# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 381-1:2005 (MPEG) and ST 381-3:2025 (AVC) Generic Container mapping checks of mxf_smpte_check.py."""

import struct

from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items
from mxf_structure import batch_refs

MPEG_MAPPING_KINDS = {0x04: "MPEG ES", 0x07: "MPEG PES", 0x08: "MPEG PS", 0x09: "MPEG TS"}  # ST 381-1 Table 5 byte 14
AVC_MAPPING_KINDS = {0x0F: "AVC NAL unit stream", 0x10: "AVC byte stream"}  # ST 381-3 Table 2 byte 14
ELEMENT_TYPES = {0x05: 1, 0x06: 2, 0x07: None}  # element key byte 15 -> label byte 16 (frame, clip); 07h custom
MPEG_ITEMS = (0x15, 0x16, 0x17)  # GC Picture, Sound and Data Items
KIND_MPEG_VIDEO_DESCRIPTOR = 0x51  # ST 381-1 8.1.1, Table 8
KIND_AVC_SUB_DESCRIPTOR = 0x6E  # ST 381-3 9.2, Table 9
KIND_MULTIPLE_DESCRIPTOR = 0x44
KIND_ESSENCE_CONTAINER_DATA = 0x23
ITEM_OF_DESCRIPTOR = {0x27: 0x15, 0x28: 0x15, 0x29: 0x15, 0x51: 0x15, 0x42: 0x16, 0x47: 0x16, 0x48: 0x16}  # set kind -> GC Item
PICTURE_CODING_MPEG = bytes.fromhex("0401020201")  # Picture Essence Coding label bytes 9 to 13: MPEG picture coding
AVC_LABEL_VERSION = {0x09: 0x0D}  # ST 381-3 8.1 NOTE 2; 0Ah for the other wrappings

AVC_ITEMS = {name: (bytes.fromhex("060e2b340101010e0401060601%02x0000" % byte), length) for name, byte, length in (  # ST 381-3 Table 5
    ("Constant B Picture Flag", 0x03, 1), ("Coded Content Kind", 0x04, 1), ("Closed GOP Indicator", 0x06, 1), ("Identical GOP Indicator", 0x07, 1),
    ("Maximum GOP Size", 0x08, 2), ("Maximum B-Picture Count", 0x09, 2), ("Profile", 0x0A, 1), ("Maximum Bitrate", 0x0B, 4),
    ("Profile Constraint", 0x0C, 1), ("Level", 0x0D, 1), ("Decoding Delay", 0x0E, 1), ("Maximum Ref Frames", 0x0F, 1),
    ("Sequence Parameter Set Flag", 0x10, 1), ("Picture Parameter Set Flag", 0x11, 1), ("Average Bitrate", 0x14, 4))}
UL_SUB_DESCRIPTORS = bytes.fromhex("060e2b34010101090601010406100000")


def _mapping(ec):
    """'mpeg', 'avc' or None for an Essence Container label."""
    if len(ec) != 16 or ec[8:12] != ESSENCE_ITEM_DESIGNATOR or ec[12] != 0x02:
        return None
    return "mpeg" if ec[13] in MPEG_MAPPING_KINDS else "avc" if ec[13] in AVC_MAPPING_KINDS else None


def is_mpeg_label(ec):
    return _mapping(ec) == "mpeg"


def check_mpeg(rep, sets, all_ecs, stats, index_segments, ul_tags):
    """ST 381-1 6, 7, 8.1, A.2 and ST 381-3 7, 8, 9, 10: labels, element keys and length fields,
    descriptors and long GOP Index Entry flags."""
    mpeg = sorted(ec for ec in all_ecs if _mapping(ec) == "mpeg")
    avc = sorted(ec for ec in all_ecs if _mapping(ec) == "avc")
    if not mpeg and not avc:
        return
    wrappings = set()
    if mpeg:
        rep.info("381-1:7", "%d MPEG Essence Container labels: ST 381-1 applies" % len(mpeg))
        wrappings |= _check_mpeg_labels(rep, mpeg)
    if avc:
        rep.info("381-3:8.1", "%d AVC Essence Container labels: ST 381-3 applies" % len(avc))
        wrappings |= _check_avc_labels(rep, avc)
    _check_elements(rep, stats, wrappings, "381-1:6.1" if mpeg else "381-3:7")
    _check_descriptors(rep, sets, ul_tags)
    _check_index_flags(rep, sets, index_segments)


def _check_mpeg_labels(rep, labels):
    """ST 381-1 7, Tables 5 and 6."""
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
    return wrappings


