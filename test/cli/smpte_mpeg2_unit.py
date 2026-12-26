#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Unit test of tools/smpte_check/mxf_mpeg2.py, mxf_packages.py, mxf_sdticp.py and the parts of mxf_rdd9.py that use them. The
streams, Content Packages, Index Entries, System Items and ANC elements are built here from the text of ISO/IEC 13818-2 and the
SMPTE documents. Each case names the clause and the text of the finding; the valid variant must not raise it.
Usage: smpte_mpeg2_unit.py CHECKER_DIR
"""

import struct
import sys
from fractions import Fraction

sys.path.insert(0, sys.argv[1])
import mxf_mpeg as mpeg  # noqa: E402
import mxf_mpeg2 as m2  # noqa: E402
import mxf_packages as pk  # noqa: E402
import mxf_rdd9 as r9  # noqa: E402
import mxf_sdticp as cp  # noqa: E402
from mxf_klv import FILL_KEY, KIND_SOURCE_PACKAGE, PARTITION_PREFIX, Report  # noqa: E402
from mxf_verdict import verdicts  # noqa: E402

failures = []
count = 0


def expect(name, got, wanted):
    global count
    count += 1
    if got != wanted:
        failures.append("%s: %r, expected %r" % (name, got, wanted))


def case(name, bad, good, clause, text, level="ERROR"):
    """bad and good: functions of a Report."""
    for label, function, present in ((name + " (valid)", good, False), (name, bad, True)):
        rep = Report()
        function(rep)
        hits = [i for i in rep.items if i[0] == level and i[1] == clause and text in i[2]]
        expect(label + " " + clause + " " + repr(text), bool(hits), present)
        if bool(hits) != present:
            failures.append("    got: %s" % [i for i in rep.items if i[0] != "INFO"][:5])


# --- ISO/IEC 13818-2 headers
def bits(*fields):
    """(value, width) pairs, most significant bit first, filled with zeros to a whole byte."""
    text = "".join(format(value, "0%db" % width) for value, width in fields)
    text += "0" * (-len(text) % 8)
    return bytes(int(text[i : i + 8], 2) for i in range(0, len(text), 8))


def sequence(width=1920, height=1080, rate=3, bit_rate=50000000, profile_level=0x82, progressive=0, chroma=2, low_delay=0, extension=True):
    units = bit_rate // 400
    out = b"\0\0\x01\xb3" + bits((width & 4095, 12), (height & 4095, 12), (3, 4), (rate, 4), (units & 0x3FFFF, 18), (1, 1), (0, 10), (0, 3))
    if extension:
        out += b"\0\0\x01\xb5" + bits((1, 4), (profile_level, 8), (progressive, 1), (chroma, 2), (width >> 12, 2), (height >> 12, 2),
                                      (units >> 18, 12), (1, 1), (0, 8), (low_delay, 1), (0, 7))
    return out


def gop(closed=0):
    return b"\0\0\x01\xb8" + bits((0, 25), (closed, 1), (0, 1))


def picture(kind, temporal, structure=3, progressive=0):
    return (b"\0\0\x01\0" + bits((temporal, 10), ("?IPB".index(kind), 3), (0xFFFF, 16)) + b"\0\0\x01\xb5"
            + bits((8, 4), (0x1111, 16), (0, 2), (structure, 2), (0, 8), (progressive, 1), (0, 7)) + b"\0\0\x01\x01slice")


OPEN = (("I", 2), ("B", 0), ("B", 1), ("P", 5), ("B", 3), ("B", 4))  # coded order, temporal_reference
CLOSED = (("I", 0), ("P", 3), ("B", 1), ("B", 2), ("P", 4))
LEADING = (("I", 2), ("B", 0), ("B", 1))  # B pictures that start a closed GOP


def access_units(*gops, **header):
    """The access units of a stream. gops: (closed, pictures)."""
    out = []
    for closed, pictures in gops:
        for n, (kind, temporal) in enumerate(pictures):
            out.append((sequence(**header) + gop(closed) if n == 0 else b"") + picture(kind, temporal, progressive=header.get("progressive", 0)))
    return out


def read(units):
    frames = []
    for unit in units:
        found, _, faults = m2.read_frames(unit, 0, len(unit))
        expect("a valid access unit", (len(found), faults), (1, []))
        frames += found
    return frames


frames = read(access_units((0, OPEN), (1, CLOSED)))
expect("picture types", "".join("?IPB"[f.type] for f in frames), "IBBPBBIPBBP")
expect("temporal references", [f.temporal for f in frames[:6]], [2, 0, 1, 5, 3, 4])
expect("closed_gop", [f.closed for f in frames if f.closed is not None], [False, True])
expect("sequence header", frames[0].sequence[1:], (True, 1920, 1080, 3, 50000000, 0x82, False, 2, False))
expect("sizes over 12 bits and a bit rate over 18 bits", m2.read_frames(sequence(4096 + 1920, 4096, bit_rate=300000000) + picture("I", 0), 0, 99)[0][0].sequence[2:6],
       (6016, 4096, 3, 300000000))
expect("MPEG-1", m2.read_frames(sequence(extension=False) + picture("I", 0), 0, 99)[0][0].sequence.mpeg2, False)
expect("a cut sequence header", m2.parse_sequence(b"\0\0\x01\xb3\x12", b""), None)
fields = sequence() + gop() + picture("I", 0, 1) + picture("P", 0, 2)
expect("two fields are one access unit", [f.type for f in m2.read_frames(fields, 0, len(fields))[0]], [m2.I])
expect("sequence end code", m2.read_frames(picture("I", 0) + b"\0\0\x01\xb7", 0, 99)[0][0].ended, True)
# The last picture of each GOP and the B pictures: ST 377-1 11.2.3 and the example of ST 381-1 A.2
expect("temporal offsets", [o[0] for o in m2.expected_offsets(frames)], [1, 1, -2, 1, 1, -2, 0, 1, 1, -2, 0])
expect("key frame offsets", [o[1] for o in m2.expected_offsets(frames)][:5], [(0,), (-1,), (-2,), (-3,), (-4,)])
second = m2.expected_offsets(read(access_units((1, LEADING), (0, OPEN), (1, LEADING))))
expect("a leading B picture of an open GOP", second[4][1:], ((-1, -4), True, False))
expect("a leading B picture of a closed GOP", second[10][1:], ((-1,), True, True))
expect("a GOP without some of its pictures", [o[0] for o in m2.expected_offsets(read(access_units((0, OPEN[:1] + OPEN[3:]))))], [None] * 4)

# --- Content Packages in a file
SID, KEY = 1, bytes.fromhex("060e2b34010201010d01030115010500")
SOUND = bytes.fromhex("060e2b34010201010d01030116010300")
LABEL = bytes.fromhex("060e2b34040101020d01030102046001")
CODING = bytes.fromhex("060e2b34040101030401020201040300")


def klv(key, value):
    return key + b"\x83" + len(value).to_bytes(3, "big") + value


def container(packages, body_offsets=(0,)):
    """(klvs, partitions, data) of a file with one Partition for each entry of body_offsets. packages: [[(key, value)]]."""
    klvs, partitions, data = [], [], b""
    share = -(-len(packages) // len(body_offsets))
    for n, offset in enumerate(body_offsets):
        partitions.append({"klv_index": len(klvs), "body_sid": SID, "status": 4, "body_offset": offset, "offset": len(data), "base": 0, "kind": 3})
        for key, value in [(PARTITION_PREFIX + b"\x03\x04\0", b"")] + [e for package in packages[n * share : (n + 1) * share] for e in package]:
            klvs.append((len(data), key, len(data) + 20, len(value)))
            data += klv(key, value)
    return klvs, partitions, data


klvs, partitions, data = container([[(KEY, b"abc"), (FILL_KEY, b"."), (SOUND, b"de")], [(KEY, b"a"), (SOUND, b"de")]], (0, 66))
found = pk.content_packages(klvs, partitions)[SID]
expect("two Partitions", [(p.start, p.size, [e.at for e in p.elements], [e.end for e in p.elements]) for p in found],
       [(0, 66, [0, 44], [44, 66]), (66, 43, [0, 21], [21, 43])])
expect("Fill", [len(e.fill) for e in found[0].elements], [1, 0])
expect("a Partition without a BodySID", pk.content_packages(klvs, [dict(p, body_sid=0) for p in partitions]), {})
expect("KLV Fill before the essence", pk.content_packages(*container([[(FILL_KEY, b"..")], [(KEY, b"a")]])[:2])[SID][0].start, 0)


def segment(entries=(), eubc=0, deltas=(), slices=0, start=0, duration=0, sid=SID):
    """entries: (Temporal Offset, Key Frame Offset, Flags, Stream Offset, Slice Offsets)."""
    body = b"".join(struct.pack(">bbBQ", *e[:4]) + b"".join(struct.pack(">I", s) for s in e[4]) for e in entries)
    delta = struct.pack(">II", len(deltas), 6) + b"".join(struct.pack(">bBI", *d) for d in deltas) if deltas else None
    return [(0, {"tag": "segment", "index_sid": 2, "body_sid": sid, "start": start, "duration": duration, "eubc": eubc, "slice_count": slices,
                 "delta": delta, "entries": body, "entry_len": 11 + 4 * slices})]


def offsets(**kw):
    return lambda rep: pk.check_index_offsets(rep, {SID: found}, segment(**kw))


ENTRIES = [(0, 0, 0, 0, (44,)), (0, 0, 0, 66, (21,))]
DELTAS = [(-1, 0, 0), (0, 1, 0)]
good = offsets(entries=ENTRIES, slices=1, deltas=DELTAS)
case("Stream Offset", offsets(entries=[ENTRIES[0], (0, 0, 0, 67, (21,))], slices=1, deltas=DELTAS), good, "11.2.3", "Edit Unit 1: Stream Offset is not the start")
case("Slice Offset", offsets(entries=[(0, 0, 0, 0, (43,)), ENTRIES[1]], slices=1, deltas=DELTAS), good, "11.2.3", "Edit Unit 0: Delta Entry 1 does not lead")
case("Element Delta", offsets(entries=ENTRIES, slices=1, deltas=[(-1, 0, 0), (0, 1, 1)]), good, "11.2.3", "Edit Unit 0 and 1 more: Delta Entry 1")
case("Index Entries after the last Content Package", offsets(entries=ENTRIES + ENTRIES[:1], slices=1), good, "11.2.3", "Edit Unit 2: no Content Package for the Edit Unit, the Essence Container has 2")
case("Edit Unit Byte Count", offsets(eubc=65), offsets(eubc=66), "11.2.3", "Edit Unit 1: Stream Offset is not the start")
case("clip wrapping is left out", offsets(eubc=65), lambda rep: pk.check_index_offsets(rep, {SID: found[:1]}, segment(eubc=65)), "11.2.3", "Stream Offset")

# --- ST 381-1: one access unit for each element
UL_TAGS = {ul[:7] + ul[8:]: 0x8000 + n for n, ul in enumerate(m2.ITEMS.values())}
VALUES = {"SingleSequence": (1, 1), "ConstantBframes": (1, 1), "CodedContentType": (2, 1), "LowDelay": (0, 1), "ClosedGOP": (0, 1), "IdenticalGOP": (0, 1),
          "MaxGOP": (6, 2), "BPictureCount": (2, 2), "ProfileAndLevel": (0x82, 1), "BitRate": (50000000, 4)}


def u32(n):
    return n.to_bytes(4, "big")


def descriptor(tags=None, **values):
    """The Items of an MPEG Video Descriptor of 1080i 4:2:2 at 50 Mbit/s. tags: Local Tag -> value, None to remove it."""
    items = {UL_TAGS[ul[:7] + ul[8:]]: values.get(name, VALUES[name][0]).to_bytes(VALUES[name][1], "big") for name, ul in m2.ITEMS.items()}
    items.update({0x3201: CODING, 0x3004: LABEL, 0x3203: u32(1920), 0x3202: u32(544), 0x320C: b"\x01", 0x3205: u32(1920), 0x3204: u32(540),
                  0x3209: u32(1920), 0x3208: u32(540), 0x3215: b"\x04", 0x320D: struct.pack(">4I", 2, 4, 21, 584), 0x3212: b"\x01",
                  0x3210: bytes(8) + r9.BT709, 0x3301: u32(8), 0x3302: u32(2), 0x3308: u32(1), 0x3303: b"\0", 0x320E: struct.pack(">II", 16, 9)})
    for tag, value in (tags or {}).items():
        items.pop(tag) if value is None else items.__setitem__(tag, value)
    return items


def package_sets(items, kind=0x51, number=KEY[12:16]):
    """The File Package with one Track of 25 Hz, the descriptor and the Essence Container Data."""
    umid, ids = bytes(32), [bytes([n]) * 16 for n in range(1, 5)]
    return [(0x23, {0x3C0A: ids[3], 0x2701: umid, 0x3F07: u32(SID), 0x3F06: u32(2)}),
            (KIND_SOURCE_PACKAGE, {0x3C0A: ids[0], 0x4401: umid, 0x4701: ids[1], 0x4403: struct.pack(">II", 1, 16) + ids[2]}),
            (kind, {**items, 0x3C0A: ids[1]}), (0x3B, {0x3C0A: ids[2], 0x4804: number, 0x4801: u32(1), 0x4B01: struct.pack(">II", 25, 1)})]


def file_check(units, items=None, kind=0x51, key=KEY):
    def run(rep):
        klvs, partitions, data = container([[(key, unit)] for unit in units])
        m2.check_mpeg2(rep, package_sets(items or descriptor(), kind, key[12:16]), pk.content_packages(klvs, partitions), [], UL_TAGS, data)
    return run


GOOD = access_units((0, OPEN), (0, OPEN))
valid = file_check(GOOD)
rep = Report()
valid(rep)
expect("a valid stream", (rep.items, rep.unread), ([], {}))
for name, units, text in (
        ("two pictures in an element", [GOOD[0], GOOD[1] + GOOD[2]], "Content Package 1: 2 video access units, shall be one"),
        ("an element without a picture", [GOOD[0], b"\0\0\x01\x01slice"], "Content Package 1: 0 video access units"),
        ("one field", [sequence() + gop() + picture("I", 0, 1)], "Content Package 0: a frame with one field picture"),
        ("fields of the same parity", [GOOD[0], picture("P", 0, 1) + picture("P", 0, 1)], "two fields of the same parity"),
        ("a header between fields", [GOOD[0], picture("P", 0, 1) + gop() + picture("P", 0, 2)], "a sequence or GOP header between the two fields"),
        ("bytes before the first start code", [GOOD[0], b"x" + GOOD[1], b"x" + GOOD[2]], "Content Package 1 and 1 more: does not start with a start code"),
        ("an element that starts with a slice", [GOOD[0], b"\0\0\x01\x01slice" + GOOD[1]], "does not start with a sequence, GOP or picture header")):
    case(name, file_check(units), valid, "381-1:6.1.5", text)
CLIP = KEY[:14] + b"\x06\0"
rep = Report()
file_check([b"".join(GOOD)], key=CLIP)(rep)
expect("a clip wrapped stream", rep.items, [])
for name, check in (("MPEG-1", file_check([sequence(extension=False) + picture("I", 0)])),
                    ("PES", file_check(GOOD, descriptor({0x3004: LABEL[:13] + b"\x07\x60\x01"}))),
                    ("custom wrapping", file_check(GOOD, key=KEY[:14] + b"\x07\0"))):
    rep = Report()
    check(rep)
    expect(name + " is not read", (rep.items, list(rep.unread)), ([], ["ST 381-1"]))
rep = Report()
file_check(GOOD, descriptor({0x3004: LABEL[:13] + b"\x10\x60\x01"}))(rep)
expect("AVC is not an MPEG stream", rep.unread, {})
OP1A = bytes.fromhex("060e2b34040101010d01020101010900")
expect("report line", dict(verdicts([("INFO", "381-1:7", "")], OP1A, [], {"ST 381-1": "x"}))["ST 381-1"], "no mismatch found; not read: x")

# --- ST 381-1 Table 7
case("long GOP without an MPEG Video Descriptor", file_check(GOOD, kind=0x28), valid, "381-1:8.1", "long GOP video with set kind 28h")
OTHER = access_units((0, OPEN)) + access_units((0, OPEN), bit_rate=40000000)
TWO_B = access_units((0, OPEN), (0, (("I", 1), ("B", 0), ("P", 2))), (0, OPEN))
for name, units, items, text in (
        ("ProfileAndLevel", GOOD, descriptor(ProfileAndLevel=0x44), "ProfileAndLevel is 68, the stream has 130"),
        ("BitRate", GOOD, descriptor(BitRate=35000000), "BitRate is 35000000, the stream has 50000000"),
        ("LowDelay", GOOD, descriptor(LowDelay=1), "LowDelay is 1, the stream has 0"),
        ("SingleSequence", OTHER, descriptor(), "SingleSequence is TRUE"),
        ("Progressive", GOOD, descriptor(CodedContentType=1), "CodedContentType is Progressive"),
        ("Interlaced", access_units((0, OPEN), progressive=1), descriptor(), "CodedContentType is Interlaced"),
        ("ClosedGOP", GOOD, descriptor(ClosedGOP=1), "ClosedGOP is TRUE"),
        ("IdenticalGOP", access_units((0, OPEN), (1, CLOSED)), descriptor(IdenticalGOP=1), "IdenticalGOP is TRUE"),
        ("ConstantBframes", TWO_B, descriptor(), "ConstantBframes is TRUE, the stream has runs of [1, 2]"),
        ("BPictureCount", GOOD, descriptor(BPictureCount=1), "BPictureCount is 1, the stream has 2"),
        ("MaxGOP", GOOD, descriptor(MaxGOP=5), "MaxGOP is 5, the stream has I pictures 6 frames apart"),
        ("coding label", GOOD, descriptor({0x3201: CODING[:13] + b"\x03\x03\0"}), "is not the label of profile and level 82h"),
        ("I-frame label", GOOD, descriptor({0x3201: CODING[:14] + b"\x02\0"}), "is I-frame only"),
        ("Stored Width", GOOD, descriptor({0x3203: u32(1440)}), "Stored Width is 1440, the stream has 1920"),
        ("Stored Height", GOOD, descriptor({0x3202: u32(1088)}), "Stored Height is 1088, the stream has 1080 lines in two fields"),
        ("Sampled Width", GOOD, descriptor({0x3205: u32(1440)}), "Sampled Width is 1440"),
        ("Sampled Height", GOOD, descriptor({0x3204: u32(544)}), "Sampled Height is 544"),
        ("subsampling", GOOD, descriptor({0x3308: u32(2)}), "Vertical Subsampling is 2, the stream has 1")):
    case(name, file_check(units, items), valid, "381-1:8.1", text)
case("Edit Rate", file_check(access_units((0, OPEN), rate=4)), valid, "381-1:8.1", "the Edit Rate is 25, the stream declares 30000/1001", "WARN")
rep = Report()
file_check(GOOD, descriptor(IdenticalGOP=1, MaxGOP=0))(rep)
expect("identical GOPs, no limit", rep.items, [])
case("stream_id of video", lambda rep: mpeg._check_descriptors(rep, [(0x51, descriptor({0x3004: LABEL[:14] + b"\x40\x01"}))], {}),
     lambda rep: mpeg._check_descriptors(rep, [(0x51, descriptor())], {}), "381-1:7", "byte 15 is 40h, not the stream_id")

# --- ST 381-1 A.2 and A.3, RDD 9 8.3.3 and 8.3.4
STREAM = read(access_units((1, LEADING + (("P", 3),)), (0, OPEN)))
FLAGS = (0xC0, 0x13, 0x13, 0x22, 0x40, 0x33, 0x33, 0x22, 0x33, 0x33)
TEMPORAL = (1, 1, -2, 0, 1, 1, -2, 1, 1, -2)
KEY_FRAME = (0, -1, -2, -3, 0, -5, -6, -3, -4, -5)
SYSTEM = pk.Element(cp.SYSTEM_PACK_KEY, 0, 512, 0, 20, 57, [])
PICTURE = pk.Element(KEY, 512, 1024, 512, 532, 1, [])
SOUNDS = [pk.Element(SOUND[:13] + bytes([2, 3, n]), 1024 + 512 * n, 1536 + 512 * n, 1024 + 512 * n, 0, 1, []) for n in range(2)]
PACKAGES = {SID: [pk.Package(2048 * n, [SYSTEM, PICTURE] + SOUNDS, 2048) for n in range(len(STREAM))]}
LAYOUT = [(0, 0, 0), (-1, 0, 512), (0, 1, 0), (0, 1, 512)]


def index(changes=None, deltas=LAYOUT, slices=1, check=m2.check_index_entries):
    """changes: Edit Unit -> (Temporal Offset, Key Frame Offset, Flags)."""
    values = [(changes or {}).get(n, v) for n, v in enumerate(zip(TEMPORAL, KEY_FRAME, FLAGS))]
    seg = segment([v + (2048 * n, (1024,) * slices) for n, v in enumerate(values)], deltas=deltas, slices=slices)
    if check is r9._check_index_layout:
        return lambda rep: check(rep, PACKAGES, {(SID, KEY): STREAM}, seg)
    return lambda rep: check(rep, {(SID, KEY): STREAM}, PACKAGES, seg)


rep = Report()
index()(rep)
index(check=r9._check_index_layout)(rep)
expect("the Index Entries of RDD 9 Figure 15", rep.items, [])
for name, unit, entry, text in (
        ("picture type", 3, (0, -3, 0x23), "Edit Unit 3: picture type bits 3 for a P picture"),
        ("Sequence Header bit missing", 4, (1, 0, 0x00), "Sequence Header bit is 0, the picture has a sequence header"),
        ("Sequence Header bit set", 3, (0, -3, 0x62), "Sequence Header bit is 1, the picture has no sequence header"),
        ("Random Access at an open GOP", 4, (1, 0, 0xC0), "Random Access bit is set without"),
        ("no Random Access at a closed GOP", 0, (1, 0, 0x40), "Random Access bit is not set at"),
        ("prediction bits of an I picture", 4, (1, 0, 0x60), "prediction bits 2 for a I picture"),
        ("prediction bits of a P picture", 3, (0, -3, 0x32), "prediction bits 3 for a P picture"),
        ("Temporal Offset", 7, (2, -3, 0x22), "Temporal Offset does not lead"),
        ("Key Frame Offset", 7, (1, -7, 0x22), "Key Frame Offset does not lead to the I picture of a P picture")):
    case(name, index({unit: entry}), index(), "381-1:A.2", text)
case("offsets out of range are not compared", index({7: (9, 9, 0x22)}), index({7: (9, 9, 0x2A)}), "381-1:A.2", "Offset does not lead")
case("a Delta Entry for every element", index(deltas=LAYOUT[:2]), index(), "381-1:A.3", "2 Delta Entries for a Content Package of 3 elements")


def layout(**kw):
    return index(check=r9._check_index_layout, **kw)


case("RDD 9 Slice Count", layout(slices=2), layout(), "rdd9:8.3.3", "Slice Count 2, shall be 1")
case("RDD 9 number of Delta Entries", layout(deltas=LAYOUT[:3]), layout(), "rdd9:8.3.3", "3 Delta Entries, the Content Package has 4 Elements to index")
case("RDD 9 Pos Table Index", layout(deltas=[LAYOUT[0], (0, 0, 512)] + LAYOUT[2:]), layout(), "rdd9:8.3.3", "Pos Table Index and Slice")
case("RDD 9 strict prediction bits", layout(changes={1: (1, -1, 0x33)}), layout(), "rdd9:8.3.4", "1 Index Entries (first Edit Unit 1) of B pictures that start a closed GOP")


# --- RDD 9 Table 1, 5.3.3 and B.8.2
def gops(units, height=540):
    return lambda rep: r9._check_gops(rep, "x", {0x3204: u32(height)}, read(units))


LONG = access_units((0, (("I", 0),) + tuple(("P", n) for n in range(1, 13))))
case("RDD 9 GOP of 13 frames", gops(LONG, 720), gops(LONG), "rdd9:5.3.3", "GOP of more than 12 frames")
case("RDD 9 GOP of 16 frames", gops(access_units((0, (("I", 0),) + tuple(("P", n) for n in range(1, 16))))), gops(LONG), "rdd9:5.3.3", "GOP of more than 15 frames")
case("RDD 9 three B pictures", gops(access_units((0, (("I", 3), ("B", 0), ("B", 1), ("B", 2))))), gops(GOOD), "rdd9:5.3.3", "more than two B pictures")
case("RDD 9 I picture without headers", gops([sequence() + picture("I", 0)]), gops(GOOD), "rdd9:B.8.2", "I picture without a Sequence Header and a GOP Header")
case("RDD 9 Sequence End Code", gops(GOOD[:-1] + [GOOD[-1] + b"\0\0\x01\xb7"]), gops(GOOD), "rdd9:B.8.2", "Sequence End Code")

def single(value, units=GOOD):
    return lambda rep: r9._check_single_sequence(rep, "x", r9._Items(descriptor(SingleSequence=value), UL_TAGS), read(units))


case("RDD 9 SingleSequence", single(0), single(1), "rdd9:C", "SingleSequence is FALSE, all the sequence headers are identical", "WARN")
case("RDD 9 SingleSequence of two sequences", single(0), single(0, OTHER), "rdd9:C", "SingleSequence is FALSE", "WARN")


# --- RDD 9 8.1, 5.4.1, 5.5, B.8.3, B.8.4
def alignment(shift=0, fill=(400, 420), at=0):
    element = pk.Element(KEY, 0, 512, at + shift, at + shift + 20, 380, [(at + shift + fill[0], at + shift + fill[1], 92)])
    return lambda rep: r9._check_alignment(rep, SID, [pk.Package(0, [element], 512)], [at])


case("RDD 9 KLV Alignment Grid", alignment(shift=1), alignment(at=100), "rdd9:8.1", "the first Element of Item 15h is not on the KLV Alignment Grid")
case("RDD 9 Fill length field", alignment(fill=(400, 417)), alignment(), "rdd9:8.1", "KLV Fill Item with a length field that is not 4 bytes")
wide = pk.Element(KEY, 0, 1024, 0, 20, 380, [(400, 420, 604)])
case("RDD 9 more Fill than needed", lambda rep: r9._check_alignment(rep, SID, [pk.Package(0, [wide], 1024)], [0]), alignment(), "rdd9:8.1", "more KLV Fill after element 15010500", "WARN")
HEADER = {"kind": 2, "offset": 0, "kag": 512, "op": bytes(12) + b"\x01\x01\0\0", "body_sid": 0}


def structure(offset):
    return lambda rep: r9._check_structure(rep, [HEADER, dict(HEADER, kind=3, offset=offset, body_sid=1)], [], True)


case("RDD 9 Partition start", structure(1000), structure(1024), "rdd9:8.1", "should start at a multiple of 512", "WARN")
DATA = KEY[:12] + b"\x17\x01\x02\x01"


def template(*sounds, data=DATA):
    keys = [cp.SYSTEM_PACK_KEY, KEY] + [SOUND[:13] + bytes([len(sounds), 3, n]) for n in sounds] + [data]
    return lambda rep: r9._check_content_package(rep, SID, keys)


case("RDD 9 three Sound Elements", template(0, 1, 2), template(0, 1), "rdd9:5.4.1", "3 Sound Elements, Table 3 gives 2, 4 or 8", "WARN")
case("RDD 9 Sound Element numbers", template(1, 2), template(0, 1), "rdd9:5.4.1", "AES3 Sound Element numbers [1, 2]")
case("RDD 9 Data Element key", template(0, 1, data=DATA[:15] + b"\0"), template(0, 1), "rdd9:5.5", "Data Element key ends 17010200, shall end 17.01.02.01")


def audio(samples, rate=Fraction(30000, 1001), block=3):
    packages = [pk.Package(0, [pk.Element(SOUND, 0, 0, 0, 0, n * 3, [])], 0) for n in samples]
    return lambda rep: r9._check_audio_sequence(rep, SID, packages, {(SID, 0x16010300): (0x47, {0x3D0A: block.to_bytes(2, "big")}, rate)}, rate)


SEQUENCE = (1602, 1601, 1602, 1601, 1602)
case("RDD 9 audio sequence", audio((1602, 1602, 1601, 1601, 1602, 1602, 5)), audio(SEQUENCE * 2 + (5,)), "rdd9:B.8.3", "do not follow the sequence 1602-1601", "WARN")
case("RDD 9 audio sequence after a cut", audio((1601,) * 6), audio(SEQUENCE[3:] + SEQUENCE), "rdd9:B.8.3", "do not follow", "WARN")
case("RDD 9 audio at 25 Hz has no sequence", audio((1601,) * 6), audio((1920,) * 6, Fraction(25)), "rdd9:B.8.3", "do not follow", "WARN")
case("RDD 9 audio without Block Align", audio((1601,) * 6), audio((1601,) * 6, block=0), "rdd9:B.8.3", "do not follow", "WARN")


def anc(wrapping=1, coding=4, user=b"\x05\x06", samples=None, size=1, dc=None, packets=1, cut=0):
    payload = bytes([0x61, 0x01, len(user) if dc is None else dc]) + user
    if coding >= 7:  # 10 bits: three words in four bytes, the first in the high-order bits, and the checksum
        words = list(payload) + [0x155]
        words += [0] * (-len(words) % 3)
        payload = b"".join(struct.pack(">I", a << 22 | b << 12 | c << 2) for a, b, c in zip(words[::3], words[1::3], words[2::3]))
    count = len(user) + (4 if coding >= 7 else 3) if samples is None else samples
    value = struct.pack(">H", packets) + struct.pack(">HBBHII", 9, wrapping, coding, count, len(payload), size) + payload
    return value[: len(value) - cut]


def anc_check(value, **kw):
    return lambda rep: cp.check_anc_elements(rep, "436", [value], **kw)


for name, value, text in (("no packets field", b"\0", "no Number of ANC Packets"), ("cut in a header", anc(packets=2), "the element ends inside an ANC Packet"),
                          ("cut in a payload", anc(cut=1), "the element ends inside an ANC Packet"), ("element length", anc(size=2) + bytes(5), "Payload Array Element Length 2, shall be 1"),
                          ("wrapping type", anc(wrapping=5), "Wrapping Type 05h, shall be"), ("sample coding", anc(coding=3), "Payload Sample Coding 3, shall be"),
                          ("samples that do not fit", anc(samples=9), "Payload Sample Count 9 does not fit in a Payload Array of 5 bytes"),
                          ("Data Count", anc(dc=1), "Payload Sample Count 5, the Data Count 1 of the packet gives 4")):
    case("ANC " + name, anc_check(value), anc_check(anc()), "436", text)
case("ANC 10 bits", anc_check(anc(coding=7, samples=5)), anc_check(anc(coding=7)), "436", "Payload Sample Count 5, the Data Count 2 of the packet gives 6")
case("ANC of RDD 9", anc_check(anc(wrapping=0x11), wrappings=(1, 4), codings=(4,)), anc_check(anc(), wrappings=(1, 4), codings=(4,)), "436", "Wrapping Type 11h, shall be 01h or 04h")


def data_item(size, fast=False):
    value = anc()
    element = pk.Element(DATA, 0, size, 0, 0, len(value), [])
    return lambda rep: r9._check_data_items(rep, [pk.Package(0, [element], size)], value, fast)


case("RDD 9 Data Item", data_item(6144), data_item(5632), "rdd9:B.8.4", "Data Item of more than 5632 bytes")
case("RDD 9 Data Item of 50p", data_item(3072, True), data_item(2560, True), "rdd9:B.8.4", "Data Item of more than 2560 bytes")
expect("59.94p has the small Data Item", [r9._is_fast_progressive({0: (0x51, {0x320C: layout_}, rate)}) for layout_, rate in (
    (b"\0", Fraction(60000, 1001)), (b"\1", Fraction(60000, 1001)), (b"\0", Fraction(25)))], [True, False, False])

# --- ST 385, ST 326 and ST 331: the System Metadata Pack
EC = bytes.fromhex("060e2b34040101030d010301027f0100")


def pack(count=1, bitmap=0x5C, rate=0x04, label=EC, created=bytes(17), stamp=b"\x81\x24\x59\x59\x23" + bytes(12)):
    return bytes([bitmap, rate, 0, 0, 0]) + struct.pack(">H", count) + label + created + stamp


def system(*packs, rate=Fraction(25), has_data=False, sizes=None):
    data, klvs = b"", []
    for n, value in enumerate(packs):
        klvs.append((0, cp.SYSTEM_PACK_KEY, len(data), sizes[n] if sizes else len(value)))
        data += value
    return lambda rep: cp.check_system_packs(rep, "x", [(0x44, {0x3004: EC})], klvs, data, has_data, rate)


good = system(pack(65535), pack(0))
for name, check, text in (("length", system(pack() + b"\0"), "System Metadata Pack of 58 bytes"), ("truncated", system(pack()[:50], sizes=[57]), "truncated: 50 of 57"),
                          ("Continuity Count", system(pack(5), pack(5)), "System Item 1: Continuity Count does not increase"),
                          ("label", system(pack(label=bytes(16))), "differs from the Multiple Descriptor"),
                          ("rate", system(pack(rate=0x05)), "Content Package rate 05h, the Edit Rate 25 is 04h"),
                          ("no LTC", system(pack(stamp=bytes(17))), "the User Date starts with 00h"),
                          ("LTC filler", system(pack(stamp=b"\x81" + bytes(15) + b"\1")), "the last eight bytes of the User Date are not zero"),
                          ("LTC frames", system(pack(stamp=b"\x81\x25" + bytes(15))), "the LTC is not a valid time code"),
                          ("LTC digit", system(pack(stamp=b"\x81\x0a" + bytes(15))), "the LTC is not a valid time code")):
    case("System Item " + name, check, good, "x", text)
case("System Item bitmap", system(pack(), has_data=True), system(pack(bitmap=0x5E), has_data=True), "x", "System Metadata Bitmap 5ch, should be 5eh", "WARN")
case("System Item creation date", system(pack(created=b"\x82" + bytes(16))), good, "x", "Package creation date is not blank", "WARN")
case("System Item of 50p", system(pack(rate=0x0A, stamp=b"\x81\x25" + bytes(15)), rate=Fraction(50)), system(pack(rate=0x0A), rate=Fraction(50)), "x", "not a valid time code")
expect("Content Package rates", [cp.cp_rate_byte(r) for r in (Fraction(24000, 1001), Fraction(30000, 1001), Fraction(50), Fraction(60000, 1001), Fraction(7), None)],
       [0x03, 0x07, 0x0A, 0x0D, None, None])


def metadata(*blocks, count=None, kind=2, tail=b""):
    value = b"".join(bytes([tag]) + struct.pack(">H", size) + bytes(size) for tag, size in blocks) + tail
    key = cp.METADATA_SET_PREFIX + bytes([kind, len(blocks) if count is None else count])
    return lambda rep: cp.check_metadata_sets(rep, {2: "x", 3: "y"}, [(0, key, 0, len(value))], value)


good = metadata((0x83, 64), (0x88, 20))
case("Metadata Block Count", metadata((0x83, 64), count=2), good, "x", "the key says 2 Metadata Blocks, the set has 1")
case("Metadata Block sizes", metadata((0x83, 64), tail=b"\x88\0"), good, "x", "its Metadata Blocks do not end where the set ends")
case("UMID size", metadata((0x83, 33)), metadata((0x83, 32)), "x", "UMID of 33 bytes")
case("UMID after another block", metadata((0x88, 20), (0x83, 64)), good, "x", "the UMID should be the first Metadata Block", "WARN")
case("Picture Metadata Set", metadata((0x88, 20), kind=3, count=0), metadata((0x88, 20), kind=3), "y", "Picture Metadata Set: the key says 0")
rep = Report()
metadata()(rep)
expect("an empty Package Metadata Set", rep.items, [])


# --- RDD 9 7 and Annex C
def values(tags=None, **mpeg_values):
    return lambda rep: r9._check_picture_values(rep, [(0x51, descriptor(tags, **mpeg_values))], UL_TAGS)


rep = Report()
values()(rep)
expect("HD422 1080i, Annex C", rep.items, [])
HD420 = {0x3203: u32(1440), 0x3205: u32(1440), 0x3209: u32(1440), 0x3308: u32(2), 0x3303: b"\x06", 0x3201: CODING[:13] + b"\x05\x03\0"}
OVER_CRANK = {**HD420, 0x320C: b"\0", 0x320D: struct.pack(">4I", 2, 4, 42, 0), 0x3201: bytes(8) + r9.OVER_CRANK_LABEL + b"\x05\x03\x01"}
for name, tags, mpeg_values in (("HD420 at 25 Mbit/s", HD420, {"ProfileAndLevel": 0x46, "BitRate": 25000000}),
                                ("over-crank", OVER_CRANK, {"ProfileAndLevel": 0x46, "BitRate": 12500000, "CodedContentType": 1})):
    rep = Report()
    values(tags, **mpeg_values)(rep)
    expect(name + ", Annex C", rep.items, [])
case("RDD 9 coding label", values({0x3201: CODING[:14] + b"\x02\0"}), values(), "rdd9:7", "is not a label of Table 6")
for name, check, text in (
        ("raster", values({0x3203: u32(720)}), "Stored Width 720, Frame Layout 1 and Stored Height 544 are not a raster"),
        ("line map", values({0x320D: struct.pack(">4I", 2, 4, 20, 583)}), "Video Line Map is"), ("dominance", values({0x3212: b"\x02"}), "Field Dominance is 02, the annex gives 1"),
        ("aspect ratio", values({0x320E: struct.pack(">II", 4, 3)}), "the annex gives 16/9"), ("transfer", values({0x3210: bytes(16)}), "Transfer Characteristic is"),
        ("operating point", values({0x3201: CODING[:13] + b"\x03\x03\0"}), "Stored Width 1920 with Picture Essence Coding"), ("profile", values(ProfileAndLevel=0x44), "ProfileAndLevel is 44h, Annex C gives 82h"),
        ("bit rate", values(BitRate=40000000), "BitRate is 40000000, Annex C gives 50000000"), ("colour siting", values({0x3303: b"\x06"}), "Color Siting is 06"),
        ("low delay", values(LowDelay=1), "LowDelay is TRUE"), ("content type", values(CodedContentType=1), "CodedContentType is 1, Annex C gives 2")):
    case("RDD 9 " + name, check, values(), "rdd9:C", text)

AES3 = {0x3D03: struct.pack(">II", 48000, 1), 0x3D02: b"\x01", 0x3D04: b"\0", 0x3D07: u32(1), 0x3D01: u32(24), 0x3D0A: b"\0\x03", 0x3D09: u32(144000),
        0x3D10: struct.pack(">IIB", 1, 1, 1), 0x3D11: struct.pack(">II", 1, 24) + b"\x85" + bytes(23)}


def sound(anc_label=r9.ANC_LABEL, **changes):
    items = {**AES3, **{int(tag[1:], 16): value for tag, value in changes.items()}}
    return lambda rep: r9._check_sound_values(rep, [(0x51, descriptor()), (0x47, items), (0x47, items), (0x5C, {0x3004: bytes(8) + anc_label})])


for name, check, text in (("16 bits in HD422", sound(t3D01=u32(16)), "Quantization bits is 00000010, the annex gives 24 (2 tracks)"),
                          ("unlocked", sound(t3D02=b"\0"), "Locked/Unlocked is 00"), ("ANC label", sound(bytes(8)), "is not the ANC frame wrapped label")):
    case("RDD 9 " + name, check, sound(), "rdd9:C", text)
case("RDD 9 Channel Status Mode", sound(t3D10=struct.pack(">IIB", 1, 1, 2)), sound(), "rdd9:C", "Channel Status Mode is", "WARN")
case("RDD 9 Fixed Channel Status Data", sound(t3D11=struct.pack(">II", 1, 24) + b"\x83" + bytes(23)), sound(t3D11=struct.pack(">II", 1, 24) + b"\x87" + bytes(23)), "rdd9:C", "Fixed Channel Status Data is", "WARN")
case("RDD 9 Sound Essence Coding", lambda rep: r9._check_descriptors(rep, [(0x47, {0x3D06: bytes(16)})], {}), lambda rep: r9._check_descriptors(rep, [(0x47, {})], {}), "rdd9:7", "Sound Essence Coding", "WARN")
case("RDD 9 Generation UID", lambda rep: r9._check_descriptors(rep, [(0x30, {0x0102: bytes(16)})], {}), lambda rep: r9._check_descriptors(rep, [(0x30, {})], {}), "rdd9:B.4", "Generation UID", "WARN")

if failures:
    print("\n".join(failures))
    print("%d findings differ in %d checks" % (len(failures), count))
    sys.exit(1)
print("%d MPEG-2 and RDD 9 checks passed" % count)
