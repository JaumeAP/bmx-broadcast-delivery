# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Unit test of tools/smpte_check/mxf_container.py: Content Packages, System Item coding, wrapping and index of a Generic
Container (ST 379-1 and ST 379-2), with KLV Packets and Header Metadata sets built by hand. The valid variant of each case
must not raise the clause.
Usage: smpte_gc_unit.py CHECKER_DIR
"""

import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_container as gc  # noqa: E402
from mxf_klv import FILL_KEY, Report, iter_klv  # noqa: E402
from mxf_mca import _ul_key  # noqa: E402
from mxf_packages import content_packages  # noqa: E402

failures = []
count = 0


def check(name, ok, got=""):
    global count
    count += 1
    if not ok:
        failures.append("%s: %s" % (name, got))


def case(name, bad, good, clause, text, level="ERROR"):
    """bad, good: functions of a Report."""
    for run, wanted in ((good, False), (bad, True)):
        rep = Report()
        run(rep)
        hit = any(i[0] == level and i[1] == clause and text in i[2] for i in rep.items)
        check("%s, %s" % (name, "wrong" if wanted else "valid"), hit == wanted, rep.items)


# Labels: the wrapping they give, from the documents that register them
for label, wanted in (
        ("01010101010100", None), ("02010101", gc.FRAME), ("02020101", gc.FRAME), ("02020102", gc.CLIP), ("02046001", gc.FRAME),
        ("02046002", gc.CLIP), ("02046003", None), ("02050129", gc.FRAME), ("0205012a", gc.CLIP), ("0205012b", None),
        ("02060100", gc.FRAME), ("02060200", gc.CLIP), ("02060300", gc.FRAME), ("02060400", gc.CLIP), ("02060800", gc.CUSTOM),
        ("02060900", gc.CUSTOM), ("020a0300", gc.CUSTOM), ("020c0100", gc.FRAME), ("020c0200", gc.CLIP), ("020c0300", None),
        ("020d0000", gc.FRAME), ("020e0000", gc.FRAME), ("02106001", gc.FRAME), ("02110200", gc.CLIP), ("02130101", gc.CLIP),
        ("021c0100", gc.FRAME), ("021d0101", gc.CLIP), ("021d0102", gc.FRAME), ("02210300", gc.CLIP), ("02250100", gc.FRAME),
        ("027f0100", None), ("02777777", None)):
    got = gc.wrapping_of(bytes.fromhex("060e2b34040101010d010301" + label))
    check("wrapping of " + label, got == wanted, got)
check("wrapping of a label that is not of the Generic Container", gc.wrapping_of(bytes.fromhex("060e2b34010101ff4b464141000d4d4f")) is None)


# The coding of packs and Local Sets (ST 336), byte 6 of the key
def pack(coding, value):
    return gc.pack_fault(bytes.fromhex("060e2b3402%02x01010d01030104010100" % coding), bytes.fromhex(value))


for name, coding, good, bad in (
        ("Local Set, 2-byte tag and length", 0x53, "0001000299990002000188", "00010003ffff"),
        ("Local Set, 1-byte tag, 2-byte length", 0x43, "830002ffff880000", "830003ffff"),
        ("Local Set, 2-byte tag, BER length", 0x13, "0001820002ffff", "00018200"),
        ("Local Set, BER object identifier tag, BER length", 0x0B, "81010155" "0200", "818181"),
        ("Local Set, 4-byte tag and length", 0x7B, "0000000100000001aa", "00000001000001"),
        ("variable-length pack, BER", 0x04, "02aabb00", "02aa"),
        ("variable-length pack, 4-byte length", 0x64, "00000001aa", "000000"),
        ("variable-length pack, 1-byte length", 0x24, "01aa00", "02aa")):
    check(name, pack(coding, good) is None, pack(coding, good))
    check(name + ", empty", pack(coding, "") is None)
    check(name + ", wrong", pack(coding, bad) is not None)
check("fixed-length pack", pack(0x05, "0102") is None)
for coding in (0x01, 0x02, 0x06, 0x0C):
    check("coding %02xh" % coding, "not a fixed-length pack" in (pack(coding, "") or ""))


# Containers
GC = "060e2b34040101010d010301"
FRAME_WAVE, CLIP_WAVE, FRAME_MPEG, CLIP_MPEG = (bytes.fromhex(GC + b) for b in ("02060100", "02060200", "02046001", "02046002"))
UNKNOWN = bytes.fromhex(GC + "02777777")
SYSTEM = bytes.fromhex("060e2b34024301010d01030104010100")
PICTURE = bytes.fromhex("060e2b34010201010d01030115010500")
SOUND = bytes.fromhex("060e2b34010201010d01030116010100")
TRIPLET = bytes.fromhex("060e2b34020401010d0103017e010000")
DARK = bytes.fromhex("060e2b34025301010d01010101017f00")
SUB_DESCRIPTORS_TAG = 0x8001
UL_TAGS = {_ul_key(bytes.fromhex("060e2b34010101090601010406100000")): SUB_DESCRIPTORS_TAG}


def klv(key, value=b"\x01" * 10):
    return key + b"\x83" + len(value).to_bytes(3, "big") + value


FILL = klv(FILL_KEY)
AUDIO, VIDEO = klv(SOUND), klv(PICTURE)


def uid(n):
    return bytes([n] * 16)


def batch(*refs):
    return struct.pack(">II", len(refs), 16) + b"".join(refs)


def header(tracks=((25, 1, 0, 3),), labels=(FRAME_WAVE,), signalled=True, referenced=True):
    """Sets of a file with one Essence Container, BodySID 1. tracks: (Edit Rate, its denominator, Origin, Duration)."""
    umid = bytes(range(32))
    sets = [(0x23, {0x3F07: struct.pack(">I", 1), 0x2701: umid, 0x3C0A: uid(1)}),
            (0x37, {0x4401: umid, 0x3C0A: uid(2), 0x4701: uid(3), 0x4403: batch(*(uid(100 + 3 * n) for n in range(len(tracks))))})]
    descriptor = {0x3C0A: uid(3), 0x3004: labels[0]}
    if len(labels) > 1:
        descriptor[0x3F01] = batch(*(uid(10 + n) for n in range(len(labels))))
        sets += [(0x48, {0x3C0A: uid(10 + n), 0x3004: label}) for n, label in enumerate(labels)]
    if referenced:
        descriptor[SUB_DESCRIPTORS_TAG] = batch(uid(4))
    sets.append((0x44 if len(labels) > 1 else 0x48, descriptor))
    if signalled:
        sets.append((0x67, {0x3C0A: uid(4)}))
    for n, (rate, den, origin, duration) in enumerate(tracks):
        sets += [(0x3B, {0x3C0A: uid(100 + 3 * n), 0x4803: uid(101 + 3 * n), 0x4B01: struct.pack(">ii", rate, den), 0x4B02: struct.pack(">q", origin)}),
                 (0x0F, {0x3C0A: uid(101 + 3 * n), 0x0202: struct.pack(">q", duration), 0x1001: batch(uid(102 + 3 * n))}),
                 (0x11, {0x3C0A: uid(102 + 3 * n)})]
    return sets


def segment(eubc=0, start=0, duration=3, offsets=(), body_sid=1):
    entries = b"".join(struct.pack(">bbBQ", 0, 0, 0x80, o) for o in offsets)
    return (0, {"body_sid": body_sid, "start": start, "duration": duration, "eubc": eubc, "entry_len": 11, "slice_count": 0, "entries": entries})


def container(essence, segments=(), **kw):
    """The checks on an Essence Container of these bytes."""
    def run(rep):
        sets = header(**kw)
        headers = gc.essence_containers(sets, UL_TAGS)
        constrained = gc.constrained_containers(rep, sets, headers)
        klvs = [(0, bytes(16), 0, 0)] + list(iter_klv(essence, 0, len(essence)))
        partitions = [{"body_sid": 1, "status": 4, "klv_index": 0, "body_offset": 0}]
        gc.check_containers(rep, headers, constrained, content_packages(klvs, partitions), list(segments), essence)
        run.unread = rep.unread
    return run


plain = {"signalled": False, "referenced": False}
three = container(AUDIO * 3)
rep = Report()
three(rep)
check("a valid frame-wrapped container", [i for i in rep.items if i[0] != "INFO"] == [] and not rep.unread, (rep.items, rep.unread))
clip = klv(SOUND, bytes(30))
CLIP = {"labels": (CLIP_WAVE,)}
good_clip = container(clip, [segment(eubc=10)], **CLIP)
rep = Report()
good_clip(rep)
check("a valid clip-wrapped container", [i for i in rep.items if i[0] != "INFO"] == [] and not rep.unread, (rep.items, rep.unread))

case("KLV Packet that is no element", container((AUDIO + klv(DARK)) * 3, **plain), container((AUDIO + FILL) * 3, **plain), "379-1:5", "is not a Generic Container element")
case("System Item coding", container((klv(SYSTEM, b"\x83\x00\x05a") + AUDIO) * 3, **plain), container((klv(SYSTEM, b"\x83\x00\x01a") + AUDIO) * 3, **plain),
     "379-1:6.2.2", "do not end where its value ends")
case("clip wrapping with Content Packages", container(AUDIO * 3, **CLIP, **plain), container(AUDIO, **CLIP, **plain), "379-1:5.4.2", "has 3 Content Packages, shall be 1")
case("clip wrapping in a sub-descriptor", container((VIDEO + AUDIO) * 3, labels=(UNKNOWN, FRAME_MPEG, CLIP_WAVE), **plain),
     container((VIDEO + AUDIO) * 3, labels=(UNKNOWN, FRAME_MPEG, FRAME_WAVE), **plain), "379-1:5.4.2", "shall be 1")
case("frame wrapping in one Content Package", container(AUDIO, tracks=((25, 1, 0, 50),), **plain), container(AUDIO, tracks=((25, 1, 0, 1),), **plain),
     "379-1:5.4.1", "the one Content Package holds 50 Edit Units")
case("one slow frame", container(AUDIO, tracks=((25, 1, 0, 50),), **plain), container(AUDIO, tracks=((1, 5, 0, 1),), **plain), "379-1:5.4.1", "the one Content Package")

case("Container Constraints not referenced", container(AUDIO * 3, referenced=False), three, "379-2:7", "is not in the SubDescriptors")
case("Container Constraints signalled", three, container(AUDIO * 3, **plain), "379-2:7", "constraints apply", "INFO")
case("two KLV Fill items", container((AUDIO + FILL * 2) * 3), container((AUDIO + FILL) * 3), "379-2:8.2", "more than one KLV Fill")
case("two KLV Fill items, not constrained", container((AUDIO + FILL * 2) * 3), container((AUDIO + FILL * 2) * 3, **plain), "379-2:8.2", "more than one KLV Fill")
case("KLV Fill missing", container((AUDIO + FILL) * 2 + AUDIO), container((AUDIO + FILL) * 3), "379-2:8.3", "not at the places")
case("Tracks of different durations", container((VIDEO + AUDIO) * 3, tracks=((25, 1, 0, 3), (25, 1, 0, 2)), labels=(FRAME_MPEG, FRAME_WAVE)),
     container((VIDEO + AUDIO) * 3, tracks=((25, 1, 0, 3), (25, 1, 0, 3)), labels=(FRAME_MPEG, FRAME_WAVE)), "379-2:8.5", "different durations")
case("Tracks of different Edit Rates", container((VIDEO + AUDIO) * 3, tracks=((25, 1, 0, 3), (50, 1, 0, 6))),
     container((VIDEO + AUDIO) * 3, tracks=((25, 1, 0, 3), (25, 1, 0, 3))), "379-2:8.4.1", "different Edit Rates")
case("Content Packages missing", container(AUDIO * 2), container(AUDIO * 4), "379-2:8.4.1", "2 Content Packages for 3 Edit Units")
case("Origin counts", container(AUDIO * 3, tracks=((25, 1, 1, 3),)), container(AUDIO * 4, tracks=((25, 1, 1, 3),)), "379-2:8.4.1", "3 Content Packages for 4 Edit Units")
case("no Duration", container(AUDIO * 2), container(AUDIO * 2, tracks=((25, 1, 0, -1),)), "379-2:8.4.1", "Content Packages for")
case("clip wrapping with two elements", container(VIDEO + AUDIO, labels=(CLIP_MPEG, CLIP_WAVE)), good_clip, "379-2:8.4.2", "with 2 elements, shall be one")
case("clip wrapping of one picture", container(VIDEO, labels=(CLIP_MPEG,), tracks=((25, 1, 0, 1),)), container(VIDEO, labels=(CLIP_MPEG,), tracks=((25, 1, 0, 2),)),
     "379-2:8.1", "clip wrapping of one picture")
case("clip of one sound frame", container(VIDEO, labels=(CLIP_MPEG,), tracks=((25, 1, 0, 1),)), container(AUDIO, tracks=((25, 1, 0, 1),), **CLIP), "379-2:8.1", "one picture")
case("CBE index longer than the clip", container(clip, [segment(eubc=11)], **CLIP), good_clip, "379-2:8.4.4", "goes to byte 33 of the value of the clip, it has 30")
case("index of another container", container(clip, [segment(eubc=11)], **CLIP), container(clip, [segment(eubc=11, body_sid=2)], **CLIP), "379-2:8.4.4", "goes to byte")
case("VBE offset past the clip", container(clip, [segment(offsets=(0, 10, 30))], **CLIP), container(clip, [segment(offsets=(0, 10, 29))], **CLIP),
     "379-2:8.4.4", "a Stream Offset is not in the value")
case("VBE index from the key", container(clip, [segment(offsets=(20, 25, 28))], **CLIP), container(clip, [segment(start=3, offsets=(20, 25, 28))], **CLIP),
     "379-2:8.4.4", "the first Stream Offset is not 0")
case("index without a start", container(clip, [segment(eubc=11)], **CLIP), container(clip, [segment(eubc=11, start=None)], **CLIP), "379-2:8.4.4", "goes to byte")

for name, run, wanted in (("a label that is not known", container(AUDIO * 3, labels=(UNKNOWN,)), {"ST 379-1", "ST 379-2"}),
                          ("encrypted elements", container(klv(TRIPLET) * 3 + klv(DARK)), set())):
    rep = Report()
    run(rep)
    check(name, set(rep.unread) == wanted and [i for i in rep.items if i[0] != "INFO"] == [], (rep.items, rep.unread))

for failure in failures:
    print("FAIL " + failure)
print("%d checks, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
