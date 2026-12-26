#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Unit test of tools/smpte_check/mxf_avc.py, mxf_xavc.py and the parts of mxf_rdd32.py on index places, Data Items and files
generated on the fly. The AVC streams are built here from the syntax of ITU-T H.264, and the values come from the tables of
SMPTE RDD 32:2017. Each case names the clause and the text of the finding; the valid variant must not raise it.
Usage: smpte_xavc_unit.py CHECKER_DIR
"""

import struct
import sys
from fractions import Fraction

sys.path.insert(0, sys.argv[1])
import mxf_avc as avc  # noqa: E402
import mxf_rdd32 as r32  # noqa: E402
import mxf_xavc as xavc  # noqa: E402
from mxf_klv import KIND_SOURCE_PACKAGE, Report  # noqa: E402
from mxf_packages import Element, Package  # noqa: E402

failures = []
count = 0


def expect(name, got, wanted):
    global count
    count += 1
    if got != wanted:
        failures.append("%s: %r, expected %r" % (name, got, wanted))


def findings(function):
    rep = Report()
    function(rep)
    return rep


def case(name, bad, good, clause, text, level="ERROR"):
    """bad and good: functions of a Report. The good one has no ERROR and no WARN."""
    expect(name + " (valid)", [i for i in findings(good).items if i[0] != "INFO"], [])
    found = findings(bad).items
    if not any(i[0] == level and i[1] == clause and text in i[2] for i in found):
        failures.append("%s: no %s %s %r in %s" % (name, level, clause, text, [i for i in found if i[0] != "INFO"][:5]))


# --- ITU-T H.264 7.3
def u(value, width):
    return format(value, "0%db" % width) if width else ""


def ue(value):
    text = format(value + 1, "b")
    return "0" * (len(text) - 1) + text


def se(value):
    return ue(2 * value - 1 if value > 0 else -2 * value)


def nal(header, bits):
    """A NAL unit without its start code, with the trailing bits and the emulation prevention bytes."""
    bits += "1"
    bits += "0" * (-len(bits) % 8)
    out, zeros = bytearray([header]), 0
    for at in range(0, len(bits), 8):
        byte = int(bits[at : at + 8], 2)
        if zeros >= 2 and byte <= 3:
            out.append(3)
            zeros = 0
        out.append(byte)
        zeros = zeros + 1 if byte == 0 else 0
    return bytes(out)


def hrd(*bit_rates):
    out = ue(len(bit_rates) - 1) + u(0, 4) + u(0, 4)
    for bit_rate in bit_rates:
        out += ue(bit_rate // 64 - 1) + ue(99) + u(0, 1)
    return out + u(0, 20)


def sps_nal(width=1920, height=1080, profile=122, constraints=0x10, level=41, chroma=2, depth=10, frame_only=1, refs=0, bit_rates=(), scaling=False, vui=None,
            order=2):
    bits = u(profile, 8) + u(constraints, 8) + u(level, 8) + ue(0)
    if profile in (100, 110, 122):
        bits += ue(chroma) + ue(depth - 8) + ue(depth - 8) + u(0, 1)
        # 8.3.1.2.1: a list that ends after two values, one that uses the default, six without values
        bits += u(1, 1) + u(1, 1) + se(-3) + se(-5) + u(1, 1) + se(-8) + u(0, 6) if scaling else u(0, 1)
    bits += ue(0)
    bits += ue(order) + (ue(4) if order == 0 else u(0, 1) + se(-1) + se(1) + ue(1) + se(2) if order == 1 else "")
    lines = 16 * (2 - frame_only)
    units = -(-height // lines)
    bits += ue(refs) + u(0, 1) + ue(width // 16 - 1) + ue(units - 1) + u(frame_only, 1) + ("" if frame_only else u(0, 1)) + u(1, 1)
    crop = (units * lines - height) // ((2 if chroma == 1 else 1) * (2 - frame_only))
    bits += u(1, 1) + ue(0) + ue(0) + ue(0) + ue(crop) if crop else u(0, 1)
    if bit_rates or vui:
        bits += u(1, 1) + (vui or u(0, 5)) + (u(1, 1) + hrd(*bit_rates) if bit_rates else u(0, 1)) + u(0, 1) + u(0, 1) + u(0, 1)
    else:
        bits += u(0, 1)
    return nal(0x67, bits)


PPS_NAL = nal(0x68, ue(0) + ue(0) + u(0, 8))
DELIMITER = b"\0\0\0\1\x09\x10"
RECOVERY = nal(0x06, u(6, 8) + u(1, 8) + u(0x84, 8))
EARLIER = nal(0x06, u(255, 8) + u(1, 8) + u(2, 8) + u(0xAAAA, 16) + u(6, 8) + u(1, 8) + u(0x84, 8))  # a message of type 256 first


def slice_nal(kind, idr=False, field=None, frame_only=1, size=60):
    """field: None for a frame, else bottom_field_flag."""
    bits = ue(0) + ue(5 + "PBI".index(kind)) + ue(0) + u(0, 4)
    if not frame_only:
        bits += u(0, 1) if field is None else u(1, 1) + u(field, 1)
    return nal(0x65 if idr else 0x41, bits) + b"\x55" * size


def unit(*nals):
    return DELIMITER + b"".join(b"\0\0\0\1" + n for n in nals)


def read(data, sps=None):
    return avc.read_access_unit(data, 0, len(data), sps)


for name, options, wanted in (
        ("1920x1080p", {}, (122, 16, 41, 1920, 1080, 2, 10, True, 0, ())),
        ("1920x1080i 4:2:2", {"frame_only": 0}, (122, 16, 41, 1920, 1080, 2, 10, False, 0, ())),
        ("4:2:0 fields", {"chroma": 1, "frame_only": 0, "profile": 110}, (110, 16, 41, 1920, 1080, 1, 10, False, 0, ())),
        ("1280x720", {"width": 1280, "height": 720}, (122, 16, 41, 1280, 720, 2, 10, True, 0, ())),
        ("HRD", {"bit_rates": (50000000, 25000000), "refs": 4}, (122, 16, 41, 1920, 1080, 2, 10, True, 4, (50000000, 25000000))),
        ("scaling lists", {"scaling": True, "bit_rates": (50000000,)}, (122, 16, 41, 1920, 1080, 2, 10, True, 0, (50000000,))),
        ("order count 0", {"order": 0}, (122, 16, 41, 1920, 1080, 2, 10, True, 0, ())),
        ("order count 1", {"order": 1}, (122, 16, 41, 1920, 1080, 2, 10, True, 0, ())),
        ("Main profile", {"profile": 77, "chroma": 1, "depth": 8}, (77, 16, 41, 1920, 1080, 1, 8, True, 0, ())),
        ("whole VUI", {"vui": u(1, 1) + u(255, 8) + u(1, 16) + u(1, 16) + u(1, 1) + u(0, 1) + u(1, 1) + u(0, 4) + u(1, 1) + u(0x010101, 24) + u(1, 1) + ue(0) + ue(0)
                       + u(1, 1) + u(1, 32) + u(50, 32) + u(1, 1), "bit_rates": (35000000,)}, (122, 16, 41, 1920, 1080, 2, 10, True, 0, (35000000,)))):
    expect("sequence parameter set, " + name, tuple(avc.parse_sps(sps_nal(**options)))[:10], wanted)
expect("a cut sequence parameter set", avc.parse_sps(sps_nal()[:6]), None)

SPS = avc.parse_sps(sps_nal())
FIELDS = avc.parse_sps(sps_nal(frame_only=0))
got = read(unit(sps_nal(), PPS_NAL, slice_nal("I", True), slice_nal("I", True)))
expect("an IDR access unit", (got.sps, got.pps, got.fields, got.types, got.idr, got.random_access), ([sps_nal()], [PPS_NAL], (), {avc.I}, True, True))
expect("without its parameter set", read(unit(slice_nal("I", True))), None)
expect("without slices", read(unit(sps_nal())), None)
expect("a cut slice", read(DELIMITER + b"\0\0\0\1\x41", SPS), None)
expect("a data partition B alone", read(unit(b"\x43\x55\x55"), SPS), None)
expect("P slices", read(unit(slice_nal("P")), SPS)[2:], ((), {avc.P}, False, False))
expect("mixed slices", read(unit(slice_nal("P"), slice_nal("B")), SPS).types, {avc.P, avc.B})
expect("an I picture with a recovery point", read(unit(RECOVERY, slice_nal("I")), SPS)[4:], (False, True))
expect("a recovery point after another message", read(unit(EARLIER, slice_nal("I")), SPS).random_access, True)
expect("an I picture without a recovery point", read(unit(nal(0x06, u(1, 8) + u(1, 8) + u(0, 8)), slice_nal("I")), SPS).random_access, False)
expect("a P picture with a recovery point", read(unit(RECOVERY, slice_nal("P")), SPS).random_access, False)
pair = unit(RECOVERY, slice_nal("I", field=0, frame_only=0), slice_nal("P", field=1, frame_only=0))
expect("a field pair", read(pair, FIELDS)[2:], ((0, 1), {avc.I, avc.P}, False, True))
expect("a frame that could be fields", read(unit(slice_nal("I", True, frame_only=0)), FIELDS).fields, ())

# --- the profiles and operating points
RATES = {"23.98": Fraction(24000, 1001), "24": Fraction(24), "25": Fraction(25), "29.97": Fraction(30000, 1001), "50": Fraction(50), "59.94": Fraction(60000, 1001)}
CODINGS = {"50": "040102020132210", "100": "040102020132310", "200": "040102020132320"}
expect("format names", [xavc.format_name(r, i) for r, i in ((RATES["25"], True), (RATES["29.97"], True), (RATES["23.98"], False), (None, False))],
       ["50i", "59.94i", "23.98p", "Nonep"])
expect("profiles", [xavc.xavc_profile(bytes.fromhex(c), w) for c, w in (
    ("0401020201323102", 1920), ("0401020201323001", 3840), ("0401020201316001", 1920), ("0401020201316001", 3840), ("0401020201314001", 3840),
    ("0401020201323105", 1920), ("0401020201322001", 1920))],
       [xavc.HD_INTRA, xavc.UHD_INTRA, xavc.HD_LONG, xavc.UHD_LONG, xavc.UHD_LONG, None, None])


def elements(units):
    data, out = b"", []
    for value in units:
        out.append(Element(b"", 0, 0, 0, len(data), len(value), []))
        data += value
    return out, data


def stream_of(units, profile, interlaced, rep=None):
    return xavc.read_stream(rep or Report(), *elements(units), profile, interlaced)


def coded(size, idr=True, parameters=(PPS_NAL,), **sps):
    """An Intra access unit with this coded frame size, all of it in a slice."""
    head = slice_nal("I", idr, frame_only=sps.get("frame_only", 1), size=0)
    return unit(sps_nal(**sps), *parameters, head + b"\x55" * (size - 4 - len(head)))


def point(xavc_profile, coding, rate, sizes, interlaced=False, cbe=True, **sps):
    """The operating point findings of an Intra stream."""
    def run(rep):
        stream = stream_of([coded(size, frame_only=0 if interlaced else 1, **sps) for size in sizes], xavc_profile, interlaced, rep)
        expect("coded frame sizes", stream.sizes, list(sizes))
        xavc._check_operating_point(rep, stream, xavc_profile, bytes.fromhex(coding), interlaced, RATES[rate], cbe)
    return run


# Table C.2, every point: width, class, size, level, [(rate, interlaced, label byte 16)]
SD59 = (("29.97", True, 1), ("23.98", False, 3), ("29.97", False, 3))
HZ50 = (("25", True, 2), ("25", False, 4))
for width, height, cls, size, level, formats in (
        (1280, 720, "100", 230912, 41, (("59.94", False, 8),)), (1280, 720, "100", 279040, 41, (("50", False, 9),)),
        (1440, 1080, "50", 223232, 40, SD59), (1440, 1080, "50", 271360, 40, HZ50),
        (1920, 1080, "100", 462848, 42, SD59 + (("59.94", False, 3),)), (1920, 1080, "100", 559104, 42, HZ50 + (("50", False, 4),)),
        (1920, 1080, "200", 943104, 50, SD59 + (("59.94", False, 3),)), (1920, 1080, "200", 1134592, 50, HZ50 + (("50", False, 4),))):
    for rate, interlaced, label in formats:
        shape = dict(width=width, height=height, level=level, profile=110 if cls == "50" else 122, chroma=1 if cls == "50" else 2)
        coding = CODINGS[cls] + str(label)
        name = "%dx%d Class %s %s%s" % (width, height, cls, rate, "i" if interlaced else "p")
        good = point(xavc.HD_INTRA, coding, rate, (size, size), interlaced, **shape)
        case(name + ": size", point(xavc.HD_INTRA, coding, rate, (size + 512,), interlaced, **shape), good, "rdd32:C.1", "Tables C.2 and C.3 give %d" % size)
        case(name + ": label", point(xavc.HD_INTRA, CODINGS[cls] + str(label % 4 + 1), rate, (size,), interlaced, **shape), good, "rdd32:6.1", "is not its label in Table 2")
# Table C.3 and C.4
for width, height, size, level, formats in ((2048, 1080, 462848, 42, RATES), (3840, 2160, 1250304, 51, set(RATES) - {"24"}), (3840, 2160, 1999872, 51, set(RATES) - {"24"}),
                                            (4096, 2160, 1250304, 51, RATES), (4096, 2160, 1999872, 51, RATES)):
    for rate in sorted(formats):
        shape = dict(width=width, height=height, level=level)
        good = point(xavc.UHD_INTRA, "0401020201323001", rate, (size,), **shape)
        case("%d at %s: size" % (width, rate), point(xavc.UHD_INTRA, "0401020201323001", rate, (size - 1,), **shape), good, "rdd32:C.1", "coded frame size of %d bytes" % (size - 1))
UHD = dict(width=3840, height=2160, level=51)
HD = dict(level=41)
good_hd = point(xavc.HD_INTRA, "0401020201323104", "25", (559104,), **HD)
good_uhd = point(xavc.UHD_INTRA, "0401020201323001", "25", (1250304,), **UHD)
vbr = point(xavc.UHD_INTRA, "0401020201323001", "25", (1250304, 700000), cbe=False, **UHD)
case("two sizes", point(xavc.UHD_INTRA, "0401020201323001", "25", (1250304, 1999872), **UHD), vbr, "rdd32:C.1", "1250304 to 1999872 bytes")
case("VBR over its maximum", point(xavc.UHD_INTRA, "0401020201323001", "25", (1999873,), cbe=False, **UHD), vbr, "rdd32:C.1", "the maximum of Table C.4 is 1999872")
case("3840 at 24p", point(xavc.UHD_INTRA, "0401020201323001", "24", (1250304,), **UHD), good_uhd, "rdd32:C.1", "no operating point")
case("4K interlaced", point(xavc.UHD_INTRA, "0401020201323001", "25", (1250304,), True, **UHD), good_uhd, "rdd32:C.1", "no operating point")
case("HD Intra without a CBE index", point(xavc.HD_INTRA, "0401020201323104", "25", (559104,), cbe=False, **HD), good_hd, "rdd32:C.1", "no CBE index table")
case("HD with the unconstrained label", point(xavc.HD_INTRA, "0401020201323001", "25", (559104,), **HD), good_hd, "rdd32:6.1", "is not its label in Table 2")
case("a size of another class", point(xavc.HD_INTRA, "0401020201323104", "25", (1134592,), **HD), good_hd, "rdd32:C.1", "give 559104")
case("picture size", point(xavc.HD_INTRA, "0401020201323104", "25", (559104,), height=720, **HD), good_hd, "rdd32:C", "not a picture size of Table C.6")
case("4K picture size", point(xavc.UHD_INTRA, "0401020201323001", "25", (1250304,), width=3200, height=1800, level=51), good_uhd, "rdd32:C", "not a picture size of Table C.8")
case("High 10 Intra in Class 100", point(xavc.HD_INTRA, "0401020201323104", "25", (559104,), profile=110, **HD), good_hd, "rdd32:C", "profile_idc 110, Table C.5 gives 122")
case("not an Intra profile", point(xavc.HD_INTRA, "0401020201323104", "25", (559104,), constraints=0, **HD), good_hd, "rdd32:C", "constraint_set3_flag is 0")


def level(xavc_profile, coding, rate, size, **sps):
    return lambda rep: point(xavc_profile, coding, rate, (size,), **sps)(rep)


for name, bad, good in (
        ("C.6 1280x720", level(xavc.HD_INTRA, "0401020201323109", "50", 279040, width=1280, height=720, level=42), level(xavc.HD_INTRA, "0401020201323109", "50", 279040, width=1280, height=720, level=40)),
        ("C.6 1440x1080", level(xavc.HD_INTRA, "0401020201322104", "25", 271360, width=1440, profile=110, chroma=1, level=41), level(xavc.HD_INTRA, "0401020201322104", "25", 271360, width=1440, level=40)),
        ("C.6 1920x1080", level(xavc.HD_INTRA, "0401020201323104", "25", 559104, level=51), level(xavc.HD_INTRA, "0401020201323104", "25", 559104, level=50)),
        ("C.8 2048x1080 (*1)", level(xavc.UHD_INTRA, "0401020201323001", "50", 462848, width=2048, level=50), level(xavc.UHD_INTRA, "0401020201323001", "59.94", 462848, width=2048, level=50)),
        ("C.8 3840x2160 (*2)", level(xavc.UHD_INTRA, "0401020201323001", "29.97", 1250304, width=3840, height=2160, level=52), level(xavc.UHD_INTRA, "0401020201323001", "50", 1250304, width=3840, height=2160, level=52)),
        ("C.8 4096x2160 (*3)", level(xavc.UHD_INTRA, "0401020201323001", "25", 1250304, width=4096, height=2160, level=52), level(xavc.UHD_INTRA, "0401020201323001", "29.97", 1250304, width=4096, height=2160, level=52))):
    case("Table " + name, bad, good, "rdd32:C", "is not a level of Table")


# --- XAVC Long GOP
def long_gop(rate, coding="0401020201316001", interlaced=False, **sps):
    sps = {"constraints": 0, "level": 42, "refs": 4, "bit_rates": (50000000,), **sps}
    parsed = avc.parse_sps(sps_nal(frame_only=0 if interlaced else 1, **sps))
    profile = xavc.xavc_profile(bytes.fromhex(coding), parsed.width)
    return lambda rep: xavc._check_operating_point(rep, xavc.Stream([], [parsed], []), profile, bytes.fromhex(coding), interlaced, RATES[rate], False)


HD720, UHD52 = dict(width=1280, height=720), dict(width=3840, height=2160, level=51)
hd = long_gop("25")
for rate, interlaced, rates in (("25", True, (25, 35, 50)), ("29.97", True, (25, 35, 50)), ("23.98", False, (25, 35, 50)), ("25", False, (25, 35, 50)),
                                ("29.97", False, (25, 35, 50)), ("50", False, (35, 50)), ("59.94", False, (35, 50))):
    for mbit in rates:
        case("Table C.9 1920x1080 %s at %d Mbit/s" % (rate, mbit), long_gop(rate, interlaced=interlaced, bit_rates=(80000064,)),
             long_gop(rate, interlaced=interlaced, bit_rates=(mbit * 1000000,)), "rdd32:C.2", "the maximum of Table C.9 is 80 Mbit/s")
for rate in ("50", "59.94"):
    case("Table C.9 1280x720 at " + rate, long_gop(rate, bit_rates=(50000064,), **HD720), long_gop(rate, **HD720), "rdd32:C.2", "is 50 Mbit/s")
    case("Table C.11 at " + rate, long_gop(rate, bit_rates=(100000000,), **UHD52), long_gop(rate, bit_rates=(140000000, 200000000), **UHD52), "rdd32:C.2", "has 140, 200 Mbit/s", "WARN")
    case("Table C.10 at " + rate, long_gop(rate, "0401020201314001", chroma=1, depth=8, profile=100, bit_rates=(300000064,), **UHD52),
         long_gop(rate, "0401020201314001", chroma=1, depth=8, profile=100, bit_rates=(300000000,), **UHD52), "rdd32:C.2", "is 300 Mbit/s")
for rate in ("23.98", "25", "29.97"):
    case("Table C.11 at " + rate, long_gop(rate, bit_rates=(240000064,), **UHD52), long_gop(rate, bit_rates=(100000000, 140000000, 200000000), **UHD52), "rdd32:C.2", "is 240 Mbit/s")
    case("Table C.10 at " + rate, long_gop(rate, "0401020201314001", chroma=1, depth=8, profile=100, bit_rates=(188000064,), **UHD52),
         long_gop(rate, "0401020201314001", chroma=1, depth=8, profile=100, bit_rates=(150000000,), **UHD52), "rdd32:C.2", "is 188 Mbit/s")
case("25 Mbit/s at 50p", long_gop("50", bit_rates=(25000000,)), hd, "rdd32:C.2", "has 35, 50 Mbit/s", "WARN")
case("1920x1080 at 24p", long_gop("24"), hd, "rdd32:C.2", "no operating point in Table C.9")
case("1280x720 at 25p", long_gop("25", **HD720), hd, "rdd32:C.2", "no operating point in Table C.9")
case("1440x1080", long_gop("25", width=1440), hd, "rdd32:C.2", "no operating point in Table C.9")
case("4:2:0 in the HD profile", long_gop("25", chroma=1), hd, "rdd32:C.2", "no operating point in Table C.9")
case("High profile with the 4:2:2 label", long_gop("25", chroma=1, depth=8, profile=100, bit_rates=(100000000,), **UHD52), hd, "rdd32:6.2", "with profile_idc 100")
case("High profile in HD", long_gop("25", profile=100), hd, "rdd32:C", "profile_idc 100, Table C.12 gives 122")
case("Table C.13", long_gop("50", width=1280, height=720, level=50), long_gop("50", width=1280, height=720, level=42), "rdd32:C", "is not a level of Table C.13")
case("Table C.15", long_gop("25", bit_rates=(100000000,), width=3840, height=2160, level=52), long_gop("50", bit_rates=(200000000,), width=3840, height=2160, level=52),
     "rdd32:C", "is not a level of Table C.15")
expect("without HRD parameters", findings(long_gop("25", bit_rates=())).unread, {"RDD 32": "the bit rate, the AVC stream has no HRD parameters"})

# --- 5.4.1 and Table D.7
LONG_SPS = dict(constraints=0, refs=4, bit_rates=(50000000,))
GOP = [unit(sps_nal(**LONG_SPS), PPS_NAL, slice_nal("I", True)), unit(slice_nal("P")), unit(slice_nal("B")), unit(slice_nal("B"))]
OPEN_GOP = [unit(sps_nal(**LONG_SPS), PPS_NAL, RECOVERY, slice_nal("I"))] + GOP[1:]
FIELD_SPS = dict(LONG_SPS, frame_only=0)


def field_pair(first, second, *before, parity=(0, 1), idr=False):
    return unit(*before, slice_nal(first, idr, parity[0], 0), slice_nal(second, False, parity[1], 0))


FIELD_GOP = [field_pair("I", "P", sps_nal(**FIELD_SPS), PPS_NAL, idr=True), field_pair("P", "P"), field_pair("B", "B"), field_pair("B", "B")]


def reading(units, profile, interlaced=False):
    return lambda rep: stream_of(units, profile, interlaced, rep)


INTRA = [coded(1000, **HD)] * 3
case("Intra picture that is not IDR", reading(INTRA + [coded(1000, False, **HD)], xavc.HD_INTRA), reading(INTRA, xavc.HD_INTRA), "rdd32:5.4.1", "not an IDR picture")
case("Intra without parameter sets", reading(INTRA + [unit(slice_nal("I", True))] * 2, xavc.HD_INTRA), reading(INTRA, xavc.HD_INTRA), "rdd32:D.7",
     "Picture Element 3 and 1 more: no sequence and picture parameter sets")
case("Intra without a picture parameter set", reading([coded(1000, parameters=(), **HD)], xavc.UHD_INTRA), reading(INTRA, xavc.HD_INTRA), "rdd32:D.7", "in every access unit")
case("a Picture Element without a picture", reading(INTRA + [DELIMITER], xavc.HD_INTRA), reading(INTRA, xavc.HD_INTRA), "rdd32:5.4.1", "no AVC picture")
case("GOP without parameter sets", reading(GOP + [unit(RECOVERY, slice_nal("I"))], xavc.HD_LONG), reading(GOP + OPEN_GOP, xavc.HD_LONG), "rdd32:D.7", "in the first access unit of a GOP")
case("interlaced Long GOP with frames", reading([unit(sps_nal(**FIELD_SPS), PPS_NAL, slice_nal("I", True, frame_only=0))], xavc.HD_LONG, True), reading(FIELD_GOP, xavc.HD_LONG, True),
     "rdd32:5.4.1", "not a complementary field pair")
case("two fields of the same parity", reading(FIELD_GOP + [field_pair("P", "P", parity=(1, 1))], xavc.HD_LONG, True), reading(FIELD_GOP + [field_pair("P", "P", parity=(1, 0))], xavc.HD_LONG, True),
     "rdd32:5.4.1", "Picture Element 4: not a complementary field pair")
case("fields in a progressive track", reading(FIELD_GOP, xavc.HD_LONG), reading(GOP, xavc.HD_LONG), "rdd32:5.4.1", "field pictures with a progressive Frame Layout")
expect("nothing to read", stream_of([DELIMITER], xavc.HD_INTRA, False), None)


# --- Tables D.3 and D.5
def u32(value):
    return struct.pack(">I", value)


def picture_items(width=1920, layout=0, stored=1088, height=1080, signal=4, lines=(42, 0), aspect=(16, 9), vertical=1, siting=0, depth=10, levels=(64, 940, 897)):
    items = {tag: u32(value) for tag, value in {0x3203: width, 0x3202: stored, 0x3205: width, 0x3204: height, 0x3209: width, 0x3208: height, 0x3302: 2, 0x3308: vertical,
                                                 0x3301: depth, 0x3304: levels[0], 0x3305: levels[1], 0x3306: levels[2]}.items()}
    items.update({tag: u32(0) for tag in (0x3206, 0x3207, 0x320A, 0x320B, 0x3211, 0x3213, 0x3214)})
    items.update({0x320C: bytes([layout]), 0x3215: bytes([signal]), 0x3303: bytes([siting]), 0x320D: struct.pack(">IIii", 2, 4, *lines), 0x320E: struct.pack(">II", *aspect)})
    return items


FULL_LEVELS = (16, 235, 225)
PICTURES = {  # the columns of Tables D.3 and D.5
    "1440x1080i": (xavc.HD_INTRA, dict(width=1440, chroma=1, profile=110, frame_only=0), dict(width=1440, layout=1, stored=544, height=540, lines=(21, 584), vertical=2, siting=6)),
    "1440x1080p": (xavc.HD_INTRA, dict(width=1440, chroma=1, profile=110), dict(width=1440, vertical=2, siting=6)),
    "1280x720p": (xavc.HD_INTRA, HD720, dict(width=1280, stored=720, height=720, signal=5, lines=(26, 0))),
    "1920x1080i": (xavc.HD_INTRA, dict(frame_only=0), dict(layout=1, stored=544, height=540, lines=(21, 584))),
    "1920x1080p": (xavc.HD_INTRA, {}, {}),
    "2048x1080p": (xavc.UHD_INTRA, dict(width=2048), dict(width=2048, signal=0, aspect=(256, 135))),
    "3840x2160p": (xavc.UHD_INTRA, UHD52, dict(width=3840, stored=2160, height=2160, signal=0)),
    "4096x2160p": (xavc.UHD_INTRA, dict(width=4096, height=2160), dict(width=4096, stored=2160, height=2160, signal=0, aspect=(256, 135))),
    "Long GOP 1920x1080i": (xavc.HD_LONG, dict(frame_only=0), dict(layout=1, stored=544, height=540, lines=(21, 584))),
    "Long GOP 3840x2160 4:2:0": (xavc.UHD_LONG, dict(UHD52, chroma=1, depth=8, profile=100),
                                 dict(width=3840, stored=2160, height=2160, signal=0, vertical=2, siting=6, depth=8, levels=FULL_LEVELS)),
}


def described(name, changes=(), **sps):
    profile, shape, items = PICTURES[name]
    return lambda rep: xavc._check_picture_descriptor(rep, {**picture_items(**items), **dict(changes)}, profile, avc.parse_sps(sps_nal(**{**shape, **sps})))


for name, (profile, _, items) in PICTURES.items():
    table = "rdd32:" + xavc.TABLES[profile].picture
    whole = picture_items(**items)
    for tag, text in ((0x3202, "Stored Height"), (0x3204, "Sampled Height"), (0x3208, "Display Height"), (0x3205, "Sampled Width"), (0x3209, "Display Width"),
                      (0x3206, "Sampled X Offset"), (0x320B, "Display Y Offset"), (0x3211, "Image Alignment Offset"), (0x3302, "Horizontal Subsampling"),
                      (0x3308, "Vertical Subsampling"), (0x3301, "Component Depth"), (0x3304, "Black Ref Level"), (0x3305, "White Ref Level"), (0x3306, "Color Range")):
        value = struct.unpack(">I", whole[tag])[0]
        case("%s: %s" % (name, text), described(name, {tag: u32(value + 1)}), described(name), table, "%s is %d, shall be %d" % (text, value + 1, value))
    for tag, text in ((0x3215, "Signal Standard"), (0x3303, "Color Siting")):
        case("%s: %s" % (name, text), described(name, {tag: b"\x01"}), described(name), table, text + " is 1")
    case(name + ": Video Line Map", described(name, {0x320D: struct.pack(">IIii", 2, 4, 1, 0)}), described(name), table, "Video Line Map is")
    case(name + ": Aspect Ratio", described(name, {0x320E: struct.pack(">II", 4, 3)}), described(name), table, "Aspect Ratio is 4/3")
case("stored width of another picture size", described("1920x1080p", width=1440), described("1920x1080p"), "rdd32:D.3", "are not in the table for pictures of 1440x1080")
case("4K with fields", described("3840x2160p", {0x320C: b"\x01"}), described("3840x2160p"), "rdd32:D.3", "Frame Layout 1 are not in the table")
case("bit depth of the pictures", described("1920x1080p", depth=8), described("1920x1080p"), "rdd32:D.3", "the pictures have 8 bits, shall have 10")


# --- Tables D.4 and D.6
class View:
    def __init__(self, values):
        self.values = {xavc.AVC_ITEMS[name]: value for name, value in values.items()}

    def get(self, ul):
        return self.values.get(ul)


WIDTHS = {"Maximum GOP Size": 2, "Maximum B-Picture Count": 2, "Maximum Bitrate": 4, "Average Bitrate": 4}


def sub_descriptor(profile, units, values, interlaced=False, rate="25", cbe=True):
    def run(rep):
        view = View({name: value.to_bytes(WIDTHS.get(name, 1), "big") for name, value in values.items() if value is not None})
        xavc._check_sub_descriptor(rep, view, profile, stream_of(units, profile, interlaced), interlaced, RATES[rate], cbe)
    return run


INTRA_VALUES = {"Constant B Picture Flag": 1, "Coded Content Kind": 1, "Closed GOP Indicator": 1, "Identical GOP Indicator": 1, "Maximum GOP Size": 1,
                "Maximum B-Picture Count": 0, "Maximum Bitrate": 1000 * 25 * 8, "Profile": 122, "Profile Constraint": 0x10, "Level": 41, "Decoding Delay": 0,
                "Maximum Ref Frames": 0, "Sequence Parameter Set Flag": 0xA0, "Picture Parameter Set Flag": 0xA0}
LONG_VALUES = {"Constant B Picture Flag": 0, "Coded Content Kind": 1, "Closed GOP Indicator": 0, "Identical GOP Indicator": 0, "Maximum GOP Size": 4,
               "Maximum B-Picture Count": 2, "Maximum Bitrate": 50000000, "Profile": 122, "Profile Constraint": 0, "Level": 41, "Decoding Delay": 2,
               "Maximum Ref Frames": 4, "Sequence Parameter Set Flag": 0x30, "Picture Parameter Set Flag": 0x30}
FIELD_VALUES = {**LONG_VALUES, "Coded Content Kind": 2, "Maximum GOP Size": 8, "Maximum B-Picture Count": 4, "Decoding Delay": 4}


def intra(units=tuple(INTRA), profile=xavc.HD_INTRA, cbe=True, interlaced=False, rate="25", **changes):
    return sub_descriptor(profile, list(units), {**INTRA_VALUES, **{k.replace("_", " "): v for k, v in changes.items()}}, interlaced, rate, cbe)


def long_values(units=tuple(GOP + GOP), interlaced=False, base=LONG_VALUES, **changes):
    changes = {k.replace("_", " ").replace("B Picture Count", "B-Picture Count"): v for k, v in changes.items()}
    return sub_descriptor(xavc.HD_LONG, list(units), {**base, **changes}, interlaced, cbe=False)


for name, value in (("Constant B Picture Flag", 0), ("Coded Content Kind", 3), ("Closed GOP Indicator", 0), ("Identical GOP Indicator", 0), ("Maximum GOP Size", 2),
                    ("Maximum B-Picture Count", 1), ("Decoding Delay", 1), ("Maximum Ref Frames", 1), ("Profile", 110), ("Level", 42), ("Profile Constraint", 0)):
    case("Table D.4 " + name, sub_descriptor(xavc.HD_INTRA, INTRA, {**INTRA_VALUES, name: value}), intra(), "rdd32:D.4", "AVC %s is %d, shall be" % (name, value))
FIELD_INTRA = [coded(1000, frame_only=0, **HD)]
case("Table D.4 Coded Content Kind, interlaced", intra(FIELD_INTRA, interlaced=True), intra(FIELD_INTRA, interlaced=True, Coded_Content_Kind=3), "rdd32:D.4", "Coded Content Kind is 1, shall be 3")
for flag in ("Sequence", "Picture"):
    name = flag + "_Parameter_Set_Flag"
    case("Table D.4 " + flag, intra(**{name: 0xB0}), intra(**{name: 0x50}), "rdd32:D.4", "AVC %s Parameter Set Flag is b0h, the table gives a0h or 50h" % flag)
    case("Table D.4 constancy, " + flag, intra(**{name: 0x20}), intra(), "rdd32:D.4", "AVC %s Parameter Set Flag is 20h" % flag, "WARN")
uhd_flags = dict(profile=xavc.UHD_INTRA, Sequence_Parameter_Set_Flag=0x20, Picture_Parameter_Set_Flag=0x20)
case("Table D.4, 4K", intra(**{**uhd_flags, "Sequence_Parameter_Set_Flag": 0x30}), intra(**uhd_flags), "rdd32:D.4", "is 30h, the table gives 20h or 10h")
case("reference frames in the stream", intra([coded(1000, refs=1, **HD)], Maximum_Ref_Frames=1), intra(), "rdd32:D.4", "max_num_ref_frames of the stream is 1")
case("constraint flags of the stream", intra([coded(1000, constraints=0x50, **HD)], Profile_Constraint=0x50), intra(), "rdd32:D.4", "constraint_set flags of the stream are 50h")
other = [coded(1000, **HD), coded(1000, scaling=True, **HD)]
case("parameter sets that change", intra(other), intra(other, **uhd_flags), "rdd32:D.7", "the parameter sets of the stream change")
case("no Maximum Bitrate", intra(Maximum_Bitrate=None), intra(), "rdd32:D.4", "no AVC Maximum Bitrate", "WARN")
case("Maximum Bitrate of a CBG stream", intra(Maximum_Bitrate=1), intra(rate="29.97", Maximum_Bitrate=1000 * 30 * 8), "rdd32:D.4", "AVC Maximum Bitrate is 1, not the coded frame size", "WARN")
case("Maximum Bitrate of a VBR stream", intra(cbe=False), intra(cbe=False, Maximum_Bitrate=1250304 * 25 * 8), "rdd32:D.4", "not the coded frame size", "WARN")
with_hrd = [coded(1000, bit_rates=(100000000, 90000000), **HD)]
case("Maximum Bitrate and the HRD", intra(with_hrd), intra(with_hrd, Maximum_Bitrate=100000000), "rdd32:D.4", "the HRD parameters of the stream have 100000000")

for name, value in (("Coded Content Kind", 2), ("Maximum B-Picture Count", 4), ("Decoding Delay", 3), ("Maximum Ref Frames", 3)):
    case("Table D.6 " + name, sub_descriptor(xavc.HD_LONG, GOP, {**LONG_VALUES, name: value}, cbe=False), long_values(), "rdd32:D.6", "AVC %s is %d, shall be" % (name, value))
fields = long_values(FIELD_GOP * 2, True, FIELD_VALUES)
for name, value in (("Coded Content Kind", 1), ("Maximum B-Picture Count", 7), ("Decoding Delay", 5)):
    case("Table D.6, interlaced, " + name, sub_descriptor(xavc.HD_LONG, FIELD_GOP, {**FIELD_VALUES, name: value}, True, cbe=False), fields, "rdd32:D.6", "AVC %s is %d, shall be" % (name, value))
case("Table D.6 Constant B", long_values(Constant_B_Picture_Flag=1), long_values(), "rdd32:D.6", "Constant B Picture Flag is TRUE", "WARN")
case("Table D.6 Sequence Parameter Set Flag", long_values(Sequence_Parameter_Set_Flag=0x20), long_values(), "rdd32:D.6", "is 20h, the table gives 30h")
case("Table D.6 Picture Parameter Set Flag", long_values(Picture_Parameter_Set_Flag=0x20), long_values([unit(sps_nal(**LONG_SPS), PPS_NAL, slice_nal("I", True))] * 2, Picture_Parameter_Set_Flag=0x20),
     "rdd32:D.7", "some have no picture parameter set")
case("GOP size of the stream", long_values(Maximum_GOP_Size=3), long_values(), "rdd32:D.6", "the stream has I pictures 4 frames apart")
case("B pictures of the stream", long_values(Maximum_B_Picture_Count=1), long_values(), "rdd32:D.6", "the stream has 2 B pictures in a row")
case("B fields of the stream", long_values(FIELD_GOP, True, FIELD_VALUES, Maximum_B_Picture_Count=2), fields, "rdd32:D.6", "the stream has 4 B pictures in a row")
silent = [unit(sps_nal(**dict(LONG_SPS, bit_rates=())), PPS_NAL, slice_nal("I", True))]
case("Maximum Bitrate without HRD", long_values(silent), long_values(silent, Maximum_Bitrate=None, Average_Bitrate=1), "rdd32:D.6", "no HRD parameters with its value")
case("no bit rate", long_values(silent, Maximum_Bitrate=None), long_values(silent, Maximum_Bitrate=None, Average_Bitrate=1), "rdd32:D.6", "one of them should be present", "WARN")

# --- check_xavc on the sets of a file
KEY = bytes.fromhex("060e2b34010201010d01030115010500")
SUB_TAG, UL_TAGS = 0xFFFF, {}
for n, ul in enumerate([bytes.fromhex("060e2b34010101090601010406100000")] + list(xavc.AVC_ITEMS.values())):
    UL_TAGS[ul[:7] + ul[8:]] = SUB_TAG - n


def batch(*uids):
    return struct.pack(">II", len(uids), 16) + b"".join(uids)


def whole_file(coding="0401020201323104", units=tuple(INTRA), number=0x15010500, **avc_values):
    ids = [bytes([n]) * 16 for n in range(1, 8)]
    names = list(xavc.AVC_ITEMS)
    sub = {SUB_TAG - 1 - names.index(name): value.to_bytes(WIDTHS.get(name, 1), "big") for name, value in {**INTRA_VALUES, **avc_values}.items()}
    sets = [(0x23, {0x3C0A: ids[0], 0x2701: b"u" * 32, 0x3F07: u32(2), 0x3F06: u32(1)}),
            (KIND_SOURCE_PACKAGE, {0x3C0A: ids[1], 0x4401: b"u" * 32, 0x4701: ids[2], 0x4403: batch(ids[3])}),
            (0x28, {**picture_items(), 0x3C0A: ids[2], 0x3201: bytes(8) + bytes.fromhex(coding), 0x3006: u32(1), SUB_TAG: batch(ids[4])}),
            (0x3B, {0x3C0A: ids[3], 0x4801: u32(1), 0x4804: u32(number), 0x4B01: struct.pack(">II", 25, 1)}),
            (0x6E, {**sub, 0x3C0A: ids[4]})]
    items, data = elements(units)
    packages = [Package(0, [e._replace(key=KEY)], e.length) for e in items]
    return lambda rep: xavc.check_xavc(rep, sets, UL_TAGS, {2: packages}, data, True)


rep = findings(whole_file())
expect("a file: only its coded frame size", {i[1] for i in rep.items if i[0] == "ERROR"}, {"rdd32:C.1"})
expect("a file: the Sub Descriptor is read", any(i[1] == "rdd32:D.4" for i in findings(whole_file(Level=42)).items), True)
expect("a file with another label", findings(whole_file("0401020201322001")).items, [])
expect("an element without a Track", findings(whole_file(number=0x15010501)).items, [])
expect("a file without readable pictures", findings(whole_file(units=(DELIMITER,))).unread, {"RDD 32": "a Picture Element without readable AVC pictures"})


# --- B.8.4: Data Items
def anc(wrapping=1, coding=4, payload=8):
    """One ANC Packet: DID, SDID, DC and user data, padded to payload bytes."""
    words = bytes([0x41, 0x05, 2, 1, 2])
    return struct.pack(">HHBBHII", 1, 9, wrapping, coding, len(words), payload, 1) + words.ljust(payload, b"\0")


def data_items(*items):
    """items: (value, bytes with the Fill)."""
    data, packages = b"", []
    for value, size in items:
        packages.append(Package(0, [Element(bytes(12) + b"\x17\x01\x02\x01", 0, size, 0, len(data), len(value), [])], size))
        data += value
    return lambda rep: r32._check_data_items(rep, packages, data)


one = data_items((anc(), 512), (anc(), 512))
case("Data Item size", data_items((anc(), 12288)), data_items((anc(), 11776)), "rdd32:B.8.4", "Data Item of more than 11776 bytes")
case("Data Item off the grid", data_items((anc(), 600)), one, "rdd32:B.8.4", "not a multiple of 512")
case("Data Items of two sizes", data_items((anc(), 512), (anc(), 1024)), one, "rdd32:B.8.4", "Content Package 1: Data Item with its Fill that differs in size")
case("Payload Byte Array padding", data_items((anc(payload=5), 512)), one, "rdd32:B.8.4", "not padded to 4 bytes")
case("HANC", data_items((anc(wrapping=0x11), 512)), one, "rdd32:B.8.4", "not the typical settings", "WARN")
case("chroma samples", data_items((anc(coding=5), 512)), one, "rdd32:B.8.4", "Payload Sample Coding 5, not the typical settings", "WARN")
case("a cut ANC element", data_items((anc()[:12], 512)), one, "rdd32:B.8.4", "ends inside an ANC Packet")


# --- 7.3 and 7.4.2: places of the index and of the metadata
def part(kind, body=0, status=4, offset=0, footer=9000):
    return {"kind": kind, "status": status, "body_sid": body, "offset": offset, "base": 0, "footer": footer}


def places(kinds, segments, eubc=0):
    """kinds: (Partition kind, has essence). segments: the partition of each segment."""
    return lambda rep: r32._check_index_places(rep, [part(kind, 2 if essence else 0) for kind, essence in kinds], [(n, {"eubc": eubc}) for n in segments])


MULTIPLE = ((2, 0), (3, 1), (3, 1), (3, 0), (4, 0))
multiple = places(MULTIPLE, (2, 3))
case("VBE index in the header", places(((2, 1), (4, 0)), (1,)), places(((2, 1), (4, 0)), (0, 0, 1)), "rdd32:7.4.2", "in the Header Partition without an Index Table Segment there")
case("index in the first Body Partition", places(MULTIPLE, (1, 2, 3)), multiple, "rdd32:7.4.2", "in the first Body Partition")
case("Body Partition without index", places(MULTIPLE, (3,)), places(MULTIPLE, (2, 3, 4, 4)), "rdd32:7.4.2", "0 Index Table Segments, shall be one")
case("Body Partition with two segments", places(MULTIPLE, (2, 3, 3)), multiple, "rdd32:7.4.2", "2 Index Table Segments, shall be one")
case("only one Body Partition", places(((2, 0), (3, 1), (4, 0)), (2,)), multiple, "rdd32:7.4.2", "only one Body Partition")
expect("a CBE index is not a VBE one", findings(places(MULTIPLE, (0,), 512)).items, [])

MATERIAL = bytes.fromhex("060e2b34025301010d01010101013600")


def open_file(header_status=1, footer_offset=0, footer_status=4, methods=(15, 3), footer_kind=4):
    data, klvs = b"", []
    for at, method in zip((100, 9100), methods):
        value = struct.pack(">HH", 0x4401, 32) + bytes(11) + bytes([0x20 | method]) + bytes(20)
        klvs.append((at, MATERIAL, len(data), len(value)))
        data += value
    partitions = [part(2, status=header_status, footer=footer_offset), part(3, 2, 3, 1000), part(footer_kind, status=footer_status, offset=9000)]
    return lambda rep: r32._check_open_header(rep, partitions, klvs, data)


case("Header Partition status", open_file(2, 9000), open_file(4, 9000, methods=(3, 3)), "rdd32:7.1", "Header Partition is closed incomplete")
case("Footer Partition in an open header", open_file(footer_offset=9000), open_file(), "rdd32:7.3.1.2", "on-the-fly generation gives 0", "WARN")
case("open footer", open_file(footer_status=2), open_file(), "rdd32:7.3.1.2", "without a closed complete Footer Partition")
case("no footer", open_file(footer_kind=3), open_file(), "rdd32:7.3.1.2", "without a closed complete Footer Partition")
case("UMID of the open header", open_file(methods=(3, 3)), open_file(), "rdd32:7.3.1.2", "3h in the open Header Partition", "WARN")
case("UMID of the footer", open_file(methods=(15, 15)), open_file(), "rdd32:7.3.1.2", "Fh in the Footer Partition", "WARN")

INDEX_KEY = bytes.fromhex("060e2b34025301010d01020101100100")


def index_items(*tags, entry_len=15):
    value = b"".join(struct.pack(">HHI", tag, 4, 0) for tag in tags)
    segment = {"eubc": 0, "entries": b"x", "entry_len": entry_len, "slice_count": 1}
    return lambda rep: r32._check_index_items(rep, [(0, segment)], [(0, INDEX_KEY, 0, len(value))], value)


case("index properties after the arrays", index_items(0x3F0B, 0x3F09, 0x3F0E, 0x3F0A), index_items(0x3F0B, 0x3F0E, 0x3F09, 0x3F0A), "rdd32:7.4.1", "properties after its arrays", "WARN")
case("Pos Table in the entries", index_items(0x3F0A, entry_len=23), index_items(0x3F0A), "rdd32:7.4.2", "Index Entries with a Pos Table", "WARN")
expect("a cut index segment", findings(lambda rep: r32._check_index_items(rep, [], [(0, INDEX_KEY, 0, 3)], b"\x3f\x0b\0")).items, [])

if failures:
    print("\n".join(failures))
    print("%d findings differ in %d checks" % (len(failures), count))
    sys.exit(1)
print("%d XAVC checks passed" % count)
