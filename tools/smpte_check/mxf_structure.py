#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Header Metadata checks of mxf_smpte_check.py: sets, Package hierarchy, Operational Patterns, Primer and Index Tables."""

import collections
import struct
from fractions import Fraction

from mxf_klv import *  # noqa: F401,F403


def is_encrypted_label(ul):
    """ST 429-6 Table 1 and 12: 060e2b34.0401010x.0d010301.020b0y00, y = 1 clip or frame, 2 clip, 3 frame wrapped."""
    return len(ul) == 16 and ul[8:12] == bytes.fromhex("0d010301") and ul[12] == 0x02 and ul[13] == 0x0B \
        and ul[14] in (1, 2, 3) and ul[15] == 0


def check_header_metadata(rep, header_hm, data, tag):
    """Header Metadata of the header partition: parsed once, then checked for Primer coverage (9.2.1),
    Primer entries (9.2, 9.2.2), Instance UID uniqueness (9.3.3), A.3 to A.5 Items and 6.8 references."""
    primer = None
    used = set()
    sets = []
    uids = {}  # Instance UID -> set kind
    by_uid = {}
    for _, key, vpos, length in header_hm:
        value = data[vpos : vpos + length]
        if key == PRIMER_KEY:
            primer = value
            continue
        if key[:5] != LOCAL_SET_PREFIX or key[5] not in (0x13, 0x53) or is_fill(key):
            continue
        try:
            items = {}
            for t, v in parse_set_items(key, value):
                if t in items:
                    rep.error("9.3", "%s: Local Set %s lists Local Tag %04Xh twice" % (tag, key[:16].hex(), t))
                items.setdefault(t, v)
        except ValueError as e:
            rep.error("9.3", "%s: Local Set %s: %s" % (tag, key[:16].hex(), e))
            continue
        used.update(items)
        if key[13] != 0x01 or key[8:12] == b"\x0d\x01\x04\x01":
            # Descriptive metadata (0d010401), or a set of a registered extension or private key (ST 429-18's Dolby Atmos
            # descriptor, a dark set): it is not checked, but its Instance UID resolves the references that point to it.
            kind = {b"\x0d\x01\x04\x01\x02\x01": KIND_CRYPTO_FRAMEWORK, b"\x0d\x01\x04\x01\x02\x02": KIND_CRYPTO_CONTEXT}.get(bytes(key[8:14]), KIND_EXTENSION)
        else:
            # Sets registered under byte 15 = 81h (e.g. ST 2131 0d010101.0101810d) are told apart by byte 16
            kind = 0x8100 | key[15] if key[14] == 0x81 else key[14]
        sets.append((kind, items))
        uid = items.get(0x3C0A)
        if uid is not None:
            if uid in uids:
                rep.error("9.3.3", "Instance UID %s used by more than one Header Metadata Set" % uid.hex())
            uids[uid] = kind
            by_uid[uid] = (kind, items)
    if primer is not None:
        check_primer(rep, tag, primer, used)
    for kind, items in sets:
        _check_set_items(rep, kind, items, uids)
    check_generation_uids(rep, sets)
    check_structure(rep, sets, by_uid)
    return sets


def check_generation_uids(rep, sets):
    """7.5.2 and A.3: a Set's Generation UID (0102h) weakly references the This Generation UID (3C09h) of an
    Identification Set in the same Header Metadata; Identification Sets themselves carry no Generation UID."""
    generations = {items[0x3C09] for kind, items in sets if kind == 0x30 and 0x3C09 in items}
    for kind, items in sets:
        gen = items.get(0x0102)
        if gen is None:
            continue
        if kind == 0x30:
            rep.error("A.3", "Identification Set has a Generation UID (0102h), which shall not be encoded there")
        elif len(gen) == 16 and gen not in generations:
            rep.error("7.5.2", "Generation UID %s of a Set references no Identification This Generation UID" % gen.hex())


def _require(rep, clause, what, items, required):
    for t, name in required:
        if t not in items:
            rep.error(clause, "%s lacks required %s (%04Xh)" % (what, name, t))


