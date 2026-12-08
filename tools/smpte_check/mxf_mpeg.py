# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 381-1:2005 (MPEG in the Generic Container) checks of mxf_smpte_check.py."""

import struct

from mxf_klv import *  # noqa: F401,F403
from mxf_structure import batch_refs

MPEG_MAPPING_KINDS = {0x04: "MPEG ES", 0x07: "MPEG PES", 0x08: "MPEG PS", 0x09: "MPEG TS"}  # Table 5 byte 14
MPEG_ELEMENT_TYPES = {0x05: 1, 0x06: 2, 0x07: None}  # element key byte 15 -> EC label byte 16 (Table 6); 07h custom
MPEG_ITEMS = (0x15, 0x16, 0x17)  # GC Picture, Sound and Data Items
KIND_MPEG_VIDEO_DESCRIPTOR = 0x51  # 8.1.1, Table 8
MPEG2_VIDEO_CODING_PREFIX = bytes.fromhex("060e2b340401010304010202")  # Picture Essence Coding, MPEG-2 video
KIND_MULTIPLE_DESCRIPTOR = 0x44
KIND_ESSENCE_CONTAINER_DATA = 0x23


def is_mpeg_label(ec):
    return len(ec) == 16 and ec[8:12] == ESSENCE_ITEM_DESIGNATOR and ec[12] == 0x02 and ec[13] in MPEG_MAPPING_KINDS


def check_mpeg(rep, sets, all_ecs, stats, index_segments):
    """ST 381-1 6 (element keys and length fields), 7 (Essence Container label), 8.1 (MPEG Video Descriptor)
    and Annex A.2 (Index Entry flags of MPEG-2 long GOP video)."""
    labels = sorted(ec for ec in all_ecs if is_mpeg_label(ec))
    if not labels:
        return
    rep.info("381-1:7", "%d MPEG Essence Container labels: ST 381-1 applies" % len(labels))
    wrappings = set()
    for ec in labels:
        name = "Essence Container label %s (%s)" % (ec.hex(), MPEG_MAPPING_KINDS[ec[13]])
        if ec[13] in (0x08, 0x09):
            if ec[14] != ec[13]:
                rep.error("381-1:7", "%s: byte 15 is %02xh, shall equal byte 14" % (name, ec[14]))
            if ec[15] != 0x02:
                rep.error("381-1:7", "%s: byte 16 is %02xh, shall be 02h (clip wrapping)" % (name, ec[15]))
        if ec[15] == 0x00 or 0x09 <= ec[15] <= 0x7E or ec[15] > 0x7F:
            rep.error("381-1:7", "%s: byte 16 is %02xh, not a wrapping in Table 6" % (name, ec[15]))
        wrappings.add(ec[15])
    _check_elements(rep, stats, wrappings)
    _check_video_descriptors(rep, sets)
    _check_index_flags(rep, sets, index_segments)


def _check_elements(rep, stats, wrappings):
    """6.1.2 to 6.3.4: element type byte 15 matches the label wrapping; BER length field of 4 or 8 bytes."""
    for (body_sid, key), (_, _, _, sizes) in sorted(stats.items()):
        if key[12] not in MPEG_ITEMS or key[14] not in MPEG_ELEMENT_TYPES or key[:4] != b"\x06\x0e\x2b\x34":
            continue
        where = "BodySID %d element %s" % (body_sid, key.hex())
        wrap = MPEG_ELEMENT_TYPES[key[14]]
        if wrap is not None and wrap not in wrappings:
            rep.error("381-1:6.1.2", "%s: element type %02xh, no MPEG Essence Container label with byte 16 = %02xh" % (where, key[14], wrap))
        need = {1: {4}, 2: {8}}.get(wrap)
        if need is not None and sizes != need:
            rep.error("381-1:6.1.4", "%s: KLV length field of %s bytes, shall be %d" % (
                where, "/".join(str(n) for n in sorted(sizes)), next(iter(need))))
        elif wrap is None and (len(sizes) != 1 or not sizes <= {4, 8}):
            rep.error("381-1:6.1.4", "%s: custom wrapping length field of %s bytes, shall be consistently 4 or 8" % (
                where, "/".join(str(n) for n in sorted(sizes))))


