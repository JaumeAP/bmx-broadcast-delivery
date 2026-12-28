#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Tests of tools/smpte_check/mxf_loudness.py on sound tracks built in memory. A stand-in prints the values that bmxloudness
would; test/ebu_r128/test_mxf_loudness.py runs the real program.
Usage: smpte_loudness_unit.py CHECKER_DIR
"""

import sys

sys.path.insert(0, sys.argv[1])

import mxf_loudness  # noqa: E402
import mxf_mixes  # noqa: E402
from mxf_klv import KIND_TIMELINE_TRACK, Report  # noqa: E402

failures = []
RATE = (48000).to_bytes(4, "big") + (1).to_bytes(4, "big")
FRAME = 1920
NON_AUDIO = (1).to_bytes(4, "big") + (24).to_bytes(4, "big") + b"\x02" + bytes(23)
OK = "integrated_lufs: -23.1|loudness_range_lu: 5.0|true_peak_dbtp: -3.0|max_momentary_lufs: -18.5|max_short_term_lufs: -inf"


def file_of(tracks, element_type=1):
    """(sets, klvs, data) of tracks (samples of each frame as bytes, frames, changed descriptor items, descriptor kind)."""
    sets, klvs, data = [], [], b""
    for i, (frame, frames, items, kind) in enumerate(tracks):
        number = bytes((0x16, len(tracks), element_type, i + 1))
        track_id = (i + 2).to_bytes(4, "big")
        sets.append((KIND_TIMELINE_TRACK, {0x4801: track_id, 0x4804: number}))
        descriptor = {0x3006: track_id, 0x3D07: (1).to_bytes(4, "big"), 0x3D01: (24).to_bytes(4, "big"), 0x3D03: RATE}
        descriptor.update(items)
        sets.append((kind, descriptor))
        for _ in range(frames):
            klvs.append((len(data), bytes.fromhex("060e2b34010201010d010301") + number, len(data), len(frame)))
            data += frame
    return sets, klvs, data


def mono(value, frames=30, items=None, kind=0x48):
    return bytes((value, value + 1, value + 2)) * FRAME, frames, items or {}, kind


def findings(output, channels, parts, status=0):
    """'LEVEL clause text' of each finding, with a stand-in that reads its input and prints output."""
    rep = Report()
    program = "import sys; sys.stdin.buffer.read(); print(%r.replace('|', chr(10))); sys.exit(%d)" % (output, status)
    try:
        mxf_loudness.check_loudness(rep, [sys.executable, "-c", program], channels, *parts)
    except mxf_loudness.ToolFailed as e:
        return ["TOOL %s" % e]
    return ["%s %s %s" % item for item in rep.items]


def expect(name, found, *texts):
    """One finding per text, in order, each with its text."""
    if len(found) != len(texts) or any(text not in line for text, line in zip(texts, found)):
        failures.append("%s: found %s, expected %s" % (name, found, texts))


def equal(name, found, wanted):
    if found != wanted:
        failures.append("%s: found %r, expected %r" % (name, found, wanted))


def mix(channels, parts):
    sets, klvs, data = parts
    return b"".join(mxf_loudness._mix(channels, mxf_loudness._sound_channels(sets), klvs, data))


# Channel lists
equal("1-2", mxf_mixes.parse_channels("1-2"), [0, 1])
equal("5.0", mxf_mixes.parse_channels("1-5"), [0, 1, 2, 3, 4])
equal("two mixes", mxf_mixes.parse_mixes("1-2/3"), [[0, 1], [2]])
equal("5.1", mxf_mixes.parse_channels("5-9,12"), [4, 5, 6, 7, 8, 11])
equal("5.1.4", mxf_mixes.parse_mixes("1-2/5-14"), [[0, 1], list(range(4, 14))])
for text in ("", "0-1", "1-3", "1,1", "2-1", "2-1,5", "a", "1-", "1 2", "1-8", "1-12"):
    try:
        failures.append("channels %r: not refused, %s" % (text, mxf_mixes.parse_channels(text)))
    except ValueError:
        pass

# The samples: 57600 of them, more than one block, in the order asked for
stereo = file_of([mono(10), mono(20), mono(30)])
equal("mix samples", mix([2, 0], stereo), bytes((30, 31, 32, 10, 11, 12)) * (30 * FRAME))
# A stereo track and a mono one, 16 bits
bits16 = {0x3D01: (16).to_bytes(4, "big")}
pair = (bytes((1, 2, 3, 4)) * FRAME, 2, {**bits16, 0x3D07: (2).to_bytes(4, "big")}, 0x48)
single = (bytes((5, 6)) * FRAME, 2, bits16, 0x48)
equal("16-bit samples", mix([1, 2], file_of([pair, single])), bytes((3, 4, 5, 6)) * (2 * FRAME))
# One clip-wrapped element
equal("clip-wrapped", mix([0], file_of([(bytes((7, 8, 9)) * 100000, 1, {}, 0x48)], 2)), bytes((7, 8, 9)) * 100000)

# The verdict
expect("pass", findings(OK, [0, 1], stereo), "INFO r128:measurement channels 1,2: -23.1 LUFS, loudness range 5.0 LU, true peak -3.0 dBTP, maximum momentary -18.5 and short-term -inf LUFS")
expect("0.2 LU", findings(OK.replace("-23.1", "-22.8"), [0], stereo), "INFO")
expect("1.0 LU", findings(OK.replace("-23.1", "-24.0"), [0], stereo), "INFO", "WARN r128:loudness")
expect("1.1 LU", findings(OK.replace("-23.1", "-21.9"), [0], stereo), "INFO", "ERROR r128:loudness")
expect("true peak -1.0", findings(OK.replace("-3.0", "-1.0"), [0], stereo), "INFO")
expect("0.3 LU", findings(OK.replace("-23.1", "-22.7"), [0], stereo), "INFO", "WARN r128:loudness channels 1: programme loudness -22.7")
expect("too low", findings(OK.replace("-23.1", "-25.0"), [0], stereo), "INFO",
       "ERROR r128:loudness channels 1: programme loudness -25.0")
expect("silence", findings(OK.replace("-23.1", "-inf"), [0], stereo), "INFO",
       "ERROR r128:loudness channels 1: programme loudness -inf")
for peak, level in (("-0.9", "WARN"), ("-0.7", "WARN"), ("-0.6", "ERROR"), ("0.4", "ERROR")):
    expect("true peak " + peak, findings(OK.replace("-3.0", peak), [0], stereo), "INFO",
           level + " r128:true-peak")
six = file_of([mono(10 * i) for i in range(6)])
expect("5.1", findings(OK, list(range(6)), six), "INFO r128:measurement channels 1,2,3,4,5,6: -23.1 LUFS")


def unread(mixes, parts, before=None):
    """What the verdict names as not read."""
    rep = Report()
    if before:
        rep.not_read("EBU R 128", before)
    program = "import sys; sys.stdin.buffer.read(); print(%r)" % OK.replace("|", "\n")
    mxf_loudness.check_mixes(rep, [sys.executable, "-c", program], mixes, *parts)
    equal("findings of %s" % mixes, len(rep.items), len(mixes))
    return rep.unread.get("EBU R 128")


equal("all the channels", unread([[0, 1], [2]], stereo), None)
equal("one mix of two", unread([[0, 1]], six), "the sound channels that are in no measured mix (3, 4, 5, 6)")
equal("ADM loudness", unread([[0, 1], [2]], stereo, "a statement"), "a statement")
equal("immersive sound", unread([[0, 1], [2]], (stereo[0] + [(0x7B, {})],) + stereo[1:]), "the immersive sound")


def profile_mixes(mixes, parts, output=OK, command=True):
    """The findings on the mixes that a profile names."""
    rep = Report()
    program = "import sys; sys.stdin.buffer.read(); print(%r)" % output.replace("|", "\n")
    mxf_loudness.check_profile_mixes(rep, [sys.executable, "-c", program] if command else None, mixes, *parts)
    return ["%s %s %s" % item for item in rep.items]


SILENT = OK.replace("-23.1", "-inf").replace("-3.0", "-inf")
expect("profile, two mixes", profile_mixes([[0, 1], [2]], stereo), "INFO r128:measurement channels 1,2: -23.1",
       "INFO r128:measurement channels 3: -23.1")
expect("profile, wrong loudness", profile_mixes([[0, 1]], stereo, OK.replace("-23.1", "-25.0")), "INFO", "ERROR r128:loudness")
expect("profile, no program", profile_mixes([[0, 1]], stereo, command=False), "INFO r128:measurement the loudness is not checked")
expect("profile, silent mix", profile_mixes([[0, 1]], stereo, SILENT), "INFO r128:measurement channels 1,2: silent")
expect("--loudness, silent mix", findings(SILENT, [0, 1], stereo), "INFO", "ERROR r128:loudness")
expect("profile, too soft to measure", profile_mixes([[0, 1]], stereo, OK.replace("-23.1", "-inf")), "INFO", "ERROR r128:loudness")
expect("profile, marked mix", profile_mixes([[0, 1]], file_of([mono(1), mono(2, items={0x3D11: NON_AUDIO}, kind=0x47)])),
       "ERROR r128:measurement channels 1,2 not measured: marked as non-audio")
expect("profile, no Channel Count", profile_mixes([[0]], file_of([mono(1, items={0x3D07: b""})])), "ERROR r128:measurement")
expect("profile, absent mix", profile_mixes([[3, 4]], stereo), "ERROR r128:measurement channels 4,5 not measured: the file has 3")

# Without a measurement there is no finding on the file
expect("program error", findings(OK, [0], stereo, 2), "TOOL bmxloudness failed with exit status 2")
expect("no values", findings("integrated_lufs: -23.0", [0], stereo), "TOOL bmxloudness failed")
for name, text, command in (("no program", "does not run", ["/no/such/program"]),
                            ("reads nothing", "exit status 5", [sys.executable, "-c", "raise SystemExit(5)"]),
                            ("stops reading", "exit status 0", [sys.executable, "-c", "print(%r)" % OK.replace("|", "\n")])):
    try:
        mxf_loudness.check_loudness(Report(), command, [0], *file_of([mono(1, 600)]))
        failures.append("%s: not refused" % name)
    except mxf_loudness.ToolFailed as e:
        expect(name, [str(e)], text)

# What cannot be measured is an error
burst = bytearray(3 * FRAME), bytearray(3 * FRAME)
burst[0][105:111], burst[1][105:108] = bytes.fromhex("20876f003c00"), bytes.fromhex("f0e154")
dolby_e = file_of([(bytes(b), 3, {}, 0x48) for b in burst])
after_one = file_of([mono(1, 3)] + [(bytes(b), 3, {}, 0x48) for b in burst])
late = file_of([(bytes(48000 * 3) + bytes(b), 1, {}, 0x48) for b in burst])
together = b"".join(bytes(burst[c][n : n + 3]) for n in range(0, 3 * FRAME, 3) for c in (0, 1))
burst16 = bytearray(2 * FRAME), bytearray(2 * FRAME)
burst16[0][70:74], burst16[1][70:72] = bytes.fromhex("72f81c00"), bytes.fromhex("1f4e")
for name, text, channels, parts in (
        ("absent channel", "the file has 3 sound channels", [3], stereo),
        ("no sound", "the file has 0 sound channels", [0], ([], [], b"")),
        ("no Channel Count", "no valid Channel Count", [0], file_of([mono(1, items={0x3D07: b""})])),
        ("marked", "marked as non-audio", [0, 1], file_of([mono(1), mono(1, items={0x3D11: NON_AUDIO}, kind=0x47)])),
        ("unmarked Dolby E", "carries Dolby E", [0, 1], dolby_e),
        ("unmarked Dolby E, reversed", "carries Dolby E", [1, 0], dolby_e),
        ("unmarked Dolby E, one channel", "carries Dolby E", [1], dolby_e),
        ("unmarked Dolby E on 2-3", "carries Dolby E", [1, 2], after_one),
        ("unmarked Dolby E on 2", "carries Dolby E", [1], after_one),
        ("unmarked Dolby E on 3", "carries Dolby E", [2], after_one),
        ("unmarked Dolby E after a second", "carries Dolby E", [0], late),
        ("unmarked Dolby E, one track", "carries Dolby E", [0], file_of([(together, 3, {0x3D07: (2).to_bytes(4, "big")}, 0x48)])),
        ("unmarked Dolby E, 16 bits", "carries Dolby E", [0, 1], file_of([(bytes(b), 3, bits16, 0x48) for b in burst16])),
        ("truncated", "truncated", [2], (stereo[0], stereo[1], stereo[2][:-6000])),
        ("96 kHz", "not 48 kHz", [0], file_of([mono(1, items={0x3D03: (96000).to_bytes(4, "big") + RATE[4:]})])),
        ("mixed bits", "all of 16 bits or all of 24 bits", [0, 1], file_of([mono(1), single])),
        ("32 bits", "all of 16 bits or all of 24 bits", [0], file_of([mono(1, items={0x3D01: (32).to_bytes(4, "big")})])),
        ("D-10 element", "not in Wave or AES3 elements", [0], file_of([mono(1)], 0x10)),
        ("no essence", "no sound essence", [0], file_of([mono(1, 0)])),
        ("lengths", "tracks of different lengths", [0, 1], file_of([mono(1), mono(1, 29)])),
        ("part of a sample", "no sound essence, or", [0], file_of([(bytes(10), 1, {}, 0x48)]))):
    expect(name, findings(OK, channels, parts), text)
# The second pair carries Dolby E: the first one is measured
expect("other pair", findings(OK, [0, 1], file_of([mono(1, 3), mono(2, 3)] + [(bytes(b), 3, {}, 0x48) for b in burst])), "INFO")

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("loudness checks tested")