def check_structure(rep, sets, by_uid):
    """Annex B and E: Package, Track, Sequence, Source Clip, Timecode and Filler Sets: fixed Item lengths,
    required Items, resolving references, unique Package UIDs and Track IDs, Source Clip targets."""
    for kind, items in sets:
        for t, n in STRUCTURE_ITEM_LENGTHS.items():
            if t in items and len(items[t]) != n:
                rep.error(STRUCTURE_CLAUSES[t >> 8], "Local Tag %04Xh is %d bytes, shall be %d" % (t, len(items[t]), n))

    package_tracks = {}  # Package UID -> set of Track IDs
    for kind, items in sets:
        if kind not in (KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE):
            continue
        what = "Material Package" if kind == KIND_MATERIAL_PACKAGE else "Source Package"
        _require(rep, "B.1", what, items, ((0x4401, "Package UID"), (0x4405, "Package Creation Date"), (0x4404, "Package Modified Date"), (0x4403, "Tracks")))
        pid = items.get(0x4401)
        track_ids = set()
        if pid is not None:
            if pid in package_tracks:
                rep.error("B.1", "Package UID %s used by more than one Package" % pid.hex())
            package_tracks[pid] = track_ids
        if 0x4403 in items:
            refs = batch_refs(items[0x4403])
            if refs is None:
                rep.error("B.1", "%s Tracks batch is malformed" % what)
            for ref in refs or []:
                target = by_uid.get(ref)
                if target is None:
                    rep.error("6.8", "%s Tracks reference %s, no such Set in the header" % (what, ref.hex()))
                elif target[0] not in TRACK_KINDS:
                    rep.error("B.1", "%s Tracks reference %s, which is not a Track Set" % (what, ref.hex()))
                else:
                    tid = target[1].get(0x4801)
                    if tid is not None:
                        if tid in track_ids:
                            rep.error("B.7", "%s lists Track ID %d twice" % (what, int.from_bytes(tid, "big")))
                        track_ids.add(tid)

    for kind, items in sets:
        if kind in TRACK_KINDS:
            _require(rep, "B.6", "Track", items, ((0x4804, "Track Number"), (0x4803, "Sequence")))
            if kind == KIND_TIMELINE_TRACK:
                _require(rep, "B.12", "Timeline Track", items, ((0x4B01, "Edit Rate"), (0x4B02, "Origin")))
            elif kind == KIND_EVENT_TRACK:
                _require(rep, "B.13", "Event Track", items, ((0x4901, "Event Edit Rate"),))
            seq = items.get(0x4803)
            if seq is not None and len(seq) == 16:
                target = by_uid.get(seq)
                if target is None:
                    rep.error("6.8", "Track Sequence reference %s, no such Set in the header" % seq.hex())
                elif target[0] != KIND_SEQUENCE:
                    rep.error("B.6", "Track Sequence reference %s is not a Sequence Set" % seq.hex())
        elif kind == KIND_SEQUENCE:
            _require(rep, "B.9", "Sequence", items, ((0x0201, "Data Definition"), (0x1001, "Structural Components")))
            if 0x1001 in items:
                refs = batch_refs(items[0x1001])
                if refs is None:
                    rep.error("B.9", "Sequence Structural Components batch is malformed")
                for ref in refs or []:
                    if ref not in by_uid:
                        rep.error("6.8", "Sequence Structural Components reference %s, no such Set in the header" % ref.hex())
        elif kind == KIND_SOURCE_CLIP:
            _require(rep, "B.10", "Source Clip", items, ((0x0201, "Data Definition"), (0x1201, "Start Position"), (0x1101, "SourcePackageID"), (0x1102, "SourceTrackID")))
            pkg, tid = items.get(0x1101), items.get(0x1102)
            if pkg is not None and tid is not None and len(pkg) == 32 and len(tid) == 4 and pkg != bytes(32):
                if pkg in package_tracks:  # a Package outside the file (AS-02 external essence) is allowed
                    if tid not in package_tracks[pkg] and tid != bytes(4):
                        rep.error("B.10", "Source Clip references Track ID %d, not a Track of Package %s" % (int.from_bytes(tid, "big"), pkg.hex()))
        elif kind == KIND_TIMECODE:
            _require(rep, "B.17", "Timecode Component", items, ((0x0201, "Data Definition"), (0x1501, "Start Timecode"), (0x1502, "Rounded Timecode Base"), (0x1503, "Drop Frame")))
        elif kind == KIND_FILLER:
            _require(rep, "B.11", "Filler", items, ((0x0201, "Data Definition"),))


TrackView = collections.namedtuple("TrackView", "items role comps rate origin duration")


def _strong_ref(items, tag, by_uid):
    ref = items.get(tag)
    return by_uid.get(ref) if ref is not None and len(ref) == 16 else None


def _int_item(items, tag, fmt, size):
    value = items.get(tag)
    return struct.unpack(fmt, value)[0] if value is not None and len(value) == size else None


def _track_view(by_uid, track_items):
    """A Track with its Sequence components resolved. role: timecode, essence (Source Clips) or other."""
    seq = _strong_ref(track_items, 0x4803, by_uid)
    comps = []
    duration = None
    if seq is not None and seq[0] == KIND_SEQUENCE:
        duration = _int_item(seq[1], 0x0202, ">q", 8)
        for ref in batch_refs(seq[1].get(0x1001, b"")) or []:
            if ref in by_uid:
                comps.append(by_uid[ref])
    kinds = {k for k, _ in comps}
    role = "timecode" if KIND_TIMECODE in kinds else "essence" if KIND_SOURCE_CLIP in kinds else "other"
    rate = None
    raw = track_items.get(0x4B01)
    if raw is not None and len(raw) == 8:
        num, den = struct.unpack(">ii", raw)
        if num > 0 and den > 0:
            rate = Fraction(num, den)
    return TrackView(track_items, role, comps, rate, _int_item(track_items, 0x4B02, ">q", 8), duration)


def _seconds(count, rate):
    return Fraction(count) / rate if count is not None and rate else None


class Model:
    """Header Metadata sets indexed once: by Instance UID, Packages by Package UID, Tracks of a Package."""

    def __init__(self, sets):
        self.by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
        self.packages = {items[0x4401]: (kind, items) for kind, items in sets
                         if kind in (KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE) and 0x4401 in items}

    def tracks_of(self, items):
        refs = batch_refs(items.get(0x4403, b"")) or []
        return [_track_view(self.by_uid, self.by_uid[r][1]) for r in refs if r in self.by_uid and self.by_uid[r][0] in TRACK_KINDS]


