#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_vc3.py (ST 2019-4) and mxf_mpeg.py (ST 381-1, ST 381-3), on synthetic labels,
element statistics and descriptor Items. The valid variant of each case must not raise the clause.
Usage: smpte_codec_unit.py CHECKER_DIR
"""

import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, sys.argv[1])
import mxf_mpeg as m  # noqa: E402
import mxf_smpte_check as c  # noqa: E402
import mxf_vc3 as v  # noqa: E402
import vc3_essence as e  # noqa: E402

failures = []
count = 0


def expect(rep, name, clause, text, present):
    global count
    count += 1
    hit = any(i[1] == clause and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def case(name, bad, good, clause, text):
    rep = c.Report()
    good(rep)
    expect(rep, name + " (valid)", clause, text, False)
    rep = c.Report()
    bad(rep)
    expect(rep, name, clause, text, True)


def label(kind, b15, b16, version=0x0D):
    return bytes.fromhex("060e2b34040101") + bytes([version]) + bytes.fromhex("0d010301") + bytes([0x02, kind, b15, b16])


# --- ST 381-1 labels
def mpeg_labels(*labels):
    return lambda rep: m._check_mpeg_labels(rep, list(labels))


case("MPEG PS byte 15", mpeg_labels(label(0x08, 0x07, 0x02)), mpeg_labels(label(0x08, 0x08, 0x02)), "381-1:7", "byte 15 is 07h, shall equal byte 14")
case("MPEG PS byte 16", mpeg_labels(label(0x08, 0x08, 0x01)), mpeg_labels(label(0x08, 0x08, 0x02)), "381-1:7", "shall be 02h (clip wrapping)")
case("MPEG byte 16 outside Table 6", mpeg_labels(label(0x04, 0x01, 0x20)), mpeg_labels(label(0x04, 0x01, 0x01)), "381-1:7", "not a wrapping in Table 6")


def avc_labels(*labels):
    return lambda rep: m._check_avc_labels(rep, list(labels))


case("AVC byte 16 outside Table 2", avc_labels(label(0x0F, 0x01, 0x05)), avc_labels(label(0x0F, 0x01, 0x01, 0x0A)), "381-3:8.1", "not a wrapping in Table 2")
case("AVC label version", avc_labels(label(0x0F, 0x01, 0x01, 0x07)), avc_labels(label(0x0F, 0x01, 0x01, 0x0A)), "381-3:8.1", "label version 07h")


def elements(clause, wrappings, stats):
    return lambda rep: m._check_elements(rep, stats, wrappings, clause)


KEY_CUSTOM = bytes.fromhex("060e2b34010201010d010301") + bytes([0x15, 1, 0x07, 0])
case("custom wrapping length field", elements("381-1:6.1", set(), {(1, KEY_CUSTOM): (0, 0, 0, {4, 8})}),
     elements("381-1:6.1", set(), {(1, KEY_CUSTOM): (0, 0, 0, {4})}), "381-1:6.1.4", "custom wrapping length field")


def avc_sub(items):
    return lambda rep: m._check_avc_sub_descriptor(rep, items)


AVC_UL = {name: ul for name, (ul, _) in m.AVC_ITEMS.items()}
GOOD_SUB = {AVC_UL["Decoding Delay"]: b"\x00", AVC_UL["Coded Content Kind"]: b"\x01", AVC_UL["Sequence Parameter Set Flag"]: b"\x00",
            AVC_UL["Picture Parameter Set Flag"]: b"\x00"}
case("AVC Coded Content Kind", avc_sub({**GOOD_SUB, **{AVC_UL["Coded Content Kind"]: b"\x07"}}), avc_sub(GOOD_SUB), "381-3:9.1", "Coded Content Kind is 7")
case("AVC Sequence Parameter Set Flag", avc_sub({**GOOD_SUB, **{AVC_UL["Sequence Parameter Set Flag"]: b"\x01"}}), avc_sub(GOOD_SUB), "381-3:9.1", "Sequence Parameter Set Flag")
case("AVC Picture Parameter Set Flag", avc_sub({**GOOD_SUB, **{AVC_UL["Picture Parameter Set Flag"]: b"\x08"}}), avc_sub(GOOD_SUB), "381-3:9.1", "Picture Parameter Set Flag")
case("AVC Sequence Parameter Set Flag, location", avc_sub({**GOOD_SUB, **{AVC_UL["Sequence Parameter Set Flag"]: b"\x40"}}), avc_sub(GOOD_SUB), "381-3:9.1", "location 4 is reserved")
case("AVC Profile Constraint", avc_sub({**GOOD_SUB, **{AVC_UL["Profile Constraint"]: b"\x11"}}), avc_sub({**GOOD_SUB, **{AVC_UL["Profile Constraint"]: b"\x10"}}),
     "381-3:9.1", "bits 1 and 0 shall be zero")
case("AVC Item length", avc_sub({**GOOD_SUB, **{AVC_UL["Maximum GOP Size"]: b"\x0c"}}), avc_sub({**GOOD_SUB, **{AVC_UL["Maximum GOP Size"]: b"\x00\x0c"}}),
     "381-3:9.1", "Maximum GOP Size is 1 bytes, shall be 2")
case("AVC byte 15 outside Table 2", avc_labels(label(0x10, 0x70, 0x01, 0x0A)), avc_labels(label(0x10, 0x60, 0x01, 0x0A)), "381-3:8.1", "byte 15 is 70h")

MPEG_EC = label(0x04, 0x01, 0x01)
MPEG_CODING = bytes.fromhex("060e2b34040101") + b"\x0a" + m.PICTURE_CODING_MPEG + b"\x01\x03\x00"


def mpeg_descriptor(kind):
    return lambda rep: m._check_descriptors(rep, [(kind, {0x3201: MPEG_CODING, 0x3004: MPEG_EC})], {})


case("MPEG video set kind", mpeg_descriptor(0x28), mpeg_descriptor(0x51), "381-1:8.1", "not the MPEG Video Descriptor")

# --- ST 2019-4
VC3_CODING = bytes.fromhex("060e2b34040101") + b"\x0a" + v.VC3_CODING + bytes([0x01, 0, 0])


def descriptor(kind=0x28, **items):
    d = {0x3201: VC3_CODING}
    for k, val in items.items():
        d[int(k[1:], 16)] = val
    return lambda rep: v._check_descriptor(rep, kind, d)


def u32(n):
    return struct.pack(">I", n)


case("VC-3 descriptor kind", descriptor(0x42), descriptor(0x28), "2019-4:9", "is set kind 42h")
case("VC-3 coding missing", lambda rep: v._check_descriptor(rep, 0x28, {}), descriptor(0x28), "2019-4:8", "is not a VC-3 label")
case("VC-3 coding bytes 15 and 16", descriptor(0x28, t3201=VC3_CODING[:14] + b"\x01\x00"), descriptor(0x28), "2019-4:8", "bytes 15 and 16 shall be 00h")
RI = VC3_CODING[:13] + b"\x24\x00\x00"
case("VC-3 RI Stored Width", descriptor(0x28, t3201=RI, t3203=u32(1921)), descriptor(0x28, t3201=RI, t3203=u32(1920)), "2019-4:9", "is not a multiple of 16")
case("VC-3 coding byte 14 outside Table 4", descriptor(0x28, t3201=VC3_CODING[:13] + b"\x7a\x00\x00"), descriptor(0x28), "2019-4:8", "not in Table 4")
case("VC-3 HD Stored Width", descriptor(0x28, t3203=u32(1280)), descriptor(0x28, t3203=u32(1920)), "2019-4:9", "Stored Width is 1280")
case("VC-3 HD Sampled Width", descriptor(0x28, t3205=u32(1280)), descriptor(0x28, t3205=u32(1920)), "2019-4:9", "Sampled Width is 1280, shall be 1920 for HD")
LINE_MAP = struct.pack(">II", 2, 4) + struct.pack(">ii", 9, 9)
case("VC-3 Video Line Map", descriptor(0x28, t320D=LINE_MAP, t3202=u32(1080)), descriptor(0x28, t320D=struct.pack(">II", 2, 4) + struct.pack(">ii", 42, 0), t3202=u32(1080)),
     "2019-4:9", "Video Line Map {9,9}")


def check(stats, segments, ecs=None):
    return lambda rep: v.check_vc3(rep, [], ecs if ecs is not None else {VC3_LABEL}, stats, segments)


VC3_LABEL = bytes.fromhex("060e2b340401010d0d01030102110100")
ELEMENT = bytes.fromhex("060e2b34010201010d010301") + bytes([0x15, 1, 0x0C, 0])
case("VC-3 without an Index Table", check({}, []), check({}, [(0, {})]), "2019-4:10.2", "constant bitrate essence without an Index Table")
case("VC-3 length field", check({(1, ELEMENT): (1, 1, 1, {8})}, [(0, {})]), check({(1, ELEMENT): (1, 1, 1, {4})}, [(0, {})]), "2019-4:6.2", "KLV length field of 8 bytes")


def vc3_coding(variant):
    return VC3_CODING[:13] + bytes([variant, 0, 0])


def vc3(variant, *frames, element=0x0C, kind=0x28, segments=((0, {"body_sid": 1, "eubc": 4096}),), mapped=True, stats=None, **items):
    """The checks on a file in memory: the frames, one per element or in one clip, and the descriptor of their Track."""
    key = ELEMENT[:14] + bytes([element, 0])
    values = [b"".join(frames)] if element == 0x0D else frames
    klvs, data = [], b""
    for value in values:
        klvs.append((len(data), key, len(data), len(value)))
        data += value
    uids = [bytes([n]) * 16 for n in range(6)]
    package_uid = bytes(32)
    desc = {0x3C0A: uids[1], 0x3006: u32(2), 0x3004: VC3_LABEL[:14] + bytes([v.ELEMENT_TYPES[element], 0]), 0x3201: vc3_coding(variant)}
    desc.update({int(k[1:], 16): val for k, val in items.items()})
    sets = [(0x23, {0x3C0A: uids[0], 0x3F07: u32(1), 0x2701: package_uid}),
            (0x37, {0x3C0A: uids[2], 0x4401: package_uid, 0x4701: uids[1], 0x4403: struct.pack(">II", 1, 16) + uids[3]}),
            (0x3B, {0x3C0A: uids[3], 0x4801: u32(2), 0x4804: key[12:16] if mapped else bytes(4), 0x4B01: struct.pack(">ii", 25, 1)}),
            (kind, desc)]
    partitions = [{"offset": 0, "base": 0, "body_sid": 1}]
    stats = stats if stats is not None else {(1, key): (len(values), 1, 1, {8 if element == 0x0D else 4})}
    return lambda rep: v.check_vc3(rep, sets, {desc[0x3004]}, stats, list(segments), (klvs, partitions, data))


# Frames: value of the elements (6.3), against ST 2019-1
F1238, F1242 = e.frame(1238), e.frame(1242)
GOOD = vc3(0x04, F1238, F1238)
for name, frames, text in (
        ("no header", (bytes(4096),), "frame 0: no VC-3 frame header"),
        ("second frame without a header", (F1238, bytes(4096)), "frame 1: no VC-3 frame header"),
        ("unknown Compression ID", (e.frame(1238, cid=1999),), "Compression ID 1999, not in ST 2019-1"),
        ("frame cut", (F1238[:-4096],), "913408 bytes, a frame of Compression ID 1238 has 917504"),
        ("two frames in an element", (F1238 + F1238,), "the element goes on after the frame, for 917504 bytes"),
        ("header version", (e.frame(1238, version=2),), "header version 2, shall be 1"),
        ("header size", (e.frame(1238, header_size=644),), "header size 644, shall be 640"),
        ("samples per line", (e.frame(1238, width=1440),), "samples per line 1440, shall be 1920"),
        ("active lines", (e.frame(1238, height=540),), "active lines 540, shall be 1080"),
        ("bit depth", (e.frame(1238, depth=10),), "bit depth 10, shall be 8"),
        ("scan type", (e.frame(1238, interlaced=1),), "scan type 1, shall be 0"),
        ("variable bitrate flag", (e.frame(1238, vbr=1),), "variable bitrate flag set"),
        ("Field/Frame Count", (e.frame(1238, ffc=2),), "coding unit 1 has Field/Frame Count 2, shall be 1"),
        ("End-Of-Frame signature", (e.frame(1238, eof=bytes(4)),), "coding unit 1 does not end with the End-Of-Frame signature"),
        ("repeated fault", (bytes(4096), bytes(4096)), "no VC-3 frame header, and 1 more frames")):
    case("VC-3 " + name, vc3(0x04, *frames), GOOD, "2019-4:6.3", text)
case("VC-3 many faults", vc3(0x04, e.frame(1238, version=2, header_size=644, width=1440, height=540, depth=10, interlaced=1)), GOOD, "2019-4:6.3", "and 1 more kinds of fault")
case("VC-3 fields in the wrong order", vc3(0x08, F1242[303104:] + F1242[:303104]), vc3(0x08, F1242), "2019-4:6.3", "coding unit 1 has Field/Frame Count 3, shall be 2")
case("VC-3 second field without a header", vc3(0x08, F1242[:303104] + bytes(303104)), vc3(0x08, F1242), "2019-4:6.3", "coding unit 2 has no header like the first one")
case("VC-3 clip, last frame cut", vc3(0x04, F1238, F1238[:-1], element=0x0D), vc3(0x04, F1238, F1238, element=0x0D), "2019-4:6.3", "frame 1: 917503 bytes")
case("VC-3 Alpha of 1253", lambda rep: [rep.error("t", f) for f in v.header_faults(v.parse_header(e.frame(1238, cid=1253, alpha=1, version=4)))],
     lambda rep: [rep.error("t", f) for f in v.header_faults(v.parse_header(e.frame(1238, alpha=1, version=4)))], "t", "Alpha flag set")
CRC = e.frame(1238, crc=1, eof=b"\x01\x02\x03\x04")
case("VC-3 CRC instead of the signature", vc3(0x04, e.frame(1238, eof=b"\x01\x02\x03\x04")), vc3(0x04, CRC), "2019-4:6.3", "End-Of-Frame signature")
# Sizes of a frame: Table C.1 with Alpha (Amendment 1), Table C.2 through formula 7.1, and the smallest one
for cid, changes, size in ((1238, {"alpha": 1}, 1376256), (1242, {}, 303104), (1260, {}, 417792), (1270, {}, 7286784), (1272, {}, 3641344),
                           (1272, {"alpha": 1}, 5464064), (1272, {"width": 64, "height": 64}, 8192), (1272, {"vbr": 1}, None)):
    count += 1
    if v.unit_size(v.parse_header(e.frame(cid, **changes))) != size:
        failures.append("VC-3 frame size of %d %s: not %s" % (cid, changes, size))

# Descriptor against the frames (8 and 9)
case("VC-3 element without a descriptor", vc3(0x04, F1238, mapped=False), GOOD, "2019-4:9", "has no Essence Descriptor with a VC-3 label")
case("VC-3 label of another Compression ID", vc3(0x03, F1238), GOOD, "2019-4:8", "frame 0: Compression ID 1238, the Picture Essence Coding label says 1237")
case("VC-3 Compression ID changes", vc3(0x04, F1238, e.frame(1235)), GOOD, "2019-4:8", "frame 1: Compression ID 1235")
case("VC-3 Component Depth below the frames", vc3(0x24, e.frame(1270), t3301=u32(10)), vc3(0x24, e.frame(1270), t3301=u32(12)), "2019-4:9", "Component Depth is 10, less than the 12 of the frame header")
case("VC-3 Horizontal Subsampling", vc3(0x26, e.frame(1272), t3302=u32(1)), vc3(0x26, e.frame(1272), t3302=u32(2)), "2019-4:9", "Horizontal Subsampling is 1, the frame header gives 2")
case("VC-3 Vertical Subsampling", vc3(0x26, e.frame(1272, ssc=1), t3308=u32(1)), vc3(0x26, e.frame(1272, ssc=1), t3308=u32(2)), "2019-4:9", "Vertical Subsampling is 1, the frame header gives 2")
SMALL = {"width": 1998, "height": 1080, "header_size": 640, "frame_size": 954368}  # 125 x 68 macroblocks: 955733, rounded to 4096
case("VC-3 RI Stored Width", vc3(0x26, e.frame(1272, **SMALL), t3203=u32(2016)), vc3(0x26, e.frame(1272, **SMALL), t3203=u32(2000)), "2019-4:9", "Stored Width is 2016, the frame header gives 2000")
case("VC-3 RI Sampled Height", vc3(0x26, e.frame(1272, **SMALL), t3204=u32(1088)), vc3(0x26, e.frame(1272, **SMALL), t3204=u32(1080)), "2019-4:9", "Sampled Height is 1088, the frame header gives 1080")
case("VC-3 RI frame size", vc3(0x26, e.frame(1272, **{**SMALL, "frame_size": 950272})), vc3(0x26, e.frame(1272, **SMALL)), "2019-4:6.3", "has 954368")
WIDE = e.frame(1272, par=(4, 3))
RATIO = {"t320E": struct.pack(">ii", 64, 27)}
case("VC-3 Aspect Ratio", vc3(0x26, WIDE, t320E=struct.pack(">ii", 16, 9)), vc3(0x26, WIDE, **RATIO), "2019-4:9", "Aspect Ratio is 16:9, the frame header gives 2.370")
ALPHA = e.frame(1238, alpha=1, version=4, frame_size=1376256)
case("VC-3 Alpha Sample Depth missing", vc3(0x04, ALPHA, t3301=u32(8)), vc3(0x04, ALPHA, t3301=u32(8), t3309=u32(8)), "2019-4:9", "Alpha Sample Depth is None, shall match Component Depth 8")
case("VC-3 Alpha Sample Depth without Alpha", vc3(0x04, F1238, t3309=u32(8)), vc3(0x04, ALPHA, t3309=u32(8)), "2019-4:9", "Alpha Sample Depth is defined, shall not be")
RGB = e.frame(1256)
case("VC-3 Alpha Max Ref without Alpha", vc3(0x16, RGB, kind=0x29, t3408=u32(1023)), vc3(0x16, RGB, kind=0x29), "2019-4:9", "Alpha Max Ref is defined, prohibited")

# Descriptor alone (9, Tables 5 to 7)
case("VC-3 Component Depth outside Table 6", descriptor(0x28, t3301=u32(9)), descriptor(0x28, t3301=u32(12)), "2019-4:9", "Component Depth is 9, shall be 8, 10 or 12")
case("VC-3 HD Component Depth", descriptor(0x28, t3301=u32(8)), descriptor(0x28, t3301=u32(12)), "2019-4:9", "Component Depth is 8, shall not be less than 10")
case("VC-3 HD Horizontal Subsampling", descriptor(0x28, t3302=u32(1)), descriptor(0x28, t3302=u32(2)), "2019-4:9", "Horizontal Subsampling is 1, shall be 2")
case("VC-3 RI Frame Layout", descriptor(0x28, t3201=RI, t320C=b"\x01"), descriptor(0x28, t3201=RI, t320C=b"\x00"), "2019-4:9", "Frame Layout is 1, shall be 0 for RI")
case("VC-3 RI Sampled Width range", descriptor(0x28, t3201=RI, t3203=u32(2000), t3205=u32(1984)), descriptor(0x28, t3201=RI, t3203=u32(2000), t3205=u32(1985)), "2019-4:9", "Sampled Width is 1984, shall be 1985 to 2000 for RI")
case("VC-3 RI Display Height", descriptor(0x28, t3201=RI, t3204=u32(1080), t3208=u32(1088)), descriptor(0x28, t3201=RI, t3204=u32(1080), t3208=u32(1080)), "2019-4:9", "Display Height is 1088, shall be the Sampled Height, 1080")
case("VC-3 RI Vertical Subsampling", descriptor(0x28, t3201=RI, t3308=u32(4)), descriptor(0x28, t3201=RI, t3308=u32(2)), "2019-4:9", "Vertical Subsampling is 4, shall be 1 or 2")
case("VC-3 RGBA with another Compression ID", descriptor(0x29), descriptor(0x29, t3201=RI), "2019-4:9", "shall only be used with 1256 and 1270")
case("VC-3 RGBA Component Max Ref", descriptor(0x29, t3201=vc3_coding(0x16), t3406=u32(4079)), descriptor(0x29, t3201=RI, t3406=u32(4079)), "2019-4:9", "Component Max Ref is 4079, shall be 1019 (Table 7)")
case("VC-3 RGBA Component Min Ref", descriptor(0x29, t3201=RI, t3407=u32(64)), descriptor(0x29, t3201=RI, t3407=u32(16)), "2019-4:9", "Component Min Ref is 64, shall be 4 or 16")
case("VC-3 RGBA Alpha Min Ref", descriptor(0x29, t3201=RI, t3409=u32(16)), descriptor(0x29, t3201=RI, t3409=u32(0)), "2019-4:9", "Alpha Min Ref is 16, shall be 0")

# Index Table (10.2)
VBR = e.frame(1272, vbr=1, frame_size=100000)
case("VC-3 VBR without an Index Table", vc3(0x26, VBR, segments=()), vc3(0x26, VBR), "2019-4:10.2", "variable bitrate essence without an Index Table")
VARIABLE = ((0, {"body_sid": 1, "eubc": 0}),)
case("VC-3 CBR with a variable Index Table", vc3(0x04, F1238, segments=VARIABLE), vc3(0x26, VBR, segments=VARIABLE), "2019-4:10.2", "should have a constant Edit Unit Byte Count")
for name, valid in (("frames", GOOD), ("interlaced", vc3(0x08, F1242)), ("CRC", vc3(0x04, CRC)), ("RI", vc3(0x26, WIDE, **RATIO)), ("VBR", vc3(0x26, VBR)),
                    ("Alpha", vc3(0x04, ALPHA, t3301=u32(8), t3309=u32(8))), ("clip", vc3(0x04, F1238, F1238, element=0x0D)), ("1260", vc3(0x1A, e.frame(1260)))):
    rep = c.Report()
    valid(rep)
    count += 1
    if any(i[0] != "INFO" for i in rep.items):
        failures.append("VC-3 valid %s: %s" % (name, [i for i in rep.items if i[0] != "INFO"]))

if failures:
    print("\n".join(failures))
    print("%d of %d codec cases failed" % (len(failures), count))
    sys.exit(1)
print("%d codec cases passed" % count)
