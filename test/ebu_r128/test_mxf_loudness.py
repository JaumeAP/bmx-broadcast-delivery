#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""mxf_smpte_check.py --loudness on MXF files that raw2bmx writes, measured with bmxloudness. The expected values are those of
1 kHz sines: a stereo sine at L dBFS peak in both channels has a loudness of L LUFS (EBU Tech 3341 cases 1, 2 and 6).
Usage: test_mxf_loudness.py RAW2BMX CHECKER BMXLOUDNESS WORKDIR
"""

import math
import os
import subprocess
import sys

raw2bmx, checker, bmxloudness, workdir = (os.path.abspath(a) for a in sys.argv[1:5])
os.makedirs(workdir, exist_ok=True)
failures = []
SECONDS = 5


def path(name):
    return os.path.join(workdir, name)


def wave(name, levels, bits):
    """A 1 kHz sine per channel at the given peak levels in dBFS: whole periods of 48 samples, repeated."""
    size = bits // 8
    period = b"".join(
        round(10 ** (level / 20) * math.sin(2 * math.pi * n / 48) * (2 ** (bits - 1) - 1)).to_bytes(size, "little", signed=True)
        for n in range(48) for level in levels)
    data = period * (1000 * SECONDS)
    block = len(levels) * size
    with open(path(name), "wb") as f:
        f.write(b"RIFF" + (36 + len(data)).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little")
                + (1).to_bytes(2, "little") + len(levels).to_bytes(2, "little") + (48000).to_bytes(4, "little")
                + (48000 * block).to_bytes(4, "little") + block.to_bytes(2, "little") + bits.to_bytes(2, "little")
                + b"data" + len(data).to_bytes(4, "little") + data)
    return path(name)


def run(*command):
    done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
    return done.returncode, done.stdout


def wrap(name, *arguments):
    status, output = run(raw2bmx, "-o", path(name), *arguments)
    if status != 0:
        raise SystemExit("%s: raw2bmx: exit status %d\n%s" % (name, status, output))


def expect(name, status, texts, *arguments):
    """The exit status, and each of the texts in the output."""
    found, output = run(sys.executable, checker, *arguments, path(name))
    if found != status or any(text not in output for text in texts):
        failures.append("%s %s: exit status %d, expected %d and %s\n%s" % (name, " ".join(arguments), found, status, texts, output))


def loudness(name, status, channels, *texts):
    expect(name, status, texts, "--loudness", channels, "--bmxloudness", bmxloudness)


# 1-2 on target, 3-4 too low, 5-6 0.5 LU away, 7-8 with a peak above -1 dBTP; one mono track per channel
eight = wave("eight.wav", (-23, -23, -33, -33, -23.5, -23.5, -0.5, -0.5), 24)
wrap("eight.mxf", "-t", "op1a", "-f", "25", "--wave", eight)
loudness("eight.mxf", 0, "1-2", "channels 1,2: -23.0 LUFS", "true peak -23.0 dBTP", "result: PASS")
loudness("eight.mxf", 1, "3-4", "programme loudness -33.0 LUFS, shall be -23.0")
loudness("eight.mxf", 0, "5-6", "WARN  EBU R 128 r128:loudness: channels 5,6: programme loudness -23.5", "result: PASS")
loudness("eight.mxf", 1, "7-8", "true peak -0.5 dBTP, shall not exceed -1.0", "FAIL (2 errors)")
loudness("eight.mxf", 1, "9", "the file has 8 sound channels")

# The same sound as tracks of several channels, and at 29.97 fps, where the frames have different numbers of samples
wrap("groups.mxf", "-t", "op1a", "-f", "30000/1001", "--track-map", "0-1;2-7", "--wave", eight)
loudness("groups.mxf", 0, "1-2", "channels 1,2: -23.0 LUFS")
loudness("groups.mxf", 1, "3-4", "channels 3,4: -33.0 LUFS")

# 5.1: EBU Tech 3341 case 6 with a loud LFE, which counts for the true peak only; 16 bits
wrap("surround.mxf", "-t", "op1a", "-f", "25", "--wave", wave("surround.wav", (-28, -28, -24, -6, -30, -30), 16))
loudness("surround.mxf", 0, "1-6", "-23.0 LUFS", "true peak -6.0 dBTP", "result: PASS",
         "maximum momentary -23.0 and short-term -23.0 LUFS")
wrap("five.mxf", "-t", "op1a", "-f", "25", "--wave", wave("five.wav", (-28, -28, -24, -30, -30), 24))
loudness("five.mxf", 0, "1-5", "channels 1,2,3,4,5: -23.0 LUFS", "result: PASS")
loudness("eight.mxf", 0, "1-2/5-6", "channels 1,2: -23.0 LUFS", "channels 5,6: -23.5 LUFS",
         "the sound channels that are in no measured mix (3, 4, 7, 8)")

# 5.1.4: the overhead channels weigh 1.0 and the LFE nothing, so nine channels at -23 - 10 log10(9.82 / 2) LU
level = -23 - 10 * math.log10((3 + 2 * 1.41 + 4) / 2)
wrap("immersive.mxf", "-t", "op1a", "-f", "25", "--wave", wave("immersive.wav", (level,) * 3 + (-6,) + (level,) * 6, 24))
loudness("immersive.mxf", 0, "1-10", "channels 1,2,3,4,5,6,7,8,9,10: -23.0 LUFS", "true peak -6.0 dBTP", "result: PASS")

# The mixes of a delivery profile
with open(path("profiles.tsv"), "w", encoding="utf-8") as table:
    for name, mixes, file_name in (("good", "1-2/5-6", "*"), ("low", "3-4", "*"), ("named", "1-2", "MASTER"), ("none", "*", "*")):
        table.write("\t".join([name, "op1a"] + ["*"] * 2 + ["0"] + ["*"] * 13 + [mixes, file_name]) + "\n")
os.environ["DOLBY_E_PROFILES"] = path("profiles.tsv")
meter = ("--bmxloudness", bmxloudness)
expect("eight.mxf", 0, ["channels 1,2: -23.0 LUFS", "channels 5,6: -23.5 LUFS", "in no measured mix (3, 4, 7, 8)"], "--profile", "good", *meter)
expect("eight.mxf", 1, ["programme loudness -33.0 LUFS, shall be -23.0"], "--profile", "low", *meter)
expect("eight.mxf", 0, ["channels 1,2: -23.0 LUFS"], "--profile", "low", "--loudness", "1-2", *meter)
expect("eight.mxf", 0, ["file name 'eight', the profile takes TITLE_YEAR_MASTER"], "--profile", "named", *meter)
expect("eight.mxf", 2, ["--bmxloudness: no such program"], "--profile", "low", "--bmxloudness", path("absent"))
expect("eight.mxf", 2, ["--bmxloudness needs --loudness"], "--profile", "none", *meter)
expect("eight.mxf", 0, ["the loudness is not checked: no bmxloudness program"], "--profile", "low")
del os.environ["DOLBY_E_PROFILES"]

# Clip-wrapped, one mono channel: 3.01 LU below the stereo value
wrap("clip.mxf", "-t", "op1a", "--clip-wrap", "-f", "25", "--wave", wave("mono.wav", (-20,), 24))
loudness("clip.mxf", 0, "1", "channels 1: -23.0 LUFS")

# Marked as non-audio
wrap("marked.mxf", "-t", "op1a", "-f", "25", "--aes3-non-audio", "24", "--wave", eight)
loudness("marked.mxf", 1, "1-2", "not measured: marked as non-audio, such as Dolby E")

# A program that gives no values: no result for the file
status, output = run(sys.executable, checker, "--loudness", "1-2", "--bmxloudness", raw2bmx, path("eight.mxf"))
if status != 2 or "loudness: bmxloudness failed with exit status" not in output or "result:" in output:
    failures.append("wrong program: exit status %d, expected 2\n%s" % (status, output))

# The command line
for text, arguments in (("is not a list of channels", ("--loudness", "x", "--bmxloudness", bmxloudness)),
                        ("--loudness is given once, with a value", ("--loudness", "1", "--loudness", "1")),
                        ("no bmxloudness program", ("--loudness", "1", "--bmxloudness", path("absent"))),
                        ("the profile is for WAVE files", ("--profile", "rtve-ad", "--loudness", "1", "--bmxloudness", bmxloudness)),
                        ("--bmxloudness needs --loudness", ("--bmxloudness", bmxloudness))):
    expect("eight.mxf", 2, [text], *arguments)

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("loudness of MXF files checked")