def _check_material_packages(rep, model, mps):
    """9.5.3, 9.5.7, E.5: Material Package Tracks and Source Clips. Returns the Top-Level File Packages and per-MP links."""
    packages, tracks_of = model.packages, model.tracks_of
    top_level = {}  # Package UID -> Source Package Items
    mp_links = []  # per Material Package: (set of Top-Level Package UIDs, essence track views)
    for mp in mps:
        if 0x4701 in mp:
            rep.error("9.5.3", "Material Package has a Descriptor")
        views = tracks_of(mp)
        timecode_tracks = [v for v in views if v.role == "timecode"]
        if len(timecode_tracks) > 1:
            rep.error("9.5.3", "Material Package has %d Timecode Tracks, shall have at most one" % len(timecode_tracks))
        for v in views:
            if v.role in ("timecode", "essence") and v.origin not in (None, 0):
                rep.error("9.5.3", "Material Package %s Track has Origin %d, shall be 0" % (v.role, v.origin))
        for v in timecode_tracks:
            count = sum(1 for k, _ in v.comps if k == KIND_TIMECODE)
            if count != 1:
                rep.error("9.5.3", "Material Package Timecode Track has %d Timecode Components, shall have one" % count)
        linked = set()
        for v in views:
            if v.role != "essence":
                continue
            for kind, clip in v.comps:
                pkg = clip.get(0x1101) if kind == KIND_SOURCE_CLIP else None
                if pkg is None or len(pkg) != 32:
                    continue
                if pkg == bytes(32):
                    rep.error("9.5.3", "Material Package Essence Track has a Source Clip with a zero SourcePackageID")
                    continue
                target = packages.get(pkg)
                if target is None:
                    continue  # a Package outside the file (AS-02 external essence) cannot be checked
                if target[0] != KIND_SOURCE_PACKAGE:
                    rep.error("9.5.3/E.5", "Material Package Source Clip references a Material Package, shall reference a Source Package")
                else:
                    top_level[pkg] = target[1]
                    linked.add(pkg)
        mp_links.append((linked, [v for v in views if v.role == "essence"], views))
    return top_level, mp_links


def _package_seconds(view):
    """9.4.2, Figure 11: the duration of a File Package Track starts at its Zero Point, after the Pre-Charge."""
    if view.duration is None:
        return None
    return _seconds(view.duration - (view.origin or 0), view.rate)


def _check_file_packages(rep, model, top_level):
    """9.5.4, 9.5.5, E.3: Top-Level File Packages. Returns the Essence Track count of each."""
    by_uid, tracks_of = model.by_uid, model.tracks_of
    track_counts = []
    for pid, sp in top_level.items():
        desc = _strong_ref(sp, 0x4701, by_uid)
        if desc is None:
            rep.error("9.5.4", "Top-Level File Package %s has no resolving Descriptor" % pid.hex())
        elif 0x3004 not in desc[1] and desc[0] not in FILE_DESCRIPTOR_KINDS:
            rep.error("E.3", "Top-Level Package %s has no File Descriptor" % pid.hex())
        views = tracks_of(sp)
        essence = [v for v in views if v.role == "essence"]
        track_counts.append(len(essence))
        if len({v.rate for v in essence}) > 1:
            rep.error("9.5.5", "Top-Level File Package %s: Essence Tracks have different Edit Rates" % pid.hex())
        if len({v.origin for v in essence}) > 1:
            rep.error("9.5.5", "Top-Level File Package %s: Essence Tracks have different Origins" % pid.hex())
        if len({_seconds(v.duration, v.rate) for v in essence}) > 1:
            rep.error("9.5.5", "Top-Level File Package %s: Essence Tracks have different Sequence durations" % pid.hex())
    return track_counts


def _check_essence_container_data(rep, sets, packages, top_level):
    """A.5, 9.5.3, E.5: Essence Container Data sets. Returns the linked Package UIDs."""
    ecd_links = set()
    for kind, items in sets:
        if kind != 0x23 or len(items.get(0x2701, b"")) != 32:
            continue
        link = items[0x2701]
        ecd_links.add(link)
        if link not in packages:
            rep.error("A.5", "Essence Container Data links Package %s, no such Package in the header" % link.hex())
        elif packages[link][0] == KIND_MATERIAL_PACKAGE:
            rep.error("9.5.3", "Essence Container Data is linked to a Material Package")
        elif link not in top_level:
            rep.error("E.5", "Essence Container Data is linked to Package %s, which is not a Top-Level File Package" % link.hex())
    return ecd_links


def _check_op_axes(rep, op, model, mps, mp_links, top_level, ecd_links, track_counts):
    """8.3.1 to 8.3.3: Item and Package complexity and the qualifier bits of Operational Patterns 1 to 3."""
    packages, tracks_of = model.packages, model.tracks_of
    b13 = op[12]
    item_cx, package_cx, qual = b13, op[13], op[14]
    if package_cx not in (1, 2, 3):
        rep.error("8.3.3", "Operational Pattern byte 14 is %02xh, shall be 01h to 03h" % package_cx)
        return False
    if not qual & 1:
        rep.error("8.3.3", "Operational Pattern qualifier bit 0 (marker) is not set")
    if qual & 0xF0:
        rep.warn("8.3.3", "Operational Pattern qualifier bits 7-4 are %x, encoders should set them to zero" % (qual >> 4))

    if package_cx in (1, 2) and len(mps) > 1:
        rep.error("8.3.2", "%d Material Packages, but the Operational Pattern has no Alternate Packages" % len(mps))
    elif package_cx == 3 and len(mps) == 1:
        rep.error("8.3.2", "Alternate Packages signalled with one Material Package: signal the simplest Operational Pattern")
    for linked, _, _ in mp_links:
        if package_cx == 1 and len(linked) > 1:
            rep.error("8.3.2", "Single Package: Material Package accesses %d Top-Level File Packages" % len(linked))
        elif package_cx == 2 and len(linked) == 1 and len(mp_links) == 1:
            rep.warn("8.3.2", "Ganged Packages signalled but the Material Package accesses one Top-Level File Package")

    for linked, essence, _ in mp_links:
        for v in essence:
            clips = [c for k, c in v.comps if k == KIND_SOURCE_CLIP]
            if item_cx == 1 and len(clips) != 1:
                rep.error("8.3.1", "Single Item: Material Package Essence Track has %d Source Clips, shall have one" % len(clips))
            if item_cx == 3:
                continue
            for clip in clips:
                pkg, tid = clip.get(0x1101), clip.get(0x1102)
                target = packages.get(pkg) if pkg is not None else None
                if target is None or tid is None:
                    continue
                source = next((t for t in tracks_of(target[1]) if t.items.get(0x4801) == tid), None)
                clip_time = _seconds(_int_item(clip, 0x0202, ">q", 8), v.rate)
                if source is None or clip_time is None or clip_time == _package_seconds(source):
                    continue
                rep.error("8.3.1", "%s: Material Package Source Clip is not the same duration as the Top-Level File Package Track"
                          % ("Single Item" if item_cx == 1 else "Play-list Items"))
            if item_cx == 2:
                for clip in clips:
                    if _int_item(clip, 0x1201, ">q", 8) not in (None, 0):
                        rep.error("8.3.1", "Play-list Items: Source Clip does not start at the beginning of the Top-Level File Package")

    ext = any(pid not in ecd_links for pid in top_level)
    if top_level and bool(qual & 0x02) != ext:
        rep.error("8.3.3", "Operational Pattern qualifier bit 1 is %d, but %s" % (
            (qual >> 1) & 1, "a Top-Level File Package has no Essence Container Data" if ext else "all Essence Containers are in the file"))
    if track_counts and bool(qual & 0x08) != (max(track_counts) > 1):
        rep.error("8.3.3", "Operational Pattern qualifier bit 3 is %d, but the largest Top-Level File Package has %d Essence Tracks" % (
            (qual >> 3) & 1, max(track_counts)))
    return True


