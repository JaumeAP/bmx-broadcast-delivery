# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE RDD 9:2013 (Sony MPEG Long GOP MXF interoperability) Annex B checks of mxf_smpte_check.py.

RDD 9 is a Registered Disclosure Document, not a Standard, and a file does not declare that it follows it,
so these checks run only on request (mxf_smpte_check.py --rdd9)."""

from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items
from mxf_structure import Model

MPEG_LABEL = bytes.fromhex("0d01030102046001")  # Table 4, bytes 9 to 16
AES3_LABEL = bytes.fromhex("0d01030102060300")  # Table 5, bytes 9 to 16
OTHER_GC_LABELS = (bytes.fromhex("0d010301027f0100"), bytes.fromhex("0d010301020e0000"))  # multiple wrappings, ANC frame
ITEM_RANK = {0x04: 0, 0x14: 0, 0x05: 1, 0x15: 1, 0x06: 2, 0x16: 2, 0x07: 3, 0x17: 3}  # B.1 System, Picture, Sound, Data

FILE_DESCRIPTOR_KINDS_RDD9 = (0x28, 0x51, 0x42, 0x47, 0x48, 0x5C)  # CDCI, MPEG Video, Sound, AES3, Wave, ANC
PICTURE_TAGS = (0x3215, 0x3204, 0x3205, 0x3206, 0x3207, 0x3208, 0x3209, 0x320A, 0x320B, 0x3216, 0x3217,
                0x3210, 0x3211, 0x3212, 0x3213, 0x3214, 0x3201)
CDCI_TAGS = (0x3303, 0x3304, 0x3305, 0x3306, 0x3307, 0x3308, 0x330B)
SOUND_TAGS = (0x3D02, 0x3D04)
AES3_TAGS = (0x3D10, 0x3D11)
MPEG_VIDEO_ITEMS = {  # ST 381-1 Table 7
    "SingleSequence": "02", "ConstantBframes": "03", "CodedContentType": "04", "LowDelay": "05", "ClosedGOP": "06",
    "IdenticalGOP": "07", "MaxGOP": "08", "BPictureCount": "09", "ProfileAndLevel": "0a", "BitRate": "0b",
}
INDEX_SEGMENTATION = {  # Table B.2: Edit Rate -> (Index Duration, Index Byte Count)
    (24000, 1001): (240, 0x1000), (25, 1): (240, 0x1000), (30000, 1001): (300, 0x1400),
    (50, 1): (480, 0x1E00), (60000, 1001): (600, 0x2400),
}


def check_rdd9(rep, partitions, sets, ul_tags, state, stats, all_ecs, has_rip, index_segments):
    rep.info("rdd9:B", "RDD 9 Annex B constraints requested (--rdd9)")
    _check_structure(rep, partitions, all_ecs, has_rip)
    for body_sid, st in sorted(state.items()):
        _check_content_package(rep, body_sid, st["template"])
    _check_data_item_size(rep, stats)
    _check_descriptors(rep, sets, ul_tags)
    _check_timecode_tracks(rep, sets)
    _check_index_segmentation(rep, partitions, index_segments)


def _check_structure(rep, partitions, all_ecs, has_rip):
    """B.1 KAG 512, OP1a, Generic Container, frame wrapping (labels of Tables 4 and 5); B.7 RIP."""
    for p in partitions:
        if p["kag"] != 512:
            rep.error("rdd9:B.1", "%s partition at %d: KAG %d, shall be 512" % (KIND_NAMES[p["kind"]], p["offset"], p["kag"]))
    if partitions[0]["op"][12:14] != b"\x01\x01":
        rep.error("rdd9:B.1", "Operational Pattern is not OP1a")
    for ec in sorted(e for e in all_ecs if len(e) == 16):
        if ec[8:] in (MPEG_LABEL, AES3_LABEL) or ec[8:] in OTHER_GC_LABELS:
            continue
        rep.error("rdd9:B.1", "Essence Container label %s is not a frame-wrapped Generic Container label of Tables 4 and 5" % ec.hex())
    if not has_rip:
        rep.error("rdd9:B.7", "the Random Index Pack shall be present")


def _check_content_package(rep, body_sid, template):
    """B.1: item order System, Picture, Sound, Data; one CP System Item; 1 or 2 MPEG frame-wrapped Picture
    Elements; 1 or more AES3 frame-wrapped Sound Elements; 0 or 1 Data (ANC) Element."""
    where = "BodySID %d Content Package" % body_sid
    ranks = [ITEM_RANK.get(k[12]) for k in template]
    known = [r for r in ranks if r is not None]
    if known != sorted(known):
        rep.error("rdd9:B.1", "%s: items are not in the order System, Picture, Sound, Data" % where)
    if not any(k[12] == 0x04 for k in template):
        rep.error("rdd9:B.1", "%s: no CP System Item (04h)" % where)
    if any(k[12] == 0x14 for k in template):
        rep.error("rdd9:B.1", "%s: GC System Item (14h) present, RDD 9 uses the CP System Item" % where)
    pictures = [k for k in template if k[12] == 0x15]
    if not 1 <= len(pictures) <= 2 or any(k[14] != 0x05 for k in pictures):
        rep.error("rdd9:B.1", "%s: %d Picture Elements, shall be 1 or 2 MPEG frame-wrapped (05h)" % (where, len(pictures)))
    sounds = [k for k in template if k[12] == 0x16]
    if not sounds or any(k[14] != 0x03 for k in sounds):
        rep.error("rdd9:B.1", "%s: %d Sound Elements, shall be 1 or more AES3 frame-wrapped (03h)" % (where, len(sounds)))
    data = [k for k in template if k[12] == 0x17]
    if len(data) > 1:
        rep.error("rdd9:B.1", "%s: %d Data Elements, shall be 0 or 1" % (where, len(data)))


def _check_data_item_size(rep, stats):
    """B.8.4: Data Item at most 5632 bytes (2560 for 50 and 59.94 progressive, not separated here).
    Only the element KLV is measured; the Fill that follows it is not, so this is a lower bound."""
    for (body_sid, key), (_, _, high, sizes) in sorted(stats.items()):
        if key[12] == 0x17 and 16 + max(sizes) + high > 5632:
            rep.error("rdd9:B.8.4", "BodySID %d Data Element %s: %d bytes, more than 5632" % (body_sid, key.hex(), 16 + max(sizes) + high))


def _check_descriptors(rep, sets, ul_tags):
    """B.3, Table B.1: properties every RDD 9 Essence Descriptor carries."""
    kinds = {kind for kind, _ in sets}
    for kind, items in sets:
        if kind == 0x18 and 0x1902 not in items:
            rep.error("rdd9:B.3", "Content Storage lacks Essence Container Data (1902h)")
        if kind == 0x23 and 0x3F06 not in items:
            rep.error("rdd9:B.3", "Essence Container Data lacks Index SID (3F06h)")
        if kind not in FILE_DESCRIPTOR_KINDS_RDD9:
            continue
        need = [0x3006]
        if kind in (0x28, 0x51):
            need += list(PICTURE_TAGS) + list(CDCI_TAGS)
        if kind in (0x42, 0x47, 0x48):
            need += list(SOUND_TAGS)
        if kind == 0x47:
            need += list(AES3_TAGS)
        missing = [t for t in need if t not in items]
        if missing:
            rep.error("rdd9:B.3", "Essence Descriptor set kind %02xh lacks %s" % (kind, ", ".join("%04Xh" % t for t in missing)))
        if kind == 0x51:
            view = _Items(items, ul_tags)
            absent = [name for name, last in MPEG_VIDEO_ITEMS.items()
                      if view.get(bytes.fromhex("060e2b34010101050401060201%s0000" % last)) is None]
            if absent:
                rep.error("rdd9:B.3", "MPEG Video Descriptor lacks %s" % ", ".join(absent))
    if 0x51 not in kinds:
        rep.error("rdd9:B.3", "no MPEG Video Descriptor (01.51h)")


def _check_timecode_tracks(rep, sets, prefix="rdd9"):
    """B.5: one continuous Timecode Track in the Material Package and in the File Package (RDD 9 and RDD 32 B.5)."""
    model = Model(sets)
    for kind, items in sets:
        if kind not in (KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE):
            continue
        if kind == KIND_SOURCE_PACKAGE and 0x4701 not in items:
            continue
        name = "Material Package" if kind == KIND_MATERIAL_PACKAGE else "File Package"
        timecode = [v for v in model.tracks_of(items) if v.role == "timecode"]
        if len(timecode) != 1:
            rep.error(prefix + ":B.5", "%s has %d Timecode Tracks, shall have one" % (name, len(timecode)))
        elif sum(1 for k, _ in timecode[0].comps if k == KIND_TIMECODE) != 1:
            rep.error(prefix + ":B.5", "%s Timecode Track is not one continuous Timecode Component" % name)


def _check_index_segmentation(rep, partitions, index_segments, prefix="rdd9", table=INDEX_SEGMENTATION):
    """B.6 (should): Index Duration and Index Byte Count of every index partition but the last, Table B.2
    (RDD 9 and RDD 32 B.6). A table entry gives the Index Duration and one or more allowed Index Byte Counts."""
    index_parts = [(n, seg) for n, seg in index_segments if seg["eubc"] == 0]
    for n, seg in index_parts[:-1]:
        rate = seg["edit_rate"]
        if rate is None or len(rate) != 8:
            continue
        num, den = int.from_bytes(rate[:4], "big"), int.from_bytes(rate[4:], "big")
        expected = table.get((num, den))
        if expected is None:
            continue
        duration, byte_counts = expected[0], expected[1:]
        if seg["duration"] != duration or partitions[n]["ibc"] not in byte_counts:
            rep.warn(prefix + ":B.6", "%s: Index Duration %s and Index Byte Count %d, Table B.2 gives %d and %s" % (
                seg["tag"], seg["duration"], partitions[n]["ibc"], duration, " or ".join(str(b) for b in byte_counts)))
