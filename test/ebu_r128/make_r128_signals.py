#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Write the 48 kHz, 24 bit test signals described in EBU Tech 3341:2023 Table 1 and Tech 3342:2023 Table 1 (minimum
requirements test cases) to the directory given as the first argument. Not here: the cases with authentic programmes
(Tech 3341 cases 7 and 8, Tech 3342 cases 5 and 6; see test_official_sets.py) and those for live meters only (11, 14)."""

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


def write_tones(path, segments):
    """1 kHz tones of the given peak levels (dBFS, one per channel; None: silence) and whole milliseconds."""
    frames = bytearray()
    for levels, milliseconds in segments:
        amps = [0.0 if db is None else 10 ** (db / 20.0) for db in levels]
        frames += b"".join(struct.pack("<i", round(amp * math.sin(2 * math.pi * n / 48) * 8388607))[:3]
                           for n in range(48) for amp in amps) * milliseconds
    with wave.open(path, "wb") as w:
        w.setnchannels(len(segments[0][0]))
        w.setsampwidth(3)
        w.setframerate(FS)
        w.writeframes(bytes(frames))


def tapered(samples, rate=FS):
    """With the 10 ms fade-in and fade-out of Tech 3341."""
    ramp = rate // 100
    for i in range(ramp):
        g = 0.5 - 0.5 * math.cos(math.pi * i / ramp)
        samples[i] *= g
        samples[-1 - i] *= g
    return samples


def sine(divisor, amplitude, degrees):
    """Tech 3341 cases 15 to 19: a sine of fs/divisor."""
    return tapered([amplitude * math.sin(2 * math.pi * i / divisor + math.radians(degrees)) for i in range(FS // 5)])


def single_period(offset):
    """Tech 3341 cases 20 to 23: fs/6 at 0.5 with one period of fs/4 at 1.0, made at 4 fs, low-passed and downsampled."""
    around = [0.5 * math.sin(2 * math.pi * i / 24) for i in range(24 * 200)]
    fast = tapered(around + [math.sin(2 * math.pi * i / 16) for i in range(16)] + around, 4 * FS)
    half = 128
    taps = []  # Hann-windowed sinc, cut-off 22 kHz
    for k in range(-half, half + 1):
        x = 2 * 22000 / (4 * FS)
        taps.append((x if k == 0 else math.sin(math.pi * x * k) / (math.pi * k)) * (0.5 + 0.5 * math.cos(math.pi * k / (half + 1))))
    gain = sum(taps)
    padded = [0.0] * half + fast + [0.0] * (half + 4)
    return [sum(t * v for t, v in zip(taps, padded[i : i + len(taps)])) / gain for i in range(offset, len(fast), 4)]


def table_signals(out_dir):
    def path(name):
        return os.path.join(out_dir, name + ".wav")

    def stereo(*segments):
        return [((db, db), milliseconds) for db, milliseconds in segments]

    write_tones(path("r128_case6"), [((-28, -28, -24, -30, -30), 20000)])
    write_tones(path("r128_case9"), stereo((-20, 1340), (-30, 1660)) * 5)
    write_tones(path("r128_case12"), stereo((-20, 180), (-30, 220)) * 25)
    for i in range(20):
        write_tones(path("r128_case10_%d" % i), stereo((None, i * 150), (-23, 3000), (None, 1000)))
        write_tones(path("r128_case13_%d" % i), stereo((None, i * 20), (-23, 400), (None, 1000)))
    write_tones(path("r128_lra4"), stereo(*((db, 20000) for db in (-50, -35, -20, -35, -50))))
    for case, arguments in ((15, (4, 0.5, 0)), (16, (4, 0.5, 45)), (17, (6, 0.5, 60)), (18, (8, 0.5, 67.5)), (19, (4, 1.41, 45))):
        write(path("r128_case%d" % case), sine(*arguments))
    for offset in range(4):
        write(path("r128_case%d" % (20 + offset)), single_period(offset))


def main(out_dir):
    table_signals(out_dir)
    signals = {
        # Tech 3341 cases 1-5: expected integrated loudness in the test script
        "r128_case1.wav": tone(-23, 20),
        "r128_case2.wav": tone(-33, 20),
        "r128_case3.wav": tone(-36, 10) + tone(-23, 60) + tone(-36, 10),
        "r128_case4.wav": tone(-72, 10) + tone(-36, 10) + tone(-23, 60) + tone(-36, 10) + tone(-72, 10),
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
