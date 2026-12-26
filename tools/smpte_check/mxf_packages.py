# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Content Packages of the Essence Containers, with their byte positions, and the Index Table offsets that point at them
(ST 377-1 11), for mxf_smpte_check.py."""

import struct
from collections import namedtuple

from mxf_klv import *  # noqa: F401,F403

# start: byte offset in the Essence Container stream. elements: [Element], without the Fill. size: with the Fill
Package = namedtuple("Package", "start elements size")
# at, end: offsets in the Content Package of the key and of the next element, so with the Fill that follows.
# pos: offset of the key in the file. vpos, length: the value. fill: the Fill Items after the element, [(pos, vpos, length)]
Element = namedtuple("Element", "key at end pos vpos length fill")


def content_packages(klvs, partitions):
    """BodySID -> [Package] of the Essence Containers. A Content Package starts at each key like the first one; a container
    whose first key occurs once has one Content Package (clip wrapping)."""
    containers = {}
    for n, p in enumerate(partitions):
        if p["body_sid"] == 0 or p["status"] == GENERIC_STREAM_STATUS:
            continue
        stop = partitions[n + 1]["klv_index"] if n + 1 < len(partitions) else len(klvs)
        origin = None
        for pos, key, vpos, length in klvs[p["klv_index"] + 1 : stop]:
            essence = key[8:12] == ESSENCE_ITEM_DESIGNATOR and not is_fill(key)
            if origin is None:
                if not essence:
                    continue
                origin = pos - p["body_offset"]
            packages = containers.setdefault(p["body_sid"], [])
            if essence and (not packages or key == packages[0][1][0][0]):
                packages.append([pos - origin, []])
            start, elements = packages[-1]
            end = vpos + length - origin - start
            if essence:
                elements.append([bytes(key), pos - origin - start, end, pos, vpos, length, []])
            else:
                elements[-1][2] = end
                elements[-1][6].append((pos, vpos, length))
    return {sid: [Package(start, [Element(*e) for e in elements], elements[-1][2]) for start, elements in packages]
            for sid, packages in containers.items()}


def index_entries(seg):
    """(Edit Unit, Temporal Offset, Key Frame Offset, Flags, Stream Offset, [Slice Offset]) of an Index Table Segment."""
    size, slices = seg["entry_len"], seg["slice_count"]
    if seg["start"] is None or size < 11 + 4 * slices:
        return
    for n in range(len(seg["entries"]) // size):
        entry = seg["entries"][n * size : (n + 1) * size]
        temporal, key_frame, flags, offset = struct.unpack(">bbBQ", entry[:11])
        yield seg["start"] + n, temporal, key_frame, flags, offset, struct.unpack(">%dI" % slices, entry[11 : 11 + 4 * slices])


def delta_entries(seg):
    """[(Pos Table Index, Slice, Element Delta)] of an Index Table Segment."""
    delta = seg["delta"]
    return [struct.unpack(">bBI", delta[at : at + 6]) for at in range(8, len(delta) - 5, 6)] if delta else []


def check_index_offsets(rep, containers, index_segments):
    """11.1.4 and 11.2.3: the Stream Offset (or Edit Unit Byte Count) of an Edit Unit is the start of its Content Package,
    and each Slice Offset plus Element Delta is the start of a KLV Packet in it, or its end for an empty element. Clip
    wrapped containers have one Content Package and are left out."""
    for _, seg in index_segments:
        packages = containers.get(seg["body_sid"], [])
        if len(packages) < 2 or seg["start"] is None:
            continue
        faults = {}
        deltas = delta_entries(seg)
        if seg["eubc"]:
            last = seg["start"] + seg["duration"] if seg["duration"] else len(packages)
            units = ((n, n * seg["eubc"], ()) for n in range(seg["start"], min(last, len(packages))))
        else:
            units = ((n, offset, slices) for n, _, _, _, offset, slices in index_entries(seg))
        for n, offset, slices in units:
            if not 0 <= n < len(packages):
                text = "no Content Package for the Edit Unit, the Essence Container has %d" % len(packages)
            elif offset != packages[n].start:
                text = "Stream Offset is not the start of the Content Package"
            else:
                starts = {e.at for e in packages[n].elements} | {packages[n].size}
                starts |= {f[0] - e.pos + e.at for e in packages[n].elements for f in e.fill}
                wrong = [i for i, (_, part, at) in enumerate(deltas)
                         if part <= len(slices) and at + (slices[part - 1] if part else 0) not in starts]
                if not wrong:
                    continue
                text = "Delta Entry %d does not lead to the start of an element" % wrong[0]
            first, count = faults.get(text, (n, 0))
            faults[text] = (first, count + 1)
        for text, (first, count) in faults.items():
            rep.error("11.2.3", "%s: IndexSID %s, Edit Unit %d%s: %s" % (
                seg["tag"], seg["index_sid"], first, " and %d more" % (count - 1) if count > 1 else "", text))
