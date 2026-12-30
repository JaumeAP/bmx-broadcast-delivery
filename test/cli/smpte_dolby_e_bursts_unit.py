#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.


"""Unit test of tools/smpte_check/mxf_dolby_e_bursts.py and mxf_ed2.py: Dolby E bursts in their place give no finding, and each fault gives its own.

The rates, positions and guard bands are those of Tables 2, 4 and 5 of SMPTE RDD 33:2015 and Table 1 of SMPTE RDD 19:2011.
Usage: smpte_dolby_e_bursts_unit.py CHECKER_DIR
"""

import struct
import sys
from fractions import Fraction

sys.path.insert(0, sys.argv[1])
from mxf_bursts import Burst, Channel, Stream  # noqa: E402
from mxf_dolby_e_bursts import check_dolby_e_bursts  # noqa: E402
from mxf_ed2 import _remainder, block_words  # noqa: E402
from mxf_klv import KIND_TIMECODE, Report  # noqa: E402
from mxf_sdticp import Faults  # noqa: E402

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


def burst(at, words=2000, kind=28, dependent=0, stream=0, block=0):
    return Burst(int(at), 20, kind, dependent, stream, 0, 20 * words, 4 + words, [], block)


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
# An ED2 metadata block after the frame, in the same burst, is in the guard band and not a part of the frame
for (rate, period, _, _, ideal), guard in zip(TABLE, (100, 100, 96, 80, 80)):
    most = int(period - guard)
    name = "ED2, %.2f" % rate
    rep = run(rate, series(period, ideal, words=2 * most + 40, block=40))
    expect(name, rep)
    expect_text(name, infos(rep), "20 bursts with an ED2 metadata block of up to 40 words after the Dolby E frame")
    expect(name + ", frame one word more", run(rate, series(period, ideal, words=2 * most + 41, block=40)), "ERROR rdd33:4.12: a Dolby E frame of %d AES3 frames" % (most + 1))
    expect(name + ", subframe mode", run(rate, series(period, ideal, words=most + 40, block=40), step=1))
# 1920 - 35 AES3 frames for the preamble, the frame and the block: 3648 + 118 words end with the picture
expect("ED2 block up to the end of the picture", run(Fraction(25), [burst(n * 1920 + 35, words=3648 + 118, block=118) for n in range(20)]))
expect("ED2 block after the end of the picture", run(Fraction(25), [burst(n * 1920 + 35, words=3648 + 119, block=119) for n in range(20)]), "ERROR rdd33:4.11: ends after the end")
expect("no Dolby E", run(Fraction(25), series(1920, 0, kind=1, stream=3)))


# --- The ED2 block in the samples
def equal(name, got, wanted):
    global count
    count += 1
    if got != wanted:
        failures.append("%s: %s, wanted %s" % (name, got, wanted))


def crc(digits):
    """The remainder of the division by x16 + x15 + x2 + 1, in hexadecimal."""
    value = int(digits, 16) << 16
    while value.bit_length() > 16:
        value ^= 0x18005 << value.bit_length() - 17
    return "%04x" % value


def samples(digits, width, bits):
    """The subframes of the words that hold the hexadecimal digits."""
    size = bits // 4
    digits += "0" * (-len(digits) % size)
    return b"".join((int(digits[n : n + size], 16) << 8 * width - bits).to_bytes(width, "little") for n in range(0, len(digits), size))


def block(element, kind="bb", escape="0000"):
    """The digits of a block: marker, escape flag and code, and the body with its CRC, escaped."""
    body = kind + "%04x" % (len(element) // 2) + element
    body += crc(body)
    return "5838" + escape + (body.replace("078", escape[1:]) if escape[0] == "1" else body)


equal("CRC of the nine digits, the published check value", _remainder(b"123456789"), 0xFEE8)
PLAIN, SYNCS = "0b5a01c3" * 9, "0b5a0781" * 9  # the second one has the start of the sync word
AUDIO = "9c3e7" * 24  # 120 digits, whole words of 16, 20 and 24 bits
for bits, width in ((16, 2), (16, 3), (20, 3), (24, 3)):
    for name, digits in (("plain", block(PLAIN)), ("escaped", block(SYNCS, escape="1ffe")), ("empty", block(""))):
        name = "ED2 block, %s, %d bits in %d bytes" % (name, bits, width)
        whole = samples(digits, width, bits)
        size = len(whole) // width
        audio = samples(AUDIO, width, bits)
        equal(name, block_words(audio + whole, width, bits), size)
        equal(name + ", nothing before", block_words(whole, width, bits), size)
        equal(name + ", zeros after", block_words(audio + whole + bytes(3 * width), width, bits), size + 3)
        equal(name + ", data after", block_words(audio + whole + bytes(width) + b"\xf0" * width, width, bits), 0)
        equal(name + ", cut", [block_words(audio + whole[:n], width, bits) for n in range(0, len(whole) - 2 * width, width)], [0] * (size - 2))
        equal(name + ", after another marker", block_words(samples("5838", width, 16) + audio + whole, width, bits), size)
    equal("ED2 block not at a whole word, %d bits in %d bytes" % (bits, width), block_words(b"\0" + samples(block(PLAIN), width, bits) + bytes(width - 1), width, bits), 0)
    equal("another element, %d bits in %d bytes" % (bits, width), block_words(samples(block(PLAIN, kind="bc"), width, bits), width, bits), 0)
    equal("no block, %d bits in %d bytes" % (bits, width), block_words(samples(AUDIO, width, bits), width, bits), 0)
right = block(PLAIN)
wrong = [n for n in range(4 * 8, 4 * len(right)) if block_words(samples("%0*x" % (len(right), int(right, 16) ^ 1 << 4 * len(right) - 1 - n), 3, 20), 3, 20)]
equal("ED2 block with one bit changed", wrong, [])


def read(tail, kind=28):
    """Five bursts at 25 per second from their samples: a frame of 3648 words, the most that the guard band allows, and the tail."""
    payload = samples("9c3e7" * 3648 + tail, 3, 20)
    head = [0x6F872, 0x54E1F, (kind | 1 << 5) << 4, 20 * (len(payload) // 3)]
    one = bytes(3 * 2 * 35) + b"".join((w << 4).to_bytes(3, "little") for w in head) + payload
    faults = Faults("sound, burst")
    stream = Stream(3, 2, faults)
    stream.feed((one + bytes(3 * 2 * 1920 - len(one))) * 5, last=True)
    rep = Report()
    faults.finish(rep)
    check_dolby_e_bursts(rep, [(0x51, {0x3001: struct.pack(">ii", 25, 1)})], [([Channel("sound", 3, None, [], True, None, 48000)], stream)])
    return rep, [b.block for b in stream.bursts]


size = -(-len(right) // 5)
for name, tail, kind, blocks, wanted in (
        ("no tail", "", 28, 0, ()), ("ED2 block", right, 28, size, ()),
        ("ED2 block with a wrong CRC", right[:-1] + "%x" % (int(right[-1], 16) ^ 1), 28, 0, ("ERROR rdd33:4.12: a Dolby E frame of %d" % (1824 + -(-size // 2)),)),
        ("block in another data type", right, 1, 0, ())):
    rep, found = read(tail, kind)
    expect("samples, " + name, rep, *wanted)
    equal("samples, %s, words" % name, found, [blocks] * 5)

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
