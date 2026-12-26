# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Values of the File Descriptor Items of ST 377-1 Annexes F and G, for mxf_smpte_check.py."""

import struct

from mxf_klv import *  # noqa: F401,F403
from mxf_structure import _int_item

# Local Tag -> (clause, Item, struct format, values)
ENUMERATIONS = {
    0x3215: ("G.2.3", "Signal Standard", ">B", range(8)),
    0x320F: ("G.2.20", "Alpha Transparency", ">B", (0, 1)),
    0x3303: ("G.2.29", "Color Siting", ">B", (0, 1, 2, 3, 4, 5, 6, 0xFF)),
    0x3405: ("G.2.39", "Scanning Direction", ">B", range(8)),
    0x3D05: ("F.5", "Electro-Spatial Formulation", ">B", (0, 1, 2, 3, 4, 7, 8, 9, 15)),
}
# Label Items: Local Tag -> (clause, Item, bytes 9 to 12 of the labels of RP 224)
LABEL_NODES = {
    0x3201: ("G.2.25", "Picture Essence Coding", bytes.fromhex("0401")),
    0x3210: ("G.2.21", "Transfer Characteristic", bytes.fromhex("0401010101")),
    0x321A: ("F.4.1", "Coding Equations", bytes.fromhex("0401010102")),
    0x3219: ("F.4.1", "Color Primaries", bytes.fromhex("0401010103")),
    0x3D06: ("F.5", "Sound Essence Coding", bytes.fromhex("0402")),
    0x3E01: ("F.6", "Data Essence Coding", bytes.fromhex("0403")),
}
LABEL_PREFIX = bytes.fromhex("060e2b34040101")
ORGANIZATION_NODES = (0x0D, 0x0E, 0x0F)  # byte 9: labels an organization registers for itself
FULL_FRAME, SEGMENTED_FRAME = 0, 4
SUBSAMPLINGS = {(1, 1), (2, 1), (2, 2), (4, 1)}  # G.2.27
FLOAT_DEPTHS = (253, 254, 255)  # G.2.26

# G.2.25: bytes 13 to 16 of the labels of the uncompressed layouts -> (Component Depth, Horizontal and Vertical Subsampling,
# the other Items of CDCI express the same layout, multiple of the Stored Width, multiple of the Stored Height)
UNCOMPRESSED_NODE = bytes.fromhex("04010201")
UNCOMPRESSED_LAYOUTS = {
    bytes.fromhex("01010101"): (8, 1, 1, True, 1, 1),
    bytes.fromhex("01020101"): (8, 2, 1, True, 2, 1),
    bytes.fromhex("01020102"): (8, 2, 1, True, 1, 1),
    bytes.fromhex("01020103"): (8, 2, 1, False, 1, 1),
    bytes.fromhex("01020201"): (10, 2, 1, False, 48, 1),
    bytes.fromhex("01020202"): (10, 2, 1, False, 3, 1),
    bytes.fromhex("01020301"): (12, 2, 1, True, 2, 1),
    bytes.fromhex("01020401"): (16, 2, 1, True, 2, 1),
    bytes.fromhex("01030102"): (8, 2, 2, False, 2, 2),
}

# G.2.40: codes of the components of a pixel
COLOR_CODES, PALETTE_CODE, FILL_CODE = b"RGB", ord("P"), ord("F")
UNUSUAL_CODES = b"UVWXYZ"
LAYOUT_CODES = set(b"RGBArgbaFPUVWXYZuvwxyz") | {0xD8, 0xD9, 0xDA}


def check_descriptors(rep, sets):
    for _, items in sets:
        if 0x3004 not in items:
            continue
        for tag, (clause, name, form, values) in ENUMERATIONS.items():
            value = _int_item(items, tag, form, struct.calcsize(form))
            if value is not None and value not in values:
                rep.error(clause, "%s %d is not one of its values" % (name, value))
        for tag, (clause, name, node) in LABEL_NODES.items():
            value = items.get(tag, b"")
            if len(value) != 16 or not any(value):
                continue
            if value[:7] != LABEL_PREFIX or not (value[8] in ORGANIZATION_NODES or value.startswith(node, 8)):
                rep.error(clause, "%s %s is not a label of RP 224 for this Item" % (name, value.hex()))
        for tag, name, clause in ((0x3001, "Sample Rate", "F.2"),):
            value = items.get(tag, b"")
            if len(value) == 8 and min(struct.unpack(">ii", value)) <= 0:
                rep.error(clause, "%s %d/%d is not a positive number" % ((name,) + struct.unpack(">ii", value)))
        duration = _int_item(items, 0x3002, ">q", 8)
        if duration is not None and duration < 0:
            rep.error("F.2", "Container Duration %d, shall be omitted when it is not known" % duration)
        _check_scanning(rep, items)
        _check_cdci(rep, items)
        _check_layout(rep, items)


