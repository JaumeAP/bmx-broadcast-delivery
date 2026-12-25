#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of the partition role, Preface and Random Index Pack checks of tools/smpte_check/mxf_smpte_check.py.

The Partition Packs, Preface items and Random Index Pack of a valid sample are parsed once, copied, broken in memory and
checked again; each case names the clause and the message start the checker must raise, and the unbroken input must not raise
it. Usage: smpte_container_unit.py CHECKER_DIR SAMPLE
"""

import copy
import struct
import sys

checker_dir, sample = sys.argv[1:3]
sys.path.insert(0, checker_dir)
import mxf_smpte_check as c  # noqa: E402

seen = {}
originals = {}


def spy(name):
    originals[name] = getattr(c, name)

    def wrapper(rep, *args):
        seen[name] = args
        return originals[name](rep, *args)

    setattr(c, name, wrapper)


for fn in ("check_partition_roles", "check_prefaces", "check_rip"):
    spy(fn)
c.check(sample)
for fn, original in originals.items():
    setattr(c, fn, original)
failures = []
count = 0


def expect(rep, name, clause, text, present):
    global count
    count += 1
    hit = any(i[1] == clause and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def roles(mutate):
    partitions = copy.deepcopy(seen["check_partition_roles"][0])
    mutate(partitions)
    header = partitions[0]
    footer = partitions[-1] if partitions[-1]["kind"] == 4 else None
    rep = c.Report()
    c.check_partition_roles(rep, partitions, header, footer)
    return rep


def prefaces(mutate, is_op1a=False):
    partitions, header = copy.deepcopy(seen["check_prefaces"][1]), None
    header = partitions[0]
    preface_seen = copy.deepcopy(seen["check_prefaces"][0])
    changed = mutate(preface_seen, header)
    preface_seen = preface_seen if changed is None else changed
    rep = c.Report()
    c.check_prefaces(rep, preface_seen, partitions, header, is_op1a)
    return rep


def rip(mutate):
    rip_pack, partitions, base, size = copy.deepcopy(seen["check_rip"])
    rip_pack, partitions, size = mutate(rip_pack, partitions, size)
    rep = c.Report()
    c.check_rip(rep, rip_pack, partitions, base, size)
    return rep


def case(name, run, mutate, clause, text, **kw):
    expect(run(lambda *a: None, **kw), name + " (valid)", clause, text, False)
    expect(run(mutate, **kw), name, clause, text, True)


def part(key, value, n=0):
    def f(partitions):
        partitions[n][key] = value
    return f


def both(*fs):
    def f(partitions):
        for g in fs:
            g(partitions)
    return f


case("header OP label outside the generic range", roles, part("op", bytes(16)), "8.2", "not in the generic OP label range")
case("header PreviousPartition", roles, part("prev", 5), "7.2.2", "header PreviousPartition is not 0")
case("header HeaderByteCount", roles, part("hbc", 0), "7.2.2", "header HeaderByteCount is 0")
case("open header, no footer", roles, both(part("status", 1), lambda p: p.__setitem__(slice(1, None), [])), "6.2.4", "header is open and there is no Footer Partition")
case("footer open", roles, part("status", 1, -1), "7.4.1", "open Footer Partitions are not permitted")
case("footer FooterPartition", roles, lambda p: p[-1].__setitem__("footer", p[-1]["offset"] + 1), "7.4.2", "differs from ThisPartition")
case("footer BodyOffset", roles, part("body_offset", 5, -1), "7.4.2", "footer BodyOffset is not 0")
case("footer BodySID", roles, part("body_sid", 1, -1), "7.4.2", "footer BodySID is not 0")
case("open header, footer without metadata", roles, both(part("status", 1), part("hbc", 0, -1)), "6.2.4/7.5", "footer has no Header Metadata")


def no_closed(partitions):
    for p in partitions:
        p["status"] = 1


case("no closed partition with metadata", roles, no_closed, "6.2.4", "no closed partition with Header Metadata")


def other_labels(partitions):
    partitions[-1]["ecs"] = [bytes([0x77]) * 16]


case("EssenceContainers differ", roles, other_labels, "7.1", "differs between closed partitions")


def preface_item(tag, value):
    def f(prefaces_seen, header):
        prefaces_seen[0][1][tag] = value
    return f


def drop(tag):
    def f(prefaces_seen, header):
        prefaces_seen[0][1].pop(tag, None)
    return f


case("no Preface", prefaces, lambda ps, h: [], "A.2", "no Preface set")
case("Preface Version missing", prefaces, drop(0x3B05), "A.2", "Version (3B05) missing")
case("Preface Version differs", prefaces, preface_item(0x3B05, struct.pack(">H", 0x0107)), "5.2.1/A.2", "does not match partition version")
case("ObjectModelVersion length", prefaces, preface_item(0x3B07, b"\x00\x01"), "A.2", "ObjectModelVersion is 2 bytes")
case("ObjectModelVersion value", prefaces, preface_item(0x3B07, struct.pack(">I", 2)), "5.2.1/A.2", "ObjectModelVersion is 2, shall be 1")
case("Preface OperationalPattern missing", prefaces, drop(0x3B09), "A.2", "OperationalPattern (3B09) missing")
case("Preface OperationalPattern differs", prefaces, preface_item(0x3B09, bytes(16)), "A.2/7.1", "OperationalPattern differs from the Partition Pack")
case("Preface EssenceContainers missing", prefaces, drop(0x3B0A), "A.2", "EssenceContainers (3B0A) missing")
case("Preface EssenceContainers differ in OP1a", prefaces, preface_item(0x3B0A, struct.pack(">II", 1, 16) + bytes([0x66]) * 16), "378:7.1",
     "EssenceContainers differs from the Partition Pack", is_op1a=True)
case("Preface DMSchemes missing", prefaces, drop(0x3B0B), "A.2", "DMSchemes (3B0B) missing")


def rip_size(rip_pack, partitions, size):
    return rip_pack, partitions, size + 5


def rip_length(rip_pack, partitions, size):
    off, val, total = rip_pack
    return (off, val[:-4] + struct.pack(">I", total + 1), total), partitions, size


def rip_entries(rip_pack, partitions, size):
    return rip_pack, partitions + [dict(partitions[-1])], size


def rip_cut(rip_pack, partitions, size):
    off, val, total = rip_pack
    return (off, val[:3], total), partitions, size


def rip_unchanged(rip_pack, partitions, size):
    return rip_pack, partitions, size


expect_rip = [("RIP not last", rip_size, "12", "is not the last KLV"), ("RIP length", rip_length, "12.2", "differs from the pack length"),
              ("RIP cut off", rip_cut, "12", "ends after 3 bytes"),
              ("RIP entry count", rip_entries, "12.2", "RIP has")]
for name, fn, clause, text in expect_rip:
    expect(rip(rip_unchanged), name + " (valid)", clause, text, False)
    expect(rip(fn), name, clause, text, True)

if failures:
    print("\n".join(failures))
    print("%d of %d container cases failed" % (len(failures), count))
    sys.exit(1)
print("%d container cases passed" % count)