def _check_minimum_sets(rep, clause, sets, external):
    """ST 378 6.5 and ST 390 7.3.1: the number of Preface, Identification, Content Storage and Essence Container Data
    Sets of the minimum implementation. external: the essence is outside the file, so it has no Essence Container Data."""
    counts = collections.Counter(kind for kind, _ in sets)
    for kind, name, many in ((0x2F, "Preface", False), (0x30, "Identification", True), (0x18, "Content Storage", False),
                             (0x23, "Essence Container Data", False)):
        if kind == 0x23 and external:
            continue
        if counts[kind] < 1 or (counts[kind] > 1 and not many):
            rep.warn(clause, "%d %s Sets, the minimum implementation lists %s" % (counts[kind], name, "1 or more" if many else "1"))


def _check_op1a_tracks(rep, model, mp_links, top_level):
    """ST 378 6.5: the Material Package has the sets of each Essence Track of the File Package."""
    linked = {(clip.get(0x1101), clip.get(0x1102)) for _, essence, _ in mp_links for v in essence
              for kind, clip in v.comps if kind == KIND_SOURCE_CLIP}
    for pid, sp in top_level.items():
        for v in model.tracks_of(sp):
            tid = v.items.get(0x4801)
            if v.role == "essence" and tid is not None and (pid, tid) not in linked:
                rep.warn("378:6.5", "OP1a minimum implementation: no Material Package Track references File Package Track ID %d" % (
                    int.from_bytes(tid, "big")))


def _check_op1a(rep, op, model, mps, mp_links, top_level):
    """ST 378 5.1, 6.2, 6.3, 6.5: Operational Pattern 1a."""
    tracks_of = model.tracks_of
    if len(mps) == 1 and len(top_level) > 1:
        rep.error("378:5.1", "OP1a has %d Top-Level File Packages, shall have at most one" % len(top_level))
    if op[15] != 0:
        rep.error("378:6.3", "OP1a Operational Pattern byte 16 is %02xh, shall be 00h" % op[15])
    for _, _, views in mp_links:
        if not any(v.role == "timecode" for v in views):
            rep.warn("378:6.5", "OP1a minimum implementation lists a Timecode Track, Material Package has none")
    for pid in top_level:
        if not any(v.role == "timecode" for v in tracks_of(top_level[pid])):
            rep.warn("378:6.5", "OP1a minimum implementation lists a Timecode Track, File Package has none")
    views = [v for _, _, vs in mp_links for v in vs] + [v for pid in top_level for v in tracks_of(top_level[pid])]
    views = [v for v in views if v.role != "other" and v.duration is not None and v.rate]
    durations = {_package_seconds(v) for v in views if v.role != "timecode"}
    # A Timecode Track counts whole frames: the last frame of clip-wrapped sound can be incomplete
    if len(durations) > 1 or any(abs(_package_seconds(v) - d) >= 1 / v.rate for v in views if v.role == "timecode" for d in durations):
        rep.error("378:6.2", "OP1a: Tracks of the Material Package and File Package have different durations")


def check_package_hierarchy(rep, sets, op, facts=None):
    """8.3, 8.5, 9.5.3 to 9.5.7, E.1 to E.5 and ST 378 (OP1a): Package hierarchy and the Operational Pattern axes."""
    model = Model(sets)
    mps = [items for kind, items in sets if kind == KIND_MATERIAL_PACKAGE]
    if not mps:
        rep.error("9.5.7", "no Material Package in the Content Storage")
    top_level, mp_links = _check_material_packages(rep, model, mps)
    track_counts = _check_file_packages(rep, model, top_level)
    ecd_links = _check_essence_container_data(rep, sets, model.packages, top_level)

    b13 = op[12]
    if b13 == 0 or 0x04 <= b13 <= 0x0F or b13 > 0x7F:
        rep.error("8.3.3", "Operational Pattern byte 13 is %02xh, outside Tables 10 and 12" % b13)
    if b13 == 0x10 and facts is not None:
        check_op_atom(rep, op, mps, mp_links, top_level, ecd_links, model.by_uid, model.tracks_of, facts)
        _check_minimum_sets(rep, "390:7.3.1", sets, False)
        _check_op_atom_recommended(rep, mp_links, facts[0])
    if b13 not in (1, 2, 3):
        return  # specialized pattern: constraints are in its own specification
    if not _check_op_axes(rep, op, model, mps, mp_links, top_level, ecd_links, track_counts):
        return
    if b13 == 1 and op[13] == 1:
        _check_op1a(rep, op, model, mps, mp_links, top_level)
        _check_op1a_tracks(rep, model, mp_links, top_level)
        _check_minimum_sets(rep, "378:6.5", sets, bool(op[14] & 0x02))


