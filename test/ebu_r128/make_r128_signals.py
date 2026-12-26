#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Write the 48 kHz, 24 bit test signals described in EBU Tech 3341 and Tech 3342 (minimum
requirements test cases) to the directory given as the first argument."""

import math
import os
import struct
import sys
import wave

FS = 48000


def tone(db, seconds, freq=1000.0, phase=0.0):
    amp = 10 ** (db / 20.0)
    n = int(round(seconds * FS))
    w = 2 * math.pi * freq / FS
    return [amp * math.sin(w * i + phase) for i in range(n)]


def write(path, mono, channels=2):
    frames = bytearray()
    for v in mono:
        s = struct.pack("<i", int(max(-1.0, min(1.0, v)) * 8388607))[:3]
        frames += s * channels
    with wave.open(path, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(3)
        w.setframerate(FS)
        w.writeframes(bytes(frames))


def write_pair(path, first, second):
    """A stereo file of two different channels, for the weights, and its samples alone in a .pcm file."""
    frames = b"".join(struct.pack("<i", int(v * 8388607))[:3] for pair in zip(first, second) for v in pair)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(3)
        w.setframerate(FS)
        w.writeframes(frames)
    with open(os.path.splitext(path)[0] + ".pcm", "wb") as f:
        f.write(frames)


def main(out_dir):
    signals = {
        # Tech 3341 cases 1-5: expected integrated loudness in the test script
        "r128_case1.wav": tone(-23, 20),
        "r128_case2.wav": tone(-33, 20),
        "r128_case3.wav": tone(-36, 10) + tone(-23, 60) + tone(-36, 10),
        "r128_case4.wav": tone(-72, 10) + tone(-36, 10) + tone(-23, 20) + tone(-36, 10) + tone(-72, 10),
        "r128_case5.wav": tone(-26, 20) + tone(-20, 20.1) + tone(-26, 20),
        # Tech 3342 cases 1-3: expected loudness range in the test script
        "r128_lra1.wav": tone(-20, 20) + tone(-30, 20),
        "r128_lra2.wav": tone(-20, 20) + tone(-15, 20),
        "r128_lra3.wav": tone(-40, 20) + tone(-20, 20),
    }
    for name, mono in signals.items():
        write(os.path.join(out_dir, name), mono)
    write_pair(os.path.join(out_dir, "r128_lfe.wav"), tone(-23, 5), tone(-10, 5))
    # true peak: fs/4 sine at 45 degrees, peak -6.02 dBFS, sample peak -9.03 dBFS. The sine fades in
    # and out over 0.5 s: an abrupt start rings through the interpolator and overshoots the true peak.
    tp = tone(-6.0206, 4, 12000.0, math.pi / 4)
    ramp = int(0.5 * FS)
    for i in range(ramp):
        g = 0.5 - 0.5 * math.cos(math.pi * i / ramp)
        tp[i] *= g
        tp[len(tp) - 1 - i] *= g
    write(os.path.join(out_dir, "r128_tp.wav"), tp, 1)


if __name__ == "__main__":
    main(sys.argv[1])