def _check_avc_labels(rep, labels):
    """ST 381-3 8.1, Table 2: byte 16 wrapping; label version (NOTE 2, informative, so WARN)."""
    wrappings = set()
    for ec in labels:
        name = "Essence Container label %s (%s)" % (ec.hex(), AVC_MAPPING_KINDS[ec[13]])
        if ec[15] not in (0x01, 0x02, 0x03, 0x06, 0x07, 0x08, 0x09):
            rep.error("381-3:8.1", "%s: byte 16 is %02xh, not a wrapping in Table 2" % (name, ec[15]))
            continue
        if not 0x60 <= ec[14] <= 0x6F:
            rep.error("381-3:8.1", "%s: byte 15 is %02xh, not a stream_id of video (60h to 6Fh)" % (name, ec[14]))
        version = AVC_LABEL_VERSION.get(ec[15], 0x0A)
        if ec[7] != version:
            rep.warn("381-3:8.1", "%s: label version %02xh, NOTE 2 gives %02xh" % (name, ec[7], version))
        wrappings.add(0x01 if ec[15] == 0x09 else ec[15])  # field wrapping uses the frame element type (7.3)
    return wrappings


def _check_elements(rep, stats, wrappings, clause):
    """ST 381-1 6.1.2 to 6.3.4, ST 381-3 7.1 and 7.2: element type byte 15 matches a label wrapping;
    BER length field 4 bytes (frame), 8 bytes (clip), constant (custom)."""
    for (body_sid, key), (_, _, _, sizes) in sorted(stats.items()):
        if key[12] not in MPEG_ITEMS or key[14] not in ELEMENT_TYPES or key[:4] != b"\x06\x0e\x2b\x34":
            continue
        where = "BodySID %d element %s" % (body_sid, key.hex())
        wrap = ELEMENT_TYPES[key[14]]
        if wrap is not None and wrap not in wrappings:
            rep.error(clause + ".2" if clause.startswith("381-1") else clause + ".1",
                      "%s: element type %02xh, no MPEG or AVC Essence Container label with byte 16 = %02xh" % (where, key[14], wrap))
        need = {1: {4}, 2: {8}}.get(wrap)
        length_clause = clause + ".4" if clause.startswith("381-1") else clause + ".2"
        if need is not None and sizes != need:
            rep.error(length_clause, "%s: KLV length field of %s bytes, shall be %d" % (
                where, "/".join(str(n) for n in sorted(sizes)), next(iter(need))))
        elif wrap is None and (len(sizes) != 1 or not sizes <= {4, 8}):
            rep.error(length_clause, "%s: custom wrapping length field of %s bytes, shall be constant, 4 or 8" % (
                where, "/".join(str(n) for n in sorted(sizes))))


def _sub_descriptors(items, by_uid, ul_tags):
    tag = ul_tags.get(UL_SUB_DESCRIPTORS[:7] + UL_SUB_DESCRIPTORS[8:])
    if tag is None or tag not in items:
        return []
    return [by_uid[r] for r in batch_refs(items[tag]) or [] if r in by_uid]


def _check_descriptors(rep, sets, ul_tags):
    """ST 381-1 7: stream_id in label byte 15 (ISO/IEC 13818-1 E0h to EFh for video, C0h to DFh for audio). 8.1: MPEG Video Descriptor for MPEG-2 video. ST 381-3 8.2: AVC Picture Essence Coding byte 14;
    9.1: AVC Sub Descriptor (should), its required Item and reserved bits."""
    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    for kind, items in sets:
        coding, ec = items.get(0x3201), items.get(0x3004)
        stream_ids = {0x15: range(0x60, 0x70), 0x16: range(0x40, 0x60)}.get(ITEM_OF_DESCRIPTOR.get(kind))
        if stream_ids and ec is not None and _mapping(ec) == "mpeg" and ec[13] in (0x04, 0x07) and ec[14] not in stream_ids:
            rep.error("381-1:7", "Essence Container label %s of a set kind %02xh descriptor: byte 15 is %02xh, not the stream_id of its kind of stream (%02xh to %02xh)" % (
                ec.hex(), kind, ec[14], stream_ids[0], stream_ids[-1]))
        if coding is None or len(coding) != 16 or ec is None:
            continue
        mapping = _mapping(ec)
        if mapping is None or coding[8:13] != PICTURE_CODING_MPEG:
            continue
        if mapping == "mpeg" and coding[13] >> 4 in (0, 1) and kind != KIND_MPEG_VIDEO_DESCRIPTOR:
            # 8.1 names MPEG-2 long GOP; the coding label alone does not tell long GOP from I-frame only.
            rep.warn("381-1:8.1", "MPEG video Essence Descriptor is set kind %02xh, not the MPEG Video Descriptor (51h)" % kind)
        if mapping != "avc":
            continue
        if coding[13] not in (0x31, 0x32):
            rep.error("381-3:8.2", "AVC Picture Essence Coding label %s: byte 14 is %02xh, shall be 31h or 32h" % (coding.hex(), coding[13]))
        subs = [s for s in _sub_descriptors(items, by_uid, ul_tags) if s[0] == KIND_AVC_SUB_DESCRIPTOR]
        if not subs:
            rep.warn("381-3:9.1", "AVC Essence Descriptor has no AVC Sub Descriptor (should be used)")
        for _, sub in subs:
            _check_avc_sub_descriptor(rep, _Items(sub, ul_tags))