def check_op_atom(rep, op, mps, mp_links, top_level, ecd_links, by_uid, tracks_of, facts):
    """ST 390 (OP-Atom, Operational Pattern label byte 13 = 10h). facts: run-in size, Partition Packs, Index Table
    Segment records, the Preface items and whether a Random Index Pack exists."""
    partitions, segments, preface, base, has_rip = facts
    if op[7] != 2:
        rep.warn("390:7.3", "OP-Atom label has Registry Version %d, it was added at version 2" % op[7])
    if op[14] != 0 or op[15] != 0:
        rep.error("390:7.3", "OP-Atom label bytes 15 and 16 are %02x%02x, shall be 0000" % (op[14], op[15]))
    clips_many = any(sum(1 for k, _ in v.comps if k == KIND_SOURCE_CLIP) > 1 for _, essence, _ in mp_links for v in essence)
    tracks_many = any(len(essence) > 1 for _, essence, _ in mp_links)
    if op[13] != int(clips_many) | int(tracks_many) << 1:
        rep.error("390:7.3", "OP-Atom label byte 14 is %02xh, the Material Package complexity is %02xh (Table 3)" % (
            op[13], int(clips_many) | int(tracks_many) << 1))
    if len(mps) != 1:
        rep.error("390:7.2", "OP-Atom has %d Material Packages, shall have one" % len(mps))
    if len(top_level) != 1:
        rep.error("390:5", "OP-Atom has %d Top-Level File Packages, shall have one" % len(top_level))
    primary = by_uid.get(preface.get(0x3B08)) if preface is not None else None
    for pid, sp in top_level.items():
        essence = [v for v in tracks_of(sp) if v.role == "essence"]
        if len(essence) != 1:
            rep.error("390:8.2.2", "OP-Atom Top-Level File Package has %d Essence Tracks, shall have one" % len(essence))
        desc = by_uid.get(sp.get(0x4701))
        if desc is not None and desc[0] == 0x44:
            rep.error("390:8.2.1", "OP-Atom Top-Level File Package has a Multiple Descriptor")
        if pid not in ecd_links:
            rep.error("390:5", "OP-Atom Essence Container is not internal: no Essence Container Data links the Top-Level File Package")
        if primary is None or primary[1].get(0x4401) != pid:
            rep.error("390:7.2", "OP-Atom Primary Package is not set or is not the Top-Level File Package")
    if base != 0:
        rep.error("390:5", "OP-Atom run-in is %d bytes, shall be 0" % base)
    if partitions[0]["status"] != 4:
        rep.error("390:5", "OP-Atom Header Partition is not closed and complete")
    footer = partitions[-1]
    if footer["kind"] == 4 and footer["status"] != 4:
        rep.error("390:6.1", "OP-Atom Footer Partition is not closed and complete")
    for n, part in enumerate(partitions):
        if n > 0 and part["hbc"] > 0:
            rep.error("390:5", "OP-Atom partition %d repeats the Header Metadata" % n)
        if part["has_essence"] and part["ibc"] > 0:
            rep.error("390:5", "OP-Atom partition %d carries essence and an Index Table: more than one data stream" % n)
        if part["ec_count"] != 1:
            rep.error("390:8.1", "OP-Atom partition %d lists %d Essence Containers, shall list one" % (n, part["ec_count"]))
    batch = batch_refs(preface[0x3B0A]) if preface is not None and 0x3B0A in preface else None
    if batch is not None and len(batch) != 1:
        rep.error("390:8.1", "OP-Atom Preface lists %d Essence Containers, shall list one" % len(batch))
    descriptors = [by_uid.get(sp.get(0x4701)) for sp in top_level.values()]
    labels = {desc[1][0x3004] for desc in descriptors if desc is not None and 0x3004 in desc[1]}
    if len(labels) == 1:
        label = labels.pop()  # ST 429-6 6: the label of an encrypted container replaces it outside the Descriptor
        if any(ec != label and not is_encrypted_label(ec) for ec in [ec for part in partitions for ec in part["ecs"]] + (batch or [])):
            rep.error("390:8.1", "OP-Atom Descriptor Essence Container label %s differs from the Preface or a Partition Pack" % label.hex())
    sids = [part["body_sid"] for part in partitions if part["has_essence"]]
    for sid in set(sids):
        if sids.count(sid) > 1:
            rep.error("390:5", "OP-Atom essence of BodySID %d is split across %d partitions" % (sid, sids.count(sid)))
    footer_segments = [seg for n, seg in segments if n == len(partitions) - 1]
    if not footer_segments:
        rep.error("390:8.2.4", "OP-Atom has no Index Table in the Footer Partition")
    elif len(top_level) == 1:
        essence = [v for v in tracks_of(next(iter(top_level.values()))) if v.role == "essence"]
        raw = footer_segments[0]["edit_rate"]
        if len(essence) == 1 and raw is not None and len(raw) == 8 and all(seg["duration"] for seg in footer_segments):
            num, den = struct.unpack(">ii", raw)
            if num > 0 and den > 0:
                covered = _seconds(sum(seg["duration"] for seg in footer_segments), Fraction(num, den))
                total = _seconds(essence[0].duration, essence[0].rate)
                if total is not None and covered != total:
                    rep.error("390:8.2.4", "OP-Atom Index Table in the Footer Partition covers %s s of %s s of essence (sparse)" % (
                        float(covered), float(total)))
    if partitions[0]["footer"] == 0 and not has_rip:
        rep.warn("390:8.2.4", "OP-Atom Header Partition has FooterPartition 0 and the file has no Random Index Pack")


