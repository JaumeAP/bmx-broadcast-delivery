#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of the Generic Container layout, Track Number and ST 382 Wave checks of tools/smpte_check/mxf_essence.py.

Content Package templates are built by hand; the Track Number and Wave checks take the sets, statistics and labels of a valid
sample, break them in memory and check again. The valid variant of each case must not raise the clause.
Usage: smpte_essence_unit.py CHECKER_DIR SAMPLE
"""

import copy
import struct
import sys

checker_dir, sample = sys.argv[1:3]
sys.path.insert(0, checker_dir)
import mxf_essence as e  # noqa: E402
import mxf_smpte_check as c  # noqa: E402

failures = []
count = 0
seen = {}
originals = {}
for name in ("check_track_numbers", "check_wave_mapping"):
    originals[name] = getattr(c, name)

    def make(name):
        def wrapper(rep, *args):
            seen[name] = args
            return originals[name](rep, *args)
        return wrapper

    setattr(c, name, make(name))
c.check(sample)
for name, fn in originals.items():
    setattr(c, name, fn)


def expect(rep, name, clause, text, present):
    global count
    count += 1
    hit = any(i[1] == clause and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def case(name, bad, good, clause, text):
    rep = c.Report()
    good(rep)
    expect(rep, name + " (valid)", clause, text, False)
    rep = c.Report()
    bad(rep)
    expect(rep, name, clause, text, True)


def element(item, count=1, kind=5, number=0, prefix="060e2b34010201010d010301"):
    return bytes.fromhex(prefix) + bytes([item, count, kind, number])


SYSTEM = bytes.fromhex("060e2b34020501010d010301") + bytes([0x04, 1, 1, 0])
PICTURE = element(0x15)
SOUND = element(0x16, 1, 3, 0)


def layout(template, constrained=False):
    return lambda rep: e.check_gc_layout(rep, 1, template, constrained)


GOOD = [SYSTEM, PICTURE, SOUND]
case("System Item key", layout([SYSTEM[:4] + b"\x01" + SYSTEM[5:], PICTURE]), layout(GOOD), "379-1:6.2.1", "does not match Table 1 bytes 1 to 7")
case("essence key prefix", layout([SYSTEM, element(0x15, prefix="060e2b34010202010d010301")]), layout(GOOD), "379-1:7.1", "does not start with the Table 2 bytes 1 to 7")
case("Item Type", layout([SYSTEM, element(0x30)]), layout(GOOD), "379-1:7.1", "not in Table 1 or Table 2")
case("Element Count out of range", layout([SYSTEM, element(0x15, 0)]), layout(GOOD), "379-1:7.1", "out of range")
case("Items not contiguous", layout([SYSTEM, PICTURE, SOUND, element(0x15, 1, 5, 1)]), layout(GOOD), "379-1:5.3", "contiguous group")
case("System Item not first", layout([PICTURE, SYSTEM]), layout(GOOD), "379-1:5.3", "does not come first")
case("System Item Element Identifier", layout([SYSTEM[:14] + b"\x02" + SYSTEM[15:], PICTURE]), layout(GOOD), "379-1:6.2.1", "shall be 01h")
case("Element Count differs from the Elements", layout([SYSTEM, element(0x15, 1), element(0x15, 1, 5, 1)]), layout(GOOD), "379-1:7.1", "Element Count byte says")
case("127 Elements", layout([element(0x15, 127, 5, n) for n in range(128)]), layout([element(0x15, 127, 5, n) for n in range(127)]), "379-1:5.1", "shall be up to 127")
case("Element Numbers not unique", layout([element(0x17, 2, 1, 1), element(0x17, 2, 2, 1)]), layout([element(0x17, 2, 1, 1), element(0x17, 2, 2, 2)]),
     "379-1:7.1", "with the same Element Number")
case("Element Numbers with a gap", layout([element(0x16, 2, 3, 0), element(0x16, 2, 3, 2)]), layout([element(0x16, 2, 3, 4), element(0x16, 2, 3, 5)]),
     "379-1:7.1", "each one should be the one before plus 1")
SYSTEM_14 = SYSTEM[:12] + b"\x14" + SYSTEM[13:]
case("two System Items of different kinds", layout([SYSTEM, PICTURE, SYSTEM_14]), layout([SYSTEM, SYSTEM_14, PICTURE]), "379-1:5.3", "contiguous group")
case("no System Item", layout([PICTURE, SOUND]), layout([PICTURE]), "379-1:5.3", "one Element is recommended")
PICTURE_V2 = PICTURE[:7] + b"\x02" + PICTURE[8:]
case("version of an essence key", layout([PICTURE_V2], True), layout([PICTURE_V2]), "379-2:10.1", "version 02h")
case("version of a System Item key", layout([SYSTEM[:7] + b"\x02" + SYSTEM[8:], PICTURE], True), layout(GOOD, True), "379-2:9.2.1", "version 02h")
case("identical keys", layout([SOUND, SOUND], True), layout([SOUND, SOUND]), "379-2:8.5.1", "identical keys")

sets_t, state_t = seen["check_track_numbers"]


def track_numbers(mutate):
    def run(rep):
        sets, state = copy.deepcopy(sets_t), copy.deepcopy(state_t)
        mutate(sets, state)
        e.check_track_numbers(rep, sets, state)
    return run


def same_number(sets, state):
    essence = [items for kind, items in sets if kind == 0x3B and 0x4804 in items]
    for items in essence:
        items[0x4804] = essence[0][0x4804]


def many_elements(sets, state):
    for body in state.values():
        body["template"] = list(body["template"]) + [element(0x16, 1, 3, n) for n in range(100, 125)]


case("Track Numbers shared", track_numbers(same_number), track_numbers(lambda s, st: None), "379-1:7.3", "share a Track Number")


def system_track(in_container):
    """A Track of the File Package has the number of a System Item element (6.3)."""
    def mutate(sets, state):
        track = next(items for kind, items in sets if kind == 0x3B and items.get(0x4804, bytes(4)) != bytes(4))
        for body in state.values():
            body["template"] = ([SYSTEM] if in_container else []) + [k for k in body["template"] if k[12:] != track[0x4804]]
        track[0x4804] = SYSTEM[12:]
    return mutate


case("Track of a System Item element", track_numbers(system_track(False)), track_numbers(system_track(True)), "379-1:7.3", "Track Number 04010100 matches no essence")
case("many orphan Elements", track_numbers(many_elements), track_numbers(lambda s, st: None), "379-1:7.3", "and 5 more")



# ST 378 6.4.1 and 6.4.2: qualifier bits 1 and 2 of the OP1a label
def streaming(qualifier, seconds, mutate=lambda body: None):
    """The sample with byte 15 of its label, its Essence Track durations and its Essence Container state changed."""
    def run(rep):
        sets, state = copy.deepcopy(sets_t), copy.deepcopy(state_t)
        for body in state.values():
            mutate(body)
        sequences = {items[0x4803]: items for kind, items in sets if kind == 0x3B and 0x4803 in items}
        for kind, items in sets:
            if kind == 0x0F and items.get(0x3C0A) in sequences:
                num, den = struct.unpack(">ii", sequences[items[0x3C0A]][0x4B01])
                items[0x0202] = struct.pack(">q", seconds * num // den)
        e.check_op1a_qualifiers(rep, bytes.fromhex("060e2b34040101010d0102010101") + bytes([qualifier, 0]), sets, state)
    return run


def once(body):
    """Every element occurs once: clip wrapped."""
    body.update(groups=1, done=False)


def once_alone(body):
    once(body)
    body["template"] = [SYSTEM, body["template"][0]]


case("external essence bit", streaming(0x0B, 5), streaming(0x09, 5), "378:6.4.1", "should be in the file")
case("non-stream bit on an interleaved file", streaming(0x0D, 5), streaming(0x09, 5), "378:6.4.2", "is interleaved or frame wrapped")
case("non-stream bit on a clip-wrapped file", streaming(0x0D, 5, once), streaming(0x09, 5), "378:6.4.2", "should be streamable")
case("stream bit on elements that are not interleaved", streaming(0x09, 5, once), streaming(0x09, 5), "378:6.4.2", "are not interleaved")
for name, valid in (("one clip-wrapped element", streaming(0x01, 5, once_alone)), ("one second", streaming(0x09, 1, once))):
    rep = c.Report()
    valid(rep)
    expect(rep, "stream bit, " + name, "378:6.4.2", "", False)

sets_w, stats_w, ecs_w = seen["check_wave_mapping"]


def wave(mutate):
    def run(rep):
        sets, stats = copy.deepcopy(sets_w), copy.deepcopy(stats_w)
        mutate(sets, stats)
        e.check_wave_mapping(rep, sets, stats, ecs_w)
    return run


def wave_descriptors(sets):
    return [items for kind, items in sets if kind in e.WAVE_DESCRIPTOR_KINDS]


def no_block_align(sets, stats):
    wave_descriptors(sets)[0].pop(0x3D0A, None)


def bad_length(sets, stats):
    wave_descriptors(sets)[0][0x3D0B] = b"\x00\x00\x00"


def locked_unequal(sets, stats):
    for items in wave_descriptors(sets):
        items[0x3D02] = b"\x01"
    for key, (n, low, high, sizes) in list(stats.items()):
        if key[1][12] == 0x16:
            stats[key] = (max(n, 3), low, low + 1, sizes)


case("Wave descriptor without Block Align", wave(no_block_align), wave(lambda s, st: None), "382:A.1", "lacks required Block Align")
case("Wave descriptor Item length", wave(bad_length), wave(lambda s, st: None), "382:A.1", "Local Tag 3D0Bh is 3 bytes")
case("Locked sound element sizes", wave(locked_unequal), wave(lambda s, st: None), "382:6.2", "Locked and sample rate is a multiple")

if failures:
    print("\n".join(failures))
    print("%d of %d essence cases failed" % (len(failures), count))
    sys.exit(1)
print("%d essence cases passed" % count)
