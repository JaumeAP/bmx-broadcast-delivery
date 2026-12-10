#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of the colour column of tools/smpte_check/mxf_profile.py, and of the profile table checks.
Picture descriptors are built by hand; the valid variant of each case must not raise the mismatch.
Usage: smpte_profile_unit.py CHECKER_DIR
"""

import os
import sys
import tempfile

sys.path.insert(0, sys.argv[1])
import mxf_profile as p  # noqa: E402
import mxf_smpte_check as c  # noqa: E402

failures = []
count = 0
OP = bytes.fromhex("060e2b34040101010d01020101010900")


def ul(tail):
    return bytes.fromhex("060e2b3404010101") + bytes.fromhex(tail)


BT709 = {0x3219: ul("0401010103030000"), 0x3210: ul("0401010101020000"), 0x321A: ul("0401010102020000")}
BT2020_HLG = {0x3219: ul("0401010103040000"), 0x3210: ul("04010101010b0000"), 0x321A: ul("0401010102060000")}


def profile(colour):
    return {"profile": "t", "clip": "op1a", "channels": None, "rates": None, "bits24": False, "kag": None, "colour": colour}


def run(colour, picture):
    rep = c.Report()
    p.check_profile(rep, profile(colour), [(0x51, dict(picture))], OP, [1])
    return rep


def expect(name, rep, text, present):
    global count
    count += 1
    hit = any(i[0] == "ERROR" and i[1] == "profile:t" and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %r %s\n    got: %s" % (name, text, "not raised" if present else "raised on valid input", [i[1:] for i in rep.items][:6]))


def case(name, colour, good, bad, text):
    expect(name + " (valid)", run(colour, good), text, False)
    expect(name, run(colour, bad), text, True)


def without(items, tag):
    return {k: v for k, v in items.items() if k != tag}


def replaced(items, tag, value):
    return {**items, tag: value}


for tag, what in ((0x3219, "Color Primaries"), (0x3210, "Transfer Characteristic"), (0x321A, "Coding Equations")):
    case("bt709 without " + what, "bt709", BT709, without(BT709, tag), "has no %s" % what)
    case("bt709 with a wrong " + what, "bt709", BT709, replaced(BT709, tag, BT2020_HLG[tag]), "%s %s" % (what, BT2020_HLG[tag].hex()))
    case("bt2020-hlg without " + what, "bt2020-hlg", BT2020_HLG, without(BT2020_HLG, tag), "has no %s" % what)
    case("bt2020-hlg with a wrong " + what, "bt2020-hlg", BT2020_HLG, replaced(BT2020_HLG, tag, BT709[tag]), "%s %s" % (what, BT709[tag].hex()))
case("colour item of 8 bytes", "bt709", BT709, replaced(BT709, 0x3219, bytes(8)), "has no Color Primaries")
expect("no colour requirement (valid)", run(None, {}), "Color", False)


def table(colour_value):
    f = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False)
    f.write("t\top1a\t*\t*\t0\t*\t%s\n" % colour_value)
    f.close()
    return f.name


for value, ok in (("*", True), ("bt709", True), ("bt2020-hlg", True), ("bt601", False), ("", False)):
    path = table(value)
    count += 1
    try:
        p.load_profile("t", path)
        loaded = True
    except ValueError:
        loaded = False
    os.unlink(path)
    if loaded != ok:
        failures.append("table colour %r: %s" % (value, "rejected" if ok else "accepted"))

short = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False)
short.write("t\top1a\t*\t*\t0\t*\n")
short.close()
count += 1
try:
    p.load_profile("t", short.name)
    failures.append("a row without the colour column was accepted")
except ValueError:
    pass
os.unlink(short.name)


def u32(v):
    return v.to_bytes(4, "big")


PIC = {0x3203: u32(1920), 0x3202: u32(540), 0x320C: b"\x01", 0x3302: u32(2), 0x3308: u32(1), 0x3301: u32(8)}
TC_SET = (0x14, {})


def opt_run(extra, picture, sets=()):
    prof = {**profile(None), **extra}
    rep = c.Report()
    p.check_profile(rep, prof, [(0x28, dict(picture))] + list(sets), OP, [1])
    return rep


def opt_case(name, extra, good, bad, text, sets=(), bad_sets=None):
    expect(name + " (valid)", opt_run(extra, good, sets), text, False)
    expect(name, opt_run(extra, bad, bad_sets if bad_sets is not None else sets), text, True)


OPT = {"size": "1920x1080", "scan": "i", "chroma": ["422"], "video_bits": [8], "tc_track": True}
opt_case("stored size", {"size": "1920x1080"}, PIC, {**PIC, 0x3203: u32(1280)}, "picture stored size 1280x540", sets=[TC_SET])
opt_case("stored height is the frame height for full frame", {"size": "1920x1080"}, {**PIC, 0x320C: b"\x00", 0x3202: u32(1080)}, {**PIC, 0x320C: b"\x00", 0x3202: u32(540)}, "picture stored size 1920x540, the profile takes 1920x1080", sets=[TC_SET])
opt_case("stored size absent", {"size": "1920x1080"}, PIC, without(PIC, 0x3202), "picture stored size absent")
expect("stored height without layout 1", opt_run({"size": "1920x1080"}, {**PIC, 0x320C: b"\x00"}), "picture stored size 1920x540", True)
opt_case("frame layout", {"scan": "i"}, PIC, {**PIC, 0x320C: b"\x00"}, "Frame Layout 0, the profile takes i")
opt_case("progressive layout", {"scan": "p"}, {**PIC, 0x320C: b"\x00"}, PIC, "Frame Layout 1, the profile takes p")
opt_case("chroma 4:2:2", {"chroma": ["422"]}, PIC, {**PIC, 0x3308: u32(2)}, "chroma subsampling 2:2")
opt_case("chroma 4:4:4 or 4:2:2", {"chroma": ["422", "444"]}, {**PIC, 0x3302: u32(1), 0x3308: u32(1)}, {**PIC, 0x3302: u32(4), 0x3308: u32(4)}, "chroma subsampling 4:4")
opt_case("video bits 8 or 10", {"video_bits": [8, 10]}, {**PIC, 0x3301: u32(10)}, {**PIC, 0x3301: u32(12)}, "Component Depth 12")
opt_case("timecode track required", {"tc_track": True}, PIC, PIC, "no Timecode Component in the file", sets=[TC_SET], bad_sets=[])
opt_case("timecode track forbidden", {"tc_track": False}, PIC, PIC, "a Timecode Component in the file", sets=[], bad_sets=[TC_SET])
expect("no optional constraint (valid)", opt_run({"size": None, "scan": None, "chroma": None, "video_bits": None, "tc_track": None}, {**PIC, 0x3203: u32(640)}), "stored size", False)


def table_row(row):
    f = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False)
    f.write("t\top1a\t*\t*\t0\t*\t*\t%s\n" % row)
    f.close()
    return f.name


for row, ok in (("1920x1080\ti\t422\t8\t1", True), ("*\t*\t*\t*\t*", True), ("1920x1080\tx\t422\t8\t1", False),
                ("1920x720p\ti\t422\t8\t1", False), ("1920x1080\ti\t420\t8\t1", False), ("1920x1080\ti\t422\t8,10,12\t1", True), ("1920x1080\ti\t422\tx\t1", False),
                ("1920x1080\ti\t422\t8\t2", False)):
    path = table_row(row)
    count += 1
    try:
        p.load_profile("t", path)
        loaded = True
    except ValueError:
        loaded = False
    os.unlink(path)
    if loaded != ok:
        failures.append("table optional row %r: %s" % (row, "rejected" if ok else "accepted"))


def direct(extra, sets):
    prof = {**profile(None), **extra}
    rep = c.Report()
    p.check_profile(rep, prof, sets, OP, [1])
    return rep


for allowed, n, ok in ((["2+"], 1, False), (["2+"], 2, True), (["2+"], 5, True), (["8"], 2, False), (["8"], 8, True), (["2", "8"], 8, True)):
    count += 1
    if p._tracks_allowed(n, allowed) != ok:
        failures.append("tracks %d against %s: expected %s" % (n, allowed, ok))

TC = lambda frames: (0x14, {0x1501: frames.to_bytes(8, "big")})
expect("timecode start 0 (valid)", direct({"tc_start": 0}, [TC(0)]), "Start Timecode", False)
expect("timecode start 5 frames", direct({"tc_start": 0}, [TC(5)]), "Start Timecode 5 frames, the profile takes 0", True)


def aes3(word, non_audio, container=24):
    # channel status byte 2 for word length 16, 20, 24 as raw2bmx writes it (0x08, 0x28, 0x2c)
    byte2 = {16: 0x08, 20: 0x28, 24: 0x2c}[word]
    fixed = bytes([0x02 if non_audio else 0x01, 0x00, byte2]) + bytes(21)
    items = {0x3D01: u32(container), 0x3D07: u32(1), 0x3D03: bytes(8)}
    if non_audio:
        items[0x3D11] = u32(1) + u32(24) + fixed
    return (0x47, items)


expect("Dolby E 20 bits in channel status, container 24 (valid)", direct({"dolbye_bits": 20}, [aes3(20, True)]), "Dolby E", False)
expect("Dolby E word 24 bits", direct({"dolbye_bits": 20}, [aes3(24, True)]), "channel status word length 24, the profile takes 20", True)
expect("Dolby E container 20", direct({"dolbye_bits": 20}, [aes3(20, True, container=20)]), "container Quantization Bits 20", True)
expect("AES3 audio is not Dolby E", direct({"dolbye_bits": 20}, [aes3(24, False)]), "Dolby E", False)

if failures:
    print("\n".join(failures))
    print("%d of %d profile cases failed" % (len(failures), count))
    sys.exit(1)
print("%d profile cases passed" % count)
