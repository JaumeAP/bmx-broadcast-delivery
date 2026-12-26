# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Unit test of tools/smpte_check/mxf_avc_mapping.py: AVC in the Generic Container (ST 381-3), with AVC streams, KLV Packets,
Header Metadata sets and Index Entries built by hand. The index values of the valid files are written out from Tables 10 and 11.
Usage: smpte_avc_unit.py CHECKER_DIR [PREFIX]
PREFIX: also write the streams PREFIX_closed, PREFIX_open and PREFIX_fields, for raw2bmx --avc.
"""

import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_avc_mapping as avc  # noqa: E402
from h264_syntax import hrd, nal, u, ue  # noqa: E402
from mxf_klv import Report, iter_klv  # noqa: E402
from mxf_mca import _ul_key  # noqa: E402
from mxf_mpeg import AVC_ITEMS  # noqa: E402
from mxf_packages import content_packages  # noqa: E402

failures = []
count = 0
UL_SUB_DESCRIPTORS = bytes.fromhex("060e2b34010101090601010406100000")
TAGS = {name: 0x8001 + n for n, name in enumerate(AVC_ITEMS)}
SUB_DESCRIPTORS = 0x8100
UL_TAGS = {**{_ul_key(ul): TAGS[name] for name, (ul, _) in AVC_ITEMS.items()}, _ul_key(UL_SUB_DESCRIPTORS): SUB_DESCRIPTORS}
UMID = bytes([1] * 32)


def u32(n):
    return struct.pack(">I", n)


def uid(n):
    return bytes([n] * 16)


def batch(*refs):
    return struct.pack(">II", len(refs), 16) + b"".join(refs)


def label(byte14=0x10, byte16=0x01, version=0x0A):
    return bytes.fromhex("060e2b34040101") + bytes([version]) + bytes.fromhex("0d01030102") + bytes([byte14, 0x60, byte16])


def coding(byte14, byte15, byte16):
    return bytes.fromhex("060e2b340401010a0401020201") + bytes([byte14, byte15, byte16])


def key(kind=0x05):
    return bytes.fromhex("060e2b34010201010d01030115") + bytes([1, kind, 0])


def klv(element, value, field=4):
    return element + bytes([0x7F + field]) + len(value).to_bytes(field - 1, "big") + value


# --- the AVC stream, ITU-T H.264 7.3
def sps(profile=122, constraints=0, number=0, order=0, frame_only=1, refs=4, bit_rates=(5000000,), rate=(1, 50), planes=False):
    """order: pic_order_cnt_type. rate: num_units_in_tick and time_scale."""
    bits = u(profile, 8) + u(constraints, 8) + u(41, 8) + ue(number)
    if profile in (110, 122, 244):
        bits += (ue(3) + u(1, 1) if planes else ue(2)) + ue(2) + ue(2) + u(0, 1) + u(0, 1)
    bits += ue(0) + ue(order) + (ue(4) if order == 0 else u(0, 1) + ue(0) + ue(0) + ue(0) if order == 1 else "")
    bits += ue(refs) + u(0, 1) + ue(39) + ue(29 if frame_only else 14) + u(frame_only, 1) + ("" if frame_only else u(0, 1)) + u(1, 1) + u(0, 1)
    timing = u(1, 1) + u(rate[0], 32) + u(rate[1], 32) + u(1, 1) if rate else u(0, 1)
    bits += u(1, 1) + u(0, 4) + timing + (u(1, 1) + hrd(*bit_rates) if bit_rates else u(0, 1)) + u(0, 1) + u(0, 1) + u(0, 1)
    return nal(0x67, bits)


def pps(number=0, sps_number=0):
    return nal(0x68, ue(number) + ue(sps_number) + u(0, 2) + ue(0) * 3 + u(0, 3) + ue(0) * 3 + u(0, 3))


RECOVERY = nal(0x06, u(6, 8) + u(1, 8) + u(0x84, 8))
DELIMITER = b"\x09\x10"


def coded(kind, order, idr=False, ref=True, field=None, number=0, frame_only=1, idr_id=0, order_type=0, planes=False, size=400, parts=1):
    """The slices of a picture. order: pic_order_cnt_lsb. field: bottom_field_flag. number: frame_num."""
    bits = ue(0) + ue(5 + "PBI".index(kind)) + ue(0) + (u(0, 2) if planes else "") + u(number, 4)
    if not frame_only:
        bits += u(0, 1) if field is None else u(1, 1) + u(field, 1)
    bits += (ue(idr_id) if idr else "") + (u(order, 8) if order_type == 0 else ue(0) if order_type == 1 else "")
    # direct prediction, no override of the reference count, no list modification, reference marking, QP
    bits += {"I": "", "P": u(0, 2), "B": u(0, 4)}[kind] + (u(0, 2) if idr else u(0, 1) if ref else "") + ue(0)
    head = 0x65 if idr else 0x41 if ref else 0x01
    return [nal(head, bits) + b"\x55" * (size // parts) for _ in range(parts)]


def unit(*nals):
    return b"".join(b"\0\0\0\1" + n for n in (DELIMITER,) + nals)


def picture(*args, before=(), **options):
    return unit(*before, *coded(*args, **options))


SETS = (sps(), pps())


def closed_gop(sets=SETS, **options):
    """Display order I b b P, coded I P b b."""
    return [picture("I", 0, idr=True, before=sets, **options), picture("P", 6, number=1), picture("B", 2, ref=False, number=2), picture("B", 4, ref=False, number=2)]


CLOSED_INDEX = [(0, 0, 0xC4), (1, -1, 0x26), (1, -2, 0x33), (-2, -3, 0x33)]  # Temporal Offset, Key Frame Offset, Flags
GOOD = {"Decoding Delay": 1, "Constant B Picture Flag": 1, "Coded Content Kind": 1, "Closed GOP Indicator": 1, "Identical GOP Indicator": 1,
        "Maximum GOP Size": 4, "Maximum B-Picture Count": 2, "Maximum Bitrate": 5000000, "Profile": 122, "Profile Constraint": 0, "Level": 41,
        "Maximum Ref Frames": 4, "Sequence Parameter Set Flag": 0xB0, "Picture Parameter Set Flag": 0xB0}


class File:
    """Three closed GOPs of four frames, 25 frames per second, frame wrapped. The cases change it."""

    def __init__(self):
        self.units = closed_gop() + closed_gop(idr_id=1) + closed_gop()
        self.index = CLOSED_INDEX * 3
        self.values = dict(GOOD)
        self.label, self.coding = label(), coding(0x31, 0x60, 0x01)
        self.kind, self.key, self.field, self.rate = 0x28, key(), 4, (25, 1)
        self.number = None
        self.eubc = 0
        self.start = 0

    def stream(self, units, index, **values):
        self.units, self.index = units, index
        self.values.update(values)

    def check(self, rep):
        essence = b"".join(klv(self.key, e, self.field) for e in self.units)
        klvs = [(0, bytes(16), 0, 0)] + list(iter_klv(essence, 0, len(essence)))
        containers = content_packages(klvs, [{"body_sid": 1, "status": 4, "klv_index": 0, "body_offset": 0}])
        sub = {TAGS[name]: value.to_bytes(AVC_ITEMS[name][1], "big") for name, value in self.values.items()}
        sets = [(0x23, {0x3F07: u32(1), 0x2701: UMID, 0x3C0A: uid(1)}), (0x37, {0x4401: UMID, 0x3C0A: uid(2), 0x4701: uid(3), 0x4403: batch(uid(4))}),
                (self.kind, {0x3C0A: uid(3), 0x3004: self.label, 0x3201: self.coding, SUB_DESCRIPTORS: batch(uid(5))}), (0x6E, {0x3C0A: uid(5), **sub}),
                (0x3B, {0x3C0A: uid(4), 0x4801: u32(2), 0x4804: self.number or self.key[12:], 0x4803: uid(6), 0x4B01: struct.pack(">ii", *self.rate)}),
                (0x0F, {0x3C0A: uid(6), 0x1001: batch(uid(7))}), (0x11, {0x3C0A: uid(7)})]
        entries = b"".join(struct.pack(">bbBQ", *entry, 0) for entry in self.index)
        segment = {"tag": "footer", "body_sid": 1, "eubc": self.eubc, "start": self.start, "slice_count": 0, "entry_len": 11, "entries": entries}
        avc.check_avc(rep, sets, UL_TAGS, [self.label], containers, [(0, dict(segment, body_sid=2)), (0, segment)], essence)


def run(mutate):
    rep, f = Report(), File()
    mutate(f)
    f.check(rep)
    return rep


def clean(name, mutate, unread=False):
    """No finding. unread: the checker says that it did not read the stream."""
    global count
    count += 1
    rep = run(mutate)
    if [i for i in rep.items if i[0] != "INFO"] or bool(rep.unread) != unread:
        failures.append("%s: %s %s" % (name, rep.items, rep.unread))


def wrong(name, mutate, clause, text, level="ERROR", only=True):
    """The finding is there, and with only no other one."""
    global count
    count += 1
    items = [i for i in run(mutate).items if i[0] != "INFO"]
    hits = [i for i in items if i[0] == level and i[1] == clause and text in i[2]]
    if not hits or only and len(hits) != len(items):
        failures.append("%s: %s" % (name, items))


def setting(**values):
    return lambda f: f.__dict__.update(values)


def value(name, new):
    return lambda f: f.values.__setitem__(name, new)


def without(*names):
    return lambda f: [f.values.pop(name) for name in names]


def both(*changes):
    return lambda f: [change(f) for change in changes] and None


def entry(at, *new):
    return lambda f: setattr(f, "index", f.index[:at] + [new] + f.index[at + 1 :])


def replaced(at, new):
    return lambda f: setattr(f, "units", f.units[:at] + [new] + f.units[at + 1 :])


def stream(units, index, **values):
    return lambda f: f.stream(units, index, **values)


clean("closed GOPs", lambda f: None)

# --- 7.1 to 7.3
wrong("element type", setting(key=key(0x08)), "381-3:7.1", "element type 08h")
wrong("a descriptor of another kind", setting(kind=0x42), "381-3:9.1", "set kind 42h")
clean("an RGBA descriptor", setting(kind=0x29))
wrong("no start code", replaced(1, b"\x55" + File().units[1]), "381-3:7.3", "does not start with a start code")
wrong("no NAL unit", replaced(11, unit()), "381-3:7.3", "0 pictures, shall be one frame", only=False)
wrong("two pictures in an element", replaced(1, File().units[1] + picture("P", 8, number=2)), "381-3:7.3", "2 pictures, shall be one frame", only=False)
wrong("no parameter sets", replaced(0, picture("I", 0, idr=True)), "381-3:7.3", "a slice without its parameter sets", only=False)
wrong("cut picture parameter set", replaced(0, picture("I", 0, idr=True, before=(sps(), b"\x68"))), "381-3:7.3", "a slice without its parameter sets", only=False)
wrong("cut sequence parameter set", replaced(0, picture("I", 0, idr=True, before=(sps()[:6], pps()))), "381-3:7.3", "a slice without its parameter sets", only=False)
wrong("a cut slice", replaced(11, unit(b"\x41")), "381-3:7.3", "a slice without its parameter sets", only=False)
clean("several slices", replaced(3, picture("B", 4, ref=False, number=2, parts=3)))
clean("slices of several types", replaced(3, unit(*coded("P", 4, ref=False, number=2), *coded("B", 4, ref=False, number=2), *coded("I", 4, ref=False, number=2))))
clean("I and P slices are a P picture", replaced(1, unit(*coded("I", 6, number=1), *coded("P", 6, number=1))))
wrong("Edit Rate", setting(rate=(50, 1)), "381-3:7.3", "the Edit Rate is 50, the timing in the stream gives 25", "WARN")
clean("no timing", stream(closed_gop((sps(rate=None), pps())), CLOSED_INDEX))
clean("a stream without a parameter set at all", setting(units=[], index=[]), unread=True)
clean("no AVC Track", setting(number=u32(0)), unread=True)
clean("an encrypted element", setting(key=bytes.fromhex("060e2b34020401010d010301027e0100"), number=bytes.fromhex("027e0100")), unread=True)
clean("clip wrapping", lambda f: f.__dict__.update(units=[b"".join(f.units)], label=label(byte16=0x02), key=key(0x06), field=8, rate=(50, 1)))

NAL_STREAM = [n for n in (sps() + pps() + coded("I", 0, idr=True)[0],)]
clean("a NAL unit stream", setting(label=label(0x0F), units=NAL_STREAM, index=[]), unread=True)
wrong("a byte stream with the other label", setting(label=label(0x0F)), "381-3:8.1", "a byte stream, byte 14 of the label is 0Fh")

# --- fields
FIELD_SETS = (sps(frame_only=0), pps())


def field_gop(wrapped=False, bottom_first=0):
    """An IDR field with a P field, and two B field pairs before the P pair in display order."""
    out = []
    for kind, second, order, ref, number in (("I", "P", 0, True, 0), ("P", "P", 12, True, 1), ("B", "B", 4, False, 2), ("B", "B", 8, False, 2)):
        one = picture(kind, order, idr=kind == "I", ref=ref, number=number, frame_only=0, field=bottom_first, before=FIELD_SETS if kind == "I" else ())
        two = picture(second, order + 1, ref=ref, number=number, frame_only=0, field=1 - bottom_first)
        out += [one, two] if wrapped else [one + two]
    return out


FIELD_VALUES = {"Coded Content Kind": 2, "Decoding Delay": 2, "Maximum B-Picture Count": 4, "Maximum GOP Size": 8}
clean("frame wrapped fields", stream(field_gop(), CLOSED_INDEX, **FIELD_VALUES))
clean("bottom field first", stream(field_gop(bottom_first=1), CLOSED_INDEX, **FIELD_VALUES))
wrong("one field in a frame", both(stream(field_gop(), CLOSED_INDEX, **FIELD_VALUES), replaced(3, field_gop(True)[6])), "381-3:7.3", "one field picture", only=False)
FIELD_INDEX = [(0, 0, 0xC4), (0, -1, 0x26), (2, -2, 0x26), (2, -3, 0x26), (2, -4, 0x33), (2, -5, 0x33), (-4, -6, 0x33), (-4, -7, 0x33)]


def field_wrapped(f):
    f.stream(field_gop(True), FIELD_INDEX, **FIELD_VALUES)
    f.label, f.rate = label(byte16=0x09, version=0x0D), (50, 1)


clean("field wrapping", field_wrapped)
wrong("field wrapping, the frame rate", both(field_wrapped, setting(rate=(25, 1))), "381-3:7.3", "the Edit Rate is 25, the timing in the stream gives 50", "WARN")
wrong("field wrapping, two fields", both(field_wrapped, setting(units=field_gop())), "381-3:7.3", "2 pictures, shall be one field", only=False)
wrong("field wrapping, a frame", both(field_wrapped, replaced(7, picture("B", 9, ref=False, number=2, frame_only=0))), "381-3:7.3", "a frame picture", only=False)
wrong("field wrapping, Coded Content Kind", both(field_wrapped, value("Coded Content Kind", 4)), "381-3:9.1", "NOTE 3 gives 2")
clean("field wrapping, Coded Content Kind unknown", both(field_wrapped, value("Coded Content Kind", 0)))

# --- 8.2


def profile(number, constraints=0):
    return stream(closed_gop((sps(number, constraints), pps())), CLOSED_INDEX, **{"Profile": number, "Profile Constraint": constraints & 0xFC})


INTRA = [picture("I", 0, idr=True, before=(sps(122, 0x10), pps()), idr_id=n & 1) for n in range(4)]
INTRA_VALUES = {"Profile Constraint": 0x10, "Decoding Delay": 0, "Maximum GOP Size": 1, "Maximum B-Picture Count": 0, "Sequence Parameter Set Flag": 0xA0,
                "Picture Parameter Set Flag": 0xA0}
intra = stream(INTRA, [(0, 0, 0xC4)] * 4, **INTRA_VALUES)
# The parameter sets of this builder have no fields of profile 100
for byte14, byte15, change in ((0x31, 0x10, profile(66)), (0x31, 0x11, profile(66, 0x40)), (0x31, 0x20, profile(77)), (0x31, 0x30, profile(88)),
                               (0x31, 0x50, profile(110)), (0x31, 0x70, profile(244)), (0x32, 0x30, intra)):
    clean("coding label %02x%02x" % (byte14, byte15), both(change, setting(coding=coding(byte14, byte15, 0x01))))
clean("coding label of RP 2027", both(intra, setting(coding=coding(0x32, 0x31, 0x02))))
wrong("coding label, profile", setting(coding=coding(0x31, 0x50, 0x01)), "381-3:8.2", "is for profile_idc 110, the stream has 122")
wrong("coding label, constraint", setting(coding=coding(0x32, 0x30, 0x01)), "381-3:8.2", "for profile_idc 122 with constraint_set3_flag", only=False)
wrong("Intra label, P pictures", both(setting(coding=coding(0x32, 0x30, 0x01))), "381-3:8.2", "for an Intra profile, the stream has P or B pictures", only=False)
wrong("coding label, byte 15", setting(coding=coding(0x31, 0x80, 0x01)), "381-3:8.2", "not a profile of Table 4")
wrong("coding label, byte 16", setting(coding=coding(0x31, 0x60, 0x02)), "381-3:8.2", "byte 16 is 02h")
wrong("coding label of MPEG-2", setting(coding=coding(0x04, 0x03, 0x00)), "381-3:8.2", "is not a label of AVC")
wrong("no coding label", setting(coding=b""), "381-3:8.2", "Picture Essence Coding missing")
clean("coding constraints of another document", setting(coding=coding(0x31, 0x65, 0x07)), unread=True)
wrong("coding label of a stream that is not read", setting(label=label(0x0F), units=NAL_STREAM, coding=coding(0x31, 0x80, 0x01)), "381-3:8.2", "not a profile")

# --- 9.1, Table 5
for name, new, text in (("Decoding Delay", 2, "Decoding Delay is 2, the stream has 1"), ("Coded Content Kind", 2, "(field pictures), the stream has frame"),
                        ("Maximum GOP Size", 3, "I pictures 4 frames apart"), ("Maximum B-Picture Count", 1, "has 2 B pictures in a row"),
                        ("Maximum Bitrate", 1, "Maximum Bitrate is 1, the stream has 5000000"), ("Average Bitrate", 1, "Average Bitrate is 1, the stream has"),
                        ("Profile", 100, "Profile is 100, the stream has 122"), ("Profile Constraint", 0x10, "Profile Constraint is 10h, the stream has 00h"),
                        ("Level", 40, "Level is 40, the stream has 41"), ("Maximum Ref Frames", 1, "Maximum Ref Frames is 1, the stream has 4"),
                        ("Sequence Parameter Set Flag", 0x90, "they are not only in the first access unit"),
                        ("Picture Parameter Set Flag", 0xA0, "they are not in every access unit")):
    wrong(name, value(name, new), "381-3:9.1", text)
clean("Decoding Delay not known", value("Decoding Delay", 0xFF))
clean("Maximum GOP Size not limited", value("Maximum GOP Size", 0))
clean("no optional Items", without(*(name for name in GOOD if name != "Decoding Delay")))
wrong("Coded Content Kind of fields", stream(field_gop(), CLOSED_INDEX, **{**FIELD_VALUES, "Coded Content Kind": 3}), "381-3:9.1", "(frame pictures), the stream has field")
wrong("Decoding Delay of an Intra stream", both(intra, setting(coding=coding(0x32, 0x30, 0x01)), value("Decoding Delay", 1)), "381-3:9.1", "Decoding Delay is 1, the stream has 0")
AVERAGE = 8 * 25 * sum(len(n) for n in File().units) // 12
clean("Average Bitrate", value("Average Bitrate", AVERAGE))
padded = both(lambda f: setattr(f, "units", [n + bytes(500) for n in f.units]))
clean("Average Bitrate with the zero bytes", both(padded, value("Average Bitrate", AVERAGE + 8 * 25 * 500)))
clean("Average Bitrate without the headers", both(padded, value("Average Bitrate", 8 * 25 * (len(coded("P", 6)[0]) + 4 + 500))))
wrong("Average Bitrate too high", both(padded, value("Average Bitrate", AVERAGE + 8 * 25 * 520)), "381-3:9.1", "Average Bitrate is")

SHORT = [picture("I", 0, idr=True, idr_id=1, before=SETS), picture("P", 4, number=1), picture("B", 2, ref=False, number=2)]
SHORT_INDEX = [(0, 0, 0xC4), (1, -1, 0x26), (-1, -2, 0x33)]
uneven = stream(closed_gop() + SHORT + closed_gop(), CLOSED_INDEX + SHORT_INDEX + CLOSED_INDEX, **{"Constant B Picture Flag": 0, "Identical GOP Indicator": 0})
clean("GOPs of several sizes", uneven)
wrong("Constant B Picture Flag", both(uneven, value("Constant B Picture Flag", 1)), "381-3:9.1", "runs of [1, 2] B pictures")
wrong("Identical GOP Indicator", both(uneven, value("Identical GOP Indicator", 1)), "381-3:9.1", "the GOPs differ")
clean("a last GOP that is cut", stream(File().units[:-2], CLOSED_INDEX * 2 + [(0, 0, 0xC4), (0, -1, 0x26)]))
wrong("a last GOP that differs", stream(closed_gop() + SHORT[:2] + [picture("P", 6, number=2)], CLOSED_INDEX + [(0, 0, 0xC4), (0, -1, 0x26), (0, -2, 0x26)]),
      "381-3:9.1", "the GOPs differ")

OTHER = (sps(refs=2), pps())
changing = stream(closed_gop() + closed_gop(OTHER, idr_id=1), CLOSED_INDEX * 2, **{"Sequence Parameter Set Flag": 0x30})
clean("parameter sets that change", changing)
wrong("Constancy flag", both(changing, value("Sequence Parameter Set Flag", 0xB0)), "381-3:9.1", "not identical through the stream")
once = stream(closed_gop() + closed_gop((), idr_id=1), CLOSED_INDEX + [(0, 0, 0x84)] + CLOSED_INDEX[1:], **{"Sequence Parameter Set Flag": 0x90, "Picture Parameter Set Flag": 0x90})
clean("parameter sets in the first access unit", once)
wrong("parameter sets of every GOP", both(once, value("Picture Parameter Set Flag", 0xB0)), "381-3:9.1", "not in the first access unit of every GOP")

# --- 10, Tables 10 and 11
for name, at, new, text in (
        ("picture type", 1, (1, -1, 0x27), "picture type bits 3 for a P picture"), ("IDR bit", 0, (0, 0, 0xC0), "bit 2 is 0 for an IDR picture"),
        ("Br bit", 2, (1, -2, 0x37), "bit 2 is 1 for a non-referenced B picture"), ("Sequence Parameter Set bit", 0, (0, 0, 0x84), "bit is 0, the picture has one"),
        ("Sequence Parameter Set bit, P", 1, (1, -1, 0x66), "bit is 1, the picture has none"), ("Random Access bit, P", 1, (1, -1, 0xA6), "is not a random access point"),
        ("Random Access bit, IDR", 4, (0, 0, 0x44), "Random Access bit is not set for an IDR"), ("prediction bits, I", 0, (0, 0, 0xE4), "prediction bits 2 for a I"),
        ("prediction bits, P", 1, (1, -1, 0x16), "prediction bits 1 for a P"), ("Temporal Offset", 3, (-1, -3, 0x33), "Temporal Offset does not lead"),
        ("Key Frame Offset", 3, (-2, -2, 0x33), "Key Frame Offset does not lead"), ("bit 3", 2, (1, -2, 0x3B), "bit 3 is 1, no offset is clipped")):
    wrong("index, " + name, entry(at, *new), "381-3:10", text)
wrong("index, a referenced P picture", entry(1, 1, -1, 0x22), "381-3:10", "bit 2 is 0 for a referenced P", "WARN")
clean("index, strict prediction bits", entry(2, 1, -2, 0x13))
clean("index, entries after the stream", lambda f: f.index.append((0, 0, 0)))
clean("index of constant size", setting(eubc=100, index=[(5, 5, 0xFF)]))
clean("index of a segment that starts later", lambda f: f.__dict__.update(start=4, index=f.index[4:]))
wrong("Random Access bit, parameter sets that changed", stream(closed_gop() + closed_gop(OTHER, idr_id=1) + closed_gop(()), CLOSED_INDEX * 2 + [(0, 0, 0x84)] + CLOSED_INDEX[1:], **{
    "Sequence Parameter Set Flag": 0, "Picture Parameter Set Flag": 0}), "381-3:10", "the parameter sets of the picture are not in it")

# An open GOP: I0 P3 b1 b2 | I6 b4 b5, the last two need the I picture before
OPEN = closed_gop() + [picture("I", 12, number=2, before=SETS + (RECOVERY,)), picture("B", 8, number=3, ref=True), picture("B", 10, number=3, ref=False)]
OPEN_INDEX = CLOSED_INDEX + [(1, 0, 0xC0), (1, -5, 0x37), (-2, -6, 0x33)]
OPEN_VALUES = {"Closed GOP Indicator": 0, "Identical GOP Indicator": 0}
clean("an open GOP", stream(OPEN, OPEN_INDEX, **OPEN_VALUES))
clean("an open GOP without the Random Access bit", both(stream(OPEN, OPEN_INDEX, **OPEN_VALUES), entry(4, 1, 0, 0x40)))
wrong("Closed GOP Indicator", stream(OPEN, OPEN_INDEX, **{**OPEN_VALUES, "Closed GOP Indicator": 1}), "381-3:9.1", "a GOP does not start with an IDR picture")
wrong("IDR bit of another I picture", both(stream(OPEN, OPEN_INDEX, **OPEN_VALUES), entry(4, 1, 0, 0xC4)), "381-3:10", "bit 2 is 1 for a non-IDR I picture")
wrong("Br bit of a referenced B picture", both(stream(OPEN, OPEN_INDEX, **OPEN_VALUES), entry(5, 1, -5, 0x33)), "381-3:10", "bit 2 is 0 for a referenced B picture")
NO_RECOVERY = OPEN[:4] + [picture("I", 12, number=2, before=SETS)] + OPEN[5:]
wrong("Random Access bit without a recovery point", stream(NO_RECOVERY, OPEN_INDEX, **OPEN_VALUES), "381-3:10", "is not a random access point")

# A GOP of 140 frames: the Key Frame Offset is clipped after 128
LONG = [picture("I", 0, idr=True, before=SETS)] + [picture("P", n * 2 & 255, number=n & 15) for n in range(1, 140)]
LONG_INDEX = [(0, 0, 0xC4)] + [(0, -n, 0x26) if n <= 128 else (0, -128, 0x2E) for n in range(1, 140)]
LONG_VALUES = {"Decoding Delay": 0, "Maximum B-Picture Count": 0, "Maximum GOP Size": 140}
clean("a long GOP", stream(LONG, LONG_INDEX, **LONG_VALUES))
wrong("an offset out of range without bit 3", both(stream(LONG, LONG_INDEX, **LONG_VALUES), entry(135, 0, -128, 0x26)), "381-3:10", "out of range and bit 3 is 0")

# --- picture order count types 1 and 2, and a stream that starts with a P picture
SECOND = [picture("I", 0, idr=True, before=(sps(order=2), pps()), order_type=2)] + [picture("P", 0, number=n & 15, order_type=2) for n in range(1, 20)]
clean("order count type 2", stream(SECOND, [(0, 0, 0xC4)] + [(0, -n, 0x26) for n in range(1, 20)], **{**LONG_VALUES, "Maximum GOP Size": 20}))
FIRST = [picture("I", 0, idr=True, before=(sps(order=1), pps()), order_type=1), picture("P", 0, number=1, order_type=1), picture("B", 0, number=2, ref=False, order_type=1)]
clean("order count type 1, the offsets are not known", stream(FIRST, [(0, 0, 0xC4), (5, -1, 0x26), (5, -2, 0x33)], **{"Maximum B-Picture Count": 1}))
PLANES = [picture("I", 0, idr=True, before=(sps(244, planes=True), pps()), planes=True), picture("P", 2, number=1, planes=True)]
clean("separate colour planes", both(stream(PLANES, [(0, 0, 0xC4), (0, -1, 0x26)], **{"Profile": 244, "Decoding Delay": 0}), setting(coding=coding(0x31, 0x70, 0x01))))
start_p = stream([picture("P", 0, before=SETS), picture("P", 2, number=1)] + closed_gop(), [(0, 7, 0x66), (0, 7, 0x26)] + CLOSED_INDEX, **{"Closed GOP Indicator": 1})
clean("a stream that starts with a P picture", start_p)

if len(sys.argv) > 2:
    for name, units in (("closed", File().units), ("open", OPEN), ("fields", field_gop())):
        with open("%s_%s" % (sys.argv[2], name), "wb") as out:
            out.write(b"".join(units))

for failure in failures:
    print("FAIL " + failure)
print("%d checks, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
