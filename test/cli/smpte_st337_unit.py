#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Unit test of tools/smpte_check/mxf_bursts.py: valid data bursts give no finding, and each broken one gives its own.

The bursts are built from the tables of SMPTE ST 337:2015 (Tables 2 to 8) and the data types from Table 1 of SMPTE ST 338:2016
and its Amendment 1:2019. Usage: smpte_st337_unit.py CHECKER_DIR
"""

import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_bursts as b  # noqa: E402
from mxf_klv import Report  # noqa: E402
from mxf_packages import Element, Package  # noqa: E402
from mxf_tech3250 import crcc  # noqa: E402

failures = []
count = 0
WAVE_KEY = bytes.fromhex("060e2b34010201010d01030116020300")
AES3_KEY = bytes.fromhex("060e2b34010201010d01030106011000")
PCM_LABEL = bytes.fromhex("060e2b34040101010402020100000000")
SYNC = {16: (0xF872, 0x4E1F), 20: (0x6F872, 0x54E1F), 24: (0x96F872, 0xA54E1F)}
# Byte 2 of the channel status: 24 bits at most, or 20, and the word length of each data mode
WORD_LENGTH = {16: 0x08, 20: 0x28, 24: 0x2C}


def expect(name, got, *wanted):
    """got: Report. wanted: one 'LEVEL clause: part of the text' for each finding that is not INFO."""
    global count
    count += 1
    found = ["%s %s: %s" % i for i in got.items if i[0] != "INFO"]
    if len(found) != len(wanted) or any(not any(f.startswith(w.split(": ")[0] + ":") and w.split(": ", 1)[1] in f for f in found) for w in wanted):
        failures.append("%s: %s, wanted %s" % (name, found, list(wanted)))


def expect_info(name, got, *texts):
    global count
    count += 1
    infos = [i[2] for i in got.items if i[0] == "INFO"]
    if len(infos) != len(texts) or any(t not in " | ".join(infos) for t in texts):
        failures.append("%s: %s, wanted %s" % (name, infos, texts))


def burst(bits, data_type=1, words=10, stream=0, dependent=0, error=0, mode=None, length=None, payload=None, reserved=0, sync=None):
    """The subframes of a burst, each one an audio sample word of 24 bits."""
    if payload is None:
        payload = [(n * 2654435761 >> 8) % (1 << bits) | 1 << bits - 1 for n in range(1, words + 1)]
    info = data_type | ((bits - 16) // 4 if mode is None else mode) << 5 | error << 7 | dependent << 8 | stream << 13
    length = len(payload) * bits if length is None else length
    return [v << 24 - bits for v in (*(sync or SYNC[bits]), info << bits - 16 | reserved, length, *payload)]


def join(*parts, total=None):
    """parts: numbers of zero subframes, and lists of subframes."""
    out = []
    for p in parts:
        out += [0] * p if isinstance(p, int) else p
    return out + [0] * ((total or len(out)) - len(out))


def pack(words, width):
    return b"".join(w.to_bytes(3, "little")[3 - width :] for w in words)


def word(*changes, bits=16, valid=True):
    """A channel status word for data. changes: (byte, value)."""
    out = bytearray(24)
    out[0], out[2] = 0x83, WORD_LENGTH[bits]
    for place, value in changes:
        out[place] = value
    if valid:
        out[23] = crcc(out)
    return bytes(out)


def label(data_type):
    return bytes.fromhex("060e2b3404010101040202020302") + bytes([data_type, 0])


def run(channels, width=3, statuses=None, coding=None, split=1, frames_cut=0, kind=0x47):
    """channels: the subframes of each one. split: number of elements."""
    size = max(len(c) for c in channels)
    channels = [c + [0] * (size - len(c)) for c in channels]
    data = b"".join(pack(frame, width) for frame in zip(*channels))
    block = width * len(channels)
    items = {0x3D01: struct.pack(">I", 8 * width), 0x3D07: struct.pack(">I", len(channels)), 0x3D0A: struct.pack(">H", block),
             0x3D03: struct.pack(">ii", 48000, 1)}
    if statuses:
        items[0x3D11] = struct.pack(">II", len(statuses), 24) + b"".join(statuses)
    if coding:
        items[0x3D06] = coding
    step = -(-size // split) * block
    elements = [Element(WAVE_KEY, 0, 0, 0, at, min(step, len(data) - at), []) for at in range(0, len(data), step)]
    rep = Report()
    b.check_bursts(rep, {1: [Package(0, elements, 0)]}, {}, {(1, int.from_bytes(WAVE_KEY[12:], "big")): (kind, items, None)}, {}, data)
    return rep


def frame(words, **options):
    """Frame mode: the subframes in the two channels in turn."""
    words = words + [0] * (len(words) % 2)
    return run([words[::2], words[1::2]], **options)


def subframe(words, other=None, **options):
    return run([words, other or [0] * len(words)], **options)


# --- Valid data: each data mode, frame and subframe mode, sample size and element division
for bits in (16, 20, 24):
    data = join(8, burst(bits), 20, burst(bits, words=11), 21, burst(bits, stream=1), 40)
    for width in (2, 3) if bits == 16 else (3,):
        for split in (1, 3, 7):
            name = "%d bits, %d bytes, %d elements" % (bits, width, split)
            rep = frame(data, width=width, split=split, statuses=[word(bits=bits)] * 2)
            expect("frame mode, " + name, rep)
            expect_info("frame mode, " + name, rep, "3 bursts in frame mode", "(AC-3) of %d bits, stream 0" % bits, "stream 1")
            rep = subframe(data, width=width, split=split, statuses=[word(bits=bits)] * 2)
            expect("subframe mode, " + name, rep)
            expect_info("subframe mode, " + name, rep, "3 bursts in subframe mode", "stream 0", "stream 1")
rep = run([[5, 9, 70000] * 40, join(9, burst(16), 40)], statuses=[bytes([0x85, 0, 0]) + bytes(21), word()])
expect("PCM beside data", rep)
expect_info("PCM beside data", rep, "channel 2: 1 bursts in subframe mode", "stream 0")
expect("two data channels", run([join(9, burst(16), 40), join(30, burst(20), 40)], statuses=[word(), word(bits=20)]))
expect("one channel", run([join(9, burst(16), 40)], width=2))
expect("three channels", run([join(9, burst(16), 40)] * 3))
expect("PCM", run([[5, 9, 70000] * 40] * 2))
expect("silence marked as data", run([[0] * 40] * 2, statuses=[word()] * 2))
expect("sample size that AES3 has not", run([[0] * 40] * 2, width=1))
expect("no preamble words after Pa and Pb", frame(join(8, burst(16)[:2])), "WARN 337:7.1: the sound ends inside a burst")
expect("sound that ends in a burst", frame(join(8, burst(16), 8, burst(16, words=400)[:200])), "WARN 337:7.1: the sound ends inside a burst")
expect("sound that starts in a burst", frame(join([1 << 23] * 6, 8, burst(16))), "WARN 337:7.1: starts with data")
long_sound = join(b.CHUNK_FRAMES * 2 - 6, burst(16), 40)
expect("burst across two parts that are read", frame(join(8, burst(16), total=4000) + long_sound[4000:], width=2))

# --- 7.1: marked data without bursts
noise = [5 << 8, 9 << 8, 70000] * 40
expect("marked, no burst", run([noise] * 2, statuses=[word()] * 2), *["WARN 337:7.1: channel %d: marked as data" % n for n in (1, 2)])
expect("ST 338 label, no burst", run([noise] * 2, coding=label(28)), *["ERROR 337:7.1: channel %d: marked as data" % n for n in (1, 2)])
expect("marked, one has bursts", run([join(9, burst(16), 98), noise], statuses=[word()] * 2), "WARN 337:7.1: channel 2: marked as data")

# --- 6.1: the subframes between the bursts
expect("data between the bursts", frame(join(8, burst(16), 9, [1 << 8], 8, burst(16), 40)), "ERROR 337:6.1: not zero, in 1 places")
expect("data after the last burst", subframe(join(8, burst(16), 9, [1], 8)), "ERROR 337:6.1: not zero, in 1 places")

# --- 6.2: the channel status
one = join(8, burst(20), 40)
for name, status, wanted in (
        ("consumer use", word((0, 0x82), bits=20), "byte 0 bit 0 is 0"), ("audio", word((0, 0x81), bits=20), "byte 0 bit 1 is 0"),
        ("emphasis", word((0, 0x87), bits=20), "byte 0 bits 2 to 4"), ("channel mode", word((1, 0x01), bits=20), "byte 1 bits 0 to 3"),
        ("alignment level", word((2, 0x68), bits=20), "byte 2 bits 6 and 7"), ("word length 24", word((2, 0x2C)), "byte 2 gives words of 24 bits, the data mode is of 20"),
        ("word length 16", word((2, 0x08)), "byte 2 gives words of 16 bits, the data mode is of 20"), ("CRCC", word(bits=20, valid=False), "byte 23 is not a valid CRCC")):
    expect("channel status, " + name, frame(one, statuses=[word(bits=20), status]), "ERROR 337:6.2: channel 2, channel status 0: " + wanted)
for name, changes in (("unlocked", ((0, 0xA3),)), ("no frame frequency", ((0, 0x03),)), ("user bits", ((1, 0x10),)), ("no word length", ((2, 0x00),)),
                      ("no word length, 24 bits at most", ((2, 0x04),)), ("20 bits in 24", ((2, 0x0C),))):
    expect("channel status, " + name, frame(one, statuses=[word(*changes, bits=20)] * 2))
expect("channel status, 24 bits not allowed", frame(join(8, burst(24), 40), statuses=[word(bits=24), word((2, 0x00))]),
       "ERROR 337:6.2: words of at most 20 bits, the data mode is of 24")
expect("channel status, other bytes", frame(one, statuses=[word(bits=20), word((7, 1), bits=20)]), "WARN 337:6.2: bytes 3 to 22 are not zero")
expect("channel status, one entry for all", frame(one, statuses=[word((1, 1), bits=20)]),
       *["ERROR 337:6.2: channel %d, channel status 0: byte 1" % n for n in (1, 2)])
ARD = bytes([0x83, 0, 4]) + bytes(20) + b"\x39"
rep = frame(one, statuses=[ARD] * 2)
expect("channel status, CRCC of ARD_ZDF_HDF01a", rep)
if list(rep.departures) != ["ST 337"]:
    failures.append("CRCC of ARD_ZDF_HDF01a: %s" % rep.departures)

# --- 7.2: the preamble
low = burst(16)
for name, words, wanted in (
        ("time slot 8", [low[0] | 0x10] + low[1:], ["ERROR 337:7.2.1: time slots 8 to 11 of the preamble"]),
        ("time slot 4", low[:3] + [low[3] | 0x01] + low[4:], ["WARN 337:7.2.1: time slots 4 to 7 of the preamble"]),
        ("time slot 4, 20 bits", [burst(20)[0] | 0x08] + burst(20)[1:], ["WARN 337:7.2.1: time slots 4 to 7 of the preamble"]),
        ("payload, time slot 4", low[:-1] + [low[-1] | 0x01], ["ERROR 337:7.2.4.3: unused time slots of the payload"]),
        ("payload, 20 bits, time slot 7", burst(20)[:-1] + [burst(20)[-1] | 0x08], ["ERROR 337:7.2.4.3: unused time slots of the payload"]),
        ("data_mode 0 in 20 bits", burst(20, mode=0), ["ERROR 337:7.2.4.3: data_mode 0 in a burst with a preamble of 20 bits"]),
        ("data_mode 3", burst(24, mode=3), ["ERROR 337:7.2.4.3: data_mode 3"]), ("reserved bits, 20 bits", burst(20, reserved=1), ["ERROR 337:7.2.4.1: reserved bits"]),
        ("reserved bits, 24 bits", burst(24, reserved=0x80), ["ERROR 337:7.2.4.1: reserved bits"]),
        ("error_flag", burst(16, error=1), ["WARN 337:7.2.4.4: error_flag"]),
        ("length_code past the next burst", burst(16, length=16 * 30), ["ERROR 337:7.2.5: length_code 480 goes past the start"])):
    data = join(8, burst(16), 8, words, 10, burst(16), 40)
    expect(name, frame(data), *wanted)
    expect(name + ", subframe mode", subframe(data), *wanted)
expect("sync code in the payload", frame(join(8, burst(16, payload=[1, 0xF872, 0x4E1F, 5, 0xF872, 0x4E1F, 0, 7]), 40)))

# --- 7.2.4.6: the stream numbers
expect("no stream 0", frame(join(8, burst(16, stream=1), 40)), "ERROR 337:7.2.4.6: no burst with data_stream_number 0")
expect("time stamp", frame(join(8, burst(16, data_type=2, stream=7, words=9), 9, burst(16), 40)))
expect("time stamp in stream 1", frame(join(8, burst(16, data_type=2, stream=1), 8, burst(16), 40)), "ERROR 337:7.2.4.6: data_type 2 with data_stream_number 1")
expect("AC-3 in stream 7", frame(join(8, burst(16, stream=7), 8, burst(16), 40)), "ERROR 337:7.2.4.6: data_type 1 with data_stream_number 7")

# --- 7.3: the bits after the payload
expect("payload of 12 bits", frame(join(8, burst(16, payload=[0x8010], length=12), 40)))
expect("bits after a payload of 12 bits", frame(join(8, burst(16, payload=[0x8011], length=12), 40)), "ERROR 337:7.3: unused bits after the end")
expect("bits after a payload of 12 bits, 24-bit mode", subframe(join(8, burst(24, payload=[0x800800], length=12), 40)), "ERROR 337:7.3: unused bits after the end")
expect("data in the unused subframe", frame(join(8, burst(16, payload=[0x8000, 1], length=16), 40)), "ERROR 337:7.3: unused bits after the end")
expect("data in the unused subframe after 12 bits", frame(join(8, burst(16, payload=[0x8000, 0x8000, 0x8000, 1], length=40), 40)), "ERROR 337:7.3: unused bits after the end")
expect("no payload", frame(join(8, burst(16, data_type=0, words=0), 40)))

# --- 7.4: a burst after four subframes of zeros in each 4096 frames
near = join(8, burst(16, words=1020))
for total, wanted in ((8, []), (9, ["ERROR 337:7.4: more than 4096 frames"])):
    # each burst starts right after the one before it, and only the first one has the zeros
    expect("%d bursts of 512 frames" % total, frame(join(4, burst(16, words=1020) * total)), *wanted)
expect("sound without zeros at the start", frame(burst(16, words=1020) * 8))
expect("zeros in time slots 8 to 27 only", subframe(join(4, burst(16, words=1020) * 3, [7] * 4, burst(16, words=1020) * 2)), "ERROR 337:6.1: not zero, in 1 places")
expect("gap without bursts", frame(join(8, burst(16), 20000, burst(16), 40)))

# --- ST 338: the data types
for kind in range(32):
    stream = 7 if kind == 2 else 0
    words = burst(16, data_type=kind, stream=stream, payload=[1, 0x8000, 5, 9] if kind == 31 else None)
    data = join(8, words, 8, burst(16), 40)
    expect("data type %d" % kind, frame(data), *(["ERROR 338:4: data_type %d is reserved" % kind] if kind in (8, 9, 12, 13, 14, 15, 18, 19, 20, 21, 22, 23, 25) else []))
for extended, wanted in ((0, "0000h is reserved"), (2, "0002h is reserved"), (0x4E1F, "4E1Fh is forbidden"), (0xF872, "F872h is forbidden"), (0xFFFF, "FFFFh is reserved")):
    expect("extended_data_type %04Xh" % extended, frame(join(8, burst(16, data_type=31, payload=[extended, 0, 5, 9]), 40)), "ERROR 338:5: extended_data_type " + wanted)
expect("extended_data_type, 24 bits", frame(join(8, burst(24, data_type=31, payload=[1, 0, 5, 9]), 40)))
expect("extended_data_type, high bits", frame(join(8, burst(24, data_type=31, payload=[0x100, 0, 5, 9][:1] + [0, 5, 9]), 40)), "ERROR 338:5: 0100h is reserved")
expect("extended_data_type, bits over 16", frame(join(8, burst(24, data_type=31, payload=[0x10001, 0, 5, 9]), 40)), "ERROR 337:7.2.1: high bits of extended_data_type")
expect("data type 31, short preamble", frame(join(8, burst(16, data_type=31, payload=[1]), 40)), "ERROR 337:7.2.1: data_type 31 without the six")
expect("label and data type", frame(join(8, burst(16, data_type=28), 40), coding=label(28), statuses=[word()] * 2))
expect("label of another data type", frame(join(8, burst(16), 40), coding=label(28)),
       *["ERROR 338:4: channel %d: the Sound Essence Coding is of data type 28, the bursts are of 1" % n for n in (1, 2)])
expect("label of PCM", frame(join(8, burst(16), 40), coding=PCM_LABEL))


# --- The 8-channel AES3 element of D-10
def d10(channels, statuses=None, valid=0xFF, split=2):
    size = max(len(c) for c in channels)
    data, packages = b"", []
    for n in range(split):
        first, last = n * size // split, (n + 1) * size // split
        value = bytes([0]) + struct.pack("<H", last - first) + bytes([valid])
        for i in range(first, last):
            value += b"".join(struct.pack("<I", (c[i] if i < len(c) else 0) << 4 | k) for k, c in enumerate(channels))
        packages.append(Package(0, [Element(AES3_KEY, 0, 0, 0, len(data), len(value), [])], 0))
        data += value
    rep = Report()
    b.check_bursts(rep, {1: packages}, {}, {}, statuses or {}, data)
    return rep


words = join(8, burst(24), 10, burst(20), 40)
EIGHT = [[0] * 60, [0] * 60, words[::2], words[1::2], [5] * 60, [5] * 60, words, [5] * 60]
rep = d10(EIGHT, {(1, 2): [word(bits=24)], (1, 3): [word(bits=24)], (1, 6): [word(bits=24)]})
expect("D-10", rep)
expect_info("D-10", rep, "channel 3 and the next one: 2 bursts in frame mode", "channel 7: 2 bursts in subframe mode", *["stream 0"] * 4)
expect("D-10, channel status", d10(EIGHT, {(1, 3): [word(bits=24), word((0, 0x87), bits=24)]}), "ERROR 337:6.2: channel 4, channel status 1: byte 0 bits 2 to 4")
expect("D-10, channels that are not valid", d10([[5] * 60] * 2 + [words[::2], words[1::2]] + [[5] * 60] * 4, valid=0xF3))
expect("D-10, marked without bursts", d10([[5] * 60] * 8, {(1, 0): [word()]}), "WARN 337:7.1: channel 1: marked as data")

for line in failures:
    print("FAIL " + line)
print("%d checks, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
