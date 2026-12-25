#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""The RTVE masters that dolby_e_delivery.sh writes pass mxf_smpte_check.py --profile, and damaged ones do not.
The Dolby E tracks hold SMPTE ST 337 bursts of data type 28 with an empty payload, not decodable Dolby E.
Usage: smpte_rtve_delivery.py CREATE_TEST_ESSENCE RAW2BMX DELIVERY_SCRIPT CHECKER WORKDIR
"""

import os
import subprocess
import sys

create_test_essence, raw2bmx, script, checker, workdir = (os.path.abspath(a) for a in sys.argv[1:6])
os.makedirs(workdir, exist_ok=True)
failures = []

PA, PB, PC = bytes.fromhex("20876f"), bytes.fromhex("f0e154"), bytes.fromhex("003c00")  # 20-bit words, Pc 003Ch
FRAME = 1920  # samples of a Dolby E frame at 25 frames per second


def path(name):
    return os.path.join(workdir, name)


def run(*command, env=None):
    done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    return done.returncode, done.stdout


def wave(name, channels, dolby_e, frames, start=35):
    """24-bit 48 kHz WAVE: PCM on every channel but the 1-based dolby_e ones, which hold a burst per frame at `start`."""
    frame = bytearray(b"\x11\x22\x03" * (channels * FRAME))
    for channel in dolby_e:
        for sample in range(FRAME):
            at = (sample * channels + channel - 1) * 3
            word = {start: PA if channel % 2 else PB, start + 1: PC if channel % 2 else bytes(3)}.get(sample, bytes(3))
            frame[at : at + 3] = word
    data = bytes(frame) * frames
    block = channels * 3
    header = b"RIFF" + (36 + len(data)).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little")
    header += (1).to_bytes(2, "little") + channels.to_bytes(2, "little") + (48000).to_bytes(4, "little")
    header += (48000 * block).to_bytes(4, "little") + block.to_bytes(2, "little") + (24).to_bytes(2, "little")
    with open(path(name), "wb") as f:
        f.write(header + b"data" + len(data).to_bytes(4, "little") + data)
    return path(name)


def deliver(name, *arguments):
    if os.path.exists(path(name)):
        os.remove(path(name))
    status, output = run("sh", script, *arguments, "-r", raw2bmx, "-o", path(name))
    if status != 0:
        raise SystemExit("%s: dolby_e_delivery.sh: exit status %d\n%s" % (name, status, output))


def expect(name, profile, texts=(), env=None):
    """The checker passes the file, or fails it with each of the texts and no other error."""
    status, output = run(sys.executable, checker, "--profile", profile, path(name), env=env)
    errors = [line for line in output.splitlines() if " ERROR " in line]
    if status != (1 if texts else 0) or any(not any(t in line for line in errors) for t in texts) \
            or any(not any(t in line for t in texts) for line in errors):
        failures.append("%s: exit status %d, expected %s\n%s" % (name, status, list(texts) or "no error", output))


HD = ("-v", path("hd.m2v"), "-f", "25", "-b", "20", "-e", "25")
run(create_test_essence, "-t", "14", "-d", "36", path("hd.m2v"))
run(create_test_essence, "-t", "8", "-d", "48", path("uhd.h264"))
castilian = wave("castilian.wav", 8, range(5, 9), 36)
deliver("castilian.mxf", "rtve-hd", *HD, "-m", "5-8", "-a", castilian)
expect("castilian.mxf", "rtve-hd")
deliver("co_official.mxf", "rtve-hd", *HD, "-m", "3-8", "-a", wave("co_official.wav", 8, range(3, 9), 36))
expect("co_official.mxf", "rtve-hd")
deliver("pcm.mxf", "rtve-hd", *HD, "-m", "5-8", "-a", wave("pcm.wav", 8, range(5, 7), 36))
expect("pcm.mxf", "rtve-hd", ["tracks 7-8 are marked as Dolby E and carry none"])
deliver("late.mxf", "rtve-hd", *HD, "-m", "5-8", "-a", wave("late.wav", 8, range(5, 9), 36, start=515))
expect("late.mxf", "rtve-hd", ["Dolby E bursts are not aligned with the picture"])
deliver("unmarked.mxf", "hd", "-R", "-v", path("hd.m2v"), "-f", "25", "-a", castilian)
expect("unmarked.mxf", "rtve-hd", ["(Dolby E): none", "carry Dolby E and are not marked"])
deliver("bits24.mxf", "hd", "-R", "-v", path("hd.m2v"), "-f", "25", "-m", "5-8", "-b", "24", "-a", castilian)
expect("bits24.mxf", "rtve-hd", ["channel status word length 24"])

# There is no UHD test essence: the picture size, chroma and bit depth of the profile are left out here.
table = os.path.join(os.path.dirname(script), "profiles.tsv")
with open(table, encoding="utf-8") as f:
    row = next(line for line in f if line.startswith("rtve-uhd\t")).rstrip("\r\n").split("\t")
row[7], row[8], row[9], row[10] = "*", "*", "*", "*"
with open(path("profiles.tsv"), "w", encoding="utf-8") as f:
    f.write("\t".join(row) + "\n")
uhd_env = {**os.environ, "DOLBY_E_PROFILES": path("profiles.tsv")}
UHD = ("rtve-uhd", "-v", path("uhd.h264"), "-f", "50", "-m", "3-4", "-b", "20", "-e", "25")
deliver("uhd.mxf", *UHD, "-a", wave("uhd.wav", 16, (3, 4), 24))
expect("uhd.mxf", "rtve-uhd", env=uhd_env)
deliver("uhd_second.mxf", *UHD, "-a", wave("uhd_second.wav", 16, (3, 4), 24, start=960 + 35))
expect("uhd_second.mxf", "rtve-uhd", ["start in the second picture of their pair", "Dolby E frames have no burst"], env=uhd_env)

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("RTVE delivery files checked")
