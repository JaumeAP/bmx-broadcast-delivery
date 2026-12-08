#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Check the file structure of an MXF file against SMPTE ST 377-1:2019.

Every finding cites the clause of SMPTE ST 377-1:2019 it comes from.
"ERROR" means a "shall" in the standard is not met.
"WARN" means a "should" is not met, or the file uses the older
SMPTE 377M-2004 in-file version (minor version 2).

Exit status: 0 when there is no ERROR, 1 when there is one or more,
2 when the file cannot be read or is not MXF.
"""

import functools
import mmap
import os
import struct
import sys


class NotMXF(Exception):
    """The file is not an MXF file that can be parsed; reported as exit status 2."""

PARTITION_PREFIX = bytes.fromhex("060e2b34020501010d01020101")  # 13 bytes, see 7.2.1
PRIMER_KEY = bytes.fromhex("060e2b34020501010d01020101050100")
RIP_KEY = bytes.fromhex("060e2b34020501010d01020101110100")
FILL_KEY = bytes.fromhex("060e2b34010101010301021001000000")
PREFACE_KEY = bytes.fromhex("060e2b34025301010d01010101012f00")
INDEX_KEY_PREFIX = bytes.fromhex("060e2b34025301010d0102010110")
OP_GENERIC_PREFIX = bytes.fromhex("060e2b34040101")  # Table 9 bytes 1-7
OP_GENERIC_SUFFIX = bytes.fromhex("0d010201")  # Table 9 bytes 9-12
# Annex F descriptor Items with a fixed length: static Local Tag -> bytes (Tables F.2, F.4.1, F.4.2, F.4.3, F.5)
DESCRIPTOR_ITEM_LENGTHS = {
    0x3006: 4, 0x3001: 8, 0x3002: 8, 0x3004: 16, 0x3005: 16,
    0x3215: 1, 0x320C: 1, 0x3203: 4, 0x3202: 4, 0x3216: 4, 0x3205: 4, 0x3204: 4, 0x3206: 4, 0x3207: 4, 0x3208: 4,
    0x3209: 4, 0x320A: 4, 0x320B: 4, 0x3217: 4, 0x320E: 8, 0x3218: 1, 0x320F: 1, 0x3210: 16, 0x3211: 4, 0x3213: 4,
    0x3214: 4, 0x3212: 1, 0x3201: 16, 0x321A: 16, 0x3219: 16,
    0x3301: 4, 0x3302: 4, 0x3308: 4, 0x3303: 1, 0x330B: 1, 0x3307: 2, 0x3309: 4, 0x3304: 4, 0x3305: 4, 0x3306: 4,
    0x3406: 4, 0x3407: 4, 0x3408: 4, 0x3409: 4, 0x3405: 1, 0x3401: 16,
    0x3D03: 8, 0x3D02: 1, 0x3D04: 1, 0x3D05: 1, 0x3D07: 4, 0x3D01: 4, 0x3D0C: 1, 0x3D06: 16,
}
DESCRIPTOR_CLAUSES = {0x30: "F.2", 0x32: "F.4.1", 0x33: "F.4.2", 0x34: "F.4.3", 0x3D: "F.5"}
# Set kinds of the File Descriptor family defined by ST 377-1 (Table 17): File, Generic Picture, CDCI, RGBA, Generic Sound, Generic Data, Multiple
FILE_DESCRIPTOR_KINDS = (0x25, 0x27, 0x28, 0x29, 0x42, 0x43, 0x44)
# Annex B structural metadata Items with a fixed length: static Local Tag -> bytes
STRUCTURE_ITEM_LENGTHS = {
    0x4401: 32, 0x4405: 8, 0x4404: 8, 0x4801: 4, 0x4804: 4, 0x4803: 16, 0x4B01: 8, 0x4B02: 8, 0x4901: 8, 0x4902: 8,
    0x0201: 16, 0x0202: 8, 0x1201: 8, 0x1101: 32, 0x1102: 4, 0x1501: 8, 0x1502: 2, 0x1503: 1,
}
STRUCTURE_CLAUSES = {0x44: "B.1", 0x48: "B.6", 0x4B: "B.12", 0x49: "B.13", 0x02: "B.8", 0x12: "B.10", 0x11: "B.10", 0x15: "B.17"}
# Set kinds (Table 17)
KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE = 0x36, 0x37
KIND_TIMELINE_TRACK, KIND_EVENT_TRACK, KIND_STATIC_TRACK = 0x3B, 0x39, 0x3A
KIND_SEQUENCE, KIND_SOURCE_CLIP, KIND_TIMECODE, KIND_FILLER = 0x0F, 0x11, 0x14, 0x09
TRACK_KINDS = (KIND_TIMELINE_TRACK, KIND_EVENT_TRACK, KIND_STATIC_TRACK)
LOCAL_SET_PREFIX = bytes.fromhex("060e2b3402")  # Local Sets: 06.0E.2B.34.02, byte 6 is 53h or 13h (see parse_set_items)
ESSENCE_ITEM_DESIGNATOR = bytes.fromhex("0d010301")  # ST 379-1 GC elements and system items

KIND_NAMES = {2: "header", 3: "body", 4: "footer"}
STATUS_NAMES = {1: "open incomplete", 2: "closed incomplete", 3: "open complete", 4: "closed complete"}


class Report:
    def __init__(self):
        self.items = []

    def error(self, clause, text):
        self.items.append(("ERROR", clause, text))

    def warn(self, clause, text):
        self.items.append(("WARN", clause, text))

    def info(self, clause, text):
        self.items.append(("INFO", clause, text))

    def errors(self):
        return sum(1 for i in self.items if i[0] == "ERROR")


def read_ber(data, pos):
    first = data[pos]
    if first < 0x80:
        return first, pos + 1
    n = first & 0x7F
    if n == 0 or n > 8:
        raise ValueError("bad BER length at offset %d" % pos)
    return int.from_bytes(data[pos + 1 : pos + 1 + n], "big"), pos + 1 + n


def iter_klv(data, start, end):
    pos = start
    while pos + 17 <= end:
        key = data[pos : pos + 16]
        length, vpos = read_ber(data, pos + 16)
        yield pos, key, vpos, length
        pos = vpos + length


def is_fill(key):
    # Byte 8 (registry version) is ignored for KLV Fill (ST 377-1 6.3.9).
    return key[:7] == FILL_KEY[:7] and key[8:] == FILL_KEY[8:]


def parse_partition(key, value):
    if len(value) < 88:
        raise NotMXF("Partition Pack of %d bytes is shorter than its fixed part" % len(value))
    (major, minor, kag, this_p, prev_p, footer_p, hbc, ibc, index_sid, body_offset, body_sid) = struct.unpack(
        ">HHIQQQQQIQI", value[:64]
    )
    op = value[64:80]
    count, item_len = struct.unpack(">II", value[80:88])
    if count * item_len > len(value) - 88:
        raise NotMXF("EssenceContainers batch of %d items does not fit in its Partition Pack" % count)
    ecs = [value[88 + i * item_len : 88 + (i + 1) * item_len] for i in range(count)]
    return {
        "kind": key[13],
        "status": key[14],
        "major": major,
        "minor": minor,
        "kag": kag,
        "this": this_p,
        "prev": prev_p,
        "footer": footer_p,
        "hbc": hbc,
        "ibc": ibc,
        "index_sid": index_sid,
        "body_offset": body_offset,
        "body_sid": body_sid,
        "op": op,
        "ec_count": count,
        "ec_item_len": item_len,
        "ecs": ecs,
    }


def parse_set_items(key, value):
    """(tag, bytes) pairs of a Local Set. Key byte 6 (index 5) is 53h for 2-byte lengths, 13h for BER lengths (ST 377-1 Table 25)."""
    items = []
    pos = 0
    while pos < len(value):
        if pos + 2 > len(value):
            raise ValueError("truncated local tag")
        tag = struct.unpack(">H", value[pos : pos + 2])[0]
        if key[5] == 0x13:
            try:
                length, vpos = read_ber(value, pos + 2)
            except (IndexError, ValueError):
                raise ValueError("truncated BER length of local tag %04Xh" % tag)
        else:
            if pos + 4 > len(value):
                raise ValueError("truncated local length")
            length = struct.unpack(">H", value[pos + 2 : pos + 4])[0]
            vpos = pos + 4
        if vpos + length > len(value):
            raise ValueError("local item overruns its set")
        items.append((tag, value[vpos : vpos + length]))
        pos = vpos + length
    return items


def parse_primer(value):
    """Returns (item_length, [(local tag, UL bytes)]). Raises ValueError when the batch does not fit its pack."""
    if len(value) < 8:
        raise ValueError("Primer Pack shorter than its batch header")
    count, item_len = struct.unpack(">II", value[:8])
    if len(value) != 8 + count * item_len:
        raise ValueError("Primer Pack is %d bytes, %d items of %d bytes need %d" % (len(value), count, item_len, 8 + count * item_len))
    entries = []
    if item_len == 18:
        for i in range(count):
            pos = 8 + i * 18
            entries.append((struct.unpack(">H", value[pos : pos + 2])[0], value[pos + 2 : pos + 18]))
    return item_len, entries


@functools.lru_cache(maxsize=None)
def load_annex_h():
    """Static Local Tag to UL map from Annex H, Table H.1 (tools/smpte_check/annex_h_static_tags.tsv)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "annex_h_static_tags.tsv")
    table = {}
    with open(path) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            tag, ul = line.split()
            table[int(tag, 16)] = bytes.fromhex(ul)
    return table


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
        if key[13] != 0x01:
            continue
        sets.append((key[14], items))
        uid = items.get(0x3C0A)
        if uid is not None:
            if uid in uids:
                rep.error("9.3.3", "Instance UID %s used by more than one Header Metadata Set" % uid.hex())
            uids[uid] = key[14]
            by_uid[uid] = (key[14], items)
    if primer is not None:
        check_primer(rep, tag, primer, used)
    for kind, items in sets:
        _check_set_items(rep, kind, items, uids)
    check_structure(rep, sets, by_uid)
    return sets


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
        for t, name in ((0x3C01, "Company Name"), (0x3C02, "Product Name"), (0x3C04, "Version String"), (0x3C05, "Product UID"), (0x3C06, "Modification Date")):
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
    for t in (0x3C0A, 0x3F0B, 0x3F0C, 0x3F0D, 0x3F07, 0x3F06):
        if t not in d:
            rep.error("11.2.3", "%s: Index Table Segment lacks required Local Tag %04Xh" % (tag, t))
    fixed = {0x3F0B: 8, 0x3F0C: 8, 0x3F0D: 8, 0x3F05: 4, 0x3F06: 4, 0x3F07: 4, 0x3F08: 1, 0x3F0E: 1}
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
        "delta": delta,
        "start": start,
        "duration": duration,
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




