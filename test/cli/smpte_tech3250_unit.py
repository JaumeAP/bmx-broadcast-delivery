#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Unit test of tools/smpte_check/mxf_tech3250.py: valid channel status and sub-frames give no finding, and each broken one
gives its own.

The values are those of the tables of EBU Tech 3250 (third edition) clause 4, the CRCC those of the two examples of its
Appendix 1, and the 8-channel AES3 element is built from SMPTE ST 331 Figure 2. Usage: smpte_tech3250_unit.py CHECKER_DIR
"""

import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_tech3250 as t  # noqa: E402
from mxf_klv import Report  # noqa: E402
from mxf_packages import Element, Package  # noqa: E402

failures = []
count = 0
AES3_KEY = bytes.fromhex("060e2b34010201010d01030106011000")
WAVE_KEY = bytes.fromhex("060e2b34010201010d01030116010301")
ALL = range(8)


def expect(name, got, *wanted):
    """got: [(level, clause, text)]. wanted: one 'LEVEL clause: part of the text' for each finding that is not INFO."""
    global count
    count += 1
    found = ["%s %s: %s" % f for f in got if f[0] != "INFO"]
    if len(found) != len(wanted) or any(not any(f.startswith(w.split(": ")[0] + ":") and w.split(": ", 1)[1] in f for f in found) for w in wanted):
        failures.append("%s: %s, wanted %s" % (name, found, list(wanted)))


def bits(*rows):
    """Bytes from (byte, first bit, 'states as the table shows them, lowest bit first')."""
    out = bytearray(24)
    out[0] = 1
    for byte, first, states in rows:
        for i, b in enumerate(states):
            out[byte] = out[byte] & ~(1 << first + i) | int(b) << first + i
    return out


def status(*rows, crc=True):
    out = bits(*rows)
    if crc:
        out[23] = t.crcc(out)
    return bytes(out)


# --- Appendix 1: the examples
for name, given, wanted in (("example 1", ((0, 0, "10111100"), (1, 0, "01"), (4, 0, "01")), "11011001"),
                            ("example 2", (), "01001100")):
    count += 1
    value = sum(int(b) << i for i, b in enumerate(wanted))
    if t.crcc(bits(*given)) != value:
        failures.append("%s: CRCC %02x, wanted %02x" % (name, t.crcc(bits(*given)), value))


# --- Clause 4: the channel status
def descriptor(statuses, modes=None, rate=48000, bits_per_sample=24, channels=None, den=1):
    number = channels or len(statuses)
    items = {0x3D03: struct.pack(">ii", rate, den), 0x3D07: struct.pack(">I", number), 0x3D01: struct.pack(">I", bits_per_sample),
             0x3D0A: struct.pack(">H", number * ((bits_per_sample + 7) // 8)),
             0x3D11: struct.pack(">II", len(statuses), 24) + b"".join(statuses)}
    if modes is not None:
        items[0x3D10] = struct.pack(">II", len(modes), 1) + bytes(modes)
    return items


def run(items, samples=None):
    rep = Report()
    containers, descriptors, data = {}, {}, b""
    if samples is not None:
        data = samples
        half = len(data) // 2
        containers = {1: [Package(0, [Element(WAVE_KEY, 0, 0, 0, at, half, [])], 0) for at in (0, half)]}
        descriptors = {(1, int.from_bytes(WAVE_KEY[12:], "big")): (0x47, items, None)}
    t.check_tech3250(rep, [(0x47, items)], containers, {}, descriptors, data)
    return rep


def one(*rows, crc=True, mode=3, **options):
    return run(descriptor([status(*rows, crc=crc)], [mode], **options)).items


expect("minimum", one(crc=False, mode=1))
expect("nothing", run(descriptor([bytes(24)], [0])).items)
expect("other set", run({0x3D11: b"\0"}).items)
expect("standard", one((0, 2, "100"), (0, 6, "01"), (1, 0, "0100"), (2, 0, "001"), (2, 3, "101"), (2, 6, "10"), mode=2))
expect("consumer use", one((0, 0, "0")), "ERROR 3250:5.2.1: professional use")
expect("nothing, mode FIXED", run(descriptor([bytes(24)], [3])).items, "ERROR 3250:5.2.1: professional use")
NAMES = {(0, 2): "emphasis", (1, 0): "channel mode", (1, 4): "user bits", (2, 0): "auxiliary bits", (2, 3): "word length", (2, 6): "alignment level",
         (4, 0): "reference signal", (4, 3): "sampling frequency"}
VALID = {(0, 2): "000 100 110 111", (1, 0): "0000 0001 0010 0011 0100 0101 0110 0111 1000 1001 1111", (1, 4): "0000 0001 0010 0011 0100 0101",
         (2, 0): "000 001 010 011", (2, 3): "000 001 010 011 100 101", (2, 6): "00 01 10", (4, 0): "00 01 10",
         (4, 3): "0000 1000 0100 1100 1001 0101 1101 1111"}
for (byte, first), states in VALID.items():
    size = len(states.split()[0])
    for n in range(1 << size):
        text = format(n, "0%db" % size)
        got = [f for f in one((byte, first, text)) if "sampling frequency is" not in f[2]]
        expect("byte %d, %s" % (byte, text), got, *([] if text in states.split() else ["ERROR 3250:4: " + NAMES[byte, first]]))
expect("byte 4 bit 2", one((4, 2, "1")), "ERROR 3250:4: byte 4 bit 2")
expect("byte 5", one((5, 7, "1")), "ERROR 3250:4: byte 5")
expect("byte 22 bit 3", one((22, 3, "1")), "ERROR 3250:4: reliability flags")
expect("byte 22 bit 4", one((22, 4, "1111")))
expect("channel number", one((3, 0, "1111111")))
expect("multichannel mode", one((3, 4, "1101")))
expect("multichannel mode, reserved", one((3, 4, "1011")), "ERROR 3250:4: multichannel mode")
expect("origin", one((6, 0, "10000010"), (9, 0, "01111110")))
expect("origin, control character", one((9, 0, "1")), "ERROR 3250:4: channel origin")
expect("destination, eight bits", one((10, 0, "10000011")), "ERROR 3250:4: channel destination")
expect("sample addresses", one((14, 0, "11111111"), (21, 0, "11111111")))
expect("no CRCC", one((0, 2, "100"), crc=False))
expect("no CRCC, mode STANDARD", one((0, 2, "100"), crc=False, mode=2), "ERROR 3250:5.2.2: no CRCC")
expect("CRCC", one((23, 0, "1"), crc=False), "ERROR 3250:4: does not agree")
expect("sampling frequency", one((0, 6, "01"), (1, 0, "0111"), (4, 3, "0100"), rate=48000))
expect("sampling frequency, bytes 0 and 4", one((0, 6, "01"), (4, 3, "0100"), rate=96000), "ERROR 3250:4: 48000 and 96000 Hz")
expect("sampling frequency, double rate", one((0, 6, "01"), (1, 0, "1000"), (4, 3, "0101")), "ERROR 3250:4: 48000 and 88200 Hz", "ERROR 3250:4: is 88200.00 Hz")
expect("sampling frequency 96 kHz", one((4, 3, "0100"), rate=96000))
expect("sampling frequency 96 kHz of 48 kHz", one((4, 3, "0100")), "ERROR 3250:4: is 96000.00 Hz, the sound has 48000.00 Hz")
expect("scaling flag", one((0, 6, "01"), (4, 7, "1"), rate=48000000, den=1001))
expect("scaling flag of 48 kHz", one((0, 6, "01"), (4, 7, "1")), "ERROR 3250:4: is 47952.05 Hz")
expect("sampling frequencies of a pair", run(descriptor([status((0, 6, "01")), status((0, 6, "11"))], [3, 3])).items, "ERROR 3250:2.1.1: channels 1 and 2")
for given, last in ((bits((0, 1, "1"), (0, 7, "1"), (2, 2, "1")), 0x39), (bits((0, 2, "1"), (0, 7, "1"), (2, 2, "1")), 0x60)):
    given[23] = last
    rep = run(descriptor([bytes(given)], [2]))
    expect("CRCC of ARD_ZDF_HDF01a, %02x" % last, rep.items, "WARN 3250:4: is the %02xh of ARD_ZDF_HDF01a" % last)
    if list(rep.departures) != ["EBU Tech 3250"]:
        failures.append("CRCC of ARD_ZDF_HDF01a: %s" % rep.departures)


# --- 2.2: the samples of a descriptor
def pcm(*channels, width=3):
    """channels: a list of samples of 24 bits for each channel."""
    return b"".join(v.to_bytes(3, "little")[3 - width :] for frame in zip(*channels) for v in frame)


LONG, MAX24, BITS20 = (2, 0, "001"), (2, 0, "001"), (2, 3, "100")
SAMPLES = [0, 0x7FFFF0, 0x800000, 0x000010]
expect("20 of 24 bits", run(descriptor([status(MAX24, BITS20)], [3]), pcm(SAMPLES)).items)
expect("20 of 24 bits, bit 3 used", run(descriptor([status(MAX24, BITS20)], [3]), pcm(SAMPLES[:3] + [8])).items, "ERROR 3250:2.2.1: channel 1 has samples")
expect("24 of 24 bits", run(descriptor([status(MAX24, (2, 3, "101"))], [3]), pcm([1, 2, 3, 4])).items)
expect("16 of 20 bits, auxiliary bits used", run(descriptor([status(BITS20)], [3]), pcm([0x7FFF0F, 15, 0x100, 0])).items)
expect("16 of 20 bits, bit 4 used", run(descriptor([status(BITS20)], [3]), pcm([0, 0, 0x10, 0])).items, "ERROR 3250:2.2.1: channel 1 has samples")
expect("19 of 20 bits, second channel", run(descriptor([status(), status((2, 3, "001"))], [3, 3]), pcm([0x10] * 4, [0, 0, 0, 0x10])).items, "ERROR 3250:2.2.1: channel 2")
expect("16 bits stored", run(descriptor([status(BITS20)], [3], bits_per_sample=16), pcm([0x010000, 0x7FFF00], width=2)).items)
expect("data, word length", run(descriptor([status((0, 1, "1"), BITS20)], [3]), pcm([0x10] * 4)).items)
MONO = (1, 0, "0010")
expect("monophonic, equal", run(descriptor([status(MONO), status(MONO)], [3, 3]), pcm(SAMPLES, SAMPLES)).items)
expect("monophonic, zero", run(descriptor([status(MONO), status(MONO)], [3, 3]), pcm(SAMPLES, [0] * 4)).items)
expect("monophonic, other", run(descriptor([status(MONO), status(MONO)], [3, 3]), pcm(SAMPLES, [1, 0, 0, 0])).items, "ERROR 3250:2.2.2: channel 2 is not equal")
expect("two channels", run(descriptor([status((1, 0, "0001"))] * 2, [3, 3]), pcm(SAMPLES, [1, 0, 0, 0])).items)


# --- The 8-channel AES3 element
def element(first, number, channel_status, sample=lambda c, i: 0, flags=0x80, valid=0xFF, break_parity=None, block=192, static=False):
    out = bytearray([flags]) + struct.pack("<H", number) + bytes([valid])
    for i in range(first, first + number):
        for c in ALL:
            place = i % block
            data = channel_status[c]
            bit = data[place // 8 % 24] >> place % 8 & 1
            word = sample(c, i) << 4 | c | (0x08 if place == 0 or static else 0) | bit << 30
            ones = bin(word >> 4).count("1") & 1
            if break_parity == (c, i):
                ones ^= 1
            out += struct.pack("<I", word | ones << 31)
    return bytes(out)


def stream(*elements, rate=48000):
    data = b"".join(elements)
    packages, at = [], 0
    for e in elements:
        packages.append(Package(0, [Element(AES3_KEY, 0, 0, 0, at, len(e), [])], 0))
        at += len(e)
    rep = Report()
    t.check_tech3250(rep, [(0x42, {0x3D03: struct.pack(">ii", rate, 1)})], {1: packages}, {}, {}, data)
    return rep


GOOD = [status((0, 6, "01"), (2, 0, "001"), (2, 3, "100"), (3, 0, format(c, "03b")[::-1])) for c in ALL]


def pair(channel_status=None, **options):
    """Two elements of 400 frames, with whole blocks across them."""
    return stream(*(element(at, 400, channel_status or GOOD, **options) for at in (0, 400)))


rep = pair(sample=lambda c, i: (i * 37 + c) % 4096 << 4)
expect("AES3 element", rep.items)
if not any(i[0] == "INFO" and "8 channel status blocks read" in i[2] for i in rep.items):
    failures.append("AES3 element: %s" % rep.items)
expect("parity", pair(break_parity=(2, 5)).items, "ERROR 3250:2.1.7: element 0: channel 3")
expect("parity of an invalid channel", pair(break_parity=(2, 5), valid=0xFB).items)
expect("block length", pair(block=200).items, *["ERROR 3250:2.1.11: channel %d has a block" % (c + 1) for c in ALL])
expect("word length", pair(sample=lambda c, i: int(c == 4 and i == 9)).items, "ERROR 3250:2.2.1: channel 5")
expect("status, CRCC", pair(GOOD[:7] + [status(crc=True)[:23] + b"\1"]).items, "ERROR 3250:4: channel 8: the CRCC")
expect("status, consumer use", pair([bytes(24)] + GOOD[1:]).items, "ERROR 3250:5.2.1: channel 1")
expect("status, sampling frequency", pair([status((4, 3, "0100"))] + GOOD[1:]).items, "ERROR 3250:4: channel 1: the sampling frequency is 96000.00 Hz")
for name, options, wanted in (("no status bits", {"flags": 0}, "say that they have none"), ("earlier F bit", {"static": True}, "does not mark the blocks")):
    rep = pair(**options)
    expect(name, rep.items)
    if wanted not in rep.unread.get("EBU Tech 3250", ""):
        failures.append("%s: %s" % (name, rep.unread))
expect("element cut", stream(element(0, 10, GOOD)[:-3]).items)

for line in failures:
    print("FAIL " + line)
print("%d checks, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
