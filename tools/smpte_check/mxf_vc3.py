# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 2019-4:2016 (VC-3 in the Generic Container) checks of mxf_smpte_check.py."""

import struct

from mxf_klv import *  # noqa: F401,F403

VC3_CODING = bytes.fromhex("0401020271")  # Picture Essence Compression label bytes 9 to 13 (Table 3)
ELEMENT_TYPES = {0x0C: 0x01, 0x0D: 0x02}  # element key byte 15 -> label byte 15 (frame, clip)
# Table 4: label byte 14 -> (Compression ID, stored width, stored height, Frame Layout, bit depth); HD rasters only
HD_CODINGS = {
    0x01: (1235, 1920, 1080, 0, 10), 0x03: (1237, 1920, 1080, 0, 8), 0x04: (1238, 1920, 1080, 0, 8),
    0x07: (1241, 1920, 540, 1, 10), 0x08: (1242, 1920, 540, 1, 8), 0x09: (1243, 1920, 540, 1, 8),
    0x0A: (1244, 1440, 540, 1, 8), 0x10: (1250, 1280, 720, 0, 10), 0x11: (1251, 1280, 720, 0, 8),
    0x12: (1252, 1280, 720, 0, 8), 0x13: (1253, 1920, 1080, 0, 8), 0x16: (1256, 1920, 1080, 0, 10),
    0x18: (1258, 960, 720, 0, 8), 0x19: (1259, 1440, 1080, 0, 8), 0x1A: (1260, 1440, 540, 1, 8),
}
RI_CODINGS = {0x24: 1270, 0x25: 1271, 0x26: 1272, 0x27: 1273, 0x28: 1274}
HD_LINE_MAPS = {(1080, 0): (42, 0), (540, 1): (21, 584), (720, 0): (26, 0)}


def is_vc3_label(ec):
    return len(ec) == 16 and ec[8:12] == ESSENCE_ITEM_DESIGNATOR and ec[12] == 0x02 and ec[13] == 0x11


def _uint(items, tag, size):
    value = items.get(tag)
    return int.from_bytes(value, "big") if value is not None and len(value) == size else None


def check_vc3(rep, sets, all_ecs, stats, index_segments):
    """ST 2019-4 6 (element key and length), 7 (label), 8 (compression label), 9 (descriptor values), 10.2 (index)."""
    labels = sorted(ec for ec in all_ecs if is_vc3_label(ec))
    if not labels:
        return
    rep.info("2019-4:7", "%d VC-3 Essence Container labels: ST 2019-4 applies" % len(labels))
    kinds = set()
    for ec in labels:
        if ec[14] not in (0x01, 0x02) or ec[15] != 0x00:
            rep.error("2019-4:7", "Essence Container label %s: bytes 15 and 16 are %02x%02x, shall be 0100 or 0200 (Table 2)" % (ec.hex(), ec[14], ec[15]))
        kinds.add(ec[14])
    for (body_sid, key), (_, _, _, sizes) in sorted(stats.items()):
        if key[12] != 0x15 or key[14] not in ELEMENT_TYPES:
            continue
        where = "BodySID %d VC-3 element %s" % (body_sid, key.hex())
        if ELEMENT_TYPES[key[14]] not in kinds:
            rep.error("2019-4:6.1.2", "%s: element type %02xh, no VC-3 label with byte 15 = %02xh" % (where, key[14], ELEMENT_TYPES[key[14]]))
        need = 4 if key[14] == 0x0C else 8
        if sizes != {need}:
            rep.warn("2019-4:6.2", "%s: KLV length field of %s bytes, should be %d" % (where, "/".join(str(n) for n in sorted(sizes)), need))
    for kind, items in sets:
        ec = items.get(0x3004)
        if ec is not None and is_vc3_label(ec):
            _check_descriptor(rep, kind, items)
    if not index_segments:
        rep.error("2019-4:10.2", "VC-3 essence without an Index Table (shall be provided for VBR; recommended for CBR)")


def _check_descriptor(rep, kind, items):
    """8, Tables 3 and 4; 9, Tables 5 to 7."""
    if kind not in (0x28, 0x29):
        rep.error("2019-4:9", "VC-3 Essence Descriptor is set kind %02xh, shall be CDCI (28h) or RGBA (29h)" % kind)
    coding = items.get(0x3201)
    if coding is None or len(coding) != 16 or coding[8:13] != VC3_CODING:
        rep.error("2019-4:8", "VC-3 Essence Descriptor Picture Essence Coding %s is not a VC-3 label (Table 3)" % (coding.hex() if coding else "missing"))
        return
    variant = coding[13]
    if coding[14:16] != b"\x00\x00":
        rep.error("2019-4:8", "VC-3 Picture Essence Coding %s: bytes 15 and 16 shall be 00h" % coding.hex())
    if variant in RI_CODINGS:
        for tag, name in ((0x3203, "Stored Width"), (0x3202, "Stored Height")):
            value = _uint(items, tag, 4)
            if value is not None and value % 16:
                rep.error("2019-4:9", "VC-3 RI Compression ID %d: %s %d is not a multiple of 16 (Table 5)" % (RI_CODINGS[variant], name, value))
        return
    if variant not in HD_CODINGS:
        rep.error("2019-4:8", "VC-3 Picture Essence Coding byte 14 is %02xh, not in Table 4" % variant)
        return
    cid, width, height, layout, depth = HD_CODINGS[variant]
    where = "VC-3 Compression ID %d" % cid
    expect = {0x3203: (width, 4, "Stored Width"), 0x3202: (height, 4, "Stored Height"), 0x320C: (layout, 1, "Frame Layout")}
    if kind == 0x28:
        expect[0x3301] = (depth, 4, "Component Depth")
        expect[0x3308] = (1, 4, "Vertical Subsampling")
    for tag, (value, size, name) in expect.items():
        found = _uint(items, tag, size)
        if found is not None and found != value:
            rep.error("2019-4:9", "%s: %s is %d, shall be %d (Tables 5 and 6)" % (where, name, found, value))
    for tag, stored, name in ((0x3205, width, "Sampled Width"), (0x3204, height, "Sampled Height"),
                              (0x3209, width, "Display Width"), (0x3208, height, "Display Height")):
        found = _uint(items, tag, 4)
        if found is not None and found != stored:
            rep.error("2019-4:9", "%s: %s is %d, shall be %d for HD (Table 5)" % (where, name, found, stored))
    line_map = items.get(0x320D)
    if line_map is not None and len(line_map) == 16:
        count, size = struct.unpack(">II", line_map[:8])
        lines = struct.unpack(">ii", line_map[8:16]) if count == 2 and size == 4 else None
        expected = HD_LINE_MAPS.get((height, layout))
        if lines is not None and expected is not None and lines != expected:
            rep.error("2019-4:9", "%s: Video Line Map {%d,%d}, shall be {%d,%d} (Table 5)" % (where, lines[0], lines[1], expected[0], expected[1]))
