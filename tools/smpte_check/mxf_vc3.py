# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 2019-4:2016 with Amendment 1:2024 (VC-3 in the Generic Container) checks of mxf_smpte_check.py.
The frame headers are read as SMPTE ST 2019-1:2016 with Amendment 1:2023 defines them; the picture is not decoded."""

import struct
from collections import namedtuple
from fractions import Fraction

from mxf_essence import track_descriptors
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
RGB_IDS = (1256, 1270)  # the only Compression IDs an RGBA descriptor goes with (9)
DEPTHS = (8, 10, 12)
RGBA_LEVELS = {0x3406: ((1019, 4079), "Component Max Ref"), 0x3407: ((4, 16), "Component Min Ref")}  # Table 7
ALPHA_LEVELS = {0x3408: ((1023, 4095), "Alpha Max Ref"), 0x3409: ((0,), "Alpha Min Ref")}

# ST 2019-1 Table C.1: Compression ID -> bytes of a compressed frame, without Alpha
HD_FRAME_SIZES = {
    1235: 917504, 1237: 606208, 1238: 917504, 1241: 917504, 1242: 606208, 1243: 917504, 1244: 606208, 1250: 458752,
    1251: 458752, 1252: 303104, 1253: 188416, 1256: 1835008, 1258: 212992, 1259: 417792, 1260: 417792,
}
HD_PARAMETERS = {row[0]: row[1:] for row in HD_CODINGS.values()}  # Compression ID -> width, height, layout, bit depth
RI_FRAME_SIZES = {1270: 1835008, 1271: 917504, 1272: 917504, 1273: 606208, 1274: 188416}  # Table C.2, for 8160 macroblocks
RI_DEPTHS = {1270: (10, 12), 1271: (10, 12), 1272: (8,), 1273: (8,), 1274: (8,)}
HEADER_VERSIONS = {1256: 2, 1258: 2, 1259: 2, 1260: 2, **{cid: 3 for cid in RI_FRAME_SIZES}}  # 1 for the others (7.2.1)
SUBSAMPLING = {0: (2, 1), 1: (2, 2), 2: (1, 1)}  # SSC -> Horizontal, Vertical Subsampling (7.2.5)
EOF_SIGNATURE = bytes.fromhex("600dc0de")  # 7.4, when there is no CRC
HEADER_BYTES = 0x2D  # up to Coding Control B
MAX_FAULTS = 5

Header = namedtuple("Header", "size version vbr ffc crc alpha height width par depth interlaced cid ssc")


def is_vc3_label(ec):
    return len(ec) == 16 and ec[8:12] == ESSENCE_ITEM_DESIGNATOR and ec[12] == 0x02 and ec[13] == 0x11


def _uint(items, tag, size):
    value = items.get(tag)
    return int.from_bytes(value, "big") if value is not None and len(value) == size else None


def check_vc3(rep, sets, all_ecs, stats, index_segments, essence=((), (), b"")):
    """ST 2019-4 6 (element key, length and value), 7 (label), 8 (compression label), 9 (descriptor values), 10.2 (index).
    essence: (KLV Packets, partitions, file data), for the frame headers."""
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
        if not _is_vc3_element(key):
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
    vbr = _check_essence(rep, sets, essence)
    _check_index(rep, stats, index_segments, vbr)


def _is_vc3_element(key):
    return key[12] == 0x15 and key[14] in ELEMENT_TYPES


def _check_index(rep, stats, index_segments, vbr):
    """10.2: a VBR stream has an Index Table; a CBR one should have one, with a constant Edit Unit size where possible."""
    if not index_segments:
        if vbr:
            rep.error("2019-4:10.2", "VC-3 variable bitrate essence without an Index Table, one shall be provided")
        else:
            rep.warn("2019-4:10.2", "VC-3 constant bitrate essence without an Index Table, one is recommended")
        return
    if vbr:
        return
    for body_sid in sorted({sid for sid, _ in stats}):
        keys = [key for sid, key in stats if sid == body_sid]
        if len(keys) == 1 and _is_vc3_element(keys[0]) and any(s.get("body_sid") == body_sid and s.get("eubc") == 0 for _, s in index_segments):
            rep.warn("2019-4:10.2", "BodySID %d holds constant bitrate VC-3 only, its Index Table should have a constant Edit Unit Byte Count" % body_sid)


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
    cid = _label_cid(coding)
    if cid is None:
        rep.error("2019-4:8", "VC-3 Picture Essence Coding byte 14 is %02xh, not in Table 4" % variant)
        return
    where = "VC-3 Compression ID %d" % cid
    if kind == 0x29:
        _check_rgba(rep, where, cid, items)
    depth = _uint(items, 0x3301, 4) if kind == 0x28 else None
    if depth is not None and depth not in DEPTHS:
        rep.error("2019-4:9", "%s: Component Depth is %d, shall be 8, 10 or 12 (Table 6)" % (where, depth))
    if variant in RI_CODINGS:
        _check_ri_raster(rep, where, kind, items)
        return
    _, width, height, layout, coded_depth = HD_CODINGS[variant]
    if depth is not None and depth < coded_depth:
        rep.error("2019-4:9", "%s: Component Depth is %d, shall not be less than %d (Table 6)" % (where, depth, coded_depth))
    expect = {0x3203: (width, 4, "Stored Width"), 0x3202: (height, 4, "Stored Height"), 0x320C: (layout, 1, "Frame Layout")}
    if kind == 0x28:
        expect[0x3302] = (1 if cid in RGB_IDS else 2, 4, "Horizontal Subsampling")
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


def _label_cid(coding):
    """Compression ID of a Picture Essence Coding label (Table 4), None when it names none."""
    if coding is None or len(coding) != 16 or coding[8:13] != VC3_CODING:
        return None
    return HD_CODINGS[coding[13]][0] if coding[13] in HD_CODINGS else RI_CODINGS.get(coding[13])


def _check_ri_raster(rep, where, kind, items):
    """Tables 5 and 6, resolution independent rasters."""
    if _uint(items, 0x320C, 1) not in (None, 0):
        rep.error("2019-4:9", "%s: Frame Layout is %d, shall be 0 for RI (Table 5)" % (where, _uint(items, 0x320C, 1)))
    for name, stored_tag, sampled_tag, display_tag in (("Width", 0x3203, 0x3205, 0x3209), ("Height", 0x3202, 0x3204, 0x3208)):
        stored, sampled, display = (_uint(items, tag, 4) for tag in (stored_tag, sampled_tag, display_tag))
        if stored is not None and stored % 16:
            rep.error("2019-4:9", "%s: RI Stored %s %d is not a multiple of 16 (Table 5)" % (where, name, stored))
        if None not in (stored, sampled) and not stored - 15 <= sampled <= stored:
            rep.error("2019-4:9", "%s: Sampled %s is %d, shall be %d to %d for RI (Table 5)" % (where, name, sampled, stored - 15, stored))
        if None not in (sampled, display) and display != sampled:
            rep.error("2019-4:9", "%s: Display %s is %d, shall be the Sampled %s, %d (Table 5)" % (where, name, display, name, sampled))
    if kind == 0x28:
        for tag, name in ((0x3302, "Horizontal Subsampling"), (0x3308, "Vertical Subsampling")):
            value = _uint(items, tag, 4)
            if value not in (None, 1, 2):
                rep.error("2019-4:9", "%s: %s is %d, shall be 1 or 2 (Table 6)" % (where, name, value))


def _check_rgba(rep, where, cid, items):
    """9: the RGBA descriptor goes with two Compression IDs; Table 7: its reference levels."""
    if cid not in RGB_IDS:
        rep.error("2019-4:9", "%s in an RGBA Picture Essence Descriptor, which shall only be used with 1256 and 1270" % where)
    levels = {**RGBA_LEVELS, **ALPHA_LEVELS}
    for tag, (legal, name) in levels.items():
        value = _uint(items, tag, 4)
        if tag in RGBA_LEVELS and cid == 1256:
            legal = legal[:1]
        if value is not None and value not in legal:
            rep.error("2019-4:9", "%s: %s is %d, shall be %s (Table 7)" % (where, name, value, " or ".join(str(n) for n in legal)))


# --- frame headers

def parse_header(raw):
    """The header of a VC-3 coding unit (ST 2019-1 7.2), None when the bytes are not one."""
    if len(raw) < HEADER_BYTES or not 1 <= raw[4] <= 4 or int.from_bytes(raw[:4], "big") < 640:
        return None
    par = ((raw[0x1C] >> 2 & 0x03) << 8 | raw[0x1F], (raw[0x1C] & 0x03) << 8 | raw[0x20])
    return Header(size=int.from_bytes(raw[:4], "big"), version=raw[4], vbr=raw[5] >> 4 & 1, ffc=raw[5] & 0x03, crc=raw[6] >> 4 & 1,
                  alpha=raw[7] & 1, height=int.from_bytes(raw[0x18:0x1A], "big"), width=int.from_bytes(raw[0x1A:0x1C], "big"),
                  par=par, depth={1: 8, 2: 10, 3: 12}.get(raw[0x21] >> 5, 0), interlaced=raw[0x22] >> 2 & 1,
                  cid=int.from_bytes(raw[0x28:0x2C], "big"), ssc=raw[0x2C] >> 5 & 0x03)


def unit_size(header):
    """Bytes of a coding unit (ST 2019-1 7.1, Tables C.1 and C.2); None for a variable bitrate."""
    if header.cid in HD_FRAME_SIZES:
        size = HD_FRAME_SIZES[header.cid] * (3 if header.alpha else 2) // 2
        return size // units_per_frame(header.cid)
    if header.vbr:
        return None
    blocks = ((header.width + 15) // 16) * ((header.height + 15) // 16)
    size = RI_FRAME_SIZES[header.cid] * blocks * (3 if header.alpha else 2) // (2 * 8160)
    return max((size + 2048) // 4096 * 4096, 8192)


def units_per_frame(cid):
    """Two coding units for interlaced video, except 1260, which is frame encoded (ST 2019-1 7.2.5)."""
    return 2 if cid != 1260 and cid in HD_PARAMETERS and HD_PARAMETERS[cid][2] == 1 else 1


def header_faults(header):
    """What the header of a coding unit has against ST 2019-1 7.2 and Tables C.1 and C.2."""
    cid = header.cid
    faults = []
    ri = cid in RI_FRAME_SIZES
    version = 4 if header.alpha and not ri else HEADER_VERSIONS.get(cid, 1)
    if header.version != version:
        faults.append("header version %d, shall be %d" % (header.version, version))
    size = 640 + (4 * ((header.height - 1088 + 15) // 16) if ri and header.height > 1088 else 0)
    if header.size != size:
        faults.append("header size %d, shall be %d" % (header.size, size))
    if header.alpha and cid in (1253, 1274):
        faults.append("Alpha flag set, shall not be for this Compression ID")
    if header.vbr and not ri:
        faults.append("variable bitrate flag set, only for 1270 to 1274")
    if ri:
        legal = {"bit depth": (header.depth, RI_DEPTHS[cid]), "scan type": (header.interlaced, (0,))}
    else:
        width, height, layout, depth = HD_PARAMETERS[cid]
        heights = (540, 1080) if cid == 1260 else (height,)  # Amendment 1:2023 changed 540 to 1080
        legal = {"samples per line": (header.width, (width,)), "active lines": (header.height, heights),
                 "bit depth": (header.depth, (depth,)), "scan type": (header.interlaced, (layout,))}
    for name, (found, values) in legal.items():
        if found not in values:
            faults.append("%s %d, shall be %s" % (name, found, " or ".join(str(n) for n in values)))
    return faults


def read_frame(data, start, end):
    """(header of the first coding unit, end of the frame, faults) of the VC-3 frame at start. The end is None when it
    cannot be told: no header, an unknown Compression ID, or a frame that does not fit."""
    header = parse_header(data[start : min(end, start + HEADER_BYTES)])
    if header is None:
        return None, None, ["no VC-3 frame header"]
    if header.cid not in HD_FRAME_SIZES and header.cid not in RI_FRAME_SIZES:
        return None, None, ["Compression ID %d, not in ST 2019-1" % header.cid]
    faults = header_faults(header)
    units = units_per_frame(header.cid)
    size = unit_size(header)
    if size is None:
        size = end - start
    if start + units * size > end:
        return header, None, faults + ["%d bytes, a frame of Compression ID %d has %d" % (end - start, header.cid, units * size)]
    for n in range(units):
        at = start + n * size
        unit = parse_header(data[at : at + HEADER_BYTES])
        if unit is None or unit._replace(ffc=0) != header._replace(ffc=0):
            faults.append("coding unit %d has no header like the first one" % (n + 1))
            continue
        ffc = n + 2 if units == 2 else 1
        if unit.ffc != ffc:
            faults.append("coding unit %d has Field/Frame Count %d, shall be %d" % (n + 1, unit.ffc, ffc))
        if not unit.crc and data[at + size - 4 : at + size] != EOF_SIGNATURE:
            faults.append("coding unit %d does not end with the End-Of-Frame signature" % (n + 1))
    return header, start + units * size, faults


def _check_essence(rep, sets, essence):
    """6.3: each element holds VC-3 frames, one when frame wrapped; 9: the frames match their descriptor.
    Returns whether a frame has a variable bitrate."""
    klvs, partitions, data = essence
    sids = {p["offset"] + p["base"]: p["body_sid"] for p in partitions}
    body_sid = None
    elements = {}  # (BodySID, key) -> [frames read, {fault: (first frame, count)}, {header: first frame}]
    for pos, key, vpos, length in klvs:
        body_sid = sids.get(pos, body_sid)
        if key[:7] != b"\x06\x0e\x2b\x34\x01\x02\x01" or key[8:12] != ESSENCE_ITEM_DESIGNATOR or not _is_vc3_element(key):
            continue
        record = elements.setdefault((body_sid, bytes(key)), [0, {}, {}])
        _read_element(record, data, vpos, vpos + length, key[14] == 0x0D)
    descriptors = track_descriptors(sets)
    for (sid, key), (_, faults, headers) in sorted(elements.items()):
        where = "BodySID %d VC-3 element %s" % (sid, key.hex())
        for text, (first, count) in list(faults.items())[:MAX_FAULTS]:
            rep.error("2019-4:6.3", "%s: frame %d: %s%s" % (where, first, text, ", and %d more frames" % (count - 1) if count > 1 else ""))
        if len(faults) > MAX_FAULTS:
            rep.error("2019-4:6.3", "%s: and %d more kinds of fault" % (where, len(faults) - MAX_FAULTS))
        found = descriptors.get((sid, int.from_bytes(key[12:16], "big")))
        if found is None or not is_vc3_label(found[1].get(0x3004, b"")):
            rep.error("2019-4:9", "%s has no Essence Descriptor with a VC-3 label" % where)
            continue
        seen = set()
        for header, first in headers.items():
            for clause, text in descriptor_differences(found[0], found[1], header):
                if text not in seen:
                    seen.add(text)
                    rep.error(clause, "%s: frame %d: %s" % (where, first, text))
    return any(header.vbr for _, _, headers in elements.values() for header in headers)


def _read_element(record, data, start, end, clip):
    """Adds the frames of one KLV value to the record of its element. A clip with a variable bitrate says nowhere how
    long a frame is: only its first one is read."""
    while True:
        header, stop, faults = read_frame(data, start, end)
        if stop is not None and stop < end and not clip:
            faults.append("the element goes on after the frame, for %d bytes" % (end - stop))
        for text in faults:
            first, count = record[1].get(text, (record[0], 0))
            record[1][text] = (first, count + 1)
        if header is not None:
            record[2].setdefault(header._replace(ffc=0, crc=0), record[0])
        record[0] += 1
        if stop is None or stop >= end or not clip:
            return
        start = stop


def descriptor_differences(kind, items, header):
    """8 and 9: [(clause, text)] of the descriptor values that do not match the header of a frame."""
    out = []
    cid = _label_cid(items.get(0x3201))
    if cid is not None and cid != header.cid:
        return [("2019-4:8", "Compression ID %d, the Picture Essence Coding label says %d" % (header.cid, cid))]

    def compare(tag, value, name):
        found = _uint(items, tag, 4)
        if found is not None and found != value:
            out.append(("2019-4:9", "%s is %d, the frame header gives %d" % (name, found, value)))

    if header.cid in RI_FRAME_SIZES:
        for size, name, stored, sampled in ((header.width, "Width", 0x3203, 0x3205), (header.height, "Height", 0x3202, 0x3204)):
            compare(stored, (size + 15) // 16 * 16, "Stored " + name)
            compare(sampled, size, "Sampled " + name)
        out += _aspect_difference(items, header)
    alpha = header.alpha or header.version >= 4
    if kind == 0x28:
        depth = _uint(items, 0x3301, 4)
        if depth is not None and depth < header.depth:
            out.append(("2019-4:9", "Component Depth is %d, less than the %d of the frame header" % (depth, header.depth)))
        if header.ssc in SUBSAMPLING:
            compare(0x3302, SUBSAMPLING[header.ssc][0], "Horizontal Subsampling")
            compare(0x3308, SUBSAMPLING[header.ssc][1], "Vertical Subsampling")
        alpha_depth = _uint(items, 0x3309, 4)
        if alpha_depth is not None and header.cid in HD_FRAME_SIZES and not alpha:
            out.append(("2019-4:9", "Alpha Sample Depth is defined, shall not be for an HD frame header version below 4"))
        elif header.alpha and alpha_depth != depth:
            out.append(("2019-4:9", "Alpha Sample Depth is %s, shall match Component Depth %s, the frames have Alpha" % (alpha_depth, depth)))
    elif header.cid in HD_FRAME_SIZES and not alpha:
        out += [("2019-4:9", "%s is defined, prohibited for an HD frame header version below 4" % name) for tag, (_, name) in ALPHA_LEVELS.items() if tag in items]
    return out


def _aspect_difference(items, header):
    """Table 5: the Aspect Ratio follows from the raster and the pixel aspect ratio, when the header has one."""
    raw = items.get(0x320E)
    if raw is None or len(raw) != 8 or 0 in header.par or not header.height:
        return []
    num, den = struct.unpack(">ii", raw)
    ratio = Fraction(header.width * header.par[0], header.height * header.par[1])
    if den > 0 and abs(Fraction(num, den) / ratio - 1) <= Fraction(1, 100):
        return []
    return [("2019-4:9", "Aspect Ratio is %d:%d, the frame header gives %.3f" % (num, den, float(ratio)))]