def _check_video_descriptors(rep, sets):
    """8.1: MPEG-2 long GOP video is described by the MPEG Video Descriptor (01.51h), which extends CDCI."""
    for kind, items in sets:
        coding = items.get(0x3201)
        ec = items.get(0x3004)
        if coding is None or len(coding) != 16 or ec is None or not is_mpeg_label(ec):
            continue
        if coding[:12] != MPEG2_VIDEO_CODING_PREFIX or coding[12] != 0x01:
            continue
        if kind != KIND_MPEG_VIDEO_DESCRIPTOR:
            # 8.1 names MPEG-2 long GOP; the coding label alone does not tell long GOP from I-frame only.
            rep.warn("381-1:8.1", "MPEG-2 video Essence Descriptor is set kind %02xh, not the MPEG Video Descriptor (51h)" % kind)


def _mpeg2_index_sids(sets):
    """IndexSIDs of Essence Containers whose File Package is described by an MPEG Video Descriptor."""
    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    mpeg_packages = set()
    for kind, items in sets:
        if kind != KIND_SOURCE_PACKAGE or 0x4701 not in items or 0x4401 not in items:
            continue
        desc = by_uid.get(items[0x4701])
        if desc is None:
            continue
        kinds = [desc[0]]
        if desc[0] == KIND_MULTIPLE_DESCRIPTOR:
            kinds = [by_uid[r][0] for r in batch_refs(desc[1].get(0x3F01, b"")) or [] if r in by_uid]
        if KIND_MPEG_VIDEO_DESCRIPTOR in kinds:
            mpeg_packages.add(items[0x4401])
    sids = set()
    for kind, items in sets:
        if kind == KIND_ESSENCE_CONTAINER_DATA and items.get(0x2701) in mpeg_packages and len(items.get(0x3F06, b"")) == 4:
            sids.add(struct.unpack(">I", items[0x3F06])[0])
    return sids


def _check_index_flags(rep, sets, index_segments):
    """A.2: Random Access (bit 7) implies Sequence Header (bit 6); an I frame has Key Frame Offset 0;
    Key Frame Offset is never positive."""
    sids = _mpeg2_index_sids(sets)
    for _, seg in index_segments:
        if seg["index_sid"] not in sids or not seg["entries"] or seg["entry_len"] < 11:
            continue
        entries, size = seg["entries"], seg["entry_len"]
        bad = {"bit6": 0, "key": 0, "positive": 0}
        first = {}
        for n in range(len(entries) // size):
            temporal, key_offset, flags = struct.unpack(">bbB", entries[n * size : n * size + 3])
            if flags & 0x80 and not flags & 0x40:
                bad["bit6"] += 1
                first.setdefault("bit6", n)
            if flags & 0x08:
                continue  # offsets out of range: clipped values
            if flags & 0x03 == 0 and key_offset != 0:
                bad["key"] += 1
                first.setdefault("key", n)
            if key_offset > 0:
                bad["positive"] += 1
                first.setdefault("positive", n)
        tag = seg["tag"]
        if bad["bit6"]:
            rep.error("381-1:A.2", "%s: %d Index Entries (first %d) have Random Access set but not Sequence Header" % (tag, bad["bit6"], first["bit6"]))
        if bad["key"]:
            rep.error("381-1:A.2", "%s: %d I frame Index Entries (first %d) have a non-zero Key Frame Offset" % (tag, bad["key"], first["key"]))
        if bad["positive"]:
            rep.error("381-1:A.2", "%s: %d Index Entries (first %d) have a positive Key Frame Offset" % (tag, bad["positive"], first["positive"]))