def _check_scanning(rep, items):
    """G.1.3, G.2.5, G.2.12, G.2.19: the Items whose meaning depends on the Frame Layout, and the Active Format Descriptor."""
    layout = _int_item(items, 0x320C, ">B", 1)
    for tag, name in ((0x320A, "Display X Offset"), (0x320B, "Display Y Offset")):
        offset = _int_item(items, tag, ">i", 4)
        if offset is not None and offset < 0:
            rep.error("G.1.3", "%s is %d, shall not be negative" % (name, offset))
    if 0x3212 in items and layout in (FULL_FRAME, SEGMENTED_FRAME):
        rep.warn("G.2.19", "Field Dominance present with Frame Layout %d, where it has no meaning" % layout)
    lines = items.get(0x320D)
    if lines is not None and (len(lines) != 16 or lines[:8] != struct.pack(">II", 2, 4)):
        rep.error("F.4.1", "Video Line Map is not an Array of 2 Int32")
    elif lines is not None:
        first, second = struct.unpack(">ii", lines[8:])
        if first < 0 or second < 0 or (layout in (1, 2, 3, SEGMENTED_FRAME) and first and not second):
            rep.error("G.2.12", "Video Line Map {%d, %d} with Frame Layout %s, shall have the first line of each field" % (first, second, layout))
    afd = _int_item(items, 0x3218, ">B", 1)
    if afd is not None and afd & 0x83:
        rep.error("G.2.5", "Active Format Descriptor %02xh: bits 7, 1 and 0 are reserved, shall be 0" % afd)


def _check_cdci(rep, items):
    """G.2.25 to G.2.29: component depth, subsampling and the labels of uncompressed pictures."""
    depth, horizontal, vertical = _int_item(items, 0x3301, ">I", 4), _int_item(items, 0x3302, ">I", 4), _int_item(items, 0x3308, ">I", 4)
    if depth and depth > 32 and depth not in FLOAT_DEPTHS:
        rep.error("G.2.26", "Component Depth %d, shall be a count of bits or 253 to 255" % depth)
    if horizontal and (horizontal, vertical or 1) not in SUBSAMPLINGS:
        rep.error("G.2.27", "Horizontal Subsampling %d with Vertical Subsampling %d is not one of the table" % (horizontal, vertical or 1))
    if items.get(0x3303) == b"\x04":
        rep.warn("G.2.29", "Color Siting 04h is deprecated, new encoders use 00h")
    coding = items.get(0x3201, b"")
    if len(coding) != 16 or coding[8:12] != UNCOMPRESSED_NODE or coding[12:] not in UNCOMPRESSED_LAYOUTS or depth is None:
        return
    bits, across, down, equivalent, width, height = UNCOMPRESSED_LAYOUTS[coding[12:]]
    where = "Picture Essence Coding %s" % coding[8:].hex()
    if depth != bits or (horizontal, vertical or 1) != (across, down):
        rep.error("G.2.25", "%s: Component Depth %s and Subsampling %s, %s are not the ones of the layout (%d, %d, %d)" % (
            where, depth, horizontal, vertical or 1, bits, across, down))
    if not equivalent and (0x330B in items or 0x3307 in items):
        rep.error("G.2.25", "%s: ReversedByteOrder and PaddingBits shall not be present with a layout they cannot express" % where)
    stored = _int_item(items, 0x3203, ">I", 4) or 0, _int_item(items, 0x3202, ">I", 4) or 0
    if stored[0] % width or stored[1] % height:
        rep.error("G.2.25", "%s: Stored Width %d and Height %d shall be multiples of %d and %d" % (where, stored[0], stored[1], width, height))


def _check_layout(rep, items):
    """G.2.36 to G.2.40: Pixel Layout, Palette and Palette Layout."""
    codes = {}
    for tag, name, clause in ((0x3401, "Pixel Layout", "G.2.40"), (0x3404, "Palette Layout", "G.2.38")):
        value = items.get(tag, b"")
        if len(value) != 16:
            if value:
                rep.error(clause, "%s is %d bytes, shall be 16" % (name, len(value)))
            continue
        pairs = [(value[i], value[i + 1]) for i in range(0, 16, 2)]
        used = next((n for n, pair in enumerate(pairs) if pair[0] == 0), 8)
        if any(any(pair) for pair in pairs[used:]):
            rep.error(clause, "%s %s has values after its last component" % (name, value.hex()))
        for code, bits in pairs[:used]:
            if code not in LAYOUT_CODES or not (1 <= bits <= 32 or bits in FLOAT_DEPTHS):
                rep.error(clause, "%s: component %02xh of %d bits is not in the table" % (name, code, bits))
        codes[tag] = {code for code, _ in pairs[:used]}
    pixel = codes.get(0x3401, set())
    if PALETTE_CODE in pixel:
        if pixel & set(COLOR_CODES + UNUSUAL_CODES):
            rep.error("G.2.40", "Pixel Layout has a palette code and color components")
        if 0x3403 not in items or 0x3404 not in items:
            rep.error("G.2.40", "Pixel Layout has a palette code and the Descriptor lacks the Palette or its layout")
