#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.


"""Unit test of tools/smpte_check/mxf_rdd57.py: an IAB Profile 1 bitstream gives no finding, and each limit of SMPTE RDD 57:2021 that
is passed gives its own.

The frames are built from the syntax of SMPTE ST 2098-2 clause 9 and read with mxf_iab_bitstream.py.
Usage: smpte_rdd57_unit.py CHECKER_DIR
"""

import os
import sys

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from create_test_iab import Bits, bitstream_frame, element, plex8  # noqa: E402
import mxf_iab_bitstream as b  # noqa: E402
from mxf_klv import Report  # noqa: E402
from mxf_rdd57 import check_rdd57  # noqa: E402

failures = []
count = 0
DS71 = (0x0, 0x2, 0x4, 0xD, 0x5, 0x9, 0x7, 0x8)
OH91 = DS71 + (0xB, 0xC)


def expect(name, frames, *wanted):
    global count
    count += 1
    rep = Report()
    check_rdd57(rep, b.parse_bitstream(b"".join(frames)))
    found = ["%s: %s" % i[1:] for i in rep.items if i[0] == "ERROR"]
    if len(found) != len(wanted) or any(not any(f.startswith("rdd57:" + w.split(": ")[0] + ":") and w.split(": ", 1)[1] in f for f in found) for w in wanted):
        failures.append("%s: %s, wanted %s" % (name, found, list(wanted)))


def tail(bits, kids):
    bits.align()
    bits.put(8, 0x02)  # AudioDescription
    return bits.bytes() + plex8(len(kids)) + b"".join(element(*k) for k in kids)


def use(bits, use_case, marker=False):
    bits.put(1, use_case is not None)
    if use_case is not None:
        if marker:
            bits.put(1, 1)
        bits.put(8, use_case)


def prefix(bits, value, size):
    bits.put(2, value)
    if value > 1:
        bits.put(size, 1)


def bed(channels=OH91, meta=1, use_case=None, gain=0, decor=None, audio=1, kids=()):
    bits = Bits()
    bits.plex(8, meta)
    use(bits, use_case)
    bits.plex(4, len(channels))
    for n, channel in enumerate(channels):
        bits.plex(4, channel)
        bits.plex(8, audio + n)
        prefix(bits, gain if n == 1 else 0, 10)
        bits.put(1, decor is not None)
        if decor is not None:
            bits.put(4, 0)
            prefix(bits, decor, 8)
    bits.put(10, 0x180)
    return b.ID_BED, tail(bits, kids)


def obj(meta=1, use_case=None, gain=0, snap=None, zones=None, spread=2, decor=0, audio=20, kids=(), blocks=8):
    """The parameters are those of the last sub block; the others have none that RDD 57 limits."""
    bits = Bits()
    bits.plex(8, meta)
    bits.plex(8, audio)
    use(bits, use_case, marker=True)
    bits.put(1, 0)
    for block in range(blocks):
        last = block == blocks - 1
        if block:
            bits.put(1, last)
            if not last:
                continue
        prefix(bits, gain if last else 0, 10)
        bits.put(3, 1)
        for position in (0x7FFF, 0xFFFF, 0):
            bits.put(16, position)
        bits.put(1, snap is not None and last)
        if snap is not None and last:
            bits.put(1, snap)
            if snap:
                bits.put(12, 0x800)
            bits.put(1, 0)
        bits.put(1, zones is not None and last)
        for zone in zones or () if last else ():
            prefix(bits, zone, 10)
        mode = spread if last else 2
        bits.put(2, mode)
        if mode != 1:
            bits.put({0: 8, 2: 12, 3: 36}[mode], 0)
        bits.put(4, 0)
        prefix(bits, decor if last else 0, 8)
    return b.ID_OBJECT, tail(bits, kids)


def frame(elements, rendered=11, sample_rate=0, frame_rate=0):
    body = bytes([1, sample_rate << 6 | 1 << 4 | frame_rate]) + plex8(rendered)
    return bitstream_frame(b"", element(b.ID_FRAME, body + plex8(len(elements)) + b"".join(element(i, p) for i, p in elements)))


GOOD = frame([bed(), obj(), obj(2, audio=21)])
expect("valid", [GOOD, GOOD])
expect("7.1 DS", [frame([bed(DS71)])])
expect("fewer channels", [frame([bed((0x0, 0x4))])])
expect("audio elements", [frame([bed(), (b.ID_PCM, plex8(1) + bytes(6000))])])

# --- 8.1
for code, blocks in ((0, 8), (1, 8), (2, 8), (3, 4), (4, 4), (5, 4)):
    expect("FrameRate %d" % code, [frame([bed(), obj(blocks=blocks)], frame_rate=code)])
for code, blocks, text in ((6, 2, "96/1"), (7, 2, "100/1"), (8, 2, "120/1"), (9, 8, "24000/1001")):
    expect("FrameRate %d" % code, [frame([bed(), obj(blocks=blocks)], frame_rate=code)], "8.1.2: FrameRate code %d (%s)" % (code, text))
expect("reserved FrameRate", [frame([bed()], frame_rate=12)], "8.1.2: FrameRate code 12 (reserved)")
expect("96 kHz", [frame([bed()], sample_rate=1)], "8.1.1: SampleRate code 1")
expect("MaxRendered 128", [frame([bed()], rendered=128)])
expect("MaxRendered 129", [frame([bed()], rendered=129)], "8.1.5: MaxRendered is 129")
objects = [obj(n) for n in range(1, 119)]
expect("118 objects", [frame([bed()] + objects)])
expect("119 objects", [frame([bed()] + objects + [obj(1)])], "8.1.4: 119 objects")
expect("two Beds", [GOOD, frame([bed(), bed(meta=2)])], "8.1.6: IAFrame 2: 2 Beds")
expect("11 channels", [frame([bed(OH91 + (0x0,))])], "8.1.3: a Bed of 11 channels")
expect("no Bed", [frame([obj()])], "6.2: no Bed")