def _check_op_atom_recommended(rep, mp_links, partitions):
    """ST 390 7.3.1 (Material Package Timecode Track) and 9 (recommended partitioning)."""
    for _, _, views in mp_links:
        if not any(v.role == "timecode" for v in views):
            rep.warn("390:7.3.1", "OP-Atom minimum implementation lists a Timecode Track, Material Package has none")
    for n, part in enumerate(partitions):
        if part["has_essence"] and part["kind"] != 3:
            rep.warn("390:9", "OP-Atom partition %d is not a Body Partition and carries essence" % n)
        if part["kind"] == 3 and part["ibc"] > 0 and not part["has_essence"]:
            rep.warn("390:9", "OP-Atom Body Partition %d carries an Index Table, which belongs in the Header and Footer Partitions" % n)


def _check_picture_geometry(rep, items):
    """Annex G: Frame Layout, Stored, Sampled and Display rectangles, field offsets, Field Dominance, Video Line Map,
    and non-zero denominators of Aspect Ratio and Sample Rate."""
    def u32(tag):
        v = items.get(tag)
        return struct.unpack(">I", v)[0] if v is not None and len(v) == 4 else None

    def s32(tag):
        v = items.get(tag)
        return struct.unpack(">i", v)[0] if v is not None and len(v) == 4 else None

    layout = items[0x320C][0] if 0x320C in items and len(items[0x320C]) == 1 else None
    if layout is not None and layout not in (0, 1, 2, 3, 4, 255):
        rep.error("G.2.1", "Frame Layout %d is not 0 to 4 or 255 (unknown)" % layout)
    stored_w, stored_h = u32(0x3203), u32(0x3202)
    sampled_w = u32(0x3205) if u32(0x3205) is not None else stored_w
    sampled_h = u32(0x3204) if u32(0x3204) is not None else stored_h
    if None not in (u32(0x3205), stored_w) and u32(0x3205) > stored_w:
        rep.error("G.1.2", "Sampled Width %d is greater than Stored Width %d" % (u32(0x3205), stored_w))
    if None not in (u32(0x3204), stored_h) and u32(0x3204) > stored_h:
        rep.error("G.1.2", "Sampled Height %d is greater than Stored Height %d" % (u32(0x3204), stored_h))
    for tag, name, clause in ((0x3206, "SampledXOffset", "G.2.10"), (0x3207, "SampledYOffset", "G.2.11")):
        if s32(tag) is not None and s32(tag) < 0:
            rep.error(clause, "%s is %d, shall be non-negative" % (name, s32(tag)))
    dx = s32(0x320A) or 0
    dy = s32(0x320B) or 0
    if None not in (u32(0x3209), sampled_w) and u32(0x3209) + dx > sampled_w:
        rep.error("G.1.3", "Display Width %d with X offset %d exceeds Sampled Width %d" % (u32(0x3209), dx, sampled_w))
    if None not in (u32(0x3208), sampled_h) and u32(0x3208) + dy > sampled_h:
        rep.error("G.1.3", "Display Height %d with Y offset %d exceeds Sampled Height %d" % (u32(0x3208), dy, sampled_h))
    for tag, name, clause in ((0x3217, "DisplayF2Offset", "G.2.17"), (0x3216, "StoredF2Offset", "G.2.18")):
        if s32(tag) is not None and s32(tag) not in (0, -1):
            rep.error(clause, "%s is %d, shall be 0 or -1" % (name, s32(tag)))
        if tag in items and layout in (0, 4):
            rep.warn(clause, "%s present with Frame Layout %d, where it has no meaning" % (name, layout))
    if 0x3212 in items and len(items[0x3212]) == 1 and items[0x3212][0] not in (1, 2):
        rep.error("G.2.19", "Field Dominance %d, shall be 1 or 2" % items[0x3212][0])
    for tag, name, clause in ((0x320E, "Aspect Ratio", "G.2.4"), (0x3001, "Sample Rate", "G.2.2")):
        v = items.get(tag)
        if v is not None and len(v) == 8:
            num, den = struct.unpack(">ii", v)
            if den == 0:
                rep.error(clause, "%s has a zero denominator" % name)
    lm = items.get(0x320D)
    if lm is not None and len(lm) >= 8:
        count, elen = struct.unpack(">II", lm[:8])
        if elen == 4 and len(lm) == 8 + 4 * count and count >= 2 and layout == 0:
            second = struct.unpack(">i", lm[12:16])[0]
            if second != 0:
                rep.error("G.2.12", "Video Line Map second value is %d, shall be 0 for FULL_FRAME" % second)


def _check_descriptor_items(rep, kind, items, uids):
    """Annex F: fixed Item lengths and the required Sample Rate and Essence Container of File Descriptors."""
    for t, n in DESCRIPTOR_ITEM_LENGTHS.items():
        if t in items and len(items[t]) != n:
            rep.error(DESCRIPTOR_CLAUSES[t >> 8], "descriptor Local Tag %04Xh is %d bytes, shall be %d" % (t, len(items[t]), n))
    _check_picture_geometry(rep, items)
    in_family = kind in FILE_DESCRIPTOR_KINDS or any(t in items for t in (0x3201, 0x3203, 0x3D07))
    if in_family:
        for t, name in ((0x3001, "Sample Rate"), (0x3004, "Essence Container")):
            if t not in items:
                rep.error("F.2", "File Descriptor lacks required %s (%04Xh)" % (name, t))
    if kind == 0x44:
        if 0x3F01 not in items:
            rep.error("F.3", "Multiple Descriptor lacks required File Descriptors (3F01h)")
        else:
            refs = batch_refs(items[0x3F01])
            if refs is None:
                rep.error("F.3", "Multiple Descriptor File Descriptors batch is malformed")
            for ref in refs or []:
                if ref not in uids:
                    rep.error("6.8", "Multiple Descriptor references %s, no such Set in the header" % ref.hex())


