#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_rdd9.py and mxf_rdd32.py, on synthetic Content Package templates, statistics,
descriptors and Index Table Segment records. Each case names the clause and the message start the checker must raise, and
the valid variant of the same input must not raise it. Usage: smpte_rdd_unit.py CHECKER_DIR OP1A_SAMPLE
"""

import struct
import sys

checker_dir, op1a_path = sys.argv[1:3]
sys.path.insert(0, checker_dir)
import mxf_rdd32 as r32  # noqa: E402
import mxf_rdd9 as r9  # noqa: E402
import mxf_smpte_check as c  # noqa: E402

failures = []
count = 0


def key(item, number=1, kind=5, element=0):
    return bytes.fromhex("060e2b34010201010d010301") + bytes([item, number, kind, element])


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


SYSTEM9 = key(0x04, 1, 1, 0)
PICTURE9 = key(0x15, 1, 5, 0)
SOUND9 = key(0x16, 1, 3, 0)
DATA9 = key(0x17, 1, 2, 1)
GOOD9 = [SYSTEM9, PICTURE9, SOUND9]


def cp9(template):
    return lambda rep: r9._check_content_package(rep, 1, template)


case("RDD 9 GC System Item", cp9(GOOD9 + [key(0x14)]), cp9(GOOD9), "rdd9:B.1", "GC System Item (14h) present")
case("RDD 9 two Data Elements", cp9(GOOD9 + [DATA9, DATA9]), cp9(GOOD9 + [DATA9]), "rdd9:B.1", "2 Data Elements")


def sizes9(high):
    return lambda rep: r9._check_data_item_size(rep, {(1, DATA9): (0, 10, high, {4})})


case("RDD 9 Data Item size", sizes9(6000), sizes9(100), "rdd9:B.8.4", "more than 5632")

store = {}
original = c.check_package_hierarchy


def spy(rep, sets, op, facts=None):
    store["sets"] = sets
    return original(rep, sets, op, facts)


c.check_package_hierarchy = spy
c.check(op1a_path)
c.check_package_hierarchy = original
sets = store["sets"]

case("RDD 9 Content Storage without Essence Container Data", lambda rep: r9._check_descriptors(rep, [(0x18, {})], {}),
     lambda rep: r9._check_descriptors(rep, [(0x18, {0x1902: bytes(24)})], {}), "rdd9:B.3", "Content Storage lacks Essence Container Data")
case("RDD 9 Essence Container Data without IndexSID", lambda rep: r9._check_descriptors(rep, [(0x23, {})], {}),
     lambda rep: r9._check_descriptors(rep, [(0x23, {0x3F06: bytes(4)})], {}), "rdd9:B.3", "Essence Container Data lacks Index SID")


def two_timecode_components(items):
    mutated = [(kind, dict(i)) for kind, i in items]
    timecodes = {i[0x3C0A] for kind, i in mutated if kind == 0x14 and 0x3C0A in i}
    for kind, i in mutated:
        if kind == 0x0F:
            refs = [i[0x1001][8 + 16 * n : 24 + 16 * n] for n in range(struct.unpack(">I", i[0x1001][:4])[0])]
            if any(r in timecodes for r in refs):
                refs = refs * 2
                i[0x1001] = struct.pack(">II", len(refs), 16) + b"".join(refs)
                return mutated
    raise SystemExit("no Timecode Sequence in the sample")


case("RDD 9 Timecode Track with two components", lambda rep: r9._check_timecode_tracks(rep, two_timecode_components(sets)),
     lambda rep: r9._check_timecode_tracks(rep, sets), "rdd9:B.5", "is not one continuous Timecode Component")

# --- RDD 32
SYSTEM32 = r32.SYSTEM_PACK_KEY
PACKAGE_SET = bytes.fromhex("060e2b34024301010d010301040102") + b"\x01"
PICTURE32 = key(0x15, 1, 5, 0)[:12] + b"\x15\x01\x05\x00"
SOUNDS32 = [key(0x16, 2, 3, n) for n in range(2)]
ANC32 = key(0x17, 1, 2, 1)[:12] + b"\x17\x01\x02\x01"
GOOD32 = [SYSTEM32, PACKAGE_SET, PICTURE32] + SOUNDS32


def cp32(template):
    return lambda rep: r32._check_content_package(rep, 1, template)


case("RDD 32 two System Metadata Packs", cp32(GOOD32 + [SYSTEM32]), cp32(GOOD32), "rdd32:B.1", "more than one System Metadata Pack")
case("RDD 32 GC System Item", cp32(GOOD32 + [key(0x14)]), cp32(GOOD32), "rdd32:B.1", "GC System Item (14h) present")
case("RDD 32 two Data Elements", cp32(GOOD32 + [ANC32, ANC32]), cp32(GOOD32 + [ANC32]), "rdd32:B.1", "2 Data Elements")


def lengths(low, high, kind=0x17, sizes=frozenset({4})):
    k = key(kind)
    return lambda rep: r32._check_lengths(rep, {(1, k): (0, low, high, set(sizes))})


case("RDD 32 Data Item size varies", lengths(10, 20), lengths(10, 10), "rdd32:B.8.4", "the Data Item size shall be constant")

def cbg(*elements):
    """A CBE file with these Picture Elements."""
    klvs, data = [], b""
    for value in elements:
        klvs.append((len(data), key(0x15), len(data), len(value)))
        data += value
    return lambda rep: r32._check_cbg_size(rep, [(0, {"eubc": 512})], klvs, data)


def picture(coded, headers=250):
    """An access unit: delimiter, parameter set with zeros after it, two slices with a delimiter between them, and filler data."""
    slices = b"\0\0\0\1\x65" + b"\1" * 100
    head = b"\0\0\0\1\x09\x10" + b"\0\0\0\1\x67" + bytes(headers)
    return head + slices + b"\0\0\1\x09\x10" + slices + b"\0\0\0\1\x0c" + b"\xff" * (coded - 216) + b"\x80"


CBG = "not one Intra CBG size of Tables C.2 and C.3"
case("RDD 32 CBG size", cbg(picture(230911)), cbg(picture(230912), picture(230912, 300)), "rdd32:C.1", "coded frame size of 230911 bytes")
case("RDD 32 CBG size counted with the headers", cbg(picture(230912 - 261)), cbg(picture(230912)), "rdd32:C.1", CBG)
case("RDD 32 two CBG sizes", cbg(picture(230912), picture(279040)), cbg(picture(279040)), "rdd32:C.1", "230912 to 279040 bytes")
case("RDD 32 CBE without slices", cbg(b"\0\0\0\1\x09\x10"), cbg(picture(279040)), "rdd32:C.1", "without AVC slice data")
case("RDD 32 Data Item too large", lengths(20000, 20000), lengths(100, 100), "rdd32:B.8.4", "more than 11776")


def system_items(template, klvs=(), data=b"", sets=()):
    return lambda rep: r32._check_system_items(rep, list(sets), list(klvs), data, {1: {"template": template}})


case("RDD 32 CP System Item without System Metadata Pack", system_items([key(0x04), PACKAGE_SET]), system_items(GOOD32), "rdd32:5.3.3", "has no System Metadata Pack")
case("RDD 32 CP System Item without Package Metadata Set", system_items([SYSTEM32, PICTURE32]), system_items(GOOD32), "rdd32:5.3.1", "has no Package Metadata Set")
pack = bytes([0x5C]) + bytes(4) + struct.pack(">H", 1) + bytes(16) + bytes(34)
data = bytes(16) + pack
case("RDD 32 System Metadata Pack length", system_items(GOOD32, [(0, SYSTEM32, 16, 56)], data), system_items(GOOD32, [(0, SYSTEM32, 16, 57)], data),
     "rdd32:5.3.3", "the length shall be fixed at 57")
case("RDD 32 System Metadata Pack truncated", system_items(GOOD32, [(0, SYSTEM32, 16, 57)], data[:40]), system_items(GOOD32, [(0, SYSTEM32, 16, 57)], data),
     "rdd32:5.3.3", "truncated")
bad_bitmap = bytes([0x01]) + pack[1:]
case("RDD 32 System Metadata Bitmap", system_items(GOOD32, [(0, SYSTEM32, 16, 57)], bytes(16) + bad_bitmap),
     system_items(GOOD32, [(0, SYSTEM32, 16, 57)], data), "rdd32:5.3.3", "System Metadata Bitmap")


def descriptors(sets):
    return lambda rep: r32._check_descriptors(rep, sets)


MIN32 = [(r32.KIND_MPEG_VIDEO, {}), (r32.KIND_CONTAINER_CONSTRAINTS_SUB, {}), (r32.KIND_AVC_SUB, {})]
case("RDD 32 Identification with Generation UID", descriptors(MIN32 + [(r32.KIND_IDENTIFICATION, {0x0102: bytes(16)})]),
     descriptors(MIN32 + [(r32.KIND_IDENTIFICATION, {})]), "rdd32:B.4", "Generation UID")
case("RDD 32 Content Storage without Essence Container Data", descriptors(MIN32 + [(0x18, {})]), descriptors(MIN32 + [(0x18, {0x1902: bytes(24)})]),
     "rdd32:B.3", "Content Storage lacks Essence Container Data")
case("RDD 32 Essence Container Data without IndexSID", descriptors(MIN32 + [(0x23, {})]), descriptors(MIN32 + [(0x23, {0x3F06: bytes(4)})]),
     "rdd32:B.3", "Essence Container Data lacks Index SID")
case("RDD 32 Sound Coding", descriptors(MIN32 + [(r32.KIND_AES3, {0x3D06: bytes([7]) * 16})]),
     descriptors(MIN32 + [(r32.KIND_AES3, {0x3D06: bytes(8) + r32.SOUND_CODING})]), "rdd32:6.3", "is not the ST 382 Default Uncompressed Sound Coding")

INDEX_OK = bytes.fromhex("060e2b34025301010d01020101100100")
INDEX_13 = bytes.fromhex("060e2b34021301010d01020101100100")


def segment(**kw):
    d = {"tag": "x", "eubc": 0, "start": 0, "duration": 5, "slice_count": 1, "entries": b"", "delta": None}
    d.update(kw)
    return d


def index(klvs, segs, partitions=({"kind": 2, "ibc": 512},)):
    return lambda rep: r32._check_index(rep, list(partitions), segs, [(0, k, 0, 0) for k in klvs])


case("RDD 32 Index Table Segment key byte 6", index([INDEX_13], [(0, segment())]), index([INDEX_OK], [(0, segment())]), "rdd32:7.4.1", "key byte 6")
case("RDD 32 CBE Index Entry Array", index([INDEX_OK], [(0, segment(eubc=100, start=0, duration=0, slice_count=0, entries=b"x"))]),
     index([INDEX_OK], [(0, segment(eubc=100, start=0, duration=0, slice_count=0))]), "rdd32:7.4.2", "CBE Index Entry Array shall be empty")
case("RDD 32 no Index Table Segment", index([INDEX_OK], []), index([INDEX_OK], [(0, segment())]), "rdd32:7.3", "no Index Table Segment")

if failures:
    print("\n".join(failures))
    print("%d of %d RDD cases failed" % (len(failures), count))
    sys.exit(1)
print("%d RDD cases passed" % count)