def _check_avc_sub_descriptor(rep, items):
    """ST 381-3 Table 5 to Table 8, without the stream (mxf_avc_mapping.py)."""
    values = {}
    for name, (ul, length) in AVC_ITEMS.items():
        value = items.get(ul)
        if value is not None and len(value) != length:
            rep.error("381-3:9.1", "AVC %s is %d bytes, shall be %d" % (name, len(value), length))
        elif value is not None:
            values[name] = int.from_bytes(value, "big")
    if items.get(AVC_ITEMS["Decoding Delay"][0]) is None:
        rep.error("381-3:9.1", "AVC Sub Descriptor lacks the required AVC Decoding Delay")
    if values.get("Coded Content Kind", 0) > 4:
        rep.error("381-3:9.1", "AVC Coded Content Kind is %d, values 5 to 15 are reserved (Table 6)" % values["Coded Content Kind"])
    if values.get("Profile Constraint", 0) & 3:
        rep.error("381-3:9.1", "AVC Profile Constraint %02xh: bits 1 and 0 shall be zero" % values["Profile Constraint"])
    for name in ("Sequence", "Picture"):
        flag = values.get(name + " Parameter Set Flag", 0)
        if flag & 0x0F:
            rep.error("381-3:9.1", "AVC %s Parameter Set Flag %02xh: reserved bits 3 to 0 shall be zero (Tables 7, 8)" % (name, flag))
        if flag >> 4 & 7 > 3:
            rep.error("381-3:9.1", "AVC %s Parameter Set Flag %02xh: location %d is reserved (Tables 7, 8)" % (name, flag, flag >> 4 & 7))


def _index_sids(sets):
    """IndexSID -> 'mpeg' or 'avc' for Essence Containers whose File Package has an MPEG Video Descriptor
    or a descriptor with an AVC Essence Container label."""
    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    family_of = {}
    for kind, items in sets:
        if kind != KIND_SOURCE_PACKAGE or 0x4701 not in items or 0x4401 not in items:
            continue
        desc = by_uid.get(items[0x4701])
        if desc is None:
            continue
        descs = [desc]
        if desc[0] == KIND_MULTIPLE_DESCRIPTOR:
            descs = [by_uid[r] for r in batch_refs(desc[1].get(0x3F01, b"")) or [] if r in by_uid]
        for k, d in descs:
            if k == KIND_MPEG_VIDEO_DESCRIPTOR and _mapping(d.get(0x3004, b"")) != "avc":
                family_of[items[0x4401]] = "mpeg"
            elif _mapping(d.get(0x3004, b"")) == "avc":
                family_of[items[0x4401]] = "avc"
    sids = {}
    for kind, items in sets:
        family = family_of.get(items.get(0x2701))
        if kind == KIND_ESSENCE_CONTAINER_DATA and family and len(items.get(0x3F06, b"")) == 4:
            sids[struct.unpack(">I", items[0x3F06])[0]] = family
    return sids


def _check_index_flags(rep, sets, index_segments):
    """ST 381-1 A.2 and ST 381-3 10: Key Frame Offset is 0 for an I picture and never positive.
    MPEG-2: Random Access (bit 7) implies Sequence Header (bit 6). AVC: picture type bits 1-0 are not 01."""
    sids = _index_sids(sets)
    for _, seg in index_segments:
        family = sids.get(seg["index_sid"])
        if family is None or not seg["entries"] or seg["entry_len"] < 11:
            continue
        clause = "381-1:A.2" if family == "mpeg" else "381-3:10"
        entries, size = seg["entries"], seg["entry_len"]
        bad, first = {}, {}
        for n in range(len(entries) // size):
            _, key_offset, flags = struct.unpack(">bbB", entries[n * size : n * size + 3])
            found = []
            if family == "mpeg" and flags & 0x80 and not flags & 0x40:
                found.append("bit6")
            if family == "avc" and flags & 0x03 == 0x01:
                found.append("type")
            if not flags & 0x08:  # bit 3: offsets out of range, values clipped
                if flags & 0x03 == 0 and key_offset != 0:
                    found.append("key")
                if key_offset > 0:
                    found.append("positive")
            for f in found:
                bad[f] = bad.get(f, 0) + 1
                first.setdefault(f, n)
        texts = {
            "bit6": "have Random Access set but not Sequence Header",
            "type": "have picture type bits 1-0 = 01, not used (Table 11)",
            "key": "are I pictures with a non-zero Key Frame Offset",
            "positive": "have a positive Key Frame Offset",
        }
        for f, text in texts.items():
            if f in bad:
                rep.error(clause, "%s: %d Index Entries (first %d) %s" % (seg["tag"], bad[f], first[f], text))
