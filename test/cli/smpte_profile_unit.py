#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_profile.py, mxf_profile_essence.py and wave_profile.py, and of the profile table checks.
Picture descriptors and essence elements are built by hand; the valid variant of each case must not raise the mismatch.
Usage: smpte_profile_unit.py CHECKER_DIR
"""

import os
import sys
import tempfile

sys.path.insert(0, sys.argv[1])
import mxf_profile as p  # noqa: E402
import mxf_profile_essence as e  # noqa: E402
import wave_profile as w  # noqa: E402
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
# AS-11 X1 takes the three transfer characteristics of BT.2020 pictures
for name, tail in (("PQ", "04010101010a0000"), ("HLG", "04010101010b0000"), ("SDR", "0401010101090000")):
    expect("bt2020 with " + name, run("bt2020", replaced(BT2020_HLG, 0x3210, ul(tail))), "Transfer Characteristic", False)
case("bt2020 with a wrong Transfer Characteristic", "bt2020", BT2020_HLG, replaced(BT2020_HLG, 0x3210, BT709[0x3210]),
     "Transfer Characteristic")
case("bt2020 with wrong Color Primaries", "bt2020", BT2020_HLG, replaced(BT2020_HLG, 0x3219, BT709[0x3219]), "Color Primaries")
case("colour item of 8 bytes", "bt709", BT709, replaced(BT709, 0x3219, bytes(8)), "has no Color Primaries")
expect("no colour requirement (valid)", run(None, {}), "Color", False)


def table(colour_value):
    f = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False)
    f.write("t\top1a\t*\t*\t0\t*\t%s\n" % colour_value)
    f.close()
    return f.name


for value, ok in (("*", True), ("bt709", True), ("bt2020-hlg", True), ("bt2020", True), ("bt601", False), ("", False)):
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
MB = {**PIC, 0x3202: u32(544), 0x3209: u32(1920), 0x3208: u32(540)}  # RDD 9 Annex B, HD422 1080i
opt_case("stored height of whole macroblocks per field", {"size": "1920x1080"}, MB, {**MB, 0x3202: u32(545)}, "picture stored size 1920x545", sets=[TC_SET])
opt_case("stored height of whole macroblocks per frame", {"size": "1920x1080"}, {**MB, 0x320C: b"\x00", 0x3202: u32(1088), 0x3208: u32(1080)}, {**MB, 0x320C: b"\x00"}, "picture stored size", sets=[TC_SET])
opt_case("display height", {"size": "1920x1080"}, MB, {**MB, 0x3208: u32(544)}, "picture display size 1920x544", sets=[TC_SET])
opt_case("whole macroblocks without a display height", {"size": "1920x1080"}, MB, without(without(MB, 0x3208), 0x3209), "picture display size absent", sets=[TC_SET])
opt_case("frame layout", {"scan": "i"}, PIC, {**PIC, 0x320C: b"\x00"}, "Frame Layout 0, the profile takes i")
opt_case("progressive layout", {"scan": "p"}, {**PIC, 0x320C: b"\x00"}, PIC, "Frame Layout 1, the profile takes p")
opt_case("chroma 4:2:2", {"chroma": ["422"]}, PIC, {**PIC, 0x3308: u32(2)}, "chroma subsampling 2:2")
opt_case("chroma 4:4:4 or 4:2:2", {"chroma": ["422", "444"]}, {**PIC, 0x3302: u32(1), 0x3308: u32(1)}, {**PIC, 0x3302: u32(4), 0x3308: u32(4)}, "chroma subsampling 4:4")
opt_case("video bits 8 or 10", {"video_bits": [8, 10]}, {**PIC, 0x3301: u32(10)}, {**PIC, 0x3301: u32(12)}, "Component Depth 12")
opt_case("timecode track required", {"tc_track": True}, PIC, PIC, "no Timecode Component in the file", sets=[TC_SET], bad_sets=[])
opt_case("timecode track forbidden", {"tc_track": False}, PIC, PIC, "a Timecode Component in the file", sets=[], bad_sets=[TC_SET])
expect("no optional constraint (valid)", opt_run({"size": None, "scan": None, "chroma": None, "video_bits": None, "tc_track": None}, {**PIC, 0x3203: u32(640)}), "stored size", False)


def table_row(row):
    f = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8")
    f.write("t\top1a\t*\t*\t0\t*\t*\t%s\n" % row)
    f.close()
    return f.name


for clip, loudness, name, ok in (("op1a", "1-2", "MASTER", True), ("wave", "1-2", "*", False), ("bwf", "*", "MASTER", False),
                                 ("wave", "*", "*", True)):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "t.tsv")
        with open(path, "w", encoding="utf-8") as f:
            f.write("\t".join(["t", clip] + ["*"] * 2 + ["0"] + ["*"] * 13 + [loudness, name]) + "\n")
        count += 1
        try:
            loaded = p.load_profile("t", path)
            if not ok or loaded["loudness"] != ([[0, 1]] if loudness != "*" else None) or loaded["file_name"] != (name if name != "*" else None):
                failures.append("loudness and file name of %s: got %s" % (clip, loaded))
        except ValueError as error:
            if ok:
                failures.append("loudness and file name of %s: %s" % (clip, error))


for name, ok in (("Isabel_T03_05_2019_MASTER.mxf", True), ("EspecialFindeAno_2019_MASTER.mxf", True), ("2019_MASTER.mxf", False),
                 ("Title_MASTER.mxf", False), ("Title_19_MASTER.mxf", False), ("Title_2019_master.mxf", False),
                 ("Title_2019_MASTER_UHD.mxf", False), ("Año_2019_MASTER.mxf", False), ("A title_2019_MASTER.mxf", False),
                 ("A.title_2019_MASTER.mxf", False)):
    for wanted in ("MASTER", None):
        rep = c.Report()
        p.check_file_name(rep, {"profile": "t", "file_name": wanted}, os.path.join("some folder", name))
        count += 1
        if [i[:2] for i in rep.items] != ([] if ok or wanted is None else [("WARN", "profile:t")]):
            failures.append("file name %s against %s: got %s" % (name, wanted, rep.items))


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



def x1_sound(name, sound, text, present):
    rep = c.Report()
    p._check_as11_x1_sound(rep, "profile:t", sound)
    expect(name, rep, text, present)


MODE0, MODE1 = ({0x3D32: ul("0d010801020%d0000" % n)} for n in (1, 2))
x1_sound("as11-x1 layout mode 0 (valid)", [(0x48, MODE0), (0x48, MODE0)], "", False)
x1_sound("as11-x1 layout mode 1 (valid)", [(0x48, MODE1)], "", False)
x1_sound("as11-x1 different layout modes", [(0x48, MODE0), (0x48, MODE1)], "different Channel Assignments", True)
x1_sound("as11-x1 no layout mode", [(0x48, {})], "absent", True)
x1_sound("as11-x1 layout mode 2", [(0x48, {0x3D32: ul("0d01080102030000")})], "layout mode 0 or 1", True)
x1_sound("as11-x1 AES3 descriptor", [(0x47, MODE0)], "not a Wave Audio", True)
x1_sound("as11-x1 Electro-Spatial Formulation", [(0x48, {**MODE0, 0x3D05: b"\x00"})], "Electro-Spatial", True)

TC = lambda frames: (0x14, {0x1501: frames.to_bytes(8, "big")})
expect("timecode start 0 (valid)", direct({"tc_start": 0}, [TC(0)]), "Start Timecode", False)
expect("timecode start 5 frames", direct({"tc_start": 0}, [TC(5)]), "Start Timecode 5 frames, the profile takes 0", True)


def aes3(byte2, non_audio):
    """The container words are 24 bits (RDD 9 Annex B); channel status byte 2 states the word length of the data."""
    fixed = bytes([0x02 if non_audio else 0x01, 0, byte2]) + bytes(21)
    items = {0x3D01: u32(24), 0x3D07: u32(1), 0x3D03: bytes(8)}
    if non_audio:
        items[0x3D11] = u32(1) + u32(24) + fixed
    return (0x47, items)


TEXT = "Dolby E (non-audio AES3) channel status word length "
expect("Dolby E 20 bits (valid)", direct({"dolbye_bits": 20}, [aes3(0x28, True)]), "Dolby E", False)
# EBU Tech 3250 byte 2: bits 0-2 the maximum length, bits 3-5 the length
for byte2, bits in ((0x08, 16), (0x10, 18), (0x18, None), (0x20, 19), (0x30, 17), (0x0C, 20), (0x2C, 24), (0x2A, 20), (0x29, None), (0x00, None)):
    if bits == 20:
        expect("channel status %02x" % byte2, direct({"dolbye_bits": 20}, [aes3(byte2, True)]), "Dolby E", False)
    else:
        expect("channel status %02x" % byte2, direct({"dolbye_bits": 20}, [aes3(byte2, True)]), TEXT + str(bits), True)
expect("AES3 audio is not Dolby E", direct({"dolbye_bits": 20}, [aes3(0x2C, False)]), "Dolby E", False)

for row, ok in (("50\t5-8,3-8", True), ("*\t3-4", True), ("0\t*", False), ("x\t*", False), ("*\t4-7", False), ("*\t3-5", False),
                ("*\t7-4", False), ("*\t5", False), ("*\t5-8,", False), ("*\tnone", True),
                ("*\tnone,3-4", False), ("*\t*\txavc-intra-300,xavc-longgop-200", True), ("*\t*\txavc", False),
                ("*\t*\t*\t3-4=5.1+2", True), ("*\t*\t*\t3-4=2+2+2+2:text,5-6=8x1", True), ("*\t*\t*\t3-4=5.1+2:lfe:timecode", True),
                ("*\t*\t*\t3-4", False), ("*\t*\t*\t3-6=5.1+2", False), ("*\t*\t*\t4-5=5.1+2", False), ("*\t*\t*\t3-4=5.1+2,", False),
                ("*\t*\t*\t3-4=5.1+2:lfes", False), ("*\t*\t*\t3-4=5.1+2:lfe:dialnorm-23", True), ("*\t*\t*\t*\t1-2/5-14", True),
                ("*\t*\t*\t*\t1-3", False), ("*\t*\t*\t*\t1-2/", False), ("*\t*\t*\t*\t*\tMASTER_UHD", True),
                ("*\t*\t*\t*\t*\tMASTER UHD", False), ("*\t*\t*\t*\t*\t", False), ("*\t*\t*\t*\t*\tMÀSTER", False)):
    path = table_row("*\t*\t*\t*\t*\t*\t*\t" + row)
    count += 1
    try:
        p.load_profile("t", path)
        loaded = True
    except ValueError:
        loaded = False
    os.unlink(path)
    if loaded != ok:
        failures.append("table essence columns %r: %s" % (row, "rejected" if ok else "accepted"))

# mxf_profile_essence.py: the picture and sound elements, as (position, key, value position, length) over a buffer
PERIOD = {25: 1920, 50: 960}


def element(item, kind, number):
    return bytes.fromhex("060e2b34010201010d010301") + bytes([item, 8, kind, number])


def mpeg(mbps, size=250000, header=True):
    value = mbps * 1000000 // 400
    head = b"\x00\x00\x01\xb3" + bytes(4) + ((value & 0x3FFFF) << 6).to_bytes(3, "big") + bytes(1)
    head += b"\x00\x00\x01\xb5\x10\x00" + ((value >> 18) << 1).to_bytes(2, "big")
    return (head if header else b"").ljust(size, b"\x01")


def burst(samples, at=35, width=20, data_type=28):
    """A pair of mono elements with one ST 337 burst at sample `at`; None is a pair of PCM elements."""
    first, second = bytearray(b"\x11\x22\x03" * samples), bytearray(b"\x33\x22\x01" * samples)
    if at is not None:
        pa, pb = e.PREAMBLES[width]
        first[at * 3 : at * 3 + 6] = pa + bytes([0, data_type, 0])
        second[at * 3 : at * 3 + 3] = pb
    return bytes(first), bytes(second)


def essence(extra, rate=25, pictures=30, picture=None, pairs=None, marked=(5, 6, 7, 8), kind=0x03, linked=True, coding=None):
    """Runs the check on 8 tracks. pairs: {first track: function(picture index) -> two elements}; the others are silent."""
    chunks, klvs, at = [], [], 0
    silence = bytes(PERIOD[25 if rate not in PERIOD else rate] * 3)

    def add(key, value):
        nonlocal at
        klvs.append((at, key, at, len(value)))
        chunks.append(value)
        at += len(value)

    for index in range(pictures):
        if picture is not None:
            add(element(0x15, 0x05, 0), picture)
        for first in (1, 3, 5, 7):
            a, b = (pairs or {}).get(first, lambda i: (silence, silence))(index)
            add(element(0x16, kind, first - 1), a)
            add(element(0x16, kind, first), b)
    sets = [(0x51, {0x3001: u32(rate) + u32(1), **({} if coding is None else {0x3201: ul(coding)})})]
    for track in range(1, 9):
        sets.append((0x3B, {0x4801: u32(track), 0x4804: bytes([0x16, 8, kind, track - 1])}))
        descriptor = aes3(0x28, track in marked)[1]
        sets.append((0x47, {**descriptor, 0x3006: u32(track)} if linked else descriptor))
    rep = c.Report()
    e.check_profile_essence(rep, {**profile(None), **extra}, sets, klvs, b"".join(chunks))
    return rep


def asked_pairs(profile_row, **options):
    """What check_dolby_e hands to the metadata check: (rate, clause, [(name, rules, elements)])."""
    calls = []
    saved = e.check_dolby_e_metadata, e.check_profile_essence
    e.check_dolby_e_metadata = lambda rep, rate, clause, pairs: calls.append((rate, clause, [(n, r, list(f())) for n, r, f in pairs]))
    e.check_profile_essence = lambda rep, _row, sets, klvs, data: e.check_dolby_e(rep, profile_row, sets, klvs, data)
    try:
        essence({}, **options)
    finally:
        e.check_dolby_e_metadata, e.check_profile_essence = saved
    return calls


def same(name, got, wanted):
    global count
    count += 1
    if got != wanted:
        failures.append("%s: got %s" % (name, str(got)[:300]))


def clean(name, rep):
    global count
    count += 1
    bad = [i for i in rep.items if i[0] != "INFO"]
    if bad:
        failures.append("%s: raised on valid input %s" % (name, bad[:4]))


def warns(name, rep, text):
    global count
    count += 1
    if not any(i[0] == "WARN" and text in i[2] for i in rep.items):
        failures.append("%s: %r not warned, got %s" % (name, text, rep.items[:4]))


RATE = {"video_mbps": 50}
clean("50 Mbps (valid)", essence(RATE, picture=mpeg(50)))
expect("stated 25 Mbps", essence(RATE, picture=mpeg(25)), "sequence header states 25.000 Mbps", True)
expect("stated rate above 18 bits", essence(RATE, picture=mpeg(120)), "sequence header states 120.000 Mbps", True)
expect("measured 25 Mbps", essence(RATE, pictures=150, picture=mpeg(50, 125000)), "runs at 25.0 Mbps on average", True)
expect("measured 70 Mbps", essence(RATE, pictures=150, picture=mpeg(50, 350000)), "runs at 70.0 Mbps on average", True)
expect("short file within the decoder buffer", essence(RATE, pictures=10, picture=mpeg(50, 125000)), "on average", False)
clean("no picture rate, mean not measured", essence(RATE, rate=0, picture=mpeg(50, 125000)))
expect("not MPEG-2", essence(RATE, picture=mpeg(50, header=False)), "no MPEG-2 sequence header", True)

LAYOUT = {"dolbye_tracks": ["5-8", "3-8"], "dolbye_bits": 20}
ok_pair = lambda i: burst(1920)
pcm_pair = lambda i: burst(1920, None)
good = {1: pcm_pair, 3: pcm_pair, 5: ok_pair, 7: ok_pair}
clean("Dolby E on 5-8 (valid)", essence(LAYOUT, pairs=good))
clean("Dolby E on 3-8 (valid)", essence(LAYOUT, pairs={**good, 3: ok_pair}, marked=(3, 4, 5, 6, 7, 8)))
clean("a marked pair is silent (valid)", essence(LAYOUT, pairs={1: pcm_pair, 5: ok_pair}))
clean("an unmarked pair of the layout is silent (valid)", essence(LAYOUT, pairs={1: pcm_pair, 5: ok_pair}, marked=(5, 6)))
expect("nothing marked", essence(LAYOUT, pairs=good, marked=()), "tracks marked as non-audio (Dolby E): none, the profile takes 5-8 or 3-8", True)
expect("unmarked Dolby E", essence(LAYOUT, pairs=good, marked=(5, 6)), "tracks 7-8 carry Dolby E and are not marked", True)
expect("Dolby E marked on 1-2", essence(LAYOUT, pairs={**good, 1: ok_pair}, marked=(1, 2, 5, 6, 7, 8)), "(Dolby E): 1,2,5,6,7,8", True)
expect("PCM marked as Dolby E", essence(LAYOUT, pairs={**good, 7: pcm_pair}), "tracks 7-8 are marked as Dolby E and carry none", True)
expect("another data type", essence(LAYOUT, pairs={**good, 7: lambda i: burst(1920, data_type=1)}), "tracks 7-8 are marked as Dolby E and carry none", True)
expect("late bursts", essence(LAYOUT, pairs={**good, 5: lambda i: burst(1920, 515)}), "tracks 5-6: 30 Dolby E bursts are not aligned with the picture, the first in picture 0 at 10729 microseconds", True)
expect("burst at the start of the frame", essence(LAYOUT, pairs={**good, 5: lambda i: burst(1920, 0)}), "at 0 microseconds", True)
for at, ok in ((21, False), (22, True), (89, True), (90, False)):  # 450 to 1860 microseconds
    expect("window at sample %d" % at, essence(LAYOUT, pairs={**good, 5: lambda i, at=at: burst(1920, at)}), "are not aligned", not ok)
warns("burst far from the ideal position", essence(LAYOUT, pairs={**good, 5: lambda i: burst(1920, 60)}), "tracks 5-6: 30 Dolby E bursts are more than 80 microseconds")
expect("a dropped frame", essence(LAYOUT, pairs={**good, 5: lambda i: burst(1920, None if i == 7 else 35)}), "tracks 5-6: 1 Dolby E frames have no burst, the first at picture 7", True)
expect("16-bit bursts", essence(LAYOUT, pairs={**good, 5: lambda i: burst(1920, width=16)}), "tracks 5-6: Dolby E bursts of 16 bits", True)
expect("24-bit bursts", essence(LAYOUT, pairs={**good, 5: lambda i: burst(1920, width=24)}), "tracks 5-6: Dolby E bursts of 24 bits", True)
expect("clip-wrapped sound", essence(LAYOUT, pairs=good, kind=0x04), "is not frame-wrapped 24-bit mono", True)
expect("descriptors without a track", essence(LAYOUT, pairs=good, linked=False), "(Dolby E): none", True)
expect("30 pictures per second", essence(LAYOUT, rate=30, pairs=good), "does not fit pictures at 30.0", True)
UHD = {"dolbye_tracks": ["3-4"], "dolbye_bits": 20}
in_first = {3: lambda i: burst(960, None if i % 2 else 35)}
clean("Dolby E at 25 in 50p (valid)", essence(UHD, rate=50, pictures=60, pairs=in_first, marked=(3, 4)))
late = essence(UHD, rate=50, pictures=60, pairs={3: lambda i: burst(960, 35 if i % 2 else None)}, marked=(3, 4))
expect("burst in the second picture of the pair", late, "30 Dolby E bursts start in the second picture of their pair, the first in picture 1", True)

# The pairs whose metadata is read, each with its own samples
two = {"pictures": 2, "pairs": {1: pcm_pair, 3: ok_pair, 5: ok_pair, 7: lambda i: burst(1920, 36)}, "marked": (1, 2, 7, 8)}
last = ("tracks 7-8", None, [burst(1920, 36)] * 2)
same("marked pairs with Dolby E, no profile", asked_pairs(None, **two), [(25, None, [last])])
rules = {"profile": "t", "dolbye_metadata": {0: ("5.1+2", []), 4: ("5.1+2", ["lfe"])}}
same("pairs of the profile", asked_pairs(rules, **two), [(25, "profile:t", [("tracks 5-6", ("5.1+2", ["lfe"]), [burst(1920)] * 2), last])])
same("50 pictures per second", asked_pairs(None, rate=50, pictures=2, pairs=in_first, marked=(3, 4))[0][0], 25)
same("clip-wrapped sound is not read", asked_pairs(None, kind=0x04, **two), [])

PCM_ONLY = {"dolbye_tracks": []}
clean("PCM only (valid)", essence(PCM_ONLY, pairs={1: pcm_pair}, marked=()))
expect("a marked track in a PCM profile", essence(PCM_ONLY, pairs={1: pcm_pair}, marked=(3, 4)), "tracks marked as non-audio: 3,4, the profile takes PCM only", True)
expect("unmarked Dolby E in a PCM profile", essence(PCM_ONLY, pairs={5: ok_pair}, marked=()), "tracks 5-6 carry Dolby E, the profile takes PCM only", True)
clean("PCM only, clip-wrapped sound", essence(PCM_ONLY, pairs={5: ok_pair}, marked=(), kind=0x04))

INTRA, LONG_GOP = "0401020201323001", "0401020201316001"
BOTH = {"video_coding": ["xavc-intra-300", "xavc-longgop-200"]}
AVC_HEADERS = b"\0\0\0\1\x09\x10" + b"\0\0\0\1\x67" + bytes(245) + b"\0\0\0\1\x68" + bytes(9467)  # 9728 bytes, as x264 writes them


def avc(coded):
    """An access unit with two slices and a filler data NAL unit, in all coded bytes."""
    return AVC_HEADERS + b"\0\0\0\1\x65" + b"\1" * 95 + b"\0\0\0\1\x65" + b"\1" * 95 + b"\0\0\0\1\x0c" + b"\xff" * (coded - 206) + b"\x80"


clean("XAVC Intra 300, headers not counted (valid)", essence(BOTH, rate=50, pictures=2, picture=avc(1250304), coding=INTRA))
expect("XAVC Intra over Class 300", essence(BOTH, rate=50, pictures=2, picture=avc(1250305), coding=INTRA), "a picture of 1250305 bytes of slice data", True)
expect("a picture without slice data over Class 300", essence(BOTH, rate=50, pictures=2, picture=bytes(1250305), coding=INTRA), "a picture of 1250305 bytes", True)
clean("XAVC Long GOP 200 (valid)", essence(BOTH, rate=50, pictures=100, picture=bytes(500000), coding=LONG_GOP))
expect("XAVC Long GOP at 500 Mbps", essence(BOTH, rate=50, pictures=100, picture=bytes(1250000), coding=LONG_GOP), "video essence runs at 500.0 Mbps", True)
expect("Long GOP where Intra is asked", essence({"video_coding": ["xavc-intra-300"]}, coding=LONG_GOP), "Picture Essence Coding %s, the profile takes xavc-intra-300" % LONG_GOP, True)
expect("no Picture Essence Coding", essence(BOTH), "Picture Essence Coding absent", True)


def riff(channels=1, bits=16, rate=48000, tag=1, sound=b"\1\0" * 48, bext=602, sub=None, magic=b"RIFF", align=None, cut=0):
    """The bytes of a WAVE file; bext None leaves the chunk out, and cut drops bytes at the end."""
    align = channels * bits // 8 if align is None else align
    fmt = tag.to_bytes(2, "little") + channels.to_bytes(2, "little") + rate.to_bytes(4, "little")
    fmt += (rate * align).to_bytes(4, "little") + align.to_bytes(2, "little") + bits.to_bytes(2, "little")
    if sub is not None:
        fmt += b"\x16\0" + bits.to_bytes(2, "little") + bytes(4) + sub
    parts = []
    if magic != b"RIFF":
        parts.append((b"ds64", bytes(8) + len(sound).to_bytes(8, "little") + bytes(12), None))
    if bext is not None:
        parts.append((b"bext", bytes(bext), None))
    parts += [(b"fmt ", fmt, None), (b"data", sound, None if magic == b"RIFF" else 0xFFFFFFFF)]
    body = b"".join(n + (len(v) if s is None else s).to_bytes(4, "little") + v + bytes(len(v) % 2) for n, v, s in parts)
    data = magic + (4 + len(body)).to_bytes(4, "little") + b"WAVE" + body
    return data[:len(data) - cut]


def wave(data, **extra):
    f = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
    f.write(data)
    f.close()
    try:
        row = {**profile(None), "clip": "bwf", "channels": ["1"], "wave_bits": 16, **extra}
        return w.check_wave_profile(c.Report(), row, f.name)
    finally:
        os.unlink(f.name)


clean("audio description (valid)", wave(riff()))
clean("RF64 (valid)", wave(riff(magic=b"RF64")))
clean("extensible PCM (valid)", wave(riff(tag=0xFFFE, sub=w.PCM_SUBFORMAT)))
clean("wave without bext (valid)", wave(riff(bext=None), clip="wave"))
clean("no constraint (valid)", wave(riff(channels=2), clip="wave", channels=None, wave_bits=None))
expect("extensible, not PCM", wave(riff(tag=0xFFFE, sub=bytes(16))), "format tag FFFEh is not PCM", True)
expect("float samples", wave(riff(tag=3)), "format tag 0003h is not PCM", True)
expect("44.1 kHz", wave(riff(rate=44100)), "sample rate 44100 Hz", True)
expect("24 bits", wave(riff(bits=24)), "24 bits per sample, the profile takes 16", True)
expect("stereo", wave(riff(channels=2)), "2 channels, the profile takes 1", True)
expect("wrong block align", wave(riff(align=4)), "4 bytes per sample frame", True)
expect("empty sound", wave(riff(sound=b"")), "no sound", True)
expect("cut off file", wave(riff(cut=10)), "the file is cut off: the data chunk states 96 bytes, 86 are left", True)
expect("half a sample at the end", wave(riff(sound=bytes(95))), "does not end with a whole sample frame", True)
expect("no bext chunk", wave(riff(bext=None)), "no bext chunk", True)
expect("short bext chunk", wave(riff(bext=100)), "no bext chunk", True)
for name, data in (("not a WAVE file", b"MXF"), ("no fmt chunk", b"RIFF\4\0\0\0WAVE")):
    count += 1
    try:
        wave(data)
        failures.append("%s: accepted" % name)
    except w.NotWave:
        pass

if failures:
    print("\n".join(failures))
    print("%d of %d profile cases failed" % (len(failures), count))
    sys.exit(1)
print("%d profile cases passed" % count)
