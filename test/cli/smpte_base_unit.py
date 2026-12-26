#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Unit test of the ST 377-1 checks of tools/smpte_check: mxf_partitions.py, mxf_sets.py, mxf_index.py and mxf_descriptors.py.

A small MXF file is built by hand from the text of the document (four frames of sound in two Body Partitions, with the Index
Table after the essence it indexes and a repetition of the Header Metadata in the Footer Partition). The checker must say that
it is verified against ST 377-1. Each case breaks one rule, and names the clause and the text of the finding.
Usage: smpte_base_unit.py CHECKER_DIR"""

import copy
import os
import struct
import sys
import tempfile

sys.path.insert(0, sys.argv[1])
import mxf_smpte_check as checker  # noqa: E402
import mxf_descriptors  # noqa: E402
import mxf_index  # noqa: E402
import mxf_sets as ms  # noqa: E402
from mxf_klv import FILL_KEY, PARTITION_PREFIX, PRIMER_KEY, RIP_KEY, Report  # noqa: E402

failures = []
count = 0

with open(os.path.join(sys.argv[1], "annex_h_static_tags.tsv"), encoding="utf-8") as table:
    STATIC = {int(row.split("\t")[0], 16): bytes.fromhex(row.split("\t")[1]) for row in table if not row.startswith("#")}


def u8(n):
    return struct.pack(">B", n)


def u16(n):
    return struct.pack(">H", n)


def u32(n):
    return struct.pack(">I", n)


def u64(n):
    return struct.pack(">Q", n)


def i64(n):
    return struct.pack(">q", n)


def rational(num, den=1):
    return struct.pack(">ii", num, den)


def uid(n):
    """A version 4 UUID."""
    return bytes([0x55] * 6 + [0x45, 0x55, 0x85] + [0x55] * 5) + u16(n)


def umid(n):
    return bytes.fromhex("060a2b340101010501010f2013000000") + uid(n)


def ul(text):
    return bytes.fromhex(text.replace(".", ""))


def batch(*elements, size=16):
    return struct.pack(">II", len(elements), size) + b"".join(elements)


def text(s):
    return s.encode("utf-16-be")


def key_of(kind):
    return bytes.fromhex("060e2b34025301010d010101010100")[:14] + bytes([kind, 0])


def klv(key, value, field=4):
    return key + bytes([0x7F + field]) + len(value).to_bytes(field - 1, "big") + value


def fill(size=0):
    return klv(FILL_KEY, bytes(size))


DATE = struct.pack(">hBBBBBB", 2026, 12, 24, 10, 0, 0, 0)
VERSION = struct.pack(">5H", 1, 0, 0, 0, 1)
WAVE = ul("060e2b34.04010101.0d010301.02060100")
SOUND_KEY = ul("060e2b34.01020101.0d010301.16010100")
OP1A = ul("060e2b34.04010101.0d010201.01010100")
TIMECODE, SOUND = ul("060e2b34.04010101.01030201.01000000"), ul("060e2b34.04010101.01030202.02000000")
DESCRIPTIVE = ul("060e2b34.04010101.01030201.10000000")
MATERIAL, FILE = umid(1), umid(2)
FRAME = 1920 * 2  # one frame at 25 Hz of 16-bit mono sound at 48 kHz
ESSENCE_SIZE = FRAME + 20
DM_SCHEME = ul("060e2b34.04010101.0d010401.01010100")
DM_FRAMEWORK = ul("060e2b34.02530101.0d010401.01010100")
DM_OBJECT = ul("060e2b34.02530101.0d010401.01110100")
PRIVATE = ul("060e2b34.02530101.0e0a0000.01000000")


class File:
    """The file, as the sets, partitions and values that build() writes. A case changes them before."""

    def __init__(self):
        self.run_in = b""
        self.minor = 3
        self.op = OP1A
        self.labels = [WAVE]
        self.dynamic = {}  # Item UL -> Local Tag
        self.sets = {}
        self.field = {}  # set name -> size of its length field
        self.rip = True
        self.add("preface", 0x2F, {0x3B02: DATE, 0x3B05: u16(0x0103), 0x3B06: batch(uid(2)), 0x3B03: uid(3), 0x3B09: None, 0x3B0A: None, 0x3B0B: batch()}, 1)
        self.add("identification", 0x30, {0x3C09: uid(100), 0x3C01: text("Company"), 0x3C02: text("Product"), 0x3C04: text("1.0"),
                                          0x3C05: uid(101), 0x3C06: DATE, 0x3C03: VERSION}, 2)
        self.add("storage", 0x18, {0x1901: batch(uid(5), uid(6)), 0x1902: batch(uid(4))}, 3)
        self.add("container", 0x23, {0x2701: FILE, 0x3F07: u32(1), 0x3F06: u32(2)}, 4)
        self.package("material", 0x36, MATERIAL, 5, 10, 0, FILE, 2)
        self.package("file", 0x37, FILE, 6, 20, int.from_bytes(SOUND_KEY[12:], "big"), bytes(32), 0)
        self.sets["file"][1][0x4701] = uid(30)
        self.add("descriptor", 0x48, {0x3006: u32(2), 0x3001: rational(25), 0x3002: i64(4), 0x3004: WAVE, 0x3D03: rational(48000),
                                      0x3D07: u32(1), 0x3D01: u32(16), 0x3D0A: u16(2), 0x3D09: u32(96000), 0x3D02: b"\x01"}, 30)
        self.partitions = [
            {"kind": 2, "metadata": True},
            {"kind": 3, "body": 1, "units": [0, 1]},
            {"kind": 3, "body": 1, "index": [self.segment(0, 2)], "units": [2, 3]},
            {"kind": 4, "metadata": True, "index": [self.segment(2, 2)]},
        ]

    def add(self, name, kind, items, n=None):
        """kind: the byte 15 of a structural set, or a whole key."""
        n = n if n is not None else 200 + len(self.sets)
        self.sets[name] = [key_of(kind) if isinstance(kind, int) else kind, {0x3C0A: uid(n), **items}]
        return uid(n)

    def package(self, name, kind, package_uid, n, first, track_number, source, source_track):
        self.add(name, kind, {0x4401: package_uid, 0x4405: DATE, 0x4404: DATE, 0x4403: batch(uid(first), uid(first + 3))}, n)
        rows = ((" timecode", first, 1, 0, TIMECODE), (" sound", first + 3, 2, track_number, SOUND))
        for label, at, track_id, number, definition in rows:
            self.add(name + label, 0x3B, {0x4801: u32(track_id), 0x4804: u32(number), 0x4B01: rational(25), 0x4B02: i64(0), 0x4803: uid(at + 1)}, at)
            self.add(name + label + " sequence", 0x0F, {0x0201: definition, 0x0202: i64(4), 0x1001: batch(uid(at + 2))}, at + 1)
        self.add(name + " timecode component", 0x14, {0x0201: TIMECODE, 0x0202: i64(4), 0x1501: i64(0), 0x1502: u16(25), 0x1503: b"\0"}, first + 2)
        self.add(name + " clip", 0x11, {0x0201: SOUND, 0x0202: i64(4), 0x1201: i64(0), 0x1101: source, 0x1102: u32(source_track)}, first + 5)

    def segment(self, start, duration, **more):
        return {"start": start, "duration": duration, "entries": [(0, 0, 0x80, (start + n) * ESSENCE_SIZE) for n in range(duration)],
                "items": {}, "delta": [(0, 0, 0)], "more": b"", **more}

    def segment_bytes(self, seg):
        entries = [struct.pack(">bbBQ", *e[:4]) + b"".join(e[4:]) for e in seg["entries"]]
        size = len(entries[0]) if entries else 11
        items = {0x3C0A: uid(300 + seg["start"]), 0x3F0B: rational(25), 0x3F0C: i64(seg["start"]), 0x3F0D: i64(seg["duration"]), 0x3F05: u32(0), 0x3F06: u32(2),
                 0x3F07: u32(1), 0x3F08: b"\0", 0x3F09: batch(*(struct.pack(">bBI", *d) for d in seg["delta"]), size=6),
                 0x3F0A: batch(*entries, size=size), **seg["items"]}
        return klv(ul("060e2b34.02530101.0d010201.01100100"), local_set(items))

    def tag(self, item_ul):
        return self.dynamic.setdefault(item_ul, 0x8000 + len(self.dynamic))

    def put(self, name, item_ul, value):
        """An Item without a static Local Tag."""
        self.sets[name][1][self.tag(item_ul)] = value

    def header_bytes(self, partition):
        sets = {name: [key, dict(items)] for name, (key, items) in self.sets.items()}
        preface = sets.get("preface", [None, {}])[1]
        for item, value in ((0x3B09, self.op), (0x3B0A, batch(*self.labels))):
            if item in preface and preface[item] is None:
                preface[item] = value
        for name, items in partition.get("other", {}).items():
            sets[name][1].update(items)
        tags = {t for _, items in sets.values() for t in items}
        primer = [u16(t) + STATIC[t] for t in sorted(tags) if t in STATIC] + [u16(t) + item for item, t in self.dynamic.items()]
        out = klv(PRIMER_KEY, batch(*primer, size=18))
        for name, (key, items) in sets.items():
            out += klv(key, (ber_set if key[5] == 0x13 else local_set)(items), self.field.get(name, 4))
        return out + partition.get("after metadata", b"")

    def build(self):
        packs, bodies, position, stream = [], [], len(self.run_in), 0
        for p in self.partitions:
            header = self.header_bytes(p) if p.get("metadata") else b""
            index = b"".join(self.segment_bytes(s) for s in p.get("index", []))
            essence = b"".join(p.get("first", b"") + klv(p.get("key", SOUND_KEY), bytes(FRAME)) for _ in p.get("units", []))
            body = p.get("before", b"") + header + index + p.get("between", b"") + essence + p.get("last", b"")
            packs.append({"major": 1, "minor": self.minor, "kag": 1, "this": position - len(self.run_in), "prev": packs[-1]["this"] if packs else 0, "footer": 0,
                          "hbc": len(header), "ibc": len(index), "index_sid": 2 if index else 0,
                          "offset": stream if p.get("body") else 0, "body": p.get("body", 0), "labels": self.labels})
            stream += len(essence)
            bodies.append(body)
            position += 20 + 88 + 16 * len(self.labels) + len(body)
        out = self.run_in
        for p, pack, body in zip(self.partitions, packs, bodies):
            pack["footer"] = packs[-1]["this"] if self.partitions[-1]["kind"] == 4 else 0
            pack.update(p.get("pack", {}))
            value = struct.pack(">HHIQQQQQIQI", *(pack[k] for k in ("major", "minor", "kag", "this", "prev", "footer", "hbc", "ibc", "index_sid", "offset", "body")))
            out += klv(PARTITION_PREFIX + bytes([p["kind"], p.get("status", 4), 0]), value + p.get("op", self.op) + batch(*pack["labels"])) + body
        if self.rip:
            entries = b"".join(u32(pack["body"]) + u64(pack["this"]) for pack in packs)
            out += klv(RIP_KEY, entries + u32(20 + len(entries) + 4))
        return out


def local_set(items):
    return b"".join(struct.pack(">HH", t, len(v)) + v for t, v in items.items())


def ber_set(items):
    return b"".join(u16(t) + bytes([0x83]) + len(v).to_bytes(3, "big") + v for t, v in items.items())


with tempfile.TemporaryDirectory() as folder:
    PATH = os.path.join(folder, "unit.mxf")

    def check(f):
        with open(PATH, "wb") as out:
            out.write(f.build())
        rep, summary = checker.check(PATH)
        return [i for i in rep.items if ":" not in i[1] and i[0] != "INFO"], dict(summary["verdicts"])["ST 377-1"]

    def same(f):
        pass

    def case(name, change, clause, message, level="ERROR", before=same):
        """The file with `before` has no such finding; with `change` too, it has it."""
        global count
        count += 1
        f = File()
        before(f)
        good = check(f)[0]
        change(f)
        bad = check(f)[0]
        wanted = (level, clause)
        if not any(i[:2] == wanted and message in i[2] for i in bad):
            failures.append("%s: no %s %s '%s'; found %s" % (name, level, clause, message, bad))
        if any(i[:2] == wanted and message in i[2] for i in good):
            failures.append("%s: the unbroken file has the finding too: %s" % (name, good))

    def clean(name, change):
        """A file that follows the document has no finding."""
        global count
        count += 1
        f = File()
        change(f)
        found, verdict = check(f)
        if found or verdict != "verified against SMPTE ST 377-1":
            failures.append("%s: %s, %s" % (name, verdict, found))

    def items(name, **values):
        """Changes Items by Local Tag: t3006=..., None removes the Item."""
        def change(f):
            for tag, value in values.items():
                tag = int(tag[1:], 16)
                if value is None:
                    del f.sets[name][1][tag]
                else:
                    f.sets[name][1][tag] = value
        return change

    def both(*changes):
        def change(f):
            for c in changes:
                c(f)
        return change

    def part(n, **values):
        return lambda f: f.partitions[n].update(values)

    def pack(n, **values):
        return lambda f: f.partitions[n].setdefault("pack", {}).update(values)

    def index(n, **values):
        """Changes Items of the first Index Table Segment of a partition."""
        return lambda f: f.partitions[n]["index"][0]["items"].update({int(t[1:], 16): v for t, v in values.items()})

    def every_index(**values):
        return both(index(2, **values), index(3, **values))

    clean("the file", same)

    # 6.2.1, 6.2.7, 6.6: the partitions of the file
    case("second Header Partition", part(1, kind=2), "6.2.1", "the Header Partition shall be the first partition")
    case("Footer Partition in the middle", part(1, kind=4), "6.2.7", "the Footer Partition shall be the last partition")
    case("Run-In", lambda f: setattr(f, "run_in", b"\x01" * 11), "6.2.1", "Run-In of 11 bytes")
    case("Run-In with the label", lambda f: setattr(f, "run_in", PARTITION_PREFIX[:11] + b"\0"), "6.6", "first 11 bytes of the Partition Pack label")
    case("FooterPartition 0", pack(1, footer=0), "6.2.7", "FooterPartition is 0 in a closed partition")
    case("no Footer Partition", lambda f: f.partitions.pop(), "6.2.7", "no Footer Partition, shall be present")
    case("essence in the Footer Partition", part(3, units=[0], body=1), "6.2.1", "essence in the Footer Partition")

    # 6.2.1: Stream IDs
    def generic_stream(sid):
        return lambda f: f.partitions.insert(3, {"kind": 3, "status": 0x11, "body": sid, "last": klv(ul("060e2b34.0101010c.0d010509.01000000"), b"text"), "pack": {"offset": 0}})
    clean("Generic Stream", generic_stream(9))
    case("Generic Stream with the BodySID of the essence", generic_stream(1), "6.2.1", "Stream ID 1 is both an Essence Container and a Generic Stream", before=generic_stream(9))
    f_sid = both(every_index(t3F06=u32(1)), pack(2, index_sid=1), pack(3, index_sid=1), items("container", t3F06=u32(1)))
    case("IndexSID equal to the BodySID", f_sid, "6.2.1", "Stream ID 1 is both a BodySID and an IndexSID")
    case("IndexSID equal to the BodySID, 377M-2004", both(f_sid, lambda f: setattr(f, "minor", 2), items("preface", t3B05=u16(0x0102))), "6.2.1", "Stream ID 1 is both", level="WARN")
    case("index of other essence", index(2, t3F07=u32(5)), "6.2.1", "Index Table Segment for BodySID 5 in a partition with essence of BodySID 1")
    case("two IndexSIDs", both(index(3, t3F06=u32(7)), pack(3, index_sid=7)), "11.1", "BodySID 1 is indexed by IndexSID 2 and IndexSID 7")

    # 6.3.3, 6.4: order and fill
    case("adjacent fill in the essence", part(1, last=fill() + fill()), "6.3.3", "adjacent KLV Fill items", level="WARN", before=part(1, last=fill()))
    case("two fills after the Partition Pack", part(1, before=fill() + fill()), "6.4", "more than one KLV Fill item", before=part(1, before=fill()))
    case("index after the essence", lambda f: f.partitions[2].update(last=f.segment_bytes(f.partitions[2]["index"][0])), "6.4", "Index Table Segment after essence")

    # 7.1, 6.2.6
    case("BodyOffset", pack(2, offset=5), "7.1", "BodyOffset 5, the Essence Container has %d bytes before" % (2 * ESSENCE_SIZE))
    case("segment in the middle of an Edit Unit", part(2, first=klv(SOUND_KEY[:15] + b"\1", bytes(FRAME))), "6.2.6", "does not start on an Edit Unit boundary")

    # 6.4.1: the KLV Alignment Grid
    def aligned(f, kag=512, preface=True):
        """Every partition starts, and its items are aligned, on a grid of 512 bytes."""
        def padding(size):
            free = -size % kag
            return b"" if not free else fill(free - 20 if free >= 20 else free + kag - 20)
        for p in f.partitions:
            p.setdefault("pack", {})["kag"] = kag
            pack_size = 20 + 88 + 16 * len(f.labels)
            p["before"] = padding(pack_size)
            size = pack_size + len(p["before"])
            if p.get("metadata"):
                p["after metadata"] = b""
                p["after metadata"] = padding(len(f.header_bytes(p)))
            if p.get("index"):
                p["index"][0]["items"][0x8F00] = b""
                size_of = len(f.segment_bytes(p["index"][0]))
                p["between"] = padding(size_of) if p.get("units") else b""
                if not p.get("units"):
                    p["last"] = padding(size_of)
            if p.get("units"):
                p["last"] = padding(len(p["units"]) * ESSENCE_SIZE)
    for p_name, change, message in (
            ("end of the partition", part(1, last=b""), "the partition does not end on its KLV Alignment Grid of 512 bytes"),
            ("two grids in the essence", pack(1, kag=256), "KAG 512, other partitions of BodySID 1 have 256")):
        case(p_name, change, "6.4.1", message, before=aligned)
    case("grid not used for the Preface", aligned, "6.4.1", "the Preface is not aligned to the KLV Alignment Grid", level="WARN")
    case("grid not used for the essence", part(1, before=b""), "6.4.1", "the first Content Package is not aligned", level="WARN", before=aligned)
    case("grid not used for the index", part(3, before=fill(3)), "6.4.1", "an Index Table Segment is not aligned", level="WARN", before=aligned)
    case("some partitions without a grid", pack(0, kag=1), "6.4.1", "some partitions use a KLV Alignment Grid", level="WARN", before=aligned)

    # 6.2.3: the repetitions of the Header Metadata
    unknown = items("descriptor", t3D01=u32(0))
    case("complete with a Distinguished Value", unknown, "6.2.3", "the partition is complete, but Quantization Bits is not known")
    case("complete without the Duration", items("material sound sequence", t0202=i64(-1)), "6.2.3", "the partition is complete, but Duration is not known")
    case("incomplete with all the values", part(0, status=2), "6.2.3", "the partition is incomplete, but no Best Effort Item has its Distinguished Value")
    clean("incomplete", both(unknown, *(part(n, status=2) for n in (0, 3))))
    case("incomplete without metadata", part(1, status=2), "6.2.3", "the partition is incomplete, but it has no Header Metadata")
    case("different metadata", part(3, other={"identification": {0x3C01: text("Other")}}), "6.2.3", "differs: sets of kind 0130")
    case("different references", part(3, other={"storage": {0x1901: batch(uid(5))}}), "6.2.3", "the Header Metadata of the closed partitions at 0 and")
    clean("the Batch in another order", part(3, other={"storage": {0x1901: batch(uid(6), uid(5))}}))

    # 9.3, 9.5.1, 9.6: keys and coding of the sets
    def first_set(f):
        f.sets = {"identification": f.sets.pop("identification"), **f.sets}
    case("the Preface is not the first set", first_set, "9.5.1", "the first Header Metadata Set is")
    case("a length field of one byte more", lambda f: f.field.update(storage=5), "9.3", "1 Header Metadata Sets do not have a 4-byte BER length", level="WARN")

    def set_key(name, at, value):
        def change(f):
            key = bytearray(f.sets[name][0])
            key[at] = value
            f.sets[name][0] = bytes(key)
        return change
    dark = lambda f: f.add("dark", PRIVATE, {0x3C01: text("x")})  # noqa: E731
    case("BER lengths in a private set", both(dark, set_key("dark", 5, 0x13)), "9.3", "uses BER local lengths")
    case("BER lengths in a structural set", set_key("storage", 5, 0x13), "9.6.1", "Content Storage: byte 6 of the key is 13h")
    case("registry version of a set", set_key("storage", 6, 2), "9.6.1", "is not the one of Table 16")
    case("abstract set", lambda f: f.add("abstract", 0x34, {}), "9.6.2", "abstract group of Table 19")

    # 4.2, 4.3 and the Annexes: types
    case("length of an Item", items("identification", t3C03=b"\0" * 9), "A.3", "Identification: Local Tag 3C03h is 9 bytes, shall be 10")
    case("date", items("preface", t3B02=struct.pack(">hBBBBBB", 2026, 13, 1, 0, 0, 0, 0)), "4.3", "is not a date and time")
    case("release number", items("identification", t3C03=struct.pack(">5H", 1, 0, 0, 0, 6)), "4.3", "has release number 6")
    case("string", items("identification", t3C01=b"\0a\0"), "4.3", "is not a UTF-16 string")
    case("label", items("file sound sequence", t0201=b"\x86" + SOUND[1:]), "4.2.1", "is not a Universal Label")
    case("UUID", items("identification", t3C09=uid(100)[:8] + b"\x05" + uid(100)[9:]), "4.2.1", "is not a UUID")
    case("Boolean", items("file timecode component", t1503=b"\2"), "B.17", "is 2, a Boolean is 0 or 1")
    case("Batch", items("preface", t3B0B=batch(DM_SCHEME) + b"\0"), "A.2", "is not a Batch of 16-byte elements")
    case("Batch with an element twice", items("preface", t3B0B=batch(DM_SCHEME, DM_SCHEME)), "4.3", "has an element twice")
    case("Partition Pack with a label twice", pack(1, labels=[WAVE, WAVE]), "4.3", "EssenceContainers has a label twice")
    case("UMID", lambda f: [f.sets["material"][1].update({0x4401: b"\x07" + MATERIAL[1:]})], "4.2", "is not a basic UMID")

    def counters(f):
        f.sets["identification"][1][0x3C09] = bytes(15) + b"\1"
        f.sets["material"][1][0x4401] = bytes(31) + b"\1"
    count += 1
    f = File()
    counters(f)
    if check(f) != ([], "no mismatch found; not read: the identifiers, which are the counters of the test mode of the writer"):
        failures.append("test mode identifiers: %s, %s" % check(f))

    # Required and Best Effort Items
    case("required Item", items("preface", t3B02=None), "A.2", "Preface lacks required Last Modified Date (3B02h)")
    case("Best Effort Item", items("descriptor", t3D01=None), "F.5", "lacks Best Effort Quantization Bits")

    # 9.3.2, 9.5.1: references
    locator = lambda f: f.sets["descriptor"][1].update({0x2F01: batch(f.add("locator", 0x32, {0x4001: text("file.wav")}))})  # noqa: E731
    clean("Network Locator", locator)
    case("reference to nothing", items("descriptor", t2F01=batch(uid(999))), "9.3.2", "strong reference 2F01h")
    case("reference to another kind", items("preface", t3B06=batch(uid(2), uid(4))), "A.2", "Preface Identifications references a Essence Container Data")
    case("two owners", items("material", t4403=batch(uid(10), uid(13), uid(20))), "9.3.2", "has 2 strong references, shall have one owner")
    case("lost set", lambda f: f.add("lost", 0x33, {0x4101: text("a")}), "9.5.1", "Text Locator")
    case("lost dark set", dark, "9.5.1", "is not reached from the Preface")
    clean("private reference to a private set", lambda f: f.put("preface", ul("060e2b34.0101010e.0e0a0000.01000000"), f.add("dark", PRIVATE, {0x3C01: text("x")})))

    # A.2, 7.1, 7.5.2: the Preface
    case("no Identification", both(items("preface", t3B06=batch()), lambda f: f.sets.pop("identification")), "7.5.2", "Preface Identifications is empty")
    aes3 = WAVE[:14] + b"\3\0"
    case("label not in the Preface", items("descriptor", t3004=aes3), "A.2", "Preface EssenceContainers lacks " + aes3.hex())
    case("label not in the Partition Pack", items("descriptor", t3004=aes3), "7.1", "EssenceContainers lacks " + aes3.hex())
    rip_flag = lambda value: lambda f: f.put("preface", ms.UL_RIP_PRESENT, value)  # noqa: E731
    clean("Is RIP Present", rip_flag(b"\1"))
    case("Is RIP Present", rip_flag(b"\0"), "A.2", "Preface Is RIP Present is False, the file has a Random Index Pack")

    # B.6 to B.17: Tracks
    case("Track Number of the Material Package", items("material sound", t4804=u32(7)), "B.6", "Track Number 00000007h of a Track, should be 0", level="WARN")

    def second_timecode(name, first, second):
        def change(f):
            f.sets[name + " timecode"][1][0x4804] = u32(first)
            base = 400 if name == "file" else 410
            f.add("tc2", 0x3B, {0x4801: u32(8), 0x4804: u32(second), 0x4B01: rational(25), 0x4B02: i64(0), 0x4803: uid(base + 1)}, base)
            f.add("tc2 sequence", 0x0F, {0x0201: TIMECODE, 0x0202: i64(4), 0x1001: batch(uid(base + 2))}, base + 1)
            f.add("tc2 component", 0x14, {0x0201: TIMECODE, 0x0202: i64(4), 0x1501: i64(0), 0x1502: u16(25), 0x1503: b"\0"}, base + 2)
            f.sets[name][1][0x4403] = batch(uid(20), uid(23), uid(base))
        return change
    clean("two Timecode Tracks", second_timecode("file", 1, 0))
    case("two Timecode Tracks without a default", second_timecode("file", 0, 0), "B.15", "the Track Numbers of its 2 Timecode Tracks are 0, 0")
    old = both(lambda f: setattr(f, "minor", 2), items("preface", t3B05=u16(0x0102)))
    case("two Timecode Tracks, 377M-2004", second_timecode("file", 0, 0), "B.15", "the Track Numbers of its 2 Timecode Tracks", level="WARN", before=old)
    case("Track ID 0", items("file timecode", t4801=u32(0)), "B.7", "Track ID 0, shall be present and not 0")
    case("Track ID 0, 377M-2004", items("file timecode", t4801=u32(0)), "B.7", "Track ID 0, shall be present", level="WARN", before=old)
    case("Edit Rate", items("file timecode", t4B01=rational(0)), "B.12", "Edit Rate is not a positive number")
    case("negative Origin", items("file sound", t4B02=i64(-1)), "9.4.2", "Origin -1 of an Essence Track")
    case("component of another Track", items("file sound sequence", t1001=batch(uid(22))), "B.9", "the Sequence of a sound Track references a Timecode Component")

    def filler(duration, track="file sound", start=2):
        def change(f):
            clip = f.sets[track[:4] + " clip"][1]
            clip[0x0202] = i64(4 - start)
            f.sets[track + " sequence"][1][0x1001] = batch(clip[0x3C0A], f.add("filler", 0x09, {0x0201: SOUND, 0x0202: i64(duration)}))
        return change
    case("Filler of no length", filler(0, start=0), "B.11", "a Filler without a Duration greater than 0", before=filler(2))
    case("Filler in a Timecode Track", lambda f: f.sets["file timecode sequence"][1].update({0x1001: batch(uid(22), f.add("filler", 0x09, {0x0201: TIMECODE, 0x0202: i64(1)}))}),
         "B.11", "the Sequence of a timecode Track references a Filler")
    case("Data Definition", items("file clip", t0201=TIMECODE), "B.8", "the Data Definition of its Source Clip is for timecode")
    case("negative Duration", items("file clip", t0202=i64(-2)), "4.2", "Duration -2 of a Source Clip")
    case("no Duration", items("file clip", t0202=None), "B.8", "Source Clip lacks the Duration")
    case("sum of the Durations", items("file clip", t0202=i64(3)), "B.9", "Sequence Duration 4, its components last 3")
    case("Timecode Base", items("file timecode component", t1502=u16(24)), "B.17", "Rounded Timecode Base 24, the nearest integer to the Edit Rate is 25")
    case("Start Timecode", items("file timecode component", t1501=i64(-1)), "B.17", "Start Timecode -1, shall not be negative")

    # 9.5.7, B.7, B.10, B.23: Source Clips
    case("two kinds of channel selection", items("file clip", t1103=batch(u32(1), size=4), t1104=batch(u32(1), size=4)), "B.23", "both Channel IDs and Mono Source Track IDs")
    case("end of the chain", items("file clip", t1102=u32(4)), "B.10", "SourceTrackID 4 with a zero SourcePackageID")
    case("Track ID 0 of a Package", items("material clip", t1102=u32(0)), "B.7", "SourceTrackID 0 with a SourcePackageID that is not zero")
    case("clip outside the Track", items("material clip", t1201=i64(1)), "9.5.7", "the Source Clip goes from 1 to 5, outside the Track 2")

    # B.34: the Package Marker
    def marker(track_id, kind=0x60):
        return lambda f: f.put("material", ms.UL_PACKAGE_MARKER, f.add("marker", kind, {f.tag(ms.UL_TIMEBASE_TRACK): u32(track_id)} if track_id is not None else {}))
    clean("Package Marker", marker(2))
    case("Package Marker for the timecode", marker(1), "B.34", "Timebase Reference Track ID 00000001 is not an Essence Track")
    case("Package Marker without its Track", marker(None), "B.34", "Package Marker lacks required Timebase Reference Track ID")
    case("Package Marker of another kind", marker(2, 0x33), "E.1", "the Package Marker reference leads to a Text Locator")

    # 9.5.4 to 9.5.6, 10.5, F.2, F.3: Descriptors
    def multiple(f):
        """A second Essence Track, and a Multiple Descriptor."""
        f.add("file second", 0x3B, {0x4801: u32(3), 0x4804: SOUND_KEY[12:15] + b"\1", 0x4B01: rational(25), 0x4B02: i64(0), 0x4803: uid(421)}, 420)
        f.add("file second sequence", 0x0F, {0x0201: SOUND, 0x0202: i64(4), 0x1001: batch(uid(422))}, 421)
        f.add("file second clip", 0x11, {0x0201: SOUND, 0x0202: i64(4), 0x1201: i64(0), 0x1101: bytes(32), 0x1102: u32(0)}, 422)
        f.sets["file"][1][0x4403] = batch(uid(20), uid(23), uid(420))
        f.add("second descriptor", 0x48, {**f.sets["descriptor"][1], 0x3006: u32(3), 0x3C0A: uid(424)}, 424)
        f.sets["file"][1][0x4701] = f.add("multiple", 0x44, {0x3001: rational(25), 0x3002: i64(4), 0x3004: WAVE, 0x3F01: batch(uid(30), uid(424))}, 423)
        f.op = OP1A[:14] + b"\x09\0"
        for p in f.partitions:
            if p.get("units"):
                p["last"] = b""
    case("no Descriptor", lambda f: (f.sets["file"][1].pop(0x4701), f.sets.pop("descriptor")), "9.5.4", "Source Package has no Descriptor")
    case("Descriptor of another kind", items("file", t4701=uid(4)), "E.2", "Source Package Descriptor references a Essence Container Data")
    case("Multiple Descriptor in a Multiple Descriptor", lambda f: f.sets["second descriptor"].__setitem__(0, key_of(0x44)), "F.3", "Multiple Descriptor references a Multiple Descriptor", before=multiple)
    case("no Linked Track ID", items("descriptor", t3006=None), "F.2", "no Linked Track ID in a File Descriptor of a Multiple Descriptor", before=multiple)
    case("Linked Track ID", items("descriptor", t3006=u32(9)), "F.2", "Linked Track ID 9 is not a Track of the Package")
    case("Locators inside a Multiple Descriptor", locator, "10.5.3", "Locators in a File Descriptor of a Multiple Descriptor", before=multiple)
    case("Track without Descriptor", items("second descriptor", t3006=u32(1)), "9.5.5", "no File Descriptor for the Essence Track with Track ID 3", before=multiple)

    def operational_pattern(qualifiers):
        """Two clips of four seconds, one after the other, in an OP1b file."""
        def change(f):
            multiple(f)
            f.op = OP1A[:13] + bytes([2, qualifiers, 0])
            f.partitions[1].update(units=[0], last=klv(SOUND_KEY[:15] + b"\1", bytes(FRAME)))
            f.partitions[2:] = [{"kind": 4, "metadata": True}]
            for name in ("material timecode", "material sound", "file timecode", "file sound", "file second"):
                f.sets[name][1][0x4B01] = rational(1)
        return change
    case("stream file that is not interleaved", operational_pattern(0x09), "8.3", "qualifier bit 2 is 0 (stream file)", before=operational_pattern(0x0D))
    sub = lambda *refs: lambda f: f.put("descriptor", ms.UL_SUB_DESCRIPTORS, batch(*refs))  # noqa: E731
    clean("SubDescriptor", lambda f: f.put("descriptor", ms.UL_SUB_DESCRIPTORS, batch(f.add("sub", PRIVATE, {0x3C01: text("x")}))))
    case("no SubDescriptor", sub(), "10.5.4", "the SubDescriptors Property references no SubDescriptor")
    case("SubDescriptor of another kind", sub(uid(4)), "10.5.4", "SubDescriptors references a Essence Container Data")

    # 9.4.3, 9.5.8, 11.5: Essence Container Data
    more_data = lambda **v: lambda f: f.sets["storage"][1].update({0x1902: batch(uid(4), f.add("data", 0x23, {0x2701: umid(3), 0x3F07: u32(0), 0x3F06: u32(0), **{int(t[1:], 16): x for t, x in v.items()}}))})  # noqa: E731
    clean("Essence Container Data without Stream IDs", more_data(t2701=FILE))
    case("a BodySID in two sets", more_data(t3F07=u32(1)), "9.4.3", "BodySID 1 is in 2 Essence Container Data sets")
    case("no Essence Container Data for the essence", items("container", t3F07=u32(5)), "9.4.3", "BodySID 1 has essence and no Essence Container Data set")
    case("no essence for the Essence Container Data", items("container", t3F07=u32(5)), "9.4.3", "Essence Container Data: BodySID 5 has no essence in the file")
    case("no Essence Container Data for the index", items("container", t3F06=u32(5)), "11.5.3", "IndexSID 2 has an Index Table and no Essence Container Data set")
    case("no index for the Essence Container Data", items("container", t3F06=u32(5)), "11.5.1", "Essence Container Data: IndexSID 5 has no Index Table in the file")
    case("no Essence Container Data and no Locators", lambda f: (f.sets.pop("container"), f.sets["storage"][1].pop(0x1902)), "9.4.3", "has no Essence Container Data and no Locators")

    # B.8, B.9, B.11, B.30 to B.33, 9.8: Descriptive Metadata in Timeline, Event and Static Tracks
    def descriptive(track=0x3B, event=None, duration=4, sequence=4, plug_in=None, scheme=None, framework=None, linked=None, obj=None, tracks=(2,), kind=0x41, schemes=(DM_SCHEME,)):
        def change(f):
            segment = {0x0201: DESCRIPTIVE}
            if kind == 0x41:
                segment[0x6102] = batch(*(u32(t) for t in tracks), size=4)
                children = {}
                if obj is not None:
                    children[f.tag(ul("060e2b34.01010105.06010104.05100000"))] = batch(f.add("object", DM_OBJECT, {f.tag(ms.UL_LINKED_OBJECT): obj}))
                if linked is not None:
                    children[f.tag(ms.UL_LINKED_FRAMEWORK)] = linked
                segment[0x6101] = f.add("framework", framework or DM_FRAMEWORK, children)
            else:
                segment.update({0x1201: i64(0), 0x1101: FILE, 0x1102: u32(2), 0x6103: batch(*(u32(t) for t in tracks), size=4)})
            for item, value in ((ms.UL_DM_PLUG_IN, plug_in), (ms.UL_DM_SCHEME, scheme)):
                if value is not None:
                    segment[f.tag(item)] = value
            if duration is not None:
                segment[0x0202] = i64(duration)
            if event is not None:
                segment[0x0601] = i64(event)
            clip = f.add("dm segment", kind, segment)
            seq = f.add("dm sequence", 0x0F, {0x0201: DESCRIPTIVE, 0x1001: batch(clip), **({0x0202: i64(sequence)} if sequence is not None else {})})
            rates = {0x3B: {0x4B01: rational(25), 0x4B02: i64(0)}, 0x39: {0x4901: rational(25)}, 0x3A: {}}[track]
            f.sets["material"][1][0x4403] = batch(uid(10), uid(13), f.add("dm track", track, {0x4801: u32(7), 0x4804: u32(0), 0x4803: seq, **rates}))
            f.sets["preface"][1][0x3B0B] = batch(*schemes)
        return change
    static = dict(track=0x3A, duration=None, sequence=None)
    ID, OTHER_ID = uid(501), uid(502)
    linked = dict(plug_in=ID, scheme=DM_SCHEME, linked=ID, obj=ID)
    clean("Descriptive Metadata in a Timeline Track", descriptive())
    clean("Descriptive Metadata in an Event Track", descriptive(track=0x39, event=3, duration=2, sequence=2))
    clean("Descriptive Metadata in a Static Track", descriptive(**static))
    clean("Descriptive Metadata with the plug-in identifiers", descriptive(**static, **linked))
    clean("DM Source Clip", descriptive(kind=0x45))
    for name, options, clause, message in (
            ("Duration in a Static Track", dict(static, sequence=4), "B.8", "Sequence of a Static Track has a Duration"),
            ("negative Duration in an Event Track", dict(track=0x39, event=3, duration=-1, sequence=2), "4.2", "Duration -1 of a DM Segment"),
            ("event outside an Event Track", dict(event=1), "B.30", "of a DM Segment that is not in an Event Track"),
            ("event without its start", dict(track=0x39), "B.30", "missing in a DM Segment of an Event Track"),
            ("Duration of the events", dict(track=0x39, event=3, duration=2, sequence=4), "B.9", "Sequence Duration 4, its events go from 3 to 5"),
            ("Track of another Package", dict(tracks=(9,)), "B.32", "DM Segment: Track ID 9 is not a Track of its Package"),
            ("Track of another Package, clip", dict(kind=0x45, tracks=(9,)), "B.33", "DM Source Clip: Track ID 9 is not a Track of its Package"),
            ("structural set as Framework", dict(framework=key_of(0x33)), "9.8.5", "DM Framework references a Text Locator"),
            ("no schemes", dict(schemes=()), "A.2", "Preface DM Schemes is empty"),
            ("scheme not in the Preface", dict(schemes=(DM_SCHEME[:12] + b"\5" + DM_SCHEME[13:],)), "A.2", "Preface DM Schemes lacks the label of the scheme of set"),
            ("scheme of the segment", dict(linked, scheme=DM_SCHEME[:12] + b"\5" + DM_SCHEME[13:]), "9.8.6", "is not in Preface DM Schemes"),
            ("plug-in without scheme", dict(linked, scheme=None), "9.8.6", "and no Descriptive Metadata Scheme"),
            ("plug-in of the Framework", dict(linked, linked=OTHER_ID), "9.8.6", "Linked Descriptive Framework Plug-In ID is not"),
            ("plug-in of an object", dict(linked, obj=OTHER_ID), "9.8.6", "Linked Descriptive Object Plug-In ID is not")):
        case(name, descriptive(**options), clause, message)

    def second_segment(f):
        f.sets["dm sequence"][1][0x1001] = batch(f.sets["dm segment"][1][0x3C0A], uid(520))
        f.sets["dm segment 2"] = [f.sets["dm segment"][0], {**f.sets["dm segment"][1], 0x3C0A: uid(520), 0x6101: uid(521)}]
        f.sets["framework 2"] = [f.sets["framework"][0], {**f.sets["framework"][1], 0x3C0A: uid(521)}]
    case("a plug-in in two segments", second_segment, "9.8.6", "is in 2 DM Segments", before=descriptive(**static, **linked))
    case("Filler in a Static Track", lambda f: f.sets["dm sequence"][1].update({0x1001: batch(f.sets["dm segment"][1][0x3C0A], f.add("filler", 0x09, {0x0201: DESCRIPTIVE}))}),
         "B.11", "a Filler outside a Timeline Track", before=descriptive(**static))

    # 9.7, A.1, C: Application Plug-Ins
    SCHEME = ul("060e2b34.04010101.0e0a0000.02000000")
    CHILD = ul("060e2b34.0101010e.06010104.02770000")  # a strong reference of an application

    def application(instance=ID, scheme=SCHEME, schemes=(SCHEME,), link=ID, object_class=True, child_kind=0x62, kind=0x61, refs=True):
        def change(f):
            f.put("preface", ms.UL_APPLICATION_SCHEMES, batch(*schemes))
            child = {**({0x0101: ul("060e2b34.02530101.0e0a0000.03000000")} if object_class else {})}
            if link is not None:
                child[f.tag(ms.UL_LINKED_APPLICATION)] = link
            if child_kind == 0x33:
                child = {0x4101: text("a")}
            plug_in = {f.tag(CHILD): f.add("application child", child_kind, child)}
            for item, value in ((ms.UL_APPLICATION_INSTANCE, instance), (ms.UL_APPLICATION_SCHEME, scheme)):
                if value is not None:
                    plug_in[f.tag(item)] = value
            f.put("identification", ms.UL_APPLICATION_PLUG_INS, batch(*([f.add("application", kind, plug_in)] if refs else [])))
        return change
    clean("Application Plug-In", application())
    for name, options, clause, message in (
            ("empty Application Plug-In Batch", dict(refs=False), "A.1", "the Application Plug-In Batch is empty"),
            ("Application Plug-In Batch of another kind", dict(kind=0x33), "A.1", "the Application Plug-In Batch references a Text Locator"),
            ("no link to the Plug-In", dict(link=None), "C.3", "lacks required Linked Application Plug-In Instance ID"),
            ("no Object Class", dict(object_class=False), "9.7.4", "lacks the Object Class"),
            ("no Instance ID", dict(instance=None), "C.2", "lacks its required Instance ID or Application Scheme"),
            ("scheme not in the Preface", dict(schemes=()), "9.7.4", "Preface Application Schemes lacks"),
            ("reference to a structural set", dict(child_kind=0x33), "9.7.4", "Application Plug-In references a Text Locator"),
            ("link to another Plug-In", dict(link=OTHER_ID), "9.7.4", "is not the one of the Plug-In that references it")):
        case(name, application(**options), clause, message)

    # 11: the Index Tables
    case("Index Edit Rate", every_index(t3F0B=rational(50)), "11.2.3", "Index Edit Rate 50/1 is not the Edit Rate of the Essence Tracks")

    def last_segment(start, duration, **more):
        return lambda f: f.partitions[3].update(index=[f.segment(start, duration, **more)])
    clean("the footer repeats the Index Table", last_segment(0, 4))
    case("index past the essence", last_segment(2, 3), "11.2.3", "the Index Table goes to Edit Unit 4, the Essence Container has 4")
    case("short repetition", last_segment(0, 1), "11.2.1", "a repetition of the Index Table ends at Edit Unit 1, the segments before it went to 2")
    moved = [(0, 0, 0x80, n * ESSENCE_SIZE + (n == 1) * 5) for n in range(4)]
    case("another offset in the repetition", last_segment(0, 4, entries=moved), "11.2.1", "Edit Unit 1 has other offsets than in the segment before", before=last_segment(0, 4))

    def segments(change):
        def both_segments(f):
            for n in (2, 3):
                change(f.partitions[n]["index"][0])
        return both_segments

    def positions(value, table_index=1, count_=1):
        def change(seg):
            seg["items"][0x3F0E] = u8(count_)
            seg["delta"] = [(table_index, 0, 0)]
            seg["entries"] = [e + (rational(*value) * count_,) for e in seg["entries"]]
        return segments(change)
    clean("PosTable", positions((1, 2)))
    case("PosTableIndex", positions((1, 2), 2), "11.2.3", "a Delta Entry has PosTableIndex 2, shall be -1 to PosTable Count 1")
    case("PosTable Count", positions((1, 2), 1, 2), "11.2.3", "PosTable Count 2, 1 elements have an entry in the PosTable")
    case("PosTable value", positions((3, 2)), "11.2.3", "a PosTable value of an Index Entry is 3/2")

    def temporal(delta):
        def change(seg):
            seg["delta"] = [(delta, 0, 0)]
            seg["entries"] = [(1 - 2 * (n % 2),) + e[1:] for n, e in enumerate(seg["entries"])]
        return segments(change)
    clean("reordered elements", temporal(-1))
    case("Temporal Offset without reordering", temporal(0), "11.2.3", "and no element is reordered")

    def sliced(*offsets):
        def change(seg):
            seg["items"][0x3F08] = u8(len(offsets))
            seg["entries"] = [e[:4] + tuple(u32(o) for o in offsets) for e in seg["entries"]]
        return segments(change)
    case("Slice Offsets", sliced(20, 10), "11.1.4", "the Slice Offsets of Edit Unit 0 do not increase", before=sliced(10, 20))
    case("ExtStartOffset", index(3, t3F0F=u64(7)), "11.2.3", "ExtStartOffset 7 for an Essence Container of this file")
    clean("VBE Byte Count", index(3, t3F10=u64(FRAME)))
    case("VBE Byte Count", index(3, t3F10=u64(5)), "11.2.3", "VBE Byte Count is 5, the last element has %d bytes" % FRAME)

    flags = lambda n, one, essence, forward: index(n, t3F11=bytes([one]), t3F12=bytes([essence]), t3F13=bytes([forward]))  # noqa: E731
    true_flags = both(flags(2, 0, 0, 0), flags(3, 0, 0, 0))
    clean("where the index is", true_flags)
    clean("where the index is, repeated in the footer", both(last_segment(0, 4), flags(2, 0, 0, 0), flags(3, 1, 0, 0)))
    case("index in one partition", both(true_flags, index(3, t3F11=b"\1")), "11.2.3", "Single Index Location is True, the Index Table is in 2 partitions")
    case("index repeated elsewhere", both(last_segment(0, 4), flags(2, 1, 0, 0)), "11.2.3", "Single Index Location is True, the Index Table is in other partitions too")
    case("essence in one partition", both(true_flags, index(3, t3F12=b"\1")), "11.2.3", "Single Essence Location is True")
    case("index before the essence", both(true_flags, index(3, t3F13=b"\1")), "11.2.3", "Forward Index Direction is True")
    case("index after the essence", lambda f: (f.partitions[2].pop("index"), f.partitions[3].pop("index"), f.partitions[0].update(index=[f.segment(0, 4, items={0x3F13: b"\0"})])),
         "11.2.3", "Forward Index Direction is False, the Index Table comes before the essence")
    partial = lambda f: f.partitions[3].pop("index")  # noqa: E731
    clean("partial index", partial)
    case("where a partial index is", both(partial, index(2, t3F11=b"\1")), "11.2.3", "in a sparse or partial Index Table, shall be omitted")

    # A.5: the same facts in Essence Container Data
    fact = lambda item, value: lambda f: f.put("container", item, value)  # noqa: E731
    sparse = lambda f: f.partitions[3].update(index=[f.segment(3, 1)])  # noqa: E731
    clean("the facts of the Essence Container Data", both(fact(mxf_index.UL_PRECEDING_INDEX, b"\0"), fact(mxf_index.UL_FOLLOWING_INDEX, b"\0"), fact(mxf_index.UL_SPARSE_INDEX, b"\0")))
    clean("sparse index", both(sparse, fact(mxf_index.UL_SPARSE_INDEX, b"\1")))
    for name, item in (("Preceding Index Table", mxf_index.UL_PRECEDING_INDEX), ("Following Index Table", mxf_index.UL_FOLLOWING_INDEX), ("Is Sparse", mxf_index.UL_SPARSE_INDEX)):
        case(name, fact(item, b"\1"), "A.5", "Essence Container Data: %s is True" % name)
    case("Singular Partition Usage", fact(mxf_index.UL_SINGULAR_PARTITION, b"\1"), "A.5.1", "Singular Partition Usage is True")

    # 9.5.5: durations
    longer = both(*(items(name, t0202=i64(5)) for name in ("file sound sequence", "file clip")))
    case("Track longer than the essence", longer, "9.5.5", "an Essence Track lasts 5 Edit Units, the Essence Container has 4")
    case("Container Duration", items("descriptor", t3002=i64(3)), "9.5.5", "Container Duration 3 of a File Descriptor, its elements are in 4 Edit Units")

    # 6.2.3: a set that is not in the metadata, and a reference to nothing, are differences between the repetitions
    case("a reference to nothing in one repetition", part(3, other={"storage": {0x1902: batch(uid(998))}}), "6.2.3", "differs")


# Annexes F and G: the Items of the Descriptors
CDCI = {0x3004: WAVE, 0x3001: rational(25), 0x320C: b"\1", 0x3203: u32(1920), 0x3202: u32(540), 0x320D: batch(u32(21), u32(584), size=4), 0x3301: u32(10), 0x3302: u32(2), 0x3308: u32(1)}
RGB = {0x3004: WAVE, 0x3401: b"R\x0aG\x0aB\x0a" + bytes(10)}
UYVY = ul("060e2b34.0401010a.04010201.01020101")


def descriptor(name, base, clause, message, level="ERROR", good=None, **values):
    global count
    count += 1
    found = []
    for change in (good or {}, {int(t[1:], 16): v for t, v in values.items()}):
        rep = Report()
        merged = {**base, **change}
        mxf_descriptors.check_descriptors(rep, [(0x28, {t: v for t, v in merged.items() if v is not None})])
        found.append(any(i[:2] == (level, clause) and message in i[2] for i in rep.items))
        if good is None and not change and rep.items:
            failures.append("%s: the unbroken Descriptor has findings: %s" % (name, rep.items))
    if found != [False, True]:
        failures.append("%s: %s %s '%s' in the unbroken and the broken Descriptor: %s; %s" % (name, level, clause, message, found, rep.items))


descriptor("enumeration", CDCI, "G.2.3", "Signal Standard 9 is not one of its values", t3215=b"\x09")
descriptor("label", CDCI, "G.2.25", "is not a label of RP 224", t3201=ul("060e2b34.04010101.04020201.00000000"), good={0x3201: ul("060e2b34.04010101.0e060401.02000000")})
descriptor("Sample Rate", CDCI, "F.2", "Sample Rate 0/1 is not a positive number", t3001=rational(0))
descriptor("Container Duration", CDCI, "F.2", "Container Duration -1, shall be omitted", t3002=i64(-1))
descriptor("Display X Offset", CDCI, "G.1.3", "Display X Offset is -1", t320A=struct.pack(">i", -1))
descriptor("Field Dominance", CDCI, "G.2.19", "Field Dominance present with Frame Layout 0", level="WARN", t3212=b"\1", t320C=b"\0", good={0x3212: b"\1"})
descriptor("Video Line Map Array", CDCI, "F.4.1", "Video Line Map is not an Array of 2 Int32", t320D=batch(u32(21), size=4))
descriptor("Video Line Map", CDCI, "G.2.12", "Video Line Map {42, 0} with Frame Layout 1", t320D=batch(u32(42), u32(0), size=4))
descriptor("Active Format Descriptor", CDCI, "G.2.5", "Active Format Descriptor 45h", t3218=b"\x45", good={0x3218: b"\x44"})
descriptor("Component Depth", CDCI, "G.2.26", "Component Depth 40", t3301=u32(40), good={0x3301: u32(253)})
descriptor("Subsampling", CDCI, "G.2.27", "Horizontal Subsampling 3 with Vertical Subsampling 1", t3302=u32(3))
descriptor("Color Siting", CDCI, "G.2.29", "Color Siting 04h is deprecated", level="WARN", t3303=b"\4", good={0x3303: b"\0"})
descriptor("uncompressed layout", {**CDCI, 0x3201: UYVY}, "G.2.25", "are not the ones of the layout (8, 2, 1)", good={0x3301: u32(8)}, t3301=u32(10))
descriptor("uncompressed width", {**CDCI, 0x3201: UYVY, 0x3301: u32(8)}, "G.2.25", "shall be multiples of 2 and 1", t3203=u32(1919))
descriptor("uncompressed 10-bit layout", {**CDCI, 0x3201: UYVY[:13] + b"\2\2\1"}, "G.2.25", "ReversedByteOrder and PaddingBits shall not be present", t330B=b"\0")
descriptor("Pixel Layout length", RGB, "G.2.40", "Pixel Layout is 15 bytes", t3401=RGB[0x3401][:15])
descriptor("Pixel Layout end", RGB, "G.2.40", "has values after its last component", t3401=b"R\x0a" + bytes(2) + b"B\x0a" + bytes(10))
descriptor("Pixel Layout component", RGB, "G.2.40", "component 51h of 10 bits is not in the table", t3401=b"Q\x0a" + bytes(14))
PALETTE = {0x3403: b"\0", 0x3404: RGB[0x3401]}
descriptor("palette and colors", {**RGB, **PALETTE}, "G.2.40", "Pixel Layout has a palette code and color components", t3401=b"P\x08R\x08" + bytes(12), good={0x3401: b"P\x08" + bytes(14)})
descriptor("no palette", RGB, "G.2.40", "the Descriptor lacks the Palette or its layout", t3401=b"P\x08" + bytes(14))

for line in failures:
    print("FAIL " + line[:900])
print("%d cases, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
