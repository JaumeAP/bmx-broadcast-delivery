#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_st429_3.py (ST 429-3 D-Cinema Track File).

bmx writes no D-Cinema Track File, so partitions, sets and KLVs are built by hand, checked once as valid and then broken
one rule at a time. The valid variant of each case must not raise the clause. Usage: smpte_st429_3_unit.py CHECKER_DIR
"""

import copy
import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_klv as k  # noqa: E402
import mxf_st429_3 as m  # noqa: E402

failures = []
count = 0


def expect(rep, name, clause, text, present):
    global count
    count += 1
    hit = any(i[1] == clause and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def uid(n):
    return bytes([n]) * 16


def batch(uids):
    return struct.pack(">II", len(uids), 16) + b"".join(uids)


GC = bytes.fromhex("060e2b34") + b"\x01\x02\x01\x01" + bytes.fromhex("0d010301")
OP = bytes.fromhex("060e2b34" "04010102" "0d010201" "10000000")
UMID = bytes.fromhex("060a2b34" "01010105" "01010f20" "13000000") + bytes(range(1, 17))
RATE = struct.pack(">ii", 24, 1)
SOURCE_UMID = b"\x02" * 32


def state():
    partitions = [
        {"kind": 2, "status": 4, "kag": 1, "index_sid": 0, "klv_index": 0, "op": OP},
        {"kind": 3, "status": 4, "kag": 1, "index_sid": 0, "klv_index": 2, "op": OP},
        {"kind": 4, "status": 4, "kag": 1, "index_sid": 129, "klv_index": 5, "op": OP},
    ]
    element = GC[:12] + b"\x16\x01\x01\x01"
    klvs = [(0, bytes(16), 0, 0), (0, k.PRIMER_KEY, 0, 0), (0, bytes(16), 0, 0), (0, element, 0, 0), (0, bytes(16), 0, 0), (0, bytes(16), 0, 0)]
    # The File Package has an Essence Track of one Edit Unit, a second Track of the same rate and a Timecode Track that starts at 100
    sets = [
        (k.KIND_SOURCE_PACKAGE, {0x3C0A: uid(1), 0x4401: UMID, 0x4403: batch([uid(2), uid(3), uid(7)]), 0x4701: uid(4)}),
        (k.KIND_TIMELINE_TRACK, {0x3C0A: uid(2), 0x4B01: RATE, 0x4803: uid(8), 0x4801: struct.pack(">I", 2)}),
        (k.KIND_TIMELINE_TRACK, {0x3C0A: uid(3), 0x4B01: RATE}),
        (k.KIND_TIMELINE_TRACK, {0x3C0A: uid(7), 0x4B01: struct.pack(">ii", 24, 1), 0x4803: uid(5), 0x4801: struct.pack(">I", 7)}),
        (0x42, {0x3C0A: uid(4), 0x3004: bytes(16), 0x3D03: struct.pack(">ii", 48000, 1), 0x3D01: struct.pack(">I", 24)}),
        (k.KIND_SEQUENCE, {0x3C0A: uid(5), 0x1001: batch([uid(6)])}),
        (k.KIND_TIMECODE, {0x3C0A: uid(6), 0x1501: struct.pack(">q", 100)}),
        (k.KIND_SEQUENCE, {0x3C0A: uid(8), 0x0202: struct.pack(">q", 1), 0x1001: batch([uid(9)])}),
        (k.KIND_SOURCE_CLIP, {0x3C0A: uid(9), 0x1101: SOURCE_UMID, 0x1201: struct.pack(">q", 40)}),
        (k.KIND_MATERIAL_PACKAGE, {0x3C0A: uid(10), 0x4401: b"\x01" * 32, 0x4403: batch([uid(7)])}),
        (k.KIND_SOURCE_PACKAGE, {0x3C0A: uid(11), 0x4401: SOURCE_UMID, 0x4403: batch([uid(12)])}),
        (k.KIND_TIMELINE_TRACK, {0x3C0A: uid(12), 0x4B01: RATE, 0x4803: uid(13)}),
        (k.KIND_SEQUENCE, {0x3C0A: uid(13), 0x1001: batch([uid(14)])}),
        (k.KIND_TIMECODE, {0x3C0A: uid(14), 0x1501: struct.pack(">q", 60)}),
    ]
    return {"partitions": partitions, "klvs": klvs, "sets": sets, "rip": True, "triplets": [], "data": b""}


def run(mutate):
    def go(rep):
        st = mutate(copy.deepcopy(state()))
        m.check_st429_3(rep, st["partitions"], st["sets"], st["klvs"], st["rip"], st["triplets"], st["data"])
    return go


def case(name, mutate, clause, text):
    rep = k.Report()
    run(lambda st: st)(rep)
    expect(rep, name + " (valid)", clause, text, False)
    rep = k.Report()
    run(mutate)(rep)
    expect(rep, name, clause, text, True)


def part(n, **kw):
    def mut(st):
        st["partitions"][n].update(kw)
        return st
    return mut


def edit(fn):
    def mut(st):
        fn(st)
        return st
    return mut


def source(st):
    return st["sets"][0][1]


case("extra body partition", edit(lambda st: st["partitions"].insert(2, dict(st["partitions"][1]))), "429-3:6.3.5", "partition kinds [2, 3, 3, 4]")
case("no body partition", edit(lambda st: st["partitions"].pop(1)), "429-3:6.3.5", "partition kinds [2, 4]")
case("open partition", part(1, status=3), "429-3:6.3.5", "partition 1 is not closed and complete")
case("KAG", part(0, kag=512), "429-3:6.3.7", "partition 0 has KAG 512")
case("no RIP", edit(lambda st: st.update(rip=False)), "429-3:6.3.5", "no Random Index Pack")
case("second Primer", edit(lambda st: st["klvs"].append((0, k.PRIMER_KEY, 0, 0))), "429-3:6.3.5", "Header Metadata outside the Header")
case("index in body", part(1, index_sid=129), "429-3:6.3.6", "outside the Footer")
case("index in header", part(0, index_sid=129), "429-3:6.3.6", "outside the Footer")
case("no index in footer", part(2, index_sid=0), "429-3:6.3.6", "carries no Index Table")
case("system item", edit(lambda st: st["klvs"].insert(3, (0, GC[:12] + b"\x04\x01\x01\x01", 0, 0))), "429-3:6.3.3", "System Item")
case("system item 14h", edit(lambda st: st["klvs"].insert(3, (0, GC[:12] + b"\x14\x01\x01\x01", 0, 0))), "429-3:6.3.3", "System Item")
case("interleaving", edit(lambda st: st["klvs"].insert(3, (0, GC[:12] + b"\x15\x01\x01\x01", 0, 0))), "429-3:6.3.2", "interleaves 2 essence tracks")
case("edit rates", edit(lambda st: st["sets"][2][1].update({0x4B01: struct.pack(">ii", 25, 1)})), "429-3:6.3.9", "2 different edit rates")
case("timecode segments", edit(lambda st: st["sets"][5][1].update({0x1001: batch([uid(6), uid(6)])})), "429-3:9.2", "holds 2 components")
case("Package UID byte 11", edit(lambda st: source(st).update({0x4401: UMID[:10] + b"\x0e" + UMID[11:]})), "429-3:9.3.2", "bytes 11 and 12 are 0e 20")
case("Package UID byte 12", edit(lambda st: source(st).update({0x4401: UMID[:11] + b"\x21" + UMID[12:]})), "429-3:9.3.2", "bytes 11 and 12 are 0f 21")
case("Package UID instance", edit(lambda st: source(st).update({0x4401: UMID[:14] + b"\x01" + UMID[15:]})), "429-3:9.3.2", "instance number is not 0")

case("Package UID prefix", edit(lambda st: source(st).update({0x4401: b"\x07" + UMID[1:]})), "429-3:9.3.2", "is not a basic UMID")
case("Package UID byte 9", edit(lambda st: source(st).update({0x4401: UMID[:8] + b"\x02" + UMID[9:]})), "429-3:9.3.2", "is not a basic UMID")
case("Package UID length byte", edit(lambda st: source(st).update({0x4401: UMID[:12] + b"\x33" + UMID[13:]})), "429-3:9.3.2", "is not a basic UMID")
CODING_A, CODING_B = uid(0x61), uid(0x62)
case("two picture types", edit(lambda st: st["sets"].extend([(0x28, {0x3C0A: uid(21), 0x3201: CODING_A}), (0x29, {0x3C0A: uid(22), 0x3201: CODING_B})])),
     "429-3:6.3.8", "Picture essence of 2 different types")
case("two sound types", edit(lambda st: st["sets"].extend([(0x42, {0x3C0A: uid(21), 0x3D06: CODING_A}), (0x48, {0x3C0A: uid(22), 0x3D06: CODING_B})])),
     "429-3:6.3.8", "Sound essence of 2 different types")
rep = k.Report()
run(edit(lambda st: st["sets"].extend([(0x28, {0x3C0A: uid(21), 0x3201: CODING_A}), (0x29, {0x3C0A: uid(22), 0x3201: CODING_A}),
                                       (0x42, {0x3C0A: uid(23), 0x3D06: CODING_B})])))(rep)
expect(rep, "same types", "429-3:6.3.8", "different types", False)
DM = (m.KIND_DM_SEGMENT, {0x3C0A: uid(30)})
case("DM without label", edit(lambda st: st["sets"].extend([(m.KIND_PREFACE, {0x3C0A: uid(31)}), DM])), "429-3:10", "without a DM Label")
case("DM without Preface", edit(lambda st: st["sets"].append(DM)), "429-3:10", "without a DM Label")
rep = k.Report()
run(edit(lambda st: st["sets"].extend([(m.KIND_PREFACE, {0x3C0A: uid(31), 0x3B0B: batch([uid(32)])}), DM])))(rep)
expect(rep, "DM with label", "429-3:10", "without a DM Label", False)

# Packages that are not Top-Level File Packages, and malformed batches, are left alone
for name, fn in (("no descriptor", lambda st: source(st).pop(0x4701)),
                 ("tape descriptor", lambda st: st["sets"].__setitem__(4, (0x2E, {0x3C0A: uid(4)}))),
                 ("short UMID", lambda st: source(st).update({0x4401: b"\x00" * 8})),
                 ("short track batch", lambda st: source(st).update({0x4403: b"\x00"}))):
    rep = k.Report()
    run(lambda st, fn=fn: (fn(st), st)[1])(rep)
    expect(rep, "ignored: " + name, "429-3:9.3.2", "Package UID", False)
    expect(rep, "ignored: " + name, "429-3:6.3.9", "edit rates", False)

# 6.2, 7: Operational Pattern
case("OP1a", part(0, op=OP[:12] + b"\x01\x01\x01\x00"), "429-3:6.2", "is not OP-Atom")
case("OP-Atom with several clips", part(0, op=OP[:13] + b"\x01\x00\x00"), "429-3:7", "bit 0 of byte 14")

# 6.3.1, 8: the elements of the Body Partition
SOUND, PICTURE = GC[:12] + b"\x16\x01\x01\x01", GC[:12] + b"\x15\x01\x08\x01"
CODESTREAM = b"\xff\x4f\xff\x51" + struct.pack(">HHIIIIIIIIH", 47, 3, 1998, 1080, 0, 0, 1998, 1080, 0, 0, 3) + b"\x0b\x01\x01" * 3 + b"\xff\x52"


def frames(contents, kind=0x29, key=PICTURE, encrypt=None):
    """A Picture Track File with these pictures; encrypt: Plaintext Offset of the Encrypted Triplets that hold them."""
    def fn(st):
        st["klvs"][3:4], st["data"] = [], b""
        for content in contents:
            if encrypt is not None:
                st["triplets"].append((1, {"at": len(st["data"]), "source_value": (5, 0), "source_key": key, "plaintext_offset": encrypt}))
                content = bytes(37) + content
            st["klvs"].insert(-2, (0, TRIPLET if encrypt is not None else key, len(st["data"]), len(content)))
            st["data"] += content
        st["partitions"][2]["klv_index"] = 3 + len(contents)
        st["sets"][4] = (kind, {0x3C0A: uid(4), 0x3004: bytes(16)})
        st["sets"][7][1][0x0202] = struct.pack(">q", len(contents))
    return fn


TRIPLET = bytes.fromhex("060e2b34020401010d010301027e0100")
OTHER = CODESTREAM.replace(struct.pack(">II", 1998, 1080), struct.pack(">II", 2048, 858))
NOT_READ = "the image structure of the pictures"
case("two elements in one Edit Unit", edit(lambda st: st["klvs"].insert(3, st["klvs"][3]) or st["partitions"][2].update(klv_index=6)), "429-3:6.3.1", "has 2 elements and the Track 1 Edit Units, shall have one element")
case("clip wrapping", edit(lambda st: st["sets"][7][1].update({0x0202: struct.pack(">q", 24)})), "429-3:6.3.1", "has 1 elements and the Track 24")
case("a data element in a sound file", edit(lambda st: st["klvs"].__setitem__(3, (0, GC[:12] + b"\x17\x01\x01\x01", 0, 0))), "429-3:8.3.1", "not a Generic Container Sound Element")
case("a sound element in a picture file", edit(frames([CODESTREAM], key=SOUND)), "429-3:8.2.1", "not a Generic Container Picture Element")
case("two image structures", edit(frames([CODESTREAM, OTHER])), "429-3:8.2.2", "the pictures have 2 different image structures")
case("two image structures behind a clear header", edit(frames([CODESTREAM, OTHER], encrypt=len(CODESTREAM))), "429-3:8.2.2", "the pictures have 2 different")
case("two bit depths", edit(lambda st: st["sets"].append((0x48, {0x3C0A: uid(40), 0x3D03: struct.pack(">ii", 48000, 1), 0x3D01: struct.pack(">I", 16)}))), "429-3:8.3.2", "2 different sample rates")
for name, fn, unread in (("pictures of one structure", frames([CODESTREAM, CODESTREAM[:-1] + b"\x53"]), False),
                         ("other Rsiz", frames([CODESTREAM, CODESTREAM[:6] + b"\x00\x04" + CODESTREAM[8:]]), False),
                         ("encrypted pictures", frames([CODESTREAM, CODESTREAM], encrypt=0), True),
                         ("encrypted after the header", frames([CODESTREAM, CODESTREAM], encrypt=len(CODESTREAM)), False),
                         ("MPEG pictures", frames([b"\0\0\1\xb3" + bytes(60)]), True),
                         ("a cut SIZ", frames([CODESTREAM[:20]]), True)):
    rep = k.Report()
    run(edit(fn))(rep)
    expect(rep, name, "429-3:8.2.2", "different image", False)
    expect(rep, name, "429-3:8.2.1", "Picture Element", False)
    expect(rep, name, "429-3:6.3.1", "Edit Units", False)
    count += 1
    if (NOT_READ in rep.unread.get("ST 429-3", "")) != unread:
        failures.append("%s: unread %r" % (name, rep.unread))


def stereo(elements):
    def fn(st):
        frames([CODESTREAM] * elements)(st)
        st["sets"].append((m.KIND_STEREOSCOPIC, {0x3C0A: uid(41)}))
        st["sets"][7][1][0x0202] = struct.pack(">q", 2)
    return fn


for elements in (4, 3):
    rep = k.Report()
    run(edit(stereo(elements)))(rep)
    expect(rep, "stereoscopic, %d elements" % elements, "429-3:6.3.1", "two (stereoscopic)", elements != 4)

# 9.2, 9.3.2, 10
case("no Material Package timecode", edit(lambda st: st["sets"][9][1].update({0x4403: batch([])})), "429-3:9.2.2", "Material Package has no Timecode")
case("no File Package timecode", edit(lambda st: source(st).update({0x4403: batch([uid(2)])})), "429-3:9.2.3", "File Package has no Timecode")
case("Timecode Stream", edit(lambda st: st["sets"].append((0x16, {0x3C0A: uid(42)}))), "429-3:9.2.1", "has a Timecode Stream")
case("start of the timecode", edit(lambda st: st["sets"][6][1].update({0x1501: struct.pack(">q", 0)})), "429-3:9.2.3", "starts at frame 0, the one of its Source Package at 100")
case("Package UID byte 8", edit(lambda st: source(st).update({0x4401: UMID[:7] + b"\x01" + UMID[8:]})), "429-3:9.3.2", "is not a basic UMID")
case("material number 0", edit(lambda st: source(st).update({0x4401: UMID[:16] + bytes(16)})), "429-3:9.3.2", "material number of the Package UID is 0")
rep = k.Report()
run(edit(lambda st: (st["sets"][11][1].update({0x4B01: struct.pack(">ii", 25, 1)}), st["sets"][6][1].update({0x1501: bytes(8)}))))(rep)
expect(rep, "a Source Package of another rate", "429-3:9.2.3", "starts at", False)


def dm_track(kind):
    return edit(lambda st: st["sets"].extend([(m.KIND_DM_SEGMENT, {0x3C0A: uid(30)}), (k.KIND_SEQUENCE, {0x3C0A: uid(31), 0x1001: batch([uid(30)])}),
                                              (kind, {0x3C0A: uid(32), 0x4803: uid(31), 0x4B01: RATE})]) or source(st).update({0x4403: batch([uid(2), uid(3), uid(7), uid(32)])}))


case("DM Segment in a Timeline Track", dm_track(k.KIND_TIMELINE_TRACK), "429-3:10", "is not a Static Track")
rep = k.Report()
run(dm_track(k.KIND_STATIC_TRACK))(rep)
expect(rep, "DM Segment in a Static Track", "429-3:10", "is not a Static Track", False)

if failures:
    print("\n".join(failures))
    print("%d of %d ST 429-3 cases failed" % (len(failures), count))
    sys.exit(1)
print("%d ST 429-3 cases passed" % count)
