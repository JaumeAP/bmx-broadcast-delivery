#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Unit test of tools/smpte_check/mxf_st12.py and mxf_vitc.py: valid time codes give no finding, and each broken one gives
its own.

The codewords, the packets and the lines are built here from the bit positions of SMPTE ST 12-1 (Tables 2 to 9) and ST 12-2
(Table 6). Usage: smpte_st12_unit.py CHECKER_DIR
"""

import struct
import sys
from fractions import Fraction

sys.path.insert(0, sys.argv[1])
import mxf_st12 as s  # noqa: E402
from mxf_klv import Report  # noqa: E402
from mxf_packages import Element, Package  # noqa: E402

failures = []
count = 0
PAL, NTSC, FILM, P50, P60, P48, INT30 = (Fraction(25), Fraction(30000, 1001), Fraction(24000, 1001), Fraction(50), Fraction(60000, 1001),
                                         Fraction(48), Fraction(30))
SYSTEM = bytes.fromhex("060e2b34020501010d01030104010100")
PACKAGE_SET = bytes.fromhex("060e2b34024301010d01030104010201")
SCHEME_1 = bytes.fromhex("060e2b34025301010d01030114020100")
VBI = bytes.fromhex("060e2b34010201010d01030117010101")
ANC = bytes.fromhex("060e2b34010201010d01030117010201")
INTERLACED_SD = {0x320C: b"\1", 0x3202: struct.pack(">I", 288)}
INTERLACED_HD = {0x320C: b"\1", 0x3202: struct.pack(">I", 540)}
SEGMENTED_HD = {0x320C: b"\4", 0x3202: struct.pack(">I", 540)}
PROGRESSIVE_HD = {0x320C: b"\0", 0x3202: struct.pack(">I", 1080)}
PROGRESSIVE_720 = {0x320C: b"\0", 0x3202: struct.pack(">I", 720)}


def expect(name, got, *wanted):
    """got: [(level, clause, text)] with the INFO lines left out. wanted: one 'LEVEL clause: part of the text' for each finding."""
    global count
    count += 1
    found = ["%s %s: %s" % f for f in got if f[0] != "INFO"]
    if len(found) != len(wanted) or any(not any(f.startswith(w.split(": ")[0] + ":") and w.split(": ", 1)[1] in f for f in found) for w in wanted):
        failures.append("%s: %s, wanted %s" % (name, found, list(wanted)))


# --- The 64 information bits, in the LTC order of Table 2 to 4
def word(address, rate=25, drop=0, color=0, mark=0, flags=0, groups=(0,) * 8):
    """flags: BGF2 BGF1 BGF0. Returns the bits 0 to 63."""
    bits = [0] * 64
    h, m, sec, f = address

    def put(at, size, value):
        for i in range(size):
            bits[at + i] = value >> i & 1
    for at, size, value in ((0, 4, f % 10), (8, 2, f // 10), (16, 4, sec % 10), (24, 3, sec // 10), (32, 4, m % 10), (40, 3, m // 10), (48, 4, h % 10), (56, 2, h // 10)):
        put(at, size, value)
    for i, g in enumerate(groups):
        put(4 + 8 * i, 4, g)
    place = {"mark": 59, "bgf0": 27, "bgf2": 43} if rate == 25 else {"mark": 27, "bgf0": 43, "bgf2": 59}
    bits[10], bits[11], bits[58] = drop, color, flags >> 1 & 1
    bits[place["mark"]], bits[place["bgf0"]], bits[place["bgf2"]] = mark, flags & 1, flags >> 2
    return bits


def nibble(bits, at):
    return sum(b << i for i, b in enumerate(bits[at : at + 4]))


def st331(bits):
    """Figure 6 of ST 331: the time address in four bytes, then the binary groups."""
    return bytes([nibble(bits, at) | nibble(bits, at + 8) << 4 for at in (0, 16, 32, 48)]
                 + [nibble(bits, at) | nibble(bits, at + 8) << 4 for at in (4, 20, 36, 52)])


def run(rate, picture, frames):
    """frames: for each Content Package, its [(key, value)]. Returns the findings."""
    data, packages = b"", []
    for elements in frames:
        out = []
        for key, value in elements:
            out.append(Element(key, 0, 0, 0, len(data), len(value), []))
            data += value
        packages.append(Package(0, out, 0))
    rep = Report()
    s._Carriers(rep, 1, s.Timebase(rate), picture).check(packages, data)
    return rep.items


def pack(bits, tag=0x81, creation=None):
    stamp = bytes([tag]) + st331(bits) + bytes(8)
    return bytes(23) + (bytes(17) if creation is None else bytes([0x81]) + st331(creation) + bytes(8)) + stamp


def items(rate, *words):
    return run(rate, {}, [[(SYSTEM, pack(w))] for w in words])


def at(text):
    return tuple(int(p) for p in text.split(":"))


def series(rate, addresses, **options):
    return items(rate, *(word(at(a), 25 if rate in (PAL, P50) else 30, **options) for a in addresses.split()))


# --- 5.2, 6.2, 7.2, 12.1: the count
expect("25", series(PAL, "09:59:59:23 09:59:59:24 10:00:00:00 10:00:00:01"))
expect("24", series(FILM, "23:59:59:23 00:00:00:00"))
expect("30 drop frame", series(NTSC, "00:00:59:28 00:00:59:29 00:01:00:02 00:01:00:03", drop=1))
expect("30 drop frame, tenth minute", series(NTSC, "00:09:59:29 00:10:00:00 00:10:00:01", drop=1))
expect("30 drop frame, midnight", series(NTSC, "23:59:59:29 00:00:00:00", drop=1))
expect("30 non-drop frame", series(NTSC, "00:00:59:29 00:01:00:00 00:01:00:01"))
expect("50", series(P50, "00:00:00:24 00:00:01:00 00:00:01:00 00:00:01:01 00:00:01:01"))
expect("60 drop frame", series(P60, "00:00:59:29 00:00:59:29 00:01:00:02 00:01:00:02", drop=1))
expect("48", series(P48, "00:00:00:23 00:00:00:23 00:00:01:00"))
expect("frame 25 of 25", series(PAL, "00:00:00:25"), "ERROR 12-1:6.2: above 23:59:59:24")
expect("frame 24 of 24", series(FILM, "00:00:00:24"), "ERROR 12-1:7.2: above 23:59:59:23")
expect("frame 30 of 30", series(NTSC, "00:00:00:30"), "ERROR 12-1:5.2: above 23:59:59:29")
expect("hour 24", series(PAL, "24:00:00:00"), "ERROR 12-1:6.2: above")
expect("minute 60", series(PAL, "00:60:00:00"), "ERROR 12-1:6.2: above")
expect("second 60", series(PAL, "00:00:60:00"), "ERROR 12-1:6.2: above")
bad = word((0, 0, 0, 0))
bad[17] = bad[19] = 1
expect("units digit", items(PAL, bad), "ERROR 12-1:8.2: a units digit")
expect("omitted number", series(NTSC, "00:01:00:01", drop=1), "ERROR 12-1:5.2.2: that the count omits")
expect("omission without the flag", series(NTSC, "00:00:59:29 00:01:00:02"), "ERROR 12-1:8.3.1: drop frame flag is zero")
expect("repeat", series(PAL, "00:00:00:05 00:00:00:05"), "ERROR 12-1:6.2: repeats")
expect("repeat at 50", series(P50, "00:00:00:05 00:00:00:05 00:00:00:05"), "ERROR 12-1:6.2: unique for each frame pair")
expect("count of every frame at 50", series(P50, "00:00:00:05 00:00:00:06 00:00:00:07"), "ERROR 12-1:12.1: every other frame")
expect("jump", series(PAL, "00:00:00:05 00:00:00:07"), "WARN 12-1:6.2: does not follow")
expect("jump, flag", items(NTSC, word((0, 0, 0, 5), 30), word((0, 0, 0, 6), 30, drop=1)), "WARN 12-1:5.2: does not follow")
expect("a rate without a count", series(Fraction(15), "00:00:00:05 00:00:00:05"))
expect("no rate", series(None, "00:00:00:05 00:00:00:05"))

# --- 8.3, 8.4, 9.2: flags and binary groups
expect("drop frame at 25", series(PAL, "00:00:00:05", drop=1), "WARN 12-1:8.3.1: 25 frames per second")
expect("drop frame at 24", series(FILM, "00:00:00:05", drop=1), "WARN 12-1:8.3.1: 24 frames per second")
expect("drop frame at 30", series(INT30, "00:00:00:05", drop=1), "WARN 12-1:5.2.2: need no compensation")
expect("color frame at 25", series(PAL, "00:00:00:05", color=1))
expect("color frame at 24", series(FILM, "00:00:00:05", color=1), "WARN 12-1:9.2.2: color frame flag")
expect("polarity bit", series(PAL, "00:00:00:05", mark=1))
for flags in (0, 1, 2, 5, 7):
    expect("flags %d" % flags, series(PAL, "00:00:00:05", flags=flags, groups=(15,) * 8))
expect("reserved flags at 25", series(PAL, "00:00:00:05", flags=3), "ERROR 12-1:8.4.4: 011")
expect("reserved flags at 30", series(NTSC, "00:00:00:05", flags=3), "ERROR 12-1:8.4.4: 011")
DATE = (6, 2, 2, 1, 6, 2, 5, 2)  # 26-12-26, time zone 25h
for flags, clause in ((4, "8.4.5"), (6, "8.4.7")):
    expect("date %d" % flags, series(PAL, "00:00:00:05", flags=flags, groups=DATE))
    expect("date digits %d" % flags, series(PAL, "00:00:00:05", flags=flags, groups=(10,) + DATE[1:]), "ERROR 12-1:%s: not decimal" % clause)
expect("date of month 13", series(PAL, "00:00:00:05", flags=4, groups=(6, 2, 3, 1, 6, 2, 5, 2)), "ERROR 12-1:8.4.5: no date YYMMDD")
expect("modified Julian date", series(PAL, "00:00:00:05", flags=4, groups=(8, 1, 7, 9, 4, 0, 5, 10)))
expect("time zone", series(PAL, "00:00:00:05", flags=4, groups=DATE[:6] + (7, 2)), "ERROR 12-1:8.4.5: time zone code")

# --- The other places of the System Item
expect("creation date", run(PAL, {}, [[(SYSTEM, pack(word((0, 0, 0, 0)), creation=word((0, 0, 0, 25))))]]), "ERROR 12-1:6.2: System Item, creation date")
expect("no time code", run(PAL, {}, [[(SYSTEM, pack(word((0, 0, 0, 25)), tag=0x82))]]))
expect("short pack", run(PAL, {}, [[(SYSTEM, pack(word((0, 0, 0, 25)))[:-1])]]))
expect("Package Metadata Set", run(PAL, {}, [[(PACKAGE_SET, b"\x83\0\4abcd\x81\0\x10" + st331(word((0, 0, 0, 25))) + bytes(8))]]), "ERROR 12-1:6.2: Package Metadata Set 02h")


def scheme_1(*words):
    return struct.pack(">HHII", 0x0102, 8 + 8 * len(words), len(words), 8) + b"".join(st331(w) for w in words)


expect("System Scheme 1", run(PAL, {}, [[(SCHEME_1, scheme_1(word((0, 0, 0, 24)), word((0, 0, 0, 25))))]]), "ERROR 12-1:6.2: System Scheme 1 time code 1")


# --- The Timecode Component
def component(rate, start, nominal, drop=None):
    values = {0x1501: struct.pack(">q", start), 0x1502: struct.pack(">H", nominal)}
    if drop is not None:
        values[0x1503] = bytes([drop])
    return [(level.upper(), clause, text) for level, clause, text in s.component_findings(values, rate)]


def starts(name, got, address):
    global count
    count += 1
    if not (len(got) == 1 and got[0][0] == "INFO" and "starts at %s," % address in got[0][2]):
        failures.append("%s: %s, wanted %s" % (name, got, address))


starts("component 25", component(PAL, 10 * 3600 * 25 + 7, 25, 0), "10:00:00:07")
starts("component 50", component(P50, 10 * 3600 * 50 + 7, 50, 0), "10:00:00:03")
starts("component, first omission", component(NTSC, 1800, 30, 1), "00:01:00;02")
starts("component, before the first omission", component(NTSC, 1799, 30, 1), "00:00:59;29")
starts("component, second omission", component(NTSC, 1800 + 1798, 30, 1), "00:02:00;02")
starts("component, ten minutes", component(NTSC, 17982, 30, 1), "00:10:00;00")
starts("component, last drop frame number", component(NTSC, 2589407, 30, 1), "23:59:59;29")
starts("component 60 drop frame", component(P60, 3600, 60, 1), "00:01:00;02")
starts("component, last number", component(PAL, 2159999, 25), "23:59:59:24")
expect("component of 24 hours", component(PAL, 2160000, 25), "ERROR 12-1:6.2: after 23:59:59:24")
expect("component of 24 hours, drop frame", component(NTSC, 2589408, 30, 1), "ERROR 12-1:5.2: after 23:59:59:29")
expect("component, drop frame at 25", component(PAL, 0, 25, 1), "ERROR 12-1:8.3.1: Drop Frame at 25")
expect("component, drop frame at 48", component(P48, 0, 48, 1), "ERROR 12-1:8.3.1: Drop Frame at 48")
expect("component, drop frame at 30", component(INT30, 0, 30, 1), "WARN 12-1:5.2.2: need no compensation")
expect("component of 15", component(Fraction(15), 0, 15, 0))
expect("component below zero", component(PAL, -1, 25))


def header(rate, *components):
    """The findings on Header Metadata of one Package for each component: (start, nominal, drop)."""
    sets = []
    for i, (start, nominal, drop) in enumerate(components):
        uid = [bytes([i]) * 15 + bytes([k]) for k in range(4)]
        one = struct.pack(">II", 1, 16)
        sets += [(0x36, {0x3C0A: uid[0], 0x4401: uid[0] * 2, 0x4403: one + uid[1]}),
                 (0x3B, {0x3C0A: uid[1], 0x4803: uid[2], 0x4B01: struct.pack(">ii", rate.numerator, rate.denominator)}),
                 (0x0F, {0x3C0A: uid[2], 0x1001: one + uid[3]}),
                 (0x14, {0x3C0A: uid[3], 0x1501: struct.pack(">q", start), 0x1502: struct.pack(">H", nominal), 0x1503: bytes([drop])})]
    rep = Report()
    s.check_st12(rep, sets, {}, b"")
    return rep.items


found = header(PAL, (0, 25, 0), (0, 25, 0))
expect("header", found)
if len(found) != 1:
    failures.append("header, the same time code twice: %s" % found)
expect("header, drop frame at 25", header(PAL, (0, 25, 1)), "ERROR 12-1:8.3.1: Timecode Component: Drop Frame")
expect("header, drop frame at 30", header(INT30, (0, 30, 1)), "WARN 12-1:5.2.2: Timecode Component: Drop Frame")


# --- ST 12-2: Ancillary Time Code
def parity(value):
    return value | (0x100 if bin(value).count("1") % 2 else 0x200)


def atc(bits, kind=0, dbb2=0, low=0, ten=False, dc=16, break_parity=False, break_sum=False):
    data = [nibble(bits, 4 * i) << 4 | ((kind if i < 8 else dbb2) >> (i % 8) & 1) << 3 | low for i in range(16)][:dc]
    words = [parity(w) for w in [0x60, 0x60, dc] + data]
    if not ten:
        return 4, bytes(w & 0xFF for w in words)
    if break_parity:
        words[5] ^= 0x300
    total = sum(w & 0x1FF for w in words) & 0x1FF
    words.append((total ^ (1 if break_sum else 0)) | (0 if total & 0x100 else 0x200))
    words += [0] * (-len(words) % 3)
    return 7, b"".join(struct.pack(">I", words[i] << 22 | words[i + 1] << 12 | words[i + 2] << 2) for i in range(0, len(words), 3))


def structures(*entries):
    """entries: (line, wrapping, (coding, payload), number of samples or None)."""
    out = struct.pack(">H", len(entries))
    for line, wrapping, (coding, payload), samples in entries:
        out += struct.pack(">HBBHII", line, wrapping, coding, len(payload) if samples is None else samples, len(payload), 1) + payload
    return out


def anc(rate, picture, *frames):
    return run(rate, picture, [[(ANC, structures(*((e + (None,))[:4] for e in f)))] for f in frames])


def ltc(address, line=10, wrapping=0x12, **options):
    return line, wrapping, atc(word(at(address)), **options)


def vitc(address, field, line=None, wrapping=None, mark=None, rate=25, **options):
    kind = options.pop("kind", field)
    return (line or (9 if field == 1 else 571), wrapping or (0x12 if field == 1 else 0x13),
            atc(word(at(address), rate, mark=field - 1 if mark is None else mark), kind=kind, **options))


A, B, C = "10:00:00:00", "10:00:00:01", "10:00:00:02"
expect("ATC, interlaced", anc(PAL, INTERLACED_HD, [vitc(A, 1), ltc(A), vitc(A, 2)], [vitc(B, 1), ltc(B), vitc(B, 2)]))
expect("ATC, segmented", anc(PAL, SEGMENTED_HD, [vitc(A, 1), ltc(A), vitc(A, 2)]))
expect("ATC, progressive", anc(PAL, PROGRESSIVE_HD, [vitc(A, 1, wrapping=0x14), ltc(A, wrapping=0x14)]))
expect("ATC, 50 frames", anc(P50, PROGRESSIVE_HD, [vitc(A, 1)], [vitc(A, 2, line=9)], [vitc(B, 1)], [vitc(B, 2, line=9)]))
expect("ATC, 50 frames, flag always zero", anc(P50, PROGRESSIVE_HD, [vitc(A, 1)], [vitc(A, 1)], [vitc(B, 1)]))
expect("ATC of 10 bits", anc(PAL, INTERLACED_HD, [(10, 0x12, atc(word(at(A)), ten=True), 20)]))
expect("ATC, address", anc(PAL, INTERLACED_HD, [ltc("10:00:00:25")]), "ERROR 12-1:6.2: ATC_LTC")
expect("ATC, other packets", anc(PAL, INTERLACED_HD, [(10, 2, (4, b"\x41\x05\x01\x00"))]))
expect("ATC, data count", anc(PAL, INTERLACED_HD, [ltc(A, dc=15)]), "ERROR 12-2:5: data count")
expect("ATC, parity", anc(PAL, INTERLACED_HD, [(10, 0x12, atc(word(at(A)), ten=True, break_parity=True), 20)]), "ERROR 12-2:6.1.1: parity")
expect("ATC, checksum", anc(PAL, INTERLACED_HD, [(10, 0x12, atc(word(at(A)), ten=True, break_sum=True), 20)]), "ERROR 12-2:5: checksum")
expect("ATC, low bits", anc(PAL, INTERLACED_HD, [ltc(A, low=1)]), "ERROR 12-2:6.1.4: b2 to b0")
expect("ATC, reserved type", anc(PAL, INTERLACED_HD, [ltc(A, line=12, kind=0x80)]), "ERROR 12-2:6.2.1: 80h is reserved")
expect("ATC, user type", anc(PAL, INTERLACED_HD, [ltc("45:00:00:00", line=12, kind=0x7D)]))
expect("ATC, user type on line 10", anc(PAL, INTERLACED_HD, [ltc(A, kind=0x7D)]), "WARN 12-2:8.2.1: which is for LTC or VITC")
expect("ATC in VANC", anc(PAL, INTERLACED_HD, [ltc(A, wrapping=2)]), "WARN 12-2:8.2.1: in VANC, line 10")
expect("ATC on another line", anc(PAL, PROGRESSIVE_720, [ltc(A, line=11)]), "WARN 12-2:8.2.1: line 11, should be in HANC, line 10")
expect("ATC in color difference", anc(PAL, INTERLACED_HD, [(10, 0x12, (5, atc(word(at(A)))[1]))]), "ERROR 12-2:8.2.1: Y stream")
expect("ATC, two packets", anc(PAL, INTERLACED_HD, [ltc(A), ltc(A)]))
expect("ATC, two packets that differ", anc(PAL, INTERLACED_HD, [ltc(A), ltc(B)]), "ERROR 12-2:9: different time addresses")
expect("ATC, VITC and LTC", anc(PAL, INTERLACED_HD, [vitc(B, 1), ltc(A), vitc(B, 2)]), "WARN 12-2:6.2.1: should match")
expect("ATC, LTC missing", anc(PAL, INTERLACED_HD, [ltc(A)], []), "ERROR 12-2:7.2: no ATC_LTC")
expect("ATC, one field", anc(PAL, INTERLACED_HD, [vitc(A, 1)]), "ERROR 12-2:7.2: for each field or segment")
expect("ATC, VITC missing", anc(PAL, PROGRESSIVE_HD, [vitc(A, 1)], []), "ERROR 12-2:7.2: for each frame")
expect("ATC, field mark", anc(PAL, INTERLACED_HD, [vitc(A, 1), vitc(A, 2, mark=0)]), "ERROR 12-2:9.1: ATC_VITC2 with the field mark flag 0")
expect("ATC, progressive VITC2", anc(PAL, PROGRESSIVE_HD, [vitc(A, 2, line=9)]), "WARN 12-2:7.2: a progressive system should use")
expect("ATC, 50 frames, type", anc(P50, PROGRESSIVE_HD, [vitc(A, 1)], [vitc(A, 2, line=9, kind=1)]), "WARN 12-2:7.2: should go together")
expect("ATC, 50 frames, pairs", anc(P50, PROGRESSIVE_HD, [vitc(A, 2, line=9)], [vitc(A, 1)]), "ERROR 12-2:9.2: flags 1 and 0")
SD = [dict(line=20), dict(line=333)]
expect("ATC, line select", anc(PAL, INTERLACED_SD, [vitc(A, 1, dbb2=19, **SD[0]), vitc(A, 2, dbb2=0x20 | 20, **SD[1])]))
expect("ATC, line select 23", anc(PAL, INTERLACED_SD, [vitc(A, 1, dbb2=23, **SD[0]), vitc(A, 2, dbb2=19, **SD[1])]), "ERROR 12-2:6.2.2.1: number 23")
expect("ATC, line select with repetition", anc(PAL, INTERLACED_SD, [vitc(A, 1, dbb2=0x20 | 21, **SD[0]), vitc(A, 2, dbb2=19, **SD[1])]), "ERROR 12-2:6.2.2.1: number 21")
expect("ATC, line select of 525", anc(NTSC, INTERLACED_SD, [vitc(A, 1, dbb2=9, rate=30, **SD[0]), vitc(A, 2, dbb2=19, rate=30, **SD[1])]), "ERROR 12-2:6.2.2.1: number 9")
expect("ANC element cut", run(PAL, INTERLACED_HD, [[(ANC, structures(ltc(A) + (None,))[:12])], [(ANC, structures(ltc(A) + (None,))[:-3])]]))


# --- ST 12-1 clause 10: Vertical Interval Time Code
def vitc_bits(bits):
    out = []
    for group in range(8):
        out += [1, 0] + bits[8 * group : 8 * group + 8]
    out += [1, 0]
    crc = [0] * 8
    for i, b in enumerate(out):
        crc[i % 8] ^= b
    return out + [crc[(82 + i) % 8] for i in range(8)]


def samples(bits, start=24, period=7.5, one=192, zero=16, length=720):
    line = [zero] * length
    for i in range(length):
        bit = int((i - start) // period)
        if 0 <= bit < 90 and bits[bit]:
            line[i] = one
    return line


def coded(coding, line):
    if coding in (3, 6, 9):
        line = [v for y in line for v in (128, y)]
    if coding <= 3:
        bits = [v >> 7 for v in line]
        return coding, bytes(sum(b << (7 - i) for i, b in enumerate(bits[at : at + 8])) for at in range(0, len(bits), 8)), len(line)
    if coding <= 6:
        return coding, bytes(line), len(line)
    line = line + [0] * (-len(line) % 3)
    return coding, b"".join(struct.pack(">I", line[i] << 24 | line[i + 1] << 14 | line[i + 2] << 4) for i in range(0, len(line), 3)), len(line)


def vi(line, wrapping, address, coding=4, rate=25, mark=None, flip=None, drop=0, **options):
    bits = vitc_bits(word(at(address), rate, drop=drop, mark=(wrapping == 3) if mark is None else mark))
    if flip is not None:
        bits[flip] ^= 1
    coding, payload, number = coded(coding, samples(bits, **options))
    return line, wrapping, (coding, payload), number


def vbi(rate, *frames):
    return run(rate, INTERLACED_SD, [[(VBI, structures(*f))] for f in frames])


BLANK = (20, 2, (4, bytes([16]) * 720), 720)
found = vbi(PAL, [vi(19, 2, A), vi(21, 2, A), BLANK, vi(332, 3, A), vi(334, 3, A)], [vi(19, 2, B), vi(21, 2, B), vi(332, 3, B), vi(334, 3, B)])
expect("VITC of 625 lines", found)
if ("INFO", "12-1:8", "time code read: VITC, field 2") not in found:
    failures.append("VITC was not read: %s" % found)
expect("VITC of 525 lines", vbi(NTSC, [vi(14, 2, A, rate=30, drop=1), vi(277, 3, A, rate=30, drop=1)]))
for coding in (1, 3, 6, 7, 9):
    expect("VITC, coding %d" % coding, vbi(PAL, [vi(19, 2, "10:00:00:25", coding), BLANK]), "ERROR 12-1:6.2: VITC, field 1")
expect("VITC, frame wrapping", vbi(PAL, [vi(19, 1, A, mark=0), vi(332, 1, A, mark=1)]))
expect("VITC, address", vbi(PAL, [vi(19, 2, "10:00:00:25")]), "ERROR 12-1:6.2: VITC, field 1")
expect("VITC, CRC", vbi(PAL, [vi(19, 2, A, flip=85)]), "ERROR 12-1:10.2.6: CRC")
expect("VITC, synchronization bits", vbi(PAL, [vi(19, 2, A, flip=41)]))
expect("VITC, field mark", vbi(PAL, [vi(19, 2, A, mark=1)]), "ERROR 12-1:10.2.4: field 1 with the field mark flag 1")
expect("VITC, line 23", vbi(PAL, [vi(23, 2, A)]), "ERROR 12-1:10.6: outside the lines of 625/50")
expect("VITC, line 9 of 525", vbi(NTSC, [vi(9, 2, A, rate=30)]), "ERROR 12-1:10.6: outside the lines of 525/59.94")
expect("VITC, lines of the fields", vbi(PAL, [vi(19, 2, A), vi(334, 3, A)]), "ERROR 12-1:10.6: same lines in each field")
expect("VITC, repeated lines", vbi(PAL, [vi(19, 2, A), vi(21, 2, B)]), "ERROR 12-1:10.7: different time addresses")
expect("VITC in color difference", vbi(PAL, [vi(19, 2, A, coding=5)]), "ERROR 12-1:10.6.3: luma channel")
expect("VITC, bit period", vbi(PAL, [vi(19, 2, A, period=7.3)]), "WARN 12-1:10.4: 1/115 of the line")
expect("VITC, early", vbi(PAL, [vi(19, 2, A, start=15)]), "WARN 12-1:10.5: starts less than 11.2 us")
expect("VITC, late", vbi(PAL, [vi(19, 2, A, start=36)]), "WARN 12-1:10.5: ends less than 1.9 us")
expect("VITC, high level", vbi(PAL, [vi(19, 2, A, one=235)]), "WARN 12-1:10.8.1: logical one")
expect("VITC, low level", vbi(PAL, [vi(19, 2, A, one=150)]), "WARN 12-1:10.8.1: logical one")
expect("VITC, zero level", vbi(PAL, [vi(19, 2, A, zero=40)]), "WARN 12-1:10.8.1: logical zero")
expect("VITC, line cut", vbi(PAL, [vi(19, 2, A, length=500)]))
expect("VITC from the first sample", vbi(PAL, [vi(19, 2, A, start=0)]))
expect("VI line, coding 10", vbi(PAL, [(19, 2, (10, bytes(720)), 720)]))
expect("VI line, short payload", vbi(PAL, [(19, 2, (4, bytes(700)), 720)]))

for line in failures:
    print("FAIL " + line)
print("%d checks, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
