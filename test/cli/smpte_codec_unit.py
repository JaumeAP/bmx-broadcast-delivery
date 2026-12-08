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

import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_mpeg as m  # noqa: E402
import mxf_smpte_check as c  # noqa: E402
import mxf_vc3 as v  # noqa: E402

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


GOOD_SUB = {m.UL_AVC_DECODING_DELAY: b"\x00", m.UL_AVC_CODED_CONTENT_KIND: b"\x01", m.UL_AVC_SPS_FLAG: b"\x00", m.UL_AVC_PPS_FLAG: b"\x00"}
case("AVC Coded Content Kind", avc_sub({**GOOD_SUB, **{m.UL_AVC_CODED_CONTENT_KIND: b"\x07"}}), avc_sub(GOOD_SUB), "381-3:9.1", "Coded Content Kind is 7")
case("AVC Sequence Parameter Set Flag", avc_sub({**GOOD_SUB, **{m.UL_AVC_SPS_FLAG: b"\x01"}}), avc_sub(GOOD_SUB), "381-3:9.1", "Sequence Parameter Set Flag")
case("AVC Picture Parameter Set Flag", avc_sub({**GOOD_SUB, **{m.UL_AVC_PPS_FLAG: b"\x08"}}), avc_sub(GOOD_SUB), "381-3:9.1", "Picture Parameter Set Flag")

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
case("VC-3 without an Index Table", check({}, []), check({}, [(0, {})]), "2019-4:10.2", "without an Index Table")
case("VC-3 length field", check({(1, ELEMENT): (1, 1, 1, {8})}, [(0, {})]), check({(1, ELEMENT): (1, 1, 1, {4})}, [(0, {})]), "2019-4:6.2", "KLV length field of 8 bytes")

if failures:
    print("\n".join(failures))
    print("%d of %d codec cases failed" % (len(failures), count))
    sys.exit(1)
print("%d codec cases passed" % count)
