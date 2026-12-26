#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""The RTVE masters that dolby_e_delivery.sh writes pass mxf_smpte_check.py --profile, and damaged ones do not.
The Dolby E tracks hold SMPTE ST 337 bursts of data type 28 with an empty payload, not decodable Dolby E.
Usage: smpte_rtve_delivery.py CREATE_TEST_ESSENCE RAW2BMX DELIVERY_SCRIPT CHECKER LONG_GOP_VIDEO WORKDIR
"""

import os
import subprocess
import sys

create_test_essence, raw2bmx, script, checker, long_gop, workdir = (os.path.abspath(a) for a in sys.argv[1:7])
os.makedirs(workdir, exist_ok=True)
failures = []

PA, PB, PC = bytes.fromhex("20876f"), bytes.fromhex("f0e154"), bytes.fromhex("003c00")  # 20-bit words, Pc 003Ch
PD, PAYLOAD = bytes.fromhex("000500"), bytes.fromhex("e08807")  # 80 bits: two frames of any payload
FRAME = 1920  # samples of a Dolby E frame at 25 frames per second


def path(name):
    return os.path.join(workdir, name)


def run(*command, env=None):
    done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
    return done.returncode, done.stdout


def wave(name, channels, dolby_e, frames, start=35, bits=24):
    """48 kHz WAVE, 24-bit unless `bits` says otherwise: PCM on every channel but the 1-based dolby_e ones, which hold a burst per frame at `start`."""
    size = bits // 8
    frame = bytearray(b"\x11\x22\x03"[-size:] * (channels * FRAME))
    for channel in dolby_e:
        for sample in range(FRAME):
            at = (sample * channels + channel - 1) * 3
            word = {start: PA if channel % 2 else PB, start + 1: PC if channel % 2 else PD, start + 2: PAYLOAD, start + 3: PAYLOAD}.get(sample, bytes(3))
            frame[at : at + 3] = word
    data = bytes(frame) * frames
    block = channels * size
    header = b"RIFF" + (36 + len(data)).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little")
    header += (1).to_bytes(2, "little") + channels.to_bytes(2, "little") + (48000).to_bytes(4, "little")
    header += (48000 * block).to_bytes(4, "little") + block.to_bytes(2, "little") + bits.to_bytes(2, "little")
    with open(path(name), "wb") as f:
        f.write(header + b"data" + len(data).to_bytes(4, "little") + data)
    return path(name)


def deliver(name, *arguments):
    if os.path.exists(path(name)):
        os.remove(path(name))
    status, output = run("sh", script, *arguments, "-r", raw2bmx, "-o", path(name))
    if status != 0:
        raise SystemExit("%s: dolby_e_delivery.sh: exit status %d\n%s" % (name, status, output))


def refuse(profile, text, *arguments):
    status, output = run("sh", script, profile, *arguments, "-n", "-r", raw2bmx)
    if status == 0 or text not in output:
        failures.append("%s: not refused with %r (exit status %d)\n%s" % (profile, text, status, output))


def expect(name, profile, texts=(), env=None):
    """The checker passes the file, or fails it with each of the texts and no other error."""
    status, output = run(sys.executable, checker, "--profile", profile, path(name), env=env)
    errors = [line for line in output.splitlines() if " ERROR " in line]
    if status != (1 if texts else 0) or any(not any(t in line for line in errors) for t in texts) \
            or any(not any(t in line for t in texts) for line in errors):
        failures.append("%s: exit status %d, expected %s\n%s" % (name, status, list(texts) or "no error", output))


HD = ("-v", path("hd.m2v"), "-f", "25", "-b", "20", "-e", "25")
run(create_test_essence, "-t", "63", "-d", "36", path("hd.m2v"))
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
expect("unmarked.mxf", "rtve-hd", ["(Dolby E): none", "carry Dolby E and are not marked", "337:6.2"])
deliver("bits24.mxf", "hd", "-R", "-v", path("hd.m2v"), "-f", "25", "-m", "5-8", "-b", "24", "-a", castilian)
expect("bits24.mxf", "rtve-hd", ["channel status word length 24", "337:6.2"])

# The other deliveries: signed video, promos and commercial master, all PCM, and the sound files.
MXF_HD = ("-v", path("hd.m2v"), "-f", "25")
stereo = wave("stereo.wav", 2, (), 36)
sixteen = wave("sixteen.wav", 16, (), 36)
for name, profile, sound, extra in (("signed", "rtve-signed", stereo, ()), ("promo", "rtve-promo", stereo, ("-t", "10:00:00:00")),
                                    ("com_hd", "rtve-com-hd", sixteen, ())):
    deliver(name + ".mxf", profile, *MXF_HD, *extra, "-a", sound)
    expect(name + ".mxf", profile)
expect("castilian.mxf", "rtve-promo", ["tracks marked as non-audio: 5,6,7,8", "carry Dolby E, the profile takes PCM only"])
expect("promo.mxf", "rtve-signed", ["Start Timecode 900000 frames"])
deliver("ad.wav", "rtve-ad", "-a", wave("ad_in.wav", 1, (), 5, bits=16))
expect("ad.wav", "rtve-ad")
expect("ad_in.wav", "rtve-ad", ["no bext chunk"])
deliver("com.wav", "rtve-com-wav", "-a", wave("ten.wav", 10, (), 5))
expect("com.wav", "rtve-com-wav")
expect("com.wav", "rtve-ad", ["24 bits per sample, the profile takes 16", "10 channels, the profile takes 1"])
status, output = run(sys.executable, checker, "--profile", "rtve-ad", path("signed.mxf"))
if status != 2 or "not WAVE" not in output:
    failures.append("an MXF file as audio description: exit status %d\n%s" % (status, output))

OUT = ("-o", path("refused.mxf"))
refuse("rtve-signed", "rtve-signed carries PCM tracks only", *OUT, *HD, "-m", "1-2", "-a", stereo)
refuse("rtve-signed", "the timecode starts at 00:00:00:00", *OUT, *MXF_HD, "-t", "10:00:00:00", "-a", stereo)
refuse("rtve-signed", "-R", *OUT, *MXF_HD, "-R", "-a", stereo)
refuse("rtve-promo", "rtve-promo takes 2, 4 or 8 audio tracks", *OUT, *MXF_HD, "-a", sixteen)
refuse("rtve-com-hd", "rtve-com-hd takes 16 audio tracks", *OUT, *MXF_HD, "-a", stereo)
refuse("rtve-com-hd", "-G applies only to", *OUT, *MXF_HD, "-G", "-a", sixteen)
refuse("rtve-promo-uhd", "rtve-promo-uhd takes 2+ audio tracks", *OUT, "-v", path("uhd.h264"), "-f", "50", "-a", wave("mono.wav", 1, (), 5))
refuse("rtve-promo-uhd", "-G applies only to", *OUT, "-v", path("uhd.h264"), "-f", "50", "-G", "-a", stereo)
refuse("rtve-com-uhd", "takes only 1250304", *OUT, "-v", path("uhd.h264"), "-f", "50", "-g", "1999872", "-a", sixteen)
refuse("rtve-com-uhd", "does not apply with -G", *OUT, "-v", path("uhd.h264"), "-f", "50", "-g", "1250304", "-G", "-a", sixteen)
refuse("rtve-ad", "rtve-ad needs a 16-bit WAVE", "-o", path("refused.wav"), "-a", path("mono.wav"))
refuse("rtve-ad", "output must end in .wav", *OUT, "-a", path("ad_in.wav"))
refuse("rtve-ad", "rtve-ad takes no -v", "-o", path("refused.wav"), "-v", path("hd.m2v"), "-a", path("ad_in.wav"))
refuse("rtve-com-wav", "rtve-com-wav takes 10 audio tracks", "-o", path("refused.wav"), "-a", stereo)

# The Intra test essence is not UHD: the picture size, chroma and bit depth of the profiles are left out here.
table = os.path.join(os.path.dirname(script), "profiles.tsv")
with open(table, encoding="utf-8") as f, open(path("profiles.tsv"), "w", encoding="utf-8") as out:
    for line in f:
        row = line.rstrip("\r\n").split("\t")
        if row[0] in ("rtve-uhd", "rtve-promo-uhd", "rtve-com-uhd"):
            row[7:11] = ["*"] * 4
            out.write("\t".join(row) + "\n")
uhd_env = {**os.environ, "DOLBY_E_PROFILES": path("profiles.tsv")}
UHD = ("rtve-uhd", "-v", path("uhd.h264"), "-f", "50", "-m", "3-4", "-b", "20", "-e", "25")
deliver("uhd.mxf", *UHD, "-a", wave("uhd.wav", 16, (3, 4), 24))
expect("uhd.mxf", "rtve-uhd", env=uhd_env)
deliver("uhd_second.mxf", *UHD, "-a", wave("uhd_second.wav", 16, (3, 4), 24, start=960 + 35))
expect("uhd_second.mxf", "rtve-uhd", ["start in the second picture of their pair", "starts in the second picture of its pair", "Dolby E frames have no burst"], env=uhd_env)
MXF_UHD = ("-v", path("uhd.h264"), "-f", "50", "-a")
deliver("promo_uhd.mxf", "rtve-promo-uhd", *MXF_UHD, stereo)
expect("promo_uhd.mxf", "rtve-promo-uhd", env=uhd_env)
deliver("com_uhd.mxf", "rtve-com-uhd", *MXF_UHD, sixteen)
expect("com_uhd.mxf", "rtve-com-uhd", env=uhd_env)
# XAVC Long GOP, with the whole table: 48 grey pictures of 3840x2160 at 50 per second
LONG_GOP = ("-v", long_gop, "-f", "50", "-G")
deliver("com_long_gop.mxf", "rtve-com-uhd", *LONG_GOP, "-a", wave("com_long_gop.wav", 16, (), 24))
expect("com_long_gop.mxf", "rtve-com-uhd")
deliver("long_gop.mxf", "rtve-uhd", *LONG_GOP, "-m", "3-4", "-b", "20", "-e", "25", "-a", path("uhd.wav"))
expect("long_gop.mxf", "rtve-uhd")
expect("com_long_gop.mxf", "rtve-promo-uhd", ["Picture Essence Coding 0401020201316001"])

if failures:
    print("\n".join(failures))
    sys.exit(1)
print("RTVE delivery files checked")
