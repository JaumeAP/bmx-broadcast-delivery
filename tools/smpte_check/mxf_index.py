# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Index Tables as a whole (ST 377-1 11) and the durations of the Essence Containers (9.5.5), for mxf_smpte_check.py: the Edit
Units that the segments cover, their repetitions, reordering values, and the optional Items that describe where the tables are."""

import struct

from mxf_klv import *  # noqa: F401,F403
from mxf_container import CLIP, FRAME
from mxf_mca import _Items, _ul
from mxf_packages import delta_entries, index_entries
from mxf_structure import _int_item

UL_PRECEDING_INDEX = _ul("060e2b34.0101010e.04040504.00000000")
UL_FOLLOWING_INDEX = _ul("060e2b34.0101010e.04040505.00000000")
UL_SPARSE_INDEX = _ul("060e2b34.0101010e.04040506.00000000")
UL_SINGULAR_PARTITION = _ul("060e2b34.0101010e.04060207.00000000")
SINGLE_INDEX, SINGLE_ESSENCE, FORWARD_INDEX = 0x3F11, 0x3F12, 0x3F13


def check_index(rep, sets, ul_tags, partitions, headers, containers, index_segments, data):
    """headers: essence_containers(). containers: content_packages()."""
    streams = {}
    for n, seg in index_segments:
        streams.setdefault(seg["body_sid"], []).append((n, seg))
    essence = {}  # BodySID -> [partition number]
    for n, p in enumerate(partitions):
        if p.get("has_essence") and p["status"] != GENERIC_STREAM_STATUS:
            essence.setdefault(p["body_sid"], []).append(n)
    single_essence = sum(len(at) for at in essence.values()) <= 1
    for body_sid, segments in streams.items():
        header, packages = headers.get(body_sid), containers.get(body_sid, [])
        units = edit_units(header, packages)
        _check_edit_rate(rep, header, segments)
        _check_coverage(rep, body_sid, segments, units)
        _check_repeated_offsets(rep, segments)
        for _, seg in segments:
            _check_reordering(rep, seg)
            _check_last_element(rep, seg, packages, header)
        tables = complete_tables(segments, units)
        _check_flags(rep, segments, tables, essence.get(body_sid, []), single_essence)
    _check_container_flags(rep, sets, ul_tags, partitions, essence, streams, headers, containers)
    for body_sid, header in headers.items():
        _check_durations(rep, body_sid, header, containers.get(body_sid, []))


def edit_units(header, packages):
    """The count of Edit Units of an Essence Container: its Content Packages, or what the Tracks say of a clip-wrapped one. None
    when the wrapping is another one."""
    if header is None or not packages:
        return None
    if header.wrappings == {FRAME} and len(packages) > 1:
        return len(packages)
    if header.wrappings <= {FRAME, CLIP}:
        return header.units()[0]
    return None


def _span(seg, units):
    """(first, end) Edit Units of a segment. A CBE segment of Duration 0 goes to the end of the container."""
    if seg["start"] is None or seg["duration"] is None:
        return None
    if seg["eubc"] and seg["duration"] == 0:
        return (seg["start"], max(units, seg["start"])) if units is not None else None
    return seg["start"], seg["start"] + seg["duration"]


def _check_edit_rate(rep, header, segments):
    """11.2.3 condition 7: the Index Edit Rate is the Edit Rate of the Essence Tracks."""
    rates = {v.rate for v in header.tracks if v.rate} if header is not None else set()
    for _, seg in segments:
        rate = seg["edit_rate"]
        if rate is None or len(rate) != 8 or not rates:
            continue
        num, den = struct.unpack(">ii", rate)
        if den <= 0 or any(num != den * r for r in rates):
            rep.error("11.2.3", "%s: Index Edit Rate %d/%d is not the Edit Rate of the Essence Tracks" % (seg["tag"], num, den))
            return


def _check_coverage(rep, body_sid, segments, units):
    """11.2.1 rules 5 and 6: a repetition starts when the table before it ends, unless it accumulates the segments before it."""
    known = [(n, seg, _span(seg, units)) for n, seg in segments]
    known = [k for k in known if k[2] is not None]
    if not known:
        return
    last = max(span[1] for _, _, span in known)
    if units is not None and last > units:
        rep.error("11.2.3", "BodySID %d: the Index Table goes to Edit Unit %d, the Essence Container has %d" % (body_sid, last - 1, units))
    runs = []  # [first, end] of each pass over the table
    for _, seg, (first, end) in known:
        if runs and first >= runs[-1][1]:
            runs[-1][1] = end
        else:
            runs.append([first, end])
    for before, after in zip(runs, runs[1:]):
        if after[1] < before[1]:
            rep.error("11.2.1", "BodySID %d: a repetition of the Index Table ends at Edit Unit %d, the segments before it went to %d" % (
                body_sid, after[1], before[1]))


def _check_repeated_offsets(rep, segments):
    """11.2.1 rule 4, 11.1.9: an Edit Unit has the same offsets in all the repetitions."""
    seen = {}
    for _, seg in segments:
        if seg["eubc"]:
            entries = [((seg["start"], "CBE"), seg["eubc"])]
        else:
            entries = [((entry[0], "VBE"), entry[4:]) for entry in index_entries(seg)]
        for unit, offsets in entries:
            if seen.setdefault(unit, offsets) != offsets:
                rep.error("11.2.1", "%s: Edit Unit %d has other offsets than in the segment before" % (seg["tag"], unit[0]))
                break


def _check_reordering(rep, seg):
    """11.2.3, Tables 27 and 28: the PosTable and Temporal Offset values against the Delta Entries that use them."""
    deltas = delta_entries(seg)
    positions = [d[0] for d in deltas]
    if any(p > seg["pos_count"] or p < -1 for p in positions):
        rep.error("11.2.3", "%s: a Delta Entry has PosTableIndex %d, shall be -1 to PosTable Count %d" % (
            seg["tag"], next(p for p in positions if p > seg["pos_count"] or p < -1), seg["pos_count"]))
    if seg["pos_count"] and sum(1 for p in positions if p > 0) != seg["pos_count"]:
        rep.error("11.2.3", "%s: PosTable Count %d, %d elements have an entry in the PosTable" % (
            seg["tag"], seg["pos_count"], sum(1 for p in positions if p > 0)))
    entries = list(index_entries(seg))
    moved = next((e for e in entries if e[1]), None)
    if moved is not None and deltas and -1 not in positions:
        rep.error("11.2.3", "%s: Edit Unit %d has Temporal Offset %d and no element is reordered" % (seg["tag"], moved[0], moved[1]))
    outside = next((e for e in entries if any(b < a for a, b in zip((0,) + e[5], e[5]))), None)
    if outside is not None:
        rep.error("11.1.4", "%s: the Slice Offsets of Edit Unit %d do not increase" % (seg["tag"], outside[0]))
    size, at = seg["entry_len"], 11 + 4 * seg["slice_count"]
    for n in range(len(seg["entries"]) // size if seg["pos_count"] and size >= at + 8 * seg["pos_count"] else 0):
        for i in range(seg["pos_count"]):
            num, den = struct.unpack(">ii", seg["entries"][n * size + at + 8 * i : n * size + at + 8 * i + 8])
            if den == 0 or abs(num) > abs(den):
                rep.error("11.2.3", "%s: a PosTable value of an Index Entry is %d/%d, its magnitude shall not exceed 1" % (seg["tag"], num, den))
                return


def _check_last_element(rep, seg, packages, header):
    """11.2.3 conditions 10 to 12: VBE Byte Count is the size of the last element; ExtStartOffset is for external essence."""
    if seg["body_sid"] and seg["ext_start"]:
        rep.error("11.2.3", "%s: ExtStartOffset %d for an Essence Container of this file" % (seg["tag"], seg["ext_start"]))
    if seg["vbe_count"] is None or seg["eubc"] or not packages or edit_units(header, packages) != len(packages):
        return
    end = (seg["start"] or 0) + (seg["duration"] or 0)
    if not 0 < end <= len(packages):
        return
    last = packages[end - 1].elements[-1]
    if seg["vbe_count"] not in (last.length, last.vpos - last.pos + last.length, packages[end - 1].size - last.at):
        rep.error("11.2.3", "%s: VBE Byte Count is %d, the last element has %d bytes" % (seg["tag"], seg["vbe_count"], last.length))


def complete_tables(segments, units):
    """[{partition numbers}] of each Complete Index Table: contiguous segments from Edit Unit 0 to the end of the container."""
    tables, current, reached = [], set(), 0
    for n, seg in segments:
        span = _span(seg, units)
        if span is None or units is None:
            continue
        if span[0] == 0:
            current, reached = set(), 0
        if span[0] != reached:
            continue
        current.add(n)
        reached = span[1]
        if reached >= units:
            tables.append(current)
            current, reached = set(), 0
    return tables


def _flag(value):
    return None if value is None or len(value) != 1 else bool(value[0])


def _check_flags(rep, segments, tables, essence, single_essence):
    """Table 26 and conditions 16 and 17: Single Index Location, Single Essence Location and Forward Index Direction."""
    for n, seg in segments:
        single, forward = _flag(seg["flags"].get(SINGLE_INDEX)), _flag(seg["flags"].get(FORWARD_INDEX))
        if (single is not None or forward is not None) and not tables:
            rep.error("11.2.3", "%s: Single Index Location or Forward Index Direction in a sparse or partial Index Table, shall be omitted" % seg["tag"])
            continue
        # None: a segment that a Complete Index Table of other partitions repeats
        own = next((t for t in tables if n in t), None)
        if single is not None and single != (own is not None and len(own) == 1):
            rep.error("11.2.3", "%s: Single Index Location is %s, the Index Table is in %s" % (
                seg["tag"], single, "%d partitions" % len(own) if own is not None else "other partitions too"))
        if own is None:
            continue
        if forward and essence and max(own) > min(essence):
            rep.error("11.2.3", "%s: Forward Index Direction is True, the Index Table does not come before the essence" % seg["tag"])
        elif forward is False and essence and max(own) <= min(essence):
            rep.error("11.2.3", "%s: Forward Index Direction is False, the Index Table comes before the essence" % seg["tag"])
        located = _flag(seg["flags"].get(SINGLE_ESSENCE))
        if located is not None and located != single_essence:
            rep.error("11.2.3", "%s: Single Essence Location is %s, which is not how the essence is placed" % (seg["tag"], located))


def _check_container_flags(rep, sets, ul_tags, partitions, essence, streams, headers, containers):
    """A.5, A.5.1: the optional Items of Essence Container Data that say where the Index Table is."""
    own = [p for p in partitions if p["status"] != GENERIC_STREAM_STATUS]
    mixed = [bool(p.get("has_essence")) and p["ibc"] > 0 for p in own]
    for kind, items in sets:
        if kind != 0x23:
            continue
        body_sid = _int_item(items, 0x3F07, ">I", 4)
        segments = streams.get(body_sid, [])
        units = edit_units(headers.get(body_sid), containers.get(body_sid, []))
        tables = complete_tables(segments, units)
        at = essence.get(body_sid, [])
        found = _Items(items, ul_tags)
        facts = []
        if units is not None and at:
            facts = [("Preceding Index Table", UL_PRECEDING_INDEX, any(max(t) <= min(at) for t in tables)),
                     ("Following Index Table", UL_FOLLOWING_INDEX, any(min(t) > max(at) for t in tables))]
        if units is not None:
            facts.append(("Is Sparse", UL_SPARSE_INDEX, _is_sparse(segments, units)))
        for name, ul, fact in facts:
            flag = _flag(found.get(ul))
            if flag is not None and flag != fact:
                rep.error("A.5", "Essence Container Data: %s is %s, the file has it the other way" % (name, flag))
        singular = _flag(found.get(UL_SINGULAR_PARTITION))
        every = all(m for m, p in zip(mixed, own) if p.get("has_essence")) and not (own[-1]["kind"] == 4 and own[-1]["ibc"])
        if singular is not None and not (not any(mixed) if singular else any(mixed) and every):
            rep.error("A.5.1", "Essence Container Data: Singular Partition Usage is %s, which is not how the partitions are used" % singular)


def _is_sparse(segments, units):
    """11.3: there are Edit Units without an entry between the segments."""
    reached = 0
    for first, end in sorted(s for s in (_span(seg, units) for _, seg in segments) if s is not None):
        if first > reached and reached:
            return True
        reached = max(reached, end)
    return False


def _check_durations(rep, body_sid, header, packages):
    """9.5.5 rules 13 to 17: the Essence Tracks do not go beyond the essence, and Container Duration counts the Edit Units from
    the first element that is not empty to the last one. Read in frame-wrapped containers."""
    if header.wrappings != {FRAME} or len(packages) < 2:
        return
    where = "BodySID %d" % body_sid
    for view in header.tracks:
        if view.duration is not None and (view.origin or 0) >= 0 and view.duration > len(packages):
            rep.error("9.5.5", "%s: an Essence Track lasts %d Edit Units, the Essence Container has %d" % (where, view.duration, len(packages)))
            break
    spans = {}  # last 4 bytes of the element key -> [first, last] Content Package where it is not empty
    for n, package in enumerate(packages):
        for element in package.elements:
            if element.length:
                spans.setdefault(element.key[12:], [n, n])[1] = n
    if header.descriptor is None or not spans:
        return
    numbers = {v.items.get(0x4801): v.items.get(0x4804) for v in header.tracks}
    whole = [min(s[0] for s in spans.values()), max(s[1] for s in spans.values())]
    for items, link in header.file_descriptors:
        duration = _int_item(items, 0x3002, ">q", 8)
        span = whole if link is None else spans.get(numbers.get(link))
        if duration is not None and span is not None and duration != span[1] - span[0] + 1:
            rep.error("9.5.5", "%s: Container Duration %d of a File Descriptor, its elements are in %d Edit Units" % (
                where, duration, span[1] - span[0] + 1))