def _check_set_items(rep, kind, items, uids):
    _check_descriptor_items(rep, kind, items, uids)
    if kind == 0x30:
        for t, name in ((0x3C01, "Company Name"), (0x3C02, "Product Name"), (0x3C04, "Version String"), (0x3C05, "Product UID"), (0x3C06, "Modification Date"), (0x3C09, "This Generation UID")):
            if t not in items:
                rep.error("A.3", "Identification lacks required %s (%04Xh)" % (name, t))
    elif kind == 0x18:
        if 0x1901 not in items:
            rep.error("A.4", "Content Storage lacks required Packages (1901h)")
        else:
            refs = batch_refs(items[0x1901])
            if refs is None:
                rep.error("A.4", "Content Storage Packages batch is malformed")
            for ref in refs or []:
                if ref not in uids:
                    rep.error("6.8", "Content Storage Packages reference %s, no such Set in the header" % ref.hex())
                elif uids[ref] not in (0x36, 0x37):
                    rep.error("E.1", "Content Storage Packages reference %s, which is not a Package Set" % ref.hex())
    elif kind == 0x23:
        for t, name in ((0x2701, "Linked Package UID"), (0x3F07, "BodySID")):
            if t not in items:
                rep.error("A.5", "Essence Container Data lacks required %s (%04Xh)" % (name, t))
    elif kind == 0x2F:
        cs = items.get(0x3B03)
        if cs is not None and len(cs) == 16 and cs not in uids:
            rep.error("6.8", "Preface Content Storage reference %s, no such Set in the header" % cs.hex())
        primary = items.get(0x3B08)
        if primary is not None and len(primary) == 16:
            # Any Package may be the default one (AS-02 uses a Source Package); only resolution is checked.
            if primary not in uids:
                rep.error("6.8", "Preface Primary Package reference %s, no such Set in the header" % primary.hex())


def batch_refs(value):
    """Items of a Batch of 16-byte references (8 + 16n). Returns None when the batch is malformed."""
    if len(value) < 8:
        return None
    count, item_len = struct.unpack(">II", value[:8])
    if item_len != 16 or len(value) != 8 + 16 * count:
        return None
    return [value[8 + 16 * i : 24 + 16 * i] for i in range(count)]


def check_primer(rep, tag, value, used_tags):
    """9.2: unique Local Tags, reserved ranges, Annex H static assignments, and every 2-byte tag of the Header Metadata listed (9.2.1)."""
    try:
        item_len, entries = parse_primer(value)
    except ValueError as e:
        rep.error("9.2", "%s: %s" % (tag, e))
        return
    if item_len != 18:
        rep.error("9.2", "%s: Primer item length %d, shall be 18" % (tag, item_len))
        return
    annex = load_annex_h()
    seen = set()
    for t, ul in entries:
        if t in seen:
            rep.error("9.2", "%s: Local Tag %04Xh listed twice" % (tag, t))
        seen.add(t)
        if t == 0x0000:
            rep.error("9.2.2", "%s: Local Tag 0000h shall not be used" % tag)
        elif t < 0x0100:
            rep.info("9.2.2", "%s: Local Tag %04Xh is in the AAF-reserved range" % (tag, t))
        if t < 0x8000:
            if t not in annex:
                rep.error("9.2.2", "%s: static Local Tag %04Xh is not assigned in Annex H" % (tag, t))
            elif ul[:7] + ul[8:] != annex[t][:7] + annex[t][8:]:  # byte 8 is the registry version
                rep.error("9.2.2", "%s: static Local Tag %04Xh maps to %s, Annex H says %s" % (tag, t, ul.hex(), annex[t].hex()))
    for t in sorted(used_tags - seen):
        rep.error("9.2.1", "%s: Local Tag %04Xh used in Header Metadata is not in the Primer" % (tag, t))


