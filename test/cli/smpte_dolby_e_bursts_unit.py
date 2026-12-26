#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.


"""Unit test of tools/smpte_check/mxf_dolby_e_bursts.py: Dolby E bursts in their place give no finding, and each fault gives its own.

The rates, positions and guard bands are those of Tables 2, 4 and 5 of SMPTE RDD 33:2015 and Table 1 of SMPTE RDD 19:2011.
Usage: smpte_dolby_e_bursts_unit.py CHECKER_DIR
"""

import struct
import sys
from fractions import Fraction

sys.path.insert(0, sys.argv[1])
from mxf_bursts import Burst, Channel, Stream  # noqa: E402
from mxf_dolby_e_bursts import check_dolby_e_bursts  # noqa: E402
from mxf_klv import KIND_TIMECODE, Report  # noqa: E402

failures = []
count = 0
R2398, R2997, R5994 = Fraction(24000, 1001), Fraction(30000, 1001), Fraction(60000, 1001)
# picture rate, Dolby E frame in AES3 frames, positions in microseconds: earliest, latest, ideal
TABLE = ((R2398, 2002, 390, 3610, 970), (Fraction(24), 2000, 390, 3610, 970), (Fraction(25), 1920, 450, 1860, 730),
         (R2997, Fraction(16016, 10), 510, 1400, 690), (Fraction(30), 1600, 510, 1530, 690))
FAST = ((Fraction(50), 1920, 450, 1860, 730), (R5994, Fraction(16016, 10), 510, 1400, 690), (Fraction(60), 1600, 510, 1470, 690))


def expect(name, rep, *wanted):
    """wanted: one 'LEVEL clause: part of the text' for each finding that is not INFO."""
    global count
    count += 1
    found = ["%s %s: %s" % i for i in rep.items if i[0] != "INFO"]
    if len(found) != len(wanted) or any(not any(f.startswith(w.split(": ")[0] + ":") and w.split(": ", 1)[1] in f for f in found) for w in wanted):
        failures.append("%s: %s, wanted %s" % (name, found, list(wanted)))


def expect_text(name, texts, *wanted):
    global count
    count += 1
    if any(w not in " | ".join(texts) for w in wanted):
        failures.append("%s: %s, wanted %s" % (name, texts, wanted))


def infos(rep):
    return [i[2] for i in rep.items if i[0] == "INFO"]


def burst(at, words=2000, kind=28, dependent=0, stream=0):
    return Burst(int(at), 20, kind, dependent, stream, 0, 20 * words, 4 + words, [])


def series(period, place, number=20, **options):
    """Bursts at a place in microseconds after the start of each Dolby E frame."""
    return [burst(n * period + place * Fraction(48, 1000), **options) for n in range(number)]


def run(rate, bursts, timecode=None, sound_rate=48000, step=2):
    """timecode: (rounded base, start)."""
    sets = [(0x18, {})]
    if rate is not None:
        sets.append((0x51, {0x3001: struct.pack(">ii", rate.numerator, rate.denominator)}))
    if timecode:
        sets.append((KIND_TIMECODE, {0x1502: struct.pack(">H", timecode[0]), 0x1501: struct.pack(">q", timecode[1])}))
    stream = Stream(3, step, None)
    stream.bursts = bursts
    rep = Report()
    check_dolby_e_bursts(rep, sets, [([Channel("sound", 3, None, [], True, None, sound_rate)], stream)])
    return rep


# --- RDD 33 4.9 and 4.11: rates and positions
for rate, period, earliest, latest, ideal in TABLE + FAST:
    name = "%.2f" % rate
    double = rate > 30
    rep = run(rate, series(period, ideal))
    expect(name + ", ideal", rep)
    expect_text(name + ", ideal", infos(rep), "20 Dolby E bursts at %g frames per second" % round(float(rate / 2 if double else rate), 3), *["one Dolby E frame for each two"] * double)
    if len(infos(rep)) != 1 + double:
        failures.append("%s, ideal: %s" % (name, infos(rep)))
    rep = run(rate, series(period, latest))
    expect(name + ", latest", rep)
    expect_text(name + ", latest", infos(rep), "20 bursts in a safe position")
    expect(name + ", earliest", run(rate, series(period, earliest)))
    for place in (earliest - 60, 0):
        early = place < 390 if period == 1920 else place < 450
        expect("%s, %d microseconds" % (name, place), run(rate, series(period, place)),
               "ERROR rdd33:4.11: 20 Dolby E bursts are not aligned", *["ERROR rdd19:7.3: 20 Dolby E bursts are not aligned"] * (double and early))
    late = {Fraction(25): 2000, Fraction(50): 2000}.get(rate, 3700 if rate < 25 else 1600)
    expect(name + ", late", run(rate, series(period, late)), "ERROR rdd33:4.11: 20 Dolby E bursts are not aligned", *["ERROR rdd19:7.3: Table 1 takes"] * double)
    expect(name + ", other rhythm", run(rate, series(period + 3, ideal)), "ERROR rdd33:4.9: Dolby E bursts at every")