def check(path):
    """Returns (report, summary). Raises NotMXF when the file cannot be parsed as MXF."""
    rep = Report()
    with open(path, "rb") as f:
        if f.seek(0, 2) == 0:
            raise NotMXF("empty file")
        f.seek(0)
        # Memory-mapped: the file is not read into memory, only the parts that are looked at.
        data = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)

    # Run-In: up to 65535 bytes before the Header Partition key (ST 377-1 5.4).
    base = -1
    for i in range(0, min(len(data), 65536)):
        if data[i : i + 13] == PARTITION_PREFIX and i + 13 < len(data) and data[i + 13] == 0x02:
            base = i
            break
    if base < 0:
        raise NotMXF("no Header Partition Pack in the first 65536 bytes")
    if base > 0:
        rep.info("5.4", "Run-In of %d bytes" % base)

    partitions = []
    preface_seen = []
    header_hm = []
    index_segments = []
    rip = None
    try:
        klvs = list(iter_klv(data, base, len(data)))
    except (ValueError, IndexError, struct.error) as e:
        raise NotMXF("KLV parse failure: %s" % e)
    end_of_data = klvs[-1][2] + klvs[-1][3] if klvs else base
    if end_of_data != len(data):
        rep.error("6.3", "file does not end on a KLV boundary (%d trailing bytes)" % (len(data) - end_of_data))

    for idx, (pos, key, vpos, length) in enumerate(klvs):
        if key[:13] == PARTITION_PREFIX and key[13] in (2, 3, 4):
            try:
                p = parse_partition(key, data[vpos : vpos + length])
            except struct.error as e:
                raise NotMXF("Partition Pack: %s" % e)
            p["offset"] = pos - base
            p["klv_index"] = idx
            partitions.append(p)
        elif key == RIP_KEY:
            if length < 4:
                raise NotMXF("Random Index Pack of %d bytes" % length)
            rip = (pos - base, data[vpos : vpos + length], vpos + length - pos)
        elif key == PREFACE_KEY:
            try:
                preface_seen.append((len(partitions) - 1, dict(parse_set_items(key, data[vpos : vpos + length]))))
            except ValueError as e:
                rep.error("A.2", "Preface in %s partition: %s" % (KIND_NAMES[partitions[-1]["kind"]], e))

    if not partitions:
        raise NotMXF("no Partition Packs")

    header = partitions[0]
    footer = partitions[-1] if partitions[-1]["kind"] == 4 else None
    file_major, file_minor = header["major"], header["minor"]

    # 5.2.1 / 7.1 versions
    if file_major != 1:
        rep.error("7.1", "Major Version is %d, shall be 1" % file_major)
    if file_minor == 2:
        rep.warn("5.2.1", "Minor Version 2: SMPTE 377M-2004 in-file version, current is 3")
    elif file_minor != 3:
        rep.error("5.2.1", "Minor Version is %d, shall be 3 (or 2 for 377M-2004)" % file_minor)

    offsets = [p["offset"] for p in partitions]
    for n, p in enumerate(partitions):
        tag = "%s partition at %d" % (KIND_NAMES[p["kind"]], p["offset"])
        if (p["major"], p["minor"]) != (file_major, file_minor):
            rep.error("7.1", "%s: version %d.%d differs from header %d.%d" % (tag, p["major"], p["minor"], file_major, file_minor))
        if p["status"] not in STATUS_NAMES:
            rep.error("6.2.3", "%s: status byte %02xh is not 01h..04h" % (tag, p["status"]))
        if p["this"] != p["offset"]:
            rep.error("7.1", "%s: ThisPartition is %d, actual offset is %d" % (tag, p["this"], p["offset"]))
        expected_prev = offsets[n - 1] if n > 0 else 0
        if p["prev"] != expected_prev:
            rep.error("7.1/7.2.2/7.3.2/7.4.2", "%s: PreviousPartition is %d, expected %d" % (tag, p["prev"], expected_prev))
        if footer is not None and p["footer"] not in (0, footer["offset"]):
            rep.error("7.1", "%s: FooterPartition is %d, footer is at %d" % (tag, p["footer"], footer["offset"]))
        if footer is None and p["footer"] != 0:
            rep.error("7.2.2/7.3.2", "%s: FooterPartition is %d but there is no Footer Partition" % (tag, p["footer"]))
        if p["kag"] > 1048576:
            rep.error("6.4.1", "%s: KAG %d exceeds 1048576" % (tag, p["kag"]))
        if p["ec_item_len"] != 16 and p["ec_count"] > 0:
            rep.error("7.1", "%s: EssenceContainers item length %d, shall be 16" % (tag, p["ec_item_len"]))
        if p["op"] != header["op"]:
            rep.error("7.1", "%s: Operational Pattern differs from the header" % tag)
        if p["ibc"] == 0 and p["index_sid"] != 0:
            rep.error("7.1", "%s: IndexSID %d with IndexByteCount 0" % (tag, p["index_sid"]))
        if p["body_sid"] == 0 and p["body_offset"] != 0:
            rep.error("7.1", "%s: BodyOffset %d with BodySID 0" % (tag, p["body_offset"]))

        # Byte counts: walk the KLVs that belong to this partition.
        start_i = p["klv_index"] + 1
        stop_i = partitions[n + 1]["klv_index"] if n + 1 < len(partitions) else len(klvs)
        part_klvs = klvs[start_i:stop_i]
        def run_end(i, count):
            """Index of the first KLV after the run of KLVs that starts at part_klvs[i] and is count bytes long,
            and whether that run ends on a KLV boundary."""
            end_byte = part_klvs[i][0] + count
            while i < len(part_klvs) and part_klvs[i][0] < end_byte:
                i += 1
            if i < len(part_klvs):
                return i, part_klvs[i][0] == end_byte
            next_offset = klvs[stop_i][0] if stop_i < len(klvs) else len(data)
            return i, next_offset == end_byte

        i = 0
        # KLV Fill may precede the Header Metadata or the Index Table Segments (ST 377-1 6.3.9)
        if i < len(part_klvs) and is_fill(part_klvs[i][1]):
            i += 1
        if p["hbc"] > 0:
            hm_start = i
            if i >= len(part_klvs) or part_klvs[i][1] != PRIMER_KEY:
                rep.error("9.1", "%s: Header Metadata does not start with the Primer Pack" % tag)
            else:
                i, on_boundary = run_end(i, p["hbc"])
                if not on_boundary:
                    rep.error("7.1", "%s: HeaderByteCount %d does not end on a KLV boundary" % (tag, p["hbc"]))
                elif n == 0:
                    header_hm = part_klvs[hm_start:i]
        elif i < len(part_klvs) and part_klvs[i][1] == PRIMER_KEY:
            rep.error("7.1", "%s: Header Metadata present but HeaderByteCount is 0" % tag)
        if p["ibc"] > 0:
            if i < len(part_klvs) and is_fill(part_klvs[i][1]):
                i += 1
            if i >= len(part_klvs) or part_klvs[i][1][:14] != INDEX_KEY_PREFIX:
                rep.error("7.1", "%s: IndexByteCount %d but no Index Table Segment follows" % (tag, p["ibc"]))
            else:
                i, on_boundary = run_end(i, p["ibc"])
                if not on_boundary:
                    rep.error("7.1", "%s: IndexByteCount %d does not end on a KLV boundary" % (tag, p["ibc"]))
        else:
            for k in part_klvs:
                if k[1][:14] == INDEX_KEY_PREFIX:
                    rep.error("7.1", "%s: Index Table Segment present but IndexByteCount is 0" % tag)
                    break
        for k in part_klvs:
            if k[1][:14] == INDEX_KEY_PREFIX:
                seg = check_index_segment(rep, tag, p["index_sid"], k[1], data[k[2] : k[2] + k[3]])
                if seg is not None:
                    index_segments.append((n, seg))
        has_essence = any(
            k[1][8:12] == ESSENCE_ITEM_DESIGNATOR or (k[1][4] == 0x01 and not is_fill(k[1]))
            for k in part_klvs[i:]
            if k[1] != RIP_KEY
        )
        if has_essence and p["body_sid"] == 0:
            rep.error("7.2.2/7.3.2", "%s: essence present but BodySID is 0" % tag)
        if not has_essence and p["body_sid"] != 0 and p["kind"] != 4:
            rep.warn("7.2.2/7.3.2", "%s: BodySID %d but no essence in this partition" % (tag, p["body_sid"]))

    # 9.2 to A.5 and 6.8: Header Metadata of the header partition
    check_header_metadata(rep, header_hm, data, "header partition at %d" % header["offset"])

    check_index_streams(rep, index_segments)

    # 8.2 Generic UL for all Operational Patterns: bytes 1 to 7 and 9 to 12 are fixed, byte 8 is the version
    op = header["op"]
    if op[:7] != OP_GENERIC_PREFIX or op[8:12] != OP_GENERIC_SUFFIX:
        rep.error("8.2", "Operational Pattern label %s is not in the generic OP label range (Table 9)" % op.hex())

    # 7.2.2 header
    if header["prev"] != 0:
        rep.error("7.2.2", "header PreviousPartition is not 0")
    if header["hbc"] == 0:
        rep.error("7.2.2", "header HeaderByteCount is 0")
    if header["status"] in (1, 3):
        rep.info("6.2.3", "header partition is %s" % STATUS_NAMES[header["status"]])
    if header["status"] in (1, 2):
        rep.info("6.2.3", "header partition is incomplete; a later closed partition carries the final metadata")

    # 7.4 footer
    if footer is None:
        rep.warn("5.3/7.4", "no Footer Partition")
        if header["status"] in (1, 3):
            rep.error("6.2.4", "header is open and there is no Footer Partition")
    else:
        if footer["status"] not in (2, 4):
            rep.error("7.4.1", "footer status %02xh: open Footer Partitions are not permitted" % footer["status"])
        if footer["footer"] != footer["offset"]:
            rep.error("7.4.2", "footer FooterPartition %d differs from ThisPartition %d" % (footer["footer"], footer["offset"]))
        if footer["body_offset"] != 0:
            rep.error("7.4.2", "footer BodyOffset is not 0")
        if footer["body_sid"] != 0:
            rep.error("7.4.2", "footer BodySID is not 0")
        if header["status"] in (1, 3) and footer["hbc"] == 0:
            rep.error("6.2.4/7.5", "header is open and the footer has no Header Metadata")
    closed_with_hm = [p for p in partitions if p["status"] in (2, 4) and p["hbc"] > 0]
    if not closed_with_hm:
        rep.error("6.2.4", "no closed partition with Header Metadata")

    # 7.1 EssenceContainers batch the same in closed partitions with metadata
    batches = {tuple(sorted(p["ecs"])) for p in partitions if p["status"] in (2, 4)}
    if len(batches) > 1:
        rep.error("7.1", "EssenceContainers batch differs between closed partitions")

    # A.2 Preface
    if not preface_seen:
        rep.error("A.2", "no Preface set")
    for part_index, tags in preface_seen:
        where = "Preface in %s partition" % KIND_NAMES[partitions[part_index]["kind"]]
        ver = tags.get(0x3B05)
        if ver is None or len(ver) != 2:
            rep.error("A.2", "%s: Version (3B05) missing" % where)
        else:
            v = struct.unpack(">H", ver)[0]
            if v != (file_major << 8 | file_minor):
                rep.error("5.2.1/A.2", "%s: Version %d.%d does not match partition version %d.%d" % (where, v >> 8, v & 0xFF, file_major, file_minor))
        omv = tags.get(0x3B07)
        if omv is not None and len(omv) != 4:
            rep.error("A.2", "%s: ObjectModelVersion is %d bytes, shall be 4" % (where, len(omv)))
        elif omv is not None and struct.unpack(">I", omv)[0] != 1:
            rep.error("5.2.1/A.2", "%s: ObjectModelVersion is %d, shall be 1" % (where, struct.unpack(">I", omv)[0]))
        op = tags.get(0x3B09)
        if op is None:
            rep.error("A.2", "%s: OperationalPattern (3B09) missing" % where)
        elif op != header["op"]:
            rep.error("A.2/7.1", "%s: OperationalPattern differs from the Partition Pack" % where)
        if 0x3B0A not in tags:
            rep.error("A.2", "%s: EssenceContainers (3B0A) missing" % where)
        if 0x3B0B not in tags:
            rep.error("A.2", "%s: DMSchemes (3B0B) missing" % where)

    # 12 Random Index Pack
    if rip is None:
        rep.warn("12", "no Random Index Pack (optional, recommended)")
    else:
        rip_off, rip_val, rip_total = rip
        if rip_off + rip_total + base != len(data):
            rep.error("12", "Random Index Pack is not the last KLV of the file")
        pairs = (len(rip_val) - 4) // 12
        last_len = struct.unpack(">I", rip_val[-4:])[0]
        if last_len != rip_total:
            rep.error("12.2", "RIP Length %d differs from the pack length %d" % (last_len, rip_total))
        entries = [struct.unpack(">IQ", rip_val[i * 12 : i * 12 + 12]) for i in range(pairs)]
        if len(entries) != len(partitions):
            rep.error("12.2", "RIP has %d entries, file has %d partitions" % (len(entries), len(partitions)))
        for (sid, off), p in zip(entries, partitions):
            if off != p["offset"] or sid != p["body_sid"]:
                rep.error("12.2", "RIP entry (%d, %d) does not match partition (%d, %d)" % (sid, off, p["body_sid"], p["offset"]))

    summary = {
        "version": "%d.%d" % (file_major, file_minor),
        "partitions": ["%s/%s@%d" % (KIND_NAMES[p["kind"]], STATUS_NAMES.get(p["status"], "?"), p["offset"]) for p in partitions],
        "op": header["op"].hex("."),
        "kag": sorted({p["kag"] for p in partitions}),
    }
    return rep, summary


def main(argv):
    if len(argv) < 2:
        print("usage: mxf_smpte_check.py FILE.mxf [...]", file=sys.stderr)
        return 2
    worst = 0
    for path in argv[1:]:
        try:
            rep, summary = check(path)
        except OSError as e:
            print("%s: %s" % (path, e))
            worst = max(worst, 2)
            continue
        except NotMXF as e:
            print("== %s\n   not MXF: %s" % (path, e))
            worst = max(worst, 2)
            continue
        print("== %s" % path)
        if summary:
            print("   version %s, OP %s, KAG %s" % (summary["version"], summary["op"], summary["kag"]))
            print("   partitions: %s" % ", ".join(summary["partitions"]))
        for level, clause, text in rep.items:
            print("   %-5s ST 377-1 %s: %s" % (level, clause, text))
        print("   result: %s" % ("PASS" if rep.errors() == 0 else "FAIL (%d errors)" % rep.errors()))
        if rep.errors():
            worst = max(worst, 1)
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv))