def check_index_segment(rep, tag, partition_index_sid, key, value):
    """11.2.2 / 11.2.3: key version, required Items, fixed Item lengths, Delta and Index Entry Array sizes."""
    if key[14] != 0x01:
        rep.error("11.2.2", "%s: Index Table Segment version %02xh, shall be 01h" % (tag, key[14]))
    try:
        items = parse_set_items(key, value)
    except ValueError as e:
        rep.error("11.2.3", "%s: Index Table Segment: %s" % (tag, e))
        return None
    d = {}
    for t, v in items:
        if t in d:
            rep.error("11.2.3", "%s: Index Table Segment lists Local Tag %04Xh twice" % (tag, t))
        d[t] = v
    if key[5] == 0x13 and all(len(v) <= 65535 for v in d.values()):
        rep.error("11.2.2", "%s: Index Table Segment with BER lengths and no Item above 65535 bytes, shall have 2-byte lengths" % tag)
    for t in (0x3C0A, 0x3F0B, 0x3F0C, 0x3F0D, 0x3F07, 0x3F06):
        if t not in d:
            rep.error("11.2.3", "%s: Index Table Segment lacks required Local Tag %04Xh" % (tag, t))
    fixed = {0x3F0B: 8, 0x3F0C: 8, 0x3F0D: 8, 0x3F05: 4, 0x3F06: 4, 0x3F07: 4, 0x3F08: 1, 0x3F0E: 1, 0x3F0F: 8, 0x3F10: 8, 0x3F11: 1, 0x3F12: 1, 0x3F13: 1}
    for t, n in fixed.items():
        if t in d and len(d[t]) != n:
            rep.error("11.2.3", "%s: Index Table Segment Local Tag %04Xh is %d bytes, shall be %d" % (tag, t, len(d[t]), n))
    if 0x3F06 in d and len(d[0x3F06]) == 4 and struct.unpack(">I", d[0x3F06])[0] != partition_index_sid:
        rep.error("11.2.1", "%s: IndexSID in segment differs from the Partition Pack" % tag)
    if 0x3F05 not in d:
        rep.warn("11.2.3", "%s: Index Table Segment lacks Edit Unit Byte Count (3F05h); treated as 0" % tag)
    eubc = struct.unpack(">I", d[0x3F05])[0] if 0x3F05 in d and len(d[0x3F05]) == 4 else 0
    if eubc == 0 and 0x3F0A not in d:
        rep.error("11.2.3", "%s: Index Entry Array missing although Edit Unit Byte Count is 0" % tag)
    slice_count = d[0x3F08][0] if 0x3F08 in d and len(d[0x3F08]) == 1 else 0
    pos_count = d[0x3F0E][0] if 0x3F0E in d and len(d[0x3F0E]) == 1 else 0
    start = struct.unpack(">q", d[0x3F0C])[0] if 0x3F0C in d and len(d[0x3F0C]) == 8 else None
    duration = struct.unpack(">q", d[0x3F0D])[0] if 0x3F0D in d and len(d[0x3F0D]) == 8 else None
    nie = None
    elen = 0
    if 0x3F0A in d:
        a = d[0x3F0A]
        if len(a) < 8:
            rep.error("11.2.3", "%s: Index Entry Array shorter than its header" % tag)
        else:
            nie, elen = struct.unpack(">II", a[:8])
            if len(a) != 8 + nie * elen:
                rep.error("11.2.3", "%s: Index Entry Array is %d bytes, %d entries of %d need %d" % (tag, len(a), nie, elen, 8 + nie * elen))
            elif nie > 0 and elen != 11 + 4 * slice_count + 8 * pos_count:
                rep.error("11.2.3", "%s: Index Entry length %d, Slice Count %d and PosTable Count %d need %d" % (tag, elen, slice_count, pos_count, 11 + 4 * slice_count + 8 * pos_count))
    delta = None
    if 0x3F09 in d:
        a = d[0x3F09]
        if len(a) < 8:
            rep.error("11.2.3", "%s: Delta Entry Array shorter than its header" % tag)
        else:
            nde, dlen = struct.unpack(">II", a[:8])
            if dlen != 6:
                rep.error("11.2.3", "%s: Delta Entry length %d, shall be 6" % (tag, dlen))
            if len(a) != 8 + nde * dlen:
                rep.error("11.2.3", "%s: Delta Entry Array is %d bytes, %d entries of %d need %d" % (tag, len(a), nde, dlen, 8 + nde * dlen))
            elif dlen == 6:
                delta = a
                for i in range(nde):
                    if a[8 + i * 6 + 1] > slice_count:
                        rep.error("11.2.3", "%s: Delta Entry %d names Slice %d, Slice Count is %d" % (tag, i, a[8 + i * 6 + 1], slice_count))
    if eubc == 0 and duration is not None and duration <= 0:
        rep.error("11.2.3", "%s: Index Duration %d, shall be non-zero when Edit Unit Byte Count is 0" % (tag, duration))
    if eubc == 0 and nie is not None and duration is not None and nie != duration:
        rep.error("11.1.4", "%s: %d Index Entries for an Index Duration of %d Edit Units" % (tag, nie, duration))
    return {
        "tag": tag,
        "index_sid": struct.unpack(">I", d[0x3F06])[0] if 0x3F06 in d and len(d[0x3F06]) == 4 else None,
        "body_sid": struct.unpack(">I", d[0x3F07])[0] if 0x3F07 in d and len(d[0x3F07]) == 4 else None,
        "edit_rate": d.get(0x3F0B),
        "slice_count": slice_count,
        "pos_count": pos_count,
        "vbe_count": _int_item(d, 0x3F10, ">Q", 8),
        "ext_start": _int_item(d, 0x3F0F, ">Q", 8) or 0,
        "flags": {t: d[t] for t in (0x3F11, 0x3F12, 0x3F13) if t in d},
        "delta": delta,
        "start": start,
        "duration": duration,
        "eubc": eubc,
        "entries": d[0x3F0A][8:] if nie and 0x3F0A in d and len(d[0x3F0A]) == 8 + nie * elen else b"",
        "entry_len": elen if nie else 0,
    }


def check_index_streams(rep, segments):
    """11.2.3 conditions 3, 4 and 7, and 11.2.1 rule 5. segments: [(partition number, record)] in file order."""
    streams = {}
    for _, seg in segments:
        streams.setdefault(seg["index_sid"], []).append(seg)
    for sid, segs in streams.items():
        first = segs[0]
        for seg in segs[1:]:
            for field, name in (("body_sid", "BodySID"), ("slice_count", "Slice Count"), ("delta", "Delta Entry Array"), ("edit_rate", "Index Edit Rate")):
                if seg[field] != first[field]:
                    rep.error("11.2.3", "IndexSID %s: %s differs between %s and %s" % (sid, name, first["tag"], seg["tag"]))
    per_partition = {}
    for n, seg in segments:
        per_partition.setdefault((n, seg["index_sid"]), []).append(seg)
    for (n, sid), segs in per_partition.items():
        for a, b in zip(segs, segs[1:]):
            if None in (a["start"], a["duration"], b["start"]):
                continue
            if b["start"] < a["start"] + a["duration"]:
                rep.error("11.2.1", "%s: Index Table Segments of IndexSID %s overlap or are out of order (start %d after start %d with duration %d)" % (b["tag"], sid, b["start"], a["start"], a["duration"]))