expect("60, latest of RDD 33 and not of RDD 19", run(Fraction(60), series(1600, 1525)), "ERROR rdd19:7.3: Table 1 takes 450 to 1470")
expect("one burst of twenty", run(Fraction(25), series(1920, 730, 19) + [burst(19 * 1920 + 300)]), "ERROR rdd33:4.11: 1 Dolby E bursts are not aligned with the picture, the first one is burst 19, 6250")
for rate in (Fraction(48), Fraction(100), Fraction(15), Fraction(48000, 1001)):
    expect("%g pictures per second" % rate, run(rate, series(2000, 970)), "ERROR rdd33:4.9: a rate that Table 2 does not have")
expect("one burst", run(Fraction(25), series(1920, 730, 1)))
expect("two bursts in a frame", run(Fraction(25), series(1920, 730, words=100) + [burst(19 * 1920 + 60, words=20)]), "ERROR rdd33:4.9: burst 20: a second burst")
expect("end after the picture", run(Fraction(25), series(1920, 1860, words=3648 + 20)), "ERROR rdd33:4.12: a Dolby E frame of 1834", "ERROR rdd33:4.11: ends after the end")

# --- no picture, no 48 kHz
for rate, period, *_ in TABLE:
    rep = run(None, series(period, 0))
    expect("no picture, %.2f" % rate, rep)
    expect_text("no picture, %.2f" % rate, [rep.unread.get("RDD 33", "")], "no picture")
expect("no picture, no rate", run(None, series(1700, 0)), "ERROR rdd33:4.9: every 1700 AES3 frames, a repetition rate that Table 2")
expect("no picture, one burst", run(None, series(1920, 0, 1)))
for sound_rate in (44100, None):
    rep = run(Fraction(25), series(1764, 0), sound_rate=sound_rate)
    expect("%s Hz" % sound_rate, rep)
    expect_text("%s Hz" % sound_rate, [rep.unread.get("RDD 33", "")], "48 kHz")

# --- 4.4 to 4.6: the preamble; 4.12: the guard band
expect("data_type_dependent", run(Fraction(25), series(1920, 730, dependent=1)), "ERROR rdd33:4.4: data_type_dependent is 1")
expect("data_stream_number", run(Fraction(25), series(1920, 730, stream=2)), "ERROR rdd33:4.5: data_stream_number is 2")
expect("no payload", run(Fraction(25), series(1920, 730, words=0)), "ERROR rdd33:4.6: no payload")
for (rate, period, _, _, ideal), guard in zip(TABLE, (100, 100, 96, 80, 80)):
    most = int(period - guard)
    expect("guard band, %.2f" % rate, run(rate, series(period, ideal, words=2 * most)))
    expect("guard band, %.2f, one word more" % rate, run(rate, series(period, ideal, words=2 * most + 1)), "ERROR rdd33:4.12: the guard band of Table 5 has %d" % guard)
    expect("guard band, %.2f, subframe mode" % rate, run(rate, series(period, ideal, words=most), step=1))
expect("no Dolby E", run(Fraction(25), series(1920, 0, kind=1, stream=3)))

# --- 4.13: gaps
whole = series(1920, 730)
gap = whole[:5] + whole[8:]
expect("gap", run(Fraction(25), gap), "WARN rdd33:4.13: 3 gaps of one Dolby E frame")
pauses = [burst(whole[5].at + 3 * n, words=2, kind=3) for n in range(1900)]
expect("gap with pause bursts", run(Fraction(25), whole[:5] + pauses + whole[8:]), "WARN rdd33:4.13: 3 gaps")
expect("gap with late pause bursts", run(Fraction(25), whole[:5] + pauses[2:] + whole[8:]), "WARN rdd33:4.13: 3 gaps", "ERROR rdd33:4.13: burst 4: the first pause burst of the gap after it is at 1926")
expect("pause bursts after the last one", run(Fraction(25), whole[:5] + pauses[1:9]), "ERROR rdd33:4.13: burst 4: the first pause burst of the gap after it is at 1923")
expect("pause burst in a guard band", run(Fraction(25), whole[:5] + [burst(whole[4].at + 1890, words=2, kind=3)] + whole[5:]))
expect("pause burst before the first one", run(Fraction(25), [burst(2, words=2, kind=3)] + whole))

# --- RDD 19: the first picture of each pair
for name, timecode, wanted in (("even", (50, 180000), 730), ("odd", (50, 180001), 730 + 20000), ("25 per second", (25, 90001), 730)):
    expect("timecode " + name, run(Fraction(50), series(1920, wanted), timecode))
    expect("timecode %s, second picture" % name, run(Fraction(50), series(1920, (wanted + 20000) % 40000), timecode), "ERROR rdd19:6: starts in the second picture")

for line in failures:
    print("FAIL " + line)
print("%d checks, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
