#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_structure.py.

The Header Metadata sets of a valid sample are parsed once, copied, broken in memory and checked again; every case names the
clause and the message start the checker must raise, and the unbroken sets must not raise it. Checks that the writer never
produces (OP1a with two File Packages, malformed Index Table Segments) are fed to the functions directly.
Usage: smpte_structure_unit.py CHECKER_DIR OP1A_SAMPLE OPATOM_SAMPLE
"""

import copy
import struct
import sys

checker_dir, op1a_path, opatom_path = sys.argv[1:4]
sys.path.insert(0, checker_dir)
import mxf_smpte_check as c  # noqa: E402
import mxf_structure as s  # noqa: E402

PKG_A, PKG_B = bytes([0xA1]) * 32, bytes([0xB2]) * 32
failures = []
count = 0


def capture(path):
    seen = {}
    original = c.check_package_hierarchy

    def spy(rep, sets, op, facts=None):
        seen["sets"], seen["op"], seen["facts"] = sets, op, facts
        original(rep, sets, op, facts)

    c.check_package_hierarchy = spy
    try:
        c.check(path)
    finally:
        c.check_package_hierarchy = original
    return seen


SAMPLES = {"op1a": capture(op1a_path), "opatom": capture(opatom_path)}


class Ctx:
    def __init__(self, name):
        seen = SAMPLES[name]
        self.sets = copy.deepcopy(seen["sets"])
        self.op = bytearray(seen["op"])
        self.facts = list(copy.deepcopy(seen["facts"]))

    def by_uid(self):
        return {items[0x3C0A]: (kind, items) for kind, items in self.sets if 0x3C0A in items}

    def of(self, kind):
        return [items for k, items in self.sets if k == kind]

    def first(self, kind):
        return self.of(kind)[0]

    def refs(self, items, tag):
        return s.batch_refs(items[tag])

    def tracks(self, pkg):
        by = self.by_uid()
        return [by[r][1] for r in self.refs(pkg, 0x4403)]

    def sequence_of(self, track):
        return self.by_uid()[track[0x4803]][1]

    def essence_track(self, pkg):
        by = self.by_uid()
        for t in self.tracks(pkg):
            seq = self.sequence_of(t)
            if any(by[r][0] == s.KIND_SOURCE_CLIP for r in self.refs(seq, 0x1001)):
                return t
        raise SystemExit("no essence track")

    def timecode_track(self, pkg):
        by = self.by_uid()
        for t in self.tracks(pkg):
            seq = self.sequence_of(t)
            if any(by[r][0] == s.KIND_TIMECODE for r in self.refs(seq, 0x1001)):
                return t
        return None

    def clip_of(self, track):
        by = self.by_uid()
        return by[self.refs(self.sequence_of(track), 0x1001)[0]][1]

    def new_uid(self):
        self.counter = getattr(self, "counter", 0) + 1
        return bytes([0xEE, self.counter]) * 8

    def add(self, kind, items):
        items = dict(items)
        items[0x3C0A] = self.new_uid()
        self.sets.append((kind, items))
        return items

    def copy_track(self, pkg, track, rate=None, origin=None, duration=None):
        """Adds a Track (and its Sequence) copy to the Package, changing the given Items."""
        seq = dict(self.sequence_of(track))
        if duration is not None:
            seq[0x0202] = struct.pack(">q", duration)
        seq = self.add(s.KIND_SEQUENCE, seq)
        new = dict(track)
        new[0x4803] = seq[0x3C0A]
        new[0x4801] = struct.pack(">I", 0x7F00 + len(self.sets))
        if rate is not None:
            new[0x4B01] = struct.pack(">ii", *rate)
        if origin is not None:
            new[0x4B02] = struct.pack(">q", origin)
        new = self.add(s.KIND_TIMELINE_TRACK, new)
        refs = self.refs(pkg, 0x4403) + [new[0x3C0A]]
        pkg[0x4403] = struct.pack(">II", len(refs), 16) + b"".join(refs)
        return new

    def add_package_copy(self, kind, base):
        new = dict(base)
        new[0x4401] = PKG_B
        return self.add(kind, new)


def run_all(ctx):
    """The calls check_header_metadata and check make on the sets."""
    rep = c.Report()
    uids = {items[0x3C0A]: kind for kind, items in ctx.sets if 0x3C0A in items}
    by_uid = ctx.by_uid()
    for kind, items in ctx.sets:
        s._check_set_items(rep, kind, items, uids)
    s.check_generation_uids(rep, ctx.sets)
    s.check_structure(rep, ctx.sets, by_uid)
    s.check_package_hierarchy(rep, ctx.sets, bytes(ctx.op), tuple(ctx.facts))
    return rep


def expect(rep, name, clause, text, present):
    global count
    count += 1
    hit = any(i[1] == clause and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def case(name, sample, mutate, clause, text):
    expect(run_all(Ctx(sample)), name + " (valid)", clause, text, False)
    ctx = Ctx(sample)
    mutate(ctx)
    expect(run_all(ctx), name, clause, text, True)


def direct(name, fn, clause, text, ok_fn=None):
    rep = c.Report()
    fn(rep)
    expect(rep, name, clause, text, True)
    if ok_fn is not None:
        rep = c.Report()
        ok_fn(rep)
        expect(rep, name + " (valid)", clause, text, False)


# --- Operational Pattern label and Material Packages
def set_op(index, value):
    def f(ctx):
        ctx.op[index] = value
    return f


def dup_mp(ctx):
    mp = dict(ctx.first(s.KIND_MATERIAL_PACKAGE))
    mp[0x4401] = PKG_A
    ctx.add(s.KIND_MATERIAL_PACKAGE, mp)


case("op byte 14 bad", "op1a", set_op(13, 9), "8.3.3", "byte 14 is 09h")
case("op qualifier high bits", "op1a", lambda ctx: ctx.op.__setitem__(14, ctx.op[14] | 0x10), "8.3.3", "qualifier bits 7-4")
case("op byte 13 reserved", "op1a", set_op(12, 4), "8.3.3", "byte 13 is 04h")
case("two Material Packages without Alternate Packages", "op1a", dup_mp, "8.3.2", "2 Material Packages")
case("no Material Package", "op1a", lambda ctx: ctx.sets.__setitem__(slice(None), [x for x in ctx.sets if x[0] != s.KIND_MATERIAL_PACKAGE]),
     "9.5.7", "no Material Package")
case("Ganged Packages with one File Package", "op1a", set_op(13, 2), "8.3.2", "Ganged Packages signalled")
case("OP-Atom two Material Packages", "opatom", dup_mp, "390:7.2", "2 Material Packages")


def unresolved_clip(ctx):
    ctx.clip_of(ctx.essence_track(ctx.first(s.KIND_MATERIAL_PACKAGE)))[0x1101] = bytes([7]) * 32


case("OP-Atom no Top-Level File Package", "opatom", unresolved_clip, "390:5", "0 Top-Level File Packages")


def drop_ecd(ctx):
    ctx.sets[:] = [x for x in ctx.sets if x[0] != 0x23]


case("OP-Atom essence not internal", "opatom", drop_ecd, "390:5", "no Essence Container Data links")


def facts_part(n, key, value):
    def f(ctx):
        ctx.facts[0][n][key] = value
    return f


case("OP-Atom header not closed", "opatom", facts_part(0, "status", 1), "390:5", "Header Partition is not closed")
case("OP-Atom footer not closed", "opatom", facts_part(-1, "status", 1), "390:6.1", "Footer Partition is not closed")
case("OP-Atom partition repeats header metadata", "opatom", facts_part(-1, "hbc", 5), "390:5", "repeats the Header Metadata")


def essence_with_index(ctx):
    for part in ctx.facts[0]:
        if part["has_essence"]:
            part["ibc"] = 9


case("OP-Atom essence and index together", "opatom", essence_with_index, "390:5", "more than one data stream")


def split_essence(ctx):
    parts = ctx.facts[0]
    parts.append(copy.deepcopy(next(p for p in parts if p["has_essence"])))


case("OP-Atom essence split", "opatom", split_essence, "390:5", "is split across")
case("OP-Atom no footer index", "opatom", lambda ctx: ctx.facts.__setitem__(1, []), "390:8.2.4", "no Index Table in the Footer")


def short_index(ctx):
    segments = ctx.facts[1]
    segments[:] = [(n, dict(seg, duration=max(1, seg["duration"] - 1))) for n, seg in segments]


case("OP-Atom sparse footer index", "opatom", short_index, "390:8.2.4", "covers")


# --- ST 378 6.5 and ST 390 7.3.1: minimum implementation; ST 390 9: recommended partitioning
def extra_set(kind):
    return lambda ctx: ctx.add(kind, ctx.first(kind))


def without(kind):
    return lambda ctx: ctx.sets.__setitem__(slice(None), [x for x in ctx.sets if x[0] != kind])


for sample, clause in (("op1a", "378:6.5"), ("opatom", "390:7.3.1")):
    case(sample + " two Prefaces", sample, extra_set(0x2F), clause, "2 Preface Sets")
    case(sample + " two Content Storage Sets", sample, extra_set(0x18), clause, "2 Content Storage Sets")
    case(sample + " no Identification", sample, without(0x30), clause, "0 Identification Sets")
    case(sample + " two Essence Container Data Sets", sample, extra_set(0x23), clause, "2 Essence Container Data Sets")
    two_idents = Ctx(sample)
    extra_set(0x30)(two_idents)
    expect(run_all(two_idents), sample + " two Identifications", clause, "Identification Sets", False)

external = Ctx("op1a")
without(0x23)(external)
external.op[14] |= 0x02
expect(run_all(external), "op1a external essence", "378:6.5", "Essence Container Data Sets", False)


def no_mp_timecode(ctx):
    mp = ctx.first(s.KIND_MATERIAL_PACKAGE)
    refs = [r for r in ctx.refs(mp, 0x4403) if r != ctx.timecode_track(mp)[0x3C0A]]
    mp[0x4403] = struct.pack(">II", len(refs), 16) + b"".join(refs)


case("OP1a Material Package without Timecode Track", "op1a", no_mp_timecode, "378:6.5", "Material Package has none")
case("OP-Atom Material Package without Timecode Track", "opatom", no_mp_timecode, "390:7.3.1", "Material Package has none")


def unreferenced_track(ctx):
    sp_items = ctx.first(s.KIND_SOURCE_PACKAGE)
    ctx.copy_track(sp_items, ctx.essence_track(sp_items))


case("OP1a File Package Track without Material Package Track", "op1a", unreferenced_track, "378:6.5", "no Material Package Track references")


def index_in_body(ctx):
    ctx.facts[0].insert(1, dict(ctx.facts[0][0], kind=3, has_essence=False, hbc=0, ibc=9))


case("OP-Atom partition without an Essence Container", "opatom", facts_part(0, "ec_count", 0), "390:8.1", "partition 0 lists 0 Essence Containers")
case("OP-Atom partition with another label", "opatom", facts_part(0, "ecs", [bytes(16)]), "390:8.1", "differs from the Preface or a Partition Pack")
case("OP-Atom Preface without an Essence Container", "opatom", lambda ctx: ctx.facts[2].__setitem__(0x3B0A, struct.pack(">II", 0, 16)), "390:8.1",
     "Preface lists 0 Essence Containers")
case("OP-Atom Preface with another label", "opatom", lambda ctx: ctx.facts[2].__setitem__(0x3B0A, struct.pack(">II", 1, 16) + bytes(16)), "390:8.1",
     "differs from the Preface or a Partition Pack")
case("OP-Atom essence in the Header Partition", "opatom", facts_part(0, "has_essence", True), "390:9", "is not a Body Partition and carries essence")
case("OP-Atom index in a Body Partition", "opatom", index_in_body, "390:9", "carries an Index Table")


def no_footer_pointer(ctx):
    ctx.facts[0][0]["footer"] = 0
    ctx.facts[4] = False


case("OP-Atom no footer and no RIP", "opatom", no_footer_pointer, "390:8.2.4", "FooterPartition 0")

# --- direct calls with synthetic links
base = Ctx("op1a")
model = s.Model(base.sets)
mps = [base.first(s.KIND_MATERIAL_PACKAGE)]
sp = base.first(s.KIND_SOURCE_PACKAGE)
op_1a = bytes(base.op)
direct("OP1a two File Packages", lambda rep: s._check_op1a(rep, op_1a, model, mps, [], {PKG_A: sp, PKG_B: sp}), "378:5.1", "2 Top-Level File Packages",
       lambda rep: s._check_op1a(rep, op_1a, model, mps, [], {PKG_A: sp}))
direct("Single Package with two File Packages", lambda rep: s._check_op_axes(rep, op_1a, model, mps, [({PKG_A, PKG_B}, [], [])], {}, set(), []),
       "8.3.2", "accesses 2 Top-Level File Packages",
       lambda rep: s._check_op_axes(rep, op_1a, model, mps, [({PKG_A}, [], [])], {}, set(), []))

# --- Package hierarchy
case("Material Package has a Descriptor", "op1a", lambda ctx: ctx.first(s.KIND_MATERIAL_PACKAGE).__setitem__(0x4701, bytes(16)), "9.5.3", "has a Descriptor")


def second_timecode_track(ctx):
    mp = ctx.first(s.KIND_MATERIAL_PACKAGE)
    ctx.copy_track(mp, ctx.timecode_track(mp))


case("two Material Package Timecode Tracks", "op1a", second_timecode_track, "9.5.3", "2 Timecode Tracks")


def two_timecode_components(ctx):
    seq = ctx.sequence_of(ctx.timecode_track(ctx.first(s.KIND_MATERIAL_PACKAGE)))
    refs = ctx.refs(seq, 0x1001) * 2
    seq[0x1001] = struct.pack(">II", len(refs), 16) + b"".join(refs)


case("Timecode Track with two components", "op1a", two_timecode_components, "9.5.3", "2 Timecode Components")
case("zero SourcePackageID", "op1a", lambda ctx: ctx.clip_of(ctx.essence_track(ctx.first(s.KIND_MATERIAL_PACKAGE))).__setitem__(0x1101, bytes(32)),
     "9.5.3", "zero SourcePackageID")


def clip_to_mp(ctx):
    mp = ctx.first(s.KIND_MATERIAL_PACKAGE)
    ctx.clip_of(ctx.essence_track(mp))[0x1101] = mp[0x4401]


case("Source Clip references a Material Package", "op1a", clip_to_mp, "9.5.3/E.5", "references a Material Package")
case("File Package without Descriptor", "op1a", lambda ctx: ctx.first(s.KIND_SOURCE_PACKAGE).__setitem__(0x4701, bytes([5]) * 16), "9.5.4", "no resolving Descriptor")


def non_file_descriptor(ctx):
    ctx.first(s.KIND_SOURCE_PACKAGE)[0x4701] = ctx.first(0x18)[0x3C0A]


case("File Package with a non-File Descriptor", "op1a", non_file_descriptor, "E.3", "has no File Descriptor")


def other_track(**kw):
    def f(ctx):
        sp_items = ctx.first(s.KIND_SOURCE_PACKAGE)
        ctx.copy_track(sp_items, ctx.essence_track(sp_items), **kw)
    return f


case("Essence Tracks with different Edit Rates", "op1a", other_track(rate=(1, 3)), "9.5.5", "different Edit Rates")
case("Essence Tracks with different Origins", "op1a", other_track(origin=5), "9.5.5", "different Origins")
case("Essence Tracks with different durations", "op1a", other_track(duration=3), "9.5.5", "different Sequence durations")
case("Essence Container Data links an unknown Package", "op1a", lambda ctx: ctx.first(0x23).__setitem__(0x2701, bytes([1]) * 32), "A.5", "no such Package")


def ecd_to_other_package(ctx):
    extra = ctx.add_package_copy(s.KIND_SOURCE_PACKAGE, ctx.first(s.KIND_SOURCE_PACKAGE))
    ctx.first(0x23)[0x2701] = extra[0x4401]


case("Essence Container Data linked to a non Top-Level Package", "op1a", ecd_to_other_package, "E.5", "not a Top-Level File Package")


def second_clip(ctx):
    seq = ctx.sequence_of(ctx.essence_track(ctx.first(s.KIND_MATERIAL_PACKAGE)))
    refs = ctx.refs(seq, 0x1001) * 2
    seq[0x1001] = struct.pack(">II", len(refs), 16) + b"".join(refs)


case("Single Item with two Source Clips", "op1a", second_clip, "8.3.1", "Single Item: Material Package Essence Track has 2")


def clip_length(ctx):
    clip = ctx.clip_of(ctx.essence_track(ctx.first(s.KIND_MATERIAL_PACKAGE)))
    clip[0x0202] = struct.pack(">q", struct.unpack(">q", clip[0x0202])[0] + 7)


case("Source Clip duration differs", "op1a", clip_length, "8.3.1", "not the same duration")


def playlist_start(ctx):
    ctx.op[12] = 2
    ctx.clip_of(ctx.essence_track(ctx.first(s.KIND_MATERIAL_PACKAGE)))[0x1201] = struct.pack(">q", 5)


case("Play-list Item not at the start", "op1a", playlist_start, "8.3.1", "does not start at the beginning")


def dup_package_uid(ctx):
    ctx.first(s.KIND_SOURCE_PACKAGE)[0x4401] = ctx.first(s.KIND_MATERIAL_PACKAGE)[0x4401]


case("duplicate Package UID", "op1a", dup_package_uid, "B.1", "used by more than one Package")


def malformed_tracks(ctx):
    ctx.first(s.KIND_MATERIAL_PACKAGE)[0x4403] = b"\x00\x00\x00\x01\x00\x00\x00\x10"


case("malformed Tracks batch", "op1a", malformed_tracks, "B.1", "Tracks batch is malformed")


def tracks_ref(target):
    def f(ctx):
        mp = ctx.first(s.KIND_MATERIAL_PACKAGE)
        refs = ctx.refs(mp, 0x4403)
        refs[0] = target(ctx)
        mp[0x4403] = struct.pack(">II", len(refs), 16) + b"".join(refs)
    return f


case("Tracks reference unresolved", "op1a", tracks_ref(lambda ctx: bytes([9]) * 16), "6.8", "Tracks reference")
case("Tracks reference not a Track", "op1a", tracks_ref(lambda ctx: ctx.first(0x18)[0x3C0A]), "B.1", "which is not a Track Set")


def same_track_id(ctx):
    tracks = ctx.tracks(ctx.first(s.KIND_MATERIAL_PACKAGE))
    tracks[1][0x4801] = tracks[0][0x4801]


case("duplicate Track ID", "op1a", same_track_id, "B.7", "lists Track ID")
case("Track Sequence unresolved", "op1a", lambda ctx: ctx.tracks(ctx.first(s.KIND_MATERIAL_PACKAGE))[0].__setitem__(0x4803, bytes([9]) * 16), "6.8",
     "Track Sequence reference")
case("Track Sequence is not a Sequence", "op1a", lambda ctx: ctx.tracks(ctx.first(s.KIND_MATERIAL_PACKAGE))[0].__setitem__(0x4803, ctx.first(0x18)[0x3C0A]),
     "B.6", "is not a Sequence Set")
case("Sequence components batch malformed", "op1a", lambda ctx: ctx.first(s.KIND_SEQUENCE).__setitem__(0x1001, b"\x01"), "B.9", "batch is malformed")
case("Sequence component unresolved", "op1a",
     lambda ctx: ctx.first(s.KIND_SEQUENCE).__setitem__(0x1001, struct.pack(">II", 1, 16) + bytes([9]) * 16), "6.8", "Sequence Structural Components reference")
case("Content Storage lacks Packages", "op1a", lambda ctx: ctx.first(0x18).pop(0x1901), "A.4", "Content Storage lacks required Packages")
case("Content Storage Packages malformed", "op1a", lambda ctx: ctx.first(0x18).__setitem__(0x1901, b"\x01"), "A.4", "Packages batch is malformed")
case("Content Storage Package unresolved", "op1a", lambda ctx: ctx.first(0x18).__setitem__(0x1901, struct.pack(">II", 1, 16) + bytes([9]) * 16), "6.8",
     "Content Storage Packages reference")
case("Content Storage lists a non-Package", "op1a",
     lambda ctx: ctx.first(0x18).__setitem__(0x1901, struct.pack(">II", 1, 16) + ctx.first(0x2F)[0x3C0A]), "E.1", "which is not a Package Set")
case("Preface Content Storage unresolved", "op1a", lambda ctx: ctx.first(0x2F).__setitem__(0x3B03, bytes([9]) * 16), "6.8", "Preface Content Storage reference")
case("Source Clip names a missing Track", "op1a",
     lambda ctx: ctx.clip_of(ctx.essence_track(ctx.first(s.KIND_MATERIAL_PACKAGE))).__setitem__(0x1102, struct.pack(">I", 0x7777)), "B.10", "not a Track of Package")


# --- Identification, Generation UID, fixed lengths
def ident_generation(ctx):
    ctx.first(0x30)[0x0102] = ctx.first(0x30)[0x3C09]


case("Identification with Generation UID", "op1a", ident_generation, "A.3", "Identification Set has a Generation UID")
case("Generation UID unresolved", "op1a", lambda ctx: ctx.first(s.KIND_MATERIAL_PACKAGE).__setitem__(0x0102, bytes([3]) * 16), "7.5.2", "references no Identification")
case("Identification lacks Company Name", "op1a", lambda ctx: ctx.first(0x30).pop(0x3C01), "A.3", "Identification lacks required Company Name")
case("Essence Container Data lacks BodySID", "op1a", lambda ctx: ctx.first(0x23).pop(0x3F07), "A.5", "lacks required BodySID")
case("Primary Package unresolved", "op1a", lambda ctx: ctx.first(0x2F).__setitem__(0x3B08, bytes([4]) * 16), "6.8", "Primary Package reference")

tag0, len0 = next(iter(s.STRUCTURE_ITEM_LENGTHS.items()))
case("structure Item length", "op1a",
     lambda ctx: ctx.first(s.KIND_MATERIAL_PACKAGE).__setitem__(tag0, b"x" * (len0 + 1)), s.STRUCTURE_CLAUSES[tag0 >> 8], "is %d bytes, shall be %d" % (len0 + 1, len0))

dtag, dlen = next(iter(s.DESCRIPTOR_ITEM_LENGTHS.items()))
desc_kind = next(kind for kind, items in base.sets if kind in s.FILE_DESCRIPTOR_KINDS)
case("descriptor Item length", "op1a", lambda ctx: next(i for k, i in ctx.sets if k == desc_kind).__setitem__(dtag, b"x" * (dlen + 1)),
     s.DESCRIPTOR_CLAUSES[dtag >> 8], "descriptor Local Tag %04Xh is %d bytes" % (dtag, dlen + 1))


# --- Multiple Descriptor and picture geometry, called directly
def multi(items, uids):
    return lambda rep: s._check_set_items(rep, 0x44, items, uids)


direct("Multiple Descriptor without File Descriptors", multi({}, {}), "F.3", "lacks required File Descriptors",
       multi({0x3F01: struct.pack(">II", 0, 16)}, {}))
direct("Multiple Descriptor batch malformed", multi({0x3F01: b"\x00"}, {}), "F.3", "batch is malformed")
direct("Multiple Descriptor reference unresolved", multi({0x3F01: struct.pack(">II", 1, 16) + bytes(16)}, {}), "6.8", "Multiple Descriptor references")

U32 = (0x3202, 0x3203, 0x3204, 0x3205, 0x3208, 0x3209)


def geometry(**tags):
    items = {}
    for tag, value in tags.items():
        t = int(tag[1:], 16)
        items[t] = struct.pack(">I" if t in U32 else ">i", value)
    return lambda rep: s._check_picture_geometry(rep, items)


direct("Sampled Height above Stored Height", geometry(t3202=100, t3204=200), "G.1.2", "Sampled Height 200 is greater than Stored Height 100",
       geometry(t3202=200, t3204=100))
direct("Display Width beyond Sampled Width", geometry(t3205=50, t3209=100), "G.1.3", "Display Width 100")
direct("Display Height beyond Sampled Height", geometry(t3204=50, t3208=100), "G.1.3", "Display Height 100")
direct("negative SampledXOffset", geometry(t3206=-1), "G.2.10", "SampledXOffset is -1")
direct("DisplayF2Offset out of range", geometry(t3217=5), "G.2.17", "DisplayF2Offset is 5", geometry(t3217=-1))
direct("Field Dominance 7", lambda rep: s._check_picture_geometry(rep, {0x3212: b"\x07"}), "G.2.19", "Field Dominance 7")
LINE_MAPS = [struct.pack(">IIii", 2, 4, 42, second) for second in (584, 0)]
direct("Video Line Map of two fields in a frame", lambda rep: s._check_picture_geometry(rep, {0x320C: b"\x00", 0x320D: LINE_MAPS[0]}), "G.2.12", "Video Line Map second value is 584",
       lambda rep: s._check_picture_geometry(rep, {0x320C: b"\x00", 0x320D: LINE_MAPS[1]}))

# --- Local Set parsing in check_header_metadata
SET_KEY = bytes.fromhex("060e2b34025301010d01010101012f00")


def header(value):
    data = bytes(8) + value
    return lambda rep: s.check_header_metadata(rep, [(0, SET_KEY, 8, len(value))], data, "t")


tw = struct.pack(">HH", 0x3B03, 16) + bytes(16)
direct("Local Set lists a Local Tag twice", header(tw + tw), "9.3", "lists Local Tag 3B03h twice", header(tw))
direct("Local Set truncated", header(b"\x3b\x03\x00\x10"), "9.3", "local item overruns its set")


# --- Primer
def primer(count, item_len, body):
    return lambda rep: s.check_primer(rep, "t", struct.pack(">II", count, item_len) + body, set())


direct("Primer item length", primer(1, 17, bytes(17)), "9.2", "Primer item length 17", primer(0, 18, b""))
direct("Local Tag 0000h", primer(1, 18, struct.pack(">H", 0) + bytes(16)), "9.2.2", "Local Tag 0000h shall not be used")
unassigned = next(t for t in range(0x7000, 0x8000) if t not in s.load_annex_h())
direct("static Local Tag not in Annex H", primer(1, 18, struct.pack(">H", unassigned) + bytes(16)), "9.2.2", "is not assigned in Annex H")

# --- Index Table Segments
SEG_KEY = bytes.fromhex("060e2b34025301010d01020101100100")


def seg_items(**over):
    d = {0x3C0A: bytes(16), 0x3F0B: struct.pack(">ii", 25, 1), 0x3F0C: struct.pack(">q", 0), 0x3F0D: struct.pack(">q", 2), 0x3F07: struct.pack(">I", 1),
         0x3F06: struct.pack(">I", 1), 0x3F05: struct.pack(">I", 100)}
    for k, v in over.items():
        t = int(k[1:], 16)
        if v is None:
            d.pop(t, None)
        else:
            d[t] = v
    return d


def seg_value(d, extra=b""):
    return b"".join(struct.pack(">HH", t, len(v)) + v for t, v in d.items()) + extra


def segment(d=None, key=SEG_KEY, extra=b""):
    return lambda rep: s.check_index_segment(rep, "t", 1, key, seg_value(d if d is not None else seg_items(), extra))


direct("Index Table Segment version", segment(key=SEG_KEY[:14] + b"\x02" + SEG_KEY[15:]), "11.2.2", "version 02h", segment())
BER_KEY = SEG_KEY[:5] + b"\x13" + SEG_KEY[6:]


def ber_segment(entries):
    """An Index Table Segment with 4-byte BER lengths and that many Index Entries."""
    d = seg_items(t3F05=bytes(4), t3F0D=struct.pack(">q", entries), t3F0A=struct.pack(">II", entries, 11) + bytes(11 * entries))
    return lambda rep: s.check_index_segment(rep, "t", 1, BER_KEY, b"".join(struct.pack(">HBI", t, 0x84, len(v)) + v for t, v in d.items()))


direct("Index Table Segment with BER lengths", ber_segment(10), "11.2.2", "no Item above 65535 bytes", ber_segment(6000))
direct("Index Table Segment truncated", segment(extra=b"\x3f"), "11.2.3", "Index Table Segment:")
direct("Index Table Segment tag twice", segment(extra=struct.pack(">HH", 0x3F05, 4) + bytes(4)), "11.2.3", "lists Local Tag 3F05h twice")
direct("Index Table Segment Item length", segment(seg_items(t3F05=b"\x00")), "11.2.3", "Local Tag 3F05h is 1 bytes, shall be 4")
direct("Index Table Segment without Edit Unit Byte Count", segment(seg_items(t3F05=None)), "11.2.3", "lacks Edit Unit Byte Count")
direct("Index Entry Array missing", segment(seg_items(t3F05=struct.pack(">I", 0))), "11.2.3", "Index Entry Array missing")
direct("Index Entry Array short", segment(seg_items(t3F05=struct.pack(">I", 0), t3F0A=b"\x00")), "11.2.3", "Index Entry Array shorter")
direct("Index Entry Array size", segment(seg_items(t3F05=struct.pack(">I", 0), t3F0A=struct.pack(">II", 2, 11) + bytes(11))), "11.2.3", "Index Entry Array is")
direct("Index Entry length", segment(seg_items(t3F05=struct.pack(">I", 0), t3F0A=struct.pack(">II", 1, 12) + bytes(12), t3F0D=struct.pack(">q", 1))), "11.2.3",
       "Index Entry length 12")
direct("Delta Entry Array short", segment(seg_items(t3F09=b"\x00")), "11.2.3", "Delta Entry Array shorter")
direct("Delta Entry length", segment(seg_items(t3F09=struct.pack(">II", 1, 7) + bytes(7))), "11.2.3", "Delta Entry length 7")
direct("Delta Entry Array size", segment(seg_items(t3F09=struct.pack(">II", 2, 6) + bytes(6))), "11.2.3", "Delta Entry Array is")
direct("Delta Entry names a Slice", segment(seg_items(t3F09=struct.pack(">II", 1, 6) + bytes([0, 3, 0, 0, 0, 0]))), "11.2.3", "names Slice 3",
       segment(seg_items(t3F09=struct.pack(">II", 1, 6) + bytes(6))))


def streams(first, second, same_partition=True):
    def rec(**kw):
        d = {"tag": "x", "index_sid": 1, "body_sid": 1, "slice_count": 0, "delta": None, "edit_rate": b"a", "start": 0, "duration": 5}
        d.update(kw)
        return d
    return lambda rep: s.check_index_streams(rep, [(0, rec(**first)), (0 if same_partition else 1, rec(**second))])


direct("IndexSID streams differ", streams({}, {"body_sid": 2}, False), "11.2.3", "BodySID differs", streams({}, {}, False))
direct("Index Table Segments overlap", streams({"start": 0, "duration": 5}, {"start": 3}), "11.2.1", "overlap or are out of order", streams({"start": 0, "duration": 5}, {"start": 5}))

if failures:
    print("\n".join(failures))
    print("%d of %d structure cases failed" % (len(failures), count))
    sys.exit(1)
print("%d structure cases passed" % count)