# --- Table 1
expect("B1 and B7", [frame([bed(kids=[bed(meta=2)])])], "B1: SubElementCount of a BedDefinition is 1", "8.1.6: 2 Beds")
for channel in sorted(set(range(0x18)) - set(OH91)) + [0x80, 0x89]:
    expect("B2, channel %#x" % channel, [frame([bed((0x0, channel))])], "B2: ChannelID %#x" % channel)
for gain in (1, 2):
    expect("B3, %d" % gain, [frame([bed(gain=gain)])], "B3: ChannelGainPrefix is %d" % gain)
expect("B4, always", [frame([bed(use_case=0xFF)])])
expect("B4", [frame([bed(use_case=0x02)])], "B4: BedUseCase 0x2")
for decor in (0, 1, 2):
    expect("B6, %d" % decor, [frame([bed(decor=decor)])], "B6: ChannelDecorInfoExists")
remap = Bits()
remap.plex(8, 3)
remap.put(8, 0x30)
remap.plex(4, 1)
remap.plex(4, 1)
for block in range(8):
    if block:
        remap.put(1, 0)
    else:
        remap.plex(4, 0)
        remap.put(2, 1)
remap.align()
expect("B5", [frame([bed((0x0,), kids=[(b.ID_BED_REMAP, remap.bytes() + b"\0")])])], "B1: is 1", "B5: a BedRemap element")

# --- Table 2
expect("O1, MetaID 118", [frame([bed(), obj(118)])])
expect("O1, MetaID 119", [frame([bed(), obj(119)])], "O1: MetaID of an ObjectDefinition is 119")
expect("O1, children", [frame([bed(), obj(119, kids=[obj(2)])])], "O1: MetaID of an ObjectDefinition is 119", "O1: SubElementCount of an ObjectDefinition is 1")
expect("O2, no tolerance", [frame([bed(), obj(snap=0)])])
expect("O2", [frame([bed(), obj(snap=1)])], "O2: ObjectSnapTolerance")
zone19 = Bits()
for block in range(8):
    if block:
        zone19.put(1, 0)
    else:
        zone19.put(38, 0)
zone19.align()
expect("O3", [frame([bed(), obj(kids=[(b.ID_ZONE19, zone19.bytes())])])], "O1: SubElementCount", "O3: ObjectZoneDefinition19")
# Table 4, each column from the first zone to the last one
SETS = {"1a": "111110011", "1b": "111110000", "2a": "111001111", "2b": "111001100", "3a": "010001111", "3b": "010001100",
        "4a": "111000011", "4b": "111000000", "5a": "000111111", "5b": "000111100", "6": "111111100"}
for value in range(512):
    text = format(value, "09b")
    expect("O4, " + text, [frame([bed(), obj(zones=[int(c) for c in text])])], *([] if text in SETS.values() else ["O4: ZoneGainPrefix " + text]))
expect("O4, coded gain", [frame([bed(), obj(zones=[2] + [1] * 6 + [0, 0])])], "O4: ZoneGainPrefix 211111100")
for gain in (1, 2):
    expect("O5, %d" % gain, [frame([bed(), obj(gain=gain)])], "O5: ObjectGainPrefix is %d" % gain)
for spread in (0, 1, 3):
    expect("O6, %d" % spread, [frame([bed(), obj(spread=spread)])], "O6: ObjectSpreadMode is %d" % spread)
expect("O8, 1", [frame([bed(), obj(decor=1)])])
expect("O8, 2", [frame([bed(), obj(decor=2)])], "O8: ObjectDecorCoefPrefix is 2")
expect("O9, always", [frame([bed(), obj(use_case=0xFF)])])
expect("O9", [frame([bed(), obj(use_case=0x01)])], "O9: ObjectUseCase 0x1")

# --- Table 3
expect("IM1", [frame([bed(), (0x33, b"data")])], "IM1: element 0x33")
expect("IM2", [frame([bed(), (b.ID_TOOL, b"https://www.example.com/a\0")])], "IM2: AuthoringToolInfo")
expect("IM3", [frame([bed(), (b.ID_USER, bytes.fromhex("060e2b34040101010e0a000000000000"))])], "IM3: UserData")
expect("IM4, 0xffff", [frame([bed((0x0,), audio=0xFFFF), (b.ID_PCM, plex8(0xFFFF))])])
expect("IM4, reference", [frame([bed((0x0,), audio=0x10000)])], "IM4: AudioDataID")
expect("IM4, audio", [frame([bed(), (b.ID_PCM, plex8(0x10000))])], "IM4: AudioDataID")
expect("IM5, 0xffff", [frame([bed(meta=0xFFFF)])])
expect("IM5", [frame([bed(meta=0x10000)])], "IM5: MetaID")
expect("one line for each finding", [frame([bed(), obj(gain=1), obj(2, gain=2)]), frame([bed(), obj(gain=1)])], "O5: IAFrame 1: ObjectGainPrefix is 1")

rep = Report()
check_rdd57(rep, [])
count += 1
if rep.items or "no IAB frame" not in rep.unread.get("RDD 57", ""):
    failures.append("no frames: %s %s" % (rep.items, rep.unread))

for line in failures:
    print("FAIL " + line)
print("%d checks, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
