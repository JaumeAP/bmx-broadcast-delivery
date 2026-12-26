# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The XAVC pictures of SMPTE RDD 32:2017 for mxf_rdd32.py: the AVC stream of each Picture Element (5.4.1), the operating
points of Annex C and the picture descriptor values of Annex D."""

import struct
from collections import namedtuple
from fractions import Fraction

from mxf_avc import B, I, coded_frame_size, parse_sps, read_access_unit
from mxf_essence import track_descriptors
from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items
from mxf_mpeg import KIND_AVC_SUB_DESCRIPTOR, _sub_descriptors
from mxf_sdticp import Faults

# units: [AccessUnit]. sps: the different SequenceParameters of the stream. sizes: the coded frame sizes of C.1.1
Stream = namedtuple("Stream", "units sps sizes")

RATE_NAMES = {Fraction(24000, 1001): "23.98", Fraction(24): "24", Fraction(25): "25", Fraction(30000, 1001): "29.97",
              Fraction(50): "50", Fraction(60000, 1001): "59.94"}
# The columns of the tables. An interlaced format has the name of its field rate.
NTSC, PAL = ("59.94i", "23.98p", "29.97p"), ("50i", "25p")
FULL = ("23.98p", "24p", "25p", "29.97p", "50p", "59.94p")
UHD = tuple(f for f in FULL if f != "24p")
HD_INTRA, UHD_INTRA, HD_LONG, UHD_LONG = "XAVC HD Intra", "XAVC 4K Intra", "XAVC HD", "XAVC 4K"

# Picture Essence Coding, bytes 9 to 16: Tables 2 to 5
RP2027 = bytes.fromhex("040102020132")
RP2027_CLASSES = {0x21: 50, 0x31: 100, 0x32: 200}  # byte 15
RP2027_FORMATS = {  # byte 16
    1: ("59.94i",), 2: ("50i",), 3: ("23.98p", "29.97p", "59.94p"), 4: ("25p", "50p"), 8: ("59.94p",), 9: ("50p",),
}
INTRA_UNCONSTRAINED = bytes.fromhex("0401020201323001")
LONG_422, LONG_420 = bytes.fromhex("0401020201316001"), bytes.fromhex("0401020201314001")

# Tables C.2 to C.4: (width, class) -> [(coded frame size, formats)]
INTRA_POINTS = {
    (1280, 100): ((230912, ("59.94p",)), (279040, ("50p",))),
    (1440, 50): ((223232, NTSC), (271360, PAL)),
    (1920, 100): ((462848, NTSC + ("59.94p",)), (559104, PAL + ("50p",))),
    (1920, 200): ((943104, NTSC + ("59.94p",)), (1134592, PAL + ("50p",))),
    (2048, 100): ((462848, FULL),),
    (3840, 300): ((1250304, UHD),),
    (3840, 480): ((1999872, UHD),),
    (4096, 300): ((1250304, FULL),),
    (4096, 480): ((1999872, FULL),),
}
# Tables C.9 to C.11: (width, chroma_format_idc) -> [(formats, maximum bit rate, predefined bit rates)], in Mbit/s
LONG_POINTS = {
    (1280, 2): ((("50p", "59.94p"), 50, (50,)),),
    (1920, 2): ((("50i", "59.94i", "23.98p", "25p", "29.97p"), 80, (25, 35, 50)), (("50p", "59.94p"), 80, (35, 50))),
    (3840, 1): ((("23.98p", "25p", "29.97p"), 188, ()), (("50p", "59.94p"), 300, ())),
    (3840, 2): ((("23.98p", "25p", "29.97p"), 240, (100, 140, 200)), (("50p", "59.94p"), 300, (140, 200))),
}
# Tables C.6, C.8, C.13 and C.15: width -> level_idc -> the lowest frame rate that may use it
ALL_HD_LEVELS = {40: 0, 41: 0, 42: 0, 50: 0}
UHD_LEVELS = {2048: {42: 0, 50: 59}, 3840: {51: 0, 52: 50}, 4096: {51: 0, 52: 29}}
LEVELS = {
    HD_INTRA: {1280: {40: 0, 41: 0}, 1440: {40: 0}, 1920: ALL_HD_LEVELS},
    UHD_INTRA: UHD_LEVELS,
    HD_LONG: {1280: {40: 0, 41: 0, 42: 0}, 1440: ALL_HD_LEVELS, 1920: ALL_HD_LEVELS},
    UHD_LONG: UHD_LEVELS,
}
HEIGHTS = {1280: 720, 1440: 1080, 1920: 1080, 2048: 1080, 3840: 2160, 4096: 2160}
# The tables of each XAVC profile: profile_idc, level_idc, operating points, picture descriptor and Sub Descriptor values
Tables = namedtuple("Tables", "profiles levels points picture avc")
TABLES = {
    HD_INTRA: Tables("C.5", "C.6", "C.2", "D.3", "D.4"),
    UHD_INTRA: Tables("C.7", "C.8", "C.3 and C.4", "D.3", "D.4"),
    HD_LONG: Tables("C.12", "C.13", "C.9", "D.5", "D.6"),
    UHD_LONG: Tables("C.14", "C.15", "C.10 and C.11", "D.5", "D.6"),
}

# Tables D.3 and D.5: (Stored Width, Frame Layout) -> Stored Height, Sampled and Display Height, Signal Standard, Video Line Map
RASTERS = {
    (1280, 0): (720, 720, 5, (26, 0)),
    (1440, 1): (544, 540, 4, (21, 584)), (1440, 0): (1088, 1080, 4, (42, 0)),
    (1920, 1): (544, 540, 4, (21, 584)), (1920, 0): (1088, 1080, 4, (42, 0)),
    (2048, 0): (1088, 1080, 0, (42, 0)),
    (3840, 0): (2160, 2160, 0, (42, 0)),
    (4096, 0): (2160, 2160, 0, (42, 0)),
}
ZERO_ITEMS = {0x3206: "Sampled X Offset", 0x3207: "Sampled Y Offset", 0x320A: "Display X Offset", 0x320B: "Display Y Offset",
              0x3211: "Image Alignment Offset", 0x3213: "Image Start Offset", 0x3214: "Image End Offset"}
REFERENCE_LEVELS = {8: (16, 235, 225), 10: (64, 940, 897)}  # Component Depth -> Black, White, Color Range
AVC_ITEMS = {name: bytes.fromhex("060e2b340101010e0401060601%02x0000" % byte) for name, byte in (  # ST 381-3 Table 5
    ("Constant B Picture Flag", 0x03), ("Coded Content Kind", 0x04), ("Closed GOP Indicator", 0x06), ("Identical GOP Indicator", 0x07),
    ("Maximum GOP Size", 0x08), ("Maximum B-Picture Count", 0x09), ("Profile", 0x0A), ("Maximum Bitrate", 0x0B),
    ("Profile Constraint", 0x0C), ("Level", 0x0D), ("Decoding Delay", 0x0E), ("Maximum Ref Frames", 0x0F),
    ("Sequence Parameter Set Flag", 0x10), ("Picture Parameter Set Flag", 0x11), ("Average Bitrate", 0x14))}


def check_xavc(rep, sets, ul_tags, containers, data, cbe):
    """cbe: the file has a CBE index table (7.3.1.1), so Intra CBG pictures."""
    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    descriptors = track_descriptors(sets)
    for sid, packages in sorted(containers.items()):
        for key in sorted({e.key for package in packages for e in package.elements if e.key[12] == 0x15 and e.key[14] == 0x05}):
            found = descriptors.get((sid, int.from_bytes(key[12:16], "big")))
            if found is None:
                continue
            _, items, rate = found
            coding = bytes(items.get(0x3201, b""))[8:]
            profile = xavc_profile(coding, int.from_bytes(items.get(0x3203, b""), "big"))
            if profile is None:
                continue  # an error of mxf_rdd32.py
            interlaced = items.get(0x320C, b"\0") != b"\0"
            elements = [e for package in packages for e in package.elements if e.key == key]
            stream = read_stream(rep, elements, data, profile, interlaced)
            if stream is None:
                rep.not_read("RDD 32", "a Picture Element without readable AVC pictures")
                continue
            _check_operating_point(rep, stream, profile, coding, interlaced, rate, cbe)
            _check_picture_descriptor(rep, items, profile, stream.sps[0])
            for kind, sub in _sub_descriptors(items, by_uid, ul_tags):
                if kind == KIND_AVC_SUB_DESCRIPTOR:
                    _check_sub_descriptor(rep, _Items(sub, ul_tags), profile, stream, interlaced, rate, cbe)


def xavc_profile(coding, width):
    """The XAVC profile of a Picture Essence Coding label (bytes 9 to 16) of Tables 2 to 5."""
    if coding == INTRA_UNCONSTRAINED:
        return UHD_INTRA if width > 1920 else HD_INTRA  # not the label of Table 2: an error of _check_intra_point
    if coding[:6] == RP2027 and coding[6] in RP2027_CLASSES and coding[7] in RP2027_FORMATS:
        return HD_INTRA
    if coding in (LONG_422, LONG_420):
        return UHD_LONG if width > 1920 or coding == LONG_420 else HD_LONG
    return None


def is_intra(profile):
    return profile in (HD_INTRA, UHD_INTRA)


def format_name(rate, interlaced):
    """The column of the tables of Annex C, for example 25p or 50i."""
    return RATE_NAMES.get(rate * 2 if rate and interlaced else rate, str(rate)) + ("i" if interlaced else "p")


def read_stream(rep, elements, data, profile, interlaced):
    """5.4.1: an XAVC Intra picture is an IDR picture; an interlaced XAVC Long GOP Picture Element is a complementary field pair.
    Table D.7: the place of the parameter sets."""
    intra = is_intra(profile)
    faults = Faults("Picture Element")
    units, parameters, sizes = [], [], []
    in_force = None
    for n, element in enumerate(elements):
        end = min(element.vpos + element.length, len(data))
        unit = read_access_unit(data, element.vpos, end, in_force)
        if unit is None:
            faults.add("error", "rdd32:5.4.1", n, "no AVC picture with its sequence parameter set")
            continue
        for nal in unit.sps:
            in_force = next((p for p in parameters if p.raw == nal), None)
            if in_force is None:
                in_force = parse_sps(nal)
                parameters.append(in_force)
        units.append(unit)
        sizes.append(coded_frame_size(data, element.vpos, end))
        if intra:
            if not unit.idr:
                faults.add("error", "rdd32:5.4.1", n, "not an IDR picture, an XAVC Intra picture shall be one")
            if not (unit.sps and unit.pps):
                faults.add("error", "rdd32:D.7", n, "no sequence and picture parameter sets, XAVC Intra has them in every access unit")
        else:
            if unit.random_access and not (unit.sps and unit.pps):
                faults.add("error", "rdd32:D.7", n, "no sequence and picture parameter sets in the first access unit of a GOP")
            if interlaced and sorted(unit.fields) != [0, 1]:
                faults.add("error", "rdd32:5.4.1", n, "not a complementary field pair, interlaced XAVC Long GOP shall use field coding")
        if unit.fields and not interlaced:
            faults.add("error", "rdd32:5.4.1", n, "field pictures with a progressive Frame Layout")
    faults.finish(rep)
    return Stream(units, parameters, sizes) if units else None


def _check_operating_point(rep, stream, profile, coding, interlaced, rate, cbe):
    """Annex C, for each sequence parameter set of the stream."""
    tables = TABLES[profile]
    fmt = format_name(rate, interlaced)
    for sps in stream.sps:
        name = "%s %dx%d at %s" % (profile, sps.width, sps.height, fmt)
        levels = LEVELS[profile].get(sps.width)
        if levels is None or sps.height != HEIGHTS[sps.width]:
            rep.error("rdd32:C", "%s: not a picture size of Table %s" % (name, tables.levels))
            continue
        legal = (110, 122) if (profile, sps.width) == (HD_INTRA, 1440) else (100, 122) if profile == UHD_LONG else (122,)
        if sps.profile not in legal:
            rep.error("rdd32:C", "%s: profile_idc %d, Table %s gives %s" % (name, sps.profile, tables.profiles, " or ".join(map(str, legal))))
        if is_intra(profile) and not sps.constraints & 0x10:
            rep.error("rdd32:C", "%s: constraint_set3_flag is 0, so not an Intra profile of Table %s" % (name, tables.profiles))
        if sps.level not in levels or (rate or 0) < levels[sps.level]:
            rep.error("rdd32:C", "%s: level_idc %d is not a level of Table %s for it" % (name, sps.level, tables.levels))
        if is_intra(profile):
            _check_intra_point(rep, stream.sizes, name, profile, coding, sps.width, fmt, cbe)
        else:
            _check_long_point(rep, sps, name, coding, fmt, tables.points)


def _check_intra_point(rep, sizes, name, profile, coding, width, fmt, cbe):
    """C.1.1, Tables C.2 to C.4: the size of the pictures; 6.1, Table 2: the class and the format of an HD label."""
    rp2027_class = RP2027_CLASSES.get(coding[6]) if profile == HD_INTRA else None
    if profile == HD_INTRA:
        if rp2027_class is None or fmt not in RP2027_FORMATS[coding[7]] or (coding[7] >= 8) != (width == 1280):
            rep.error("rdd32:6.1", "%s: Picture Essence Coding %s is not its label in Table 2" % (name, coding.hex()))
        if not cbe:
            rep.error("rdd32:C.1", "%s: no CBE index table, Table C.1 gives CBG compression" % name)
    points = [size for (w, cls), row in INTRA_POINTS.items() for size, formats in row
              if w == width and fmt in formats and rp2027_class in (None, cls)]
    low, high = min(sizes), max(sizes)
    if not points:
        rep.error("rdd32:C.1", "%s: no operating point in Tables C.2 to C.4" % name)
    elif cbe and (low != high or low not in points):
        rep.error("rdd32:C.1", "%s: coded frame size of %s bytes (slice data and padding), Tables C.2 and C.3 give %s" % (
            name, " to ".join(str(n) for n in sorted({low, high})), " or ".join(map(str, points))))
    elif not cbe and high > max(points):
        rep.error("rdd32:C.1", "%s: coded frame size of %d bytes, the maximum of Table C.4 is %d" % (name, high, max(points)))


def _check_long_point(rep, sps, name, coding, fmt, table):
    """C.2.1, Tables C.9 to C.11: BitRate[SchedSelIdx] of the HRD parameters."""
    if (coding == LONG_420) != (sps.profile == 100):
        rep.error("rdd32:6.2", "%s: Picture Essence Coding %s with profile_idc %d" % (name, coding.hex(), sps.profile))
    row = next((r for r in LONG_POINTS.get((sps.width, sps.chroma), ()) if fmt in r[0]), None)
    if row is None:
        rep.error("rdd32:C.2", "%s: no operating point in Table %s" % (name, table))
        return
    _, maximum, predefined = row
    if not sps.bit_rates:
        rep.not_read("RDD 32", "the bit rate, the AVC stream has no HRD parameters")
    for bit_rate in sorted(set(sps.bit_rates)):
        if bit_rate > maximum * 1000000:
            rep.error("rdd32:C.2", "%s: HRD bit rate %d, the maximum of Table %s is %d Mbit/s" % (name, bit_rate, table, maximum))
        elif predefined and bit_rate not in [r * 1000000 for r in predefined]:
            rep.warn("rdd32:C.2", "%s: HRD bit rate %d, Table %s has %s Mbit/s" % (name, bit_rate, table, ", ".join(map(str, predefined))))


def _check_picture_descriptor(rep, items, profile, sps):
    """Tables D.3 and D.5: the values of the picture descriptor, for the Items it has."""
    faults = []

    def item(tag, name, legal):
        if tag in items and int.from_bytes(items[tag], "big") != legal:
            faults.append("%s is %d, shall be %d" % (name, int.from_bytes(items[tag], "big"), legal))

    width, layout = (int.from_bytes(items.get(tag, b""), "big") for tag in (0x3203, 0x320C))
    raster = RASTERS.get((width, layout))
    if raster is None or sps.width != width:
        faults.append("Stored Width %d and Frame Layout %d are not in the table for pictures of %dx%d" % (width, layout, sps.width, sps.height))
    else:
        stored, height, signal, lines = raster
        for tag, name, legal in ((0x3202, "Stored Height", stored), (0x3204, "Sampled Height", height), (0x3208, "Display Height", height),
                                 (0x3205, "Sampled Width", width), (0x3209, "Display Width", width), (0x3215, "Signal Standard", signal)):
            item(tag, name, legal)
        line_map = struct.pack(">IIii", 2, 4, *lines)
        if items.get(0x320D, line_map) != line_map:
            faults.append("Video Line Map is %s, shall be %s" % (bytes(items[0x320D]).hex(), line_map.hex()))
        x, y = (256, 135) if width in (2048, 4096) else (16, 9)
        ratio = items.get(0x320E, b"")
        if len(ratio) == 8 and int.from_bytes(ratio[:4], "big") * y != int.from_bytes(ratio[4:], "big") * x:
            faults.append("Aspect Ratio is %d/%d, shall be %d/%d" % (*struct.unpack(">II", ratio), x, y))
    for tag, name in ZERO_ITEMS.items():
        item(tag, name, 0)
    is_420 = sps.chroma == 1
    depth = 8 if profile == UHD_LONG and is_420 else 10
    black, white, color_range = REFERENCE_LEVELS[depth]
    for tag, name, legal in ((0x3302, "Horizontal Subsampling", 2), (0x3308, "Vertical Subsampling", 2 if is_420 else 1),
                             (0x3303, "Color Siting", 6 if is_420 else 0), (0x3301, "Component Depth", depth), (0x3304, "Black Ref Level", black),
                             (0x3305, "White Ref Level", white), (0x3306, "Color Range", color_range)):
        item(tag, name, legal)
    if sps.depth != depth:
        faults.append("the pictures have %d bits, shall have %d" % (sps.depth, depth))
    for text in faults:
        rep.error("rdd32:%s" % TABLES[profile].picture, "picture descriptor: %s" % text)


def _check_sub_descriptor(rep, view, profile, stream, interlaced, rate, cbe):
    """Tables D.4, D.6 and D.7: the values of the MPEG-4 AVC Video Sub Descriptor, and the same data in the stream."""
    clause = "rdd32:%s" % TABLES[profile].avc
    raw = {name: view.get(ul) for name, ul in AVC_ITEMS.items()}
    values = {name: int.from_bytes(value, "big") for name, value in raw.items() if value is not None}
    sps = stream.sps[0]

    def parameter_sets(name, *allowed):
        """The place of the parameter sets shall be the one of Table D.7. The constancy (bit 7) is about what the writer knows."""
        name += " Parameter Set Flag"
        if name in values and values[name] not in allowed:
            report = rep.warn if values[name] ^ 0x80 in allowed else rep.error
            report(clause, "AVC %s is %02xh, the table gives %s" % (name, values[name], " or ".join("%02xh" % v for v in allowed)))

    def legal(**names):
        """Item name with _ for the spaces = its legal values."""
        for name, allowed in names.items():
            name = name.replace("_", " ").replace("B Picture Count", "B-Picture Count")
            if name in values and values[name] not in allowed:
                rep.error(clause, "AVC %s is %d, shall be %s" % (name, values[name], " or ".join(map(str, allowed)) if len(allowed) < 3 else "%d or less" % allowed[-1]))

    constraints = sps.constraints & 0xFC
    legal(Profile=(sps.profile,), Level=(sps.level,), Profile_Constraint=(constraints,), Maximum_Ref_Frames=(max(p.max_ref_frames for p in stream.sps),))
    wanted = 0x10 if is_intra(profile) else 0
    if constraints != wanted:
        rep.error(clause, "the constraint_set flags of the stream are %02xh, the AVC Profile Constraint shall be %02xh" % (constraints, wanted))
    if is_intra(profile):
        if sps.max_ref_frames:
            rep.error(clause, "max_num_ref_frames of the stream is %d, the AVC Maximum Ref Frames shall be 0" % sps.max_ref_frames)
        flags = (0xA0, 0x50) if profile == HD_INTRA else (0x20, 0x10)  # the second one is the old implementation
        legal(Constant_B_Picture_Flag=(1,), Coded_Content_Kind=(3 if interlaced else 1,), Closed_GOP_Indicator=(1,), Identical_GOP_Indicator=(1,),
              Maximum_GOP_Size=(1,), Maximum_B_Picture_Count=(0,), Decoding_Delay=(0,))
        parameter_sets("Sequence", *flags)
        parameter_sets("Picture", *flags)
        if profile == HD_INTRA and (len(stream.sps) > 1 or len({nal for unit in stream.units for nal in unit.pps}) > 1):
            rep.error("rdd32:D.7", "the parameter sets of the stream change, they are constant in %s" % profile)
    else:
        fields = 2 if interlaced else 1
        legal(Coded_Content_Kind=(fields,), Maximum_B_Picture_Count=range(3 * fields + 1), Decoding_Delay=range(2 * fields + 1))
        if values.get("Constant B Picture Flag"):
            rep.warn(clause, "AVC Constant B Picture Flag is TRUE, the table gives 0 (unknown)")
        parameter_sets("Sequence", 0x30)
        parameter_sets("Picture", 0x20, 0x30)
        if values.get("Picture Parameter Set Flag", 0) & 0x70 == 0x20 and not all(unit.pps for unit in stream.units):
            rep.error("rdd32:D.7", "the AVC Picture Parameter Set Flag says every access unit, some have no picture parameter set")
        _check_gops(rep, clause, values, stream.units, fields)
    _check_bit_rate(rep, clause, values, stream, is_intra(profile), rate, cbe)


def _check_gops(rep, clause, values, units, fields):
    """Table D.6: Maximum GOP Size and Maximum B-Picture Count against the pictures, in coded order."""
    starts = [n for n, unit in enumerate(units) if I in unit.types]
    size = max((b - a for a, b in zip(starts, starts[1:])), default=0)
    if values.get("Maximum GOP Size") and size > values["Maximum GOP Size"]:
        rep.error(clause, "AVC Maximum GOP Size is %d, the stream has I pictures %d frames apart" % (values["Maximum GOP Size"], size))
    run = longest = 0
    for unit in units:
        run = run + fields if B in unit.types else 0
        longest = max(longest, run)
    if values.get("Maximum B-Picture Count", longest) < longest:
        rep.error(clause, "AVC Maximum B-Picture Count is %d, the stream has %d B pictures in a row" % (values["Maximum B-Picture Count"], longest))


def _check_bit_rate(rep, clause, values, stream, intra, rate, cbe):
    """The notes to Tables D.4 and D.6."""
    declared = values.get("Maximum Bitrate")
    hrd = [bit_rate for sps in stream.sps for bit_rate in sps.bit_rates]
    if declared is None:
        if intra:
            rep.warn(clause, "no AVC Maximum Bitrate, it should be present")
        elif "Average Bitrate" not in values:
            rep.warn(clause, "no AVC Maximum Bitrate and no AVC Average Bitrate, one of them should be present")
    elif hrd:
        if declared != max(hrd):
            rep.error(clause, "AVC Maximum Bitrate is %d, the HRD parameters of the stream have %d" % (declared, max(hrd)))
    elif not intra:
        rep.error(clause, "AVC Maximum Bitrate is present, the stream has no HRD parameters with its value")
    elif rate:
        # The class of a VBR stream is not in the file, so any size of Table C.4 is accepted
        sizes = {max(stream.sizes)} if cbe else {size for row in INTRA_POINTS.values() for size, _ in row}
        if declared not in {size * round(rate) * 8 for size in sizes}:
            rep.warn(clause, "AVC Maximum Bitrate is %d, not the coded frame size times the frame rate and 8" % declared)
