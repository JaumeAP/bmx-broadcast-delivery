#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Unit test of tools/smpte_check/mxf_st429_20.py: one rule of SMPTE ST 429-20 broken in each case.

Usage: smpte_st429_20_unit.py CHECKER_DIR
"""

import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_klv as k  # noqa: E402
import mxf_sets as sets_of  # noqa: E402
import mxf_st429_20 as m  # noqa: E402
from mxf_mca import _ul_key  # noqa: E402

failures = []
count = 0
OP = bytes.fromhex("060e2b34040101020d01020110000000")
INDEX = k.INDEX_KEY_PREFIX + b"\x01\x00"
UL = bytes.fromhex("060e2b34010101010601010401010000")


def local_set(items, ber=False):
    return b"".join(struct.pack(">H", t) + (bytes([len(v)]) if ber else struct.pack(">H", len(v))) + v for t, v in items)


def findings(partition=None, sets=(), version=b"\x01\x02", ul=None, primer=(UL,), index=(INDEX, [(0x3F06, bytes(4))]), before=()):
    """The findings on a valid file with these changes. sets: more sets; ul: the UL of Local Tag 8000h."""
    rep = k.Report()
    rep.items += before
    partitions = [{"minor": 2, "op": OP, "index_sid": 0, "body_sid": 0}, {"minor": 2, "op": OP, "index_sid": 0, "body_sid": 1},
                  {"minor": 2, "op": OP, "index_sid": 129, "body_sid": 0}]
    partitions[2].update(partition or {})
    primer_pack = struct.pack(">II", len(primer), 18) + b"".join(struct.pack(">H", 0x3C0A + n) + v for n, v in enumerate(primer))
    segment = local_set(index[1], ber=index[0][5] == 0x13)
    data = primer_pack + segment
    preface = (0x2F, {0x3B05: version} if version is not None else {})
    m.check_st429_20(rep, partitions, [preface, *sets], [(0, index[0], len(primer_pack), len(segment))],
                     {_ul_key(ul): 0x8000} if ul is not None else {}, [(0, k.PRIMER_KEY, 0, len(primer_pack))], data)
    return rep.items


def case(name, level, clause, text, **changes):
    global count
    count += 1
    found = findings(**changes)
    if not any(i[0] == level and i[1] == "429-20:" + clause and text in i[2] for i in found) or len(found) != 1:
        failures.append("%s: %s" % (name, found))


def item(ul, kind=0x2F):
    return {"ul": ul, "sets": [(kind, {0x8000: b"\x01", 0x3B05: b"\x01\x02"})]}


count += 1
if findings():
    failures.append("valid file: %s" % findings())
case("minor version 3", "ERROR", "5.1", "partition 2 has Minor Version 3", partition={"minor": 3})
case("OP label version", "WARN", "6", "is 01h, should be 02h", partition={"op": OP[:7] + b"\x01" + OP[8:]})
case("same SIDs", "WARN", "5.9", "IndexSID 1 is a BodySID too", partition={"index_sid": 1})
case("Preface version", "ERROR", "5.2.1", "is 259, shall be 258", version=b"\x01\x03")
case("no Preface version", "ERROR", "5.2.1", "is absent", version=None)
case("Application Schemes", "WARN", "5.2.2", "Application Schemes Batch", **item(sets_of.UL_APPLICATION_SCHEMES))
case("Is RIP Present", "WARN", "5.2.2", "Preface: the Item Is RIP Present", **item(sets_of.UL_RIP_PRESENT))
case("UUID in the Primer", "WARN", "5.3", "gives 1 Local Tags a UUID, should be a UL (first 3C0Bh)", primer=(UL, bytes(range(16))))
case("BER lengths in the index", "ERROR", "5.4", "key byte 6 13h", index=(INDEX[:5] + b"\x13" + INDEX[6:], [(0x3F06, bytes(4))]))
for tag, name in m.LATER_INDEX_ITEMS:
    case(name, "WARN", "5.4", "the Item %s is not" % name, index=(INDEX, [(tag, b"\x01")]))
case("Filler set", "ERROR", "5.5", "has a Filler set", sets=[(0x09, {})])
case("Application Plug-In", "WARN", "5.6", "Application Plug-In,", sets=[(0x61, {})])
case("Application Referenced Object", "WARN", "5.6", "Application Referenced Object", sets=[(0x62, {})])
case("Linked Framework", "WARN", "5.6", "a set: the Item Linked Descriptive Framework Plug-In ID", **item(sets_of.UL_LINKED_FRAMEWORK, k.KIND_EXTENSION))
case("Linked Object", "WARN", "5.6", "Linked Descriptive Object Plug-In ID", **item(sets_of.UL_LINKED_OBJECT, k.KIND_EXTENSION))
case("DM Plug-In ID", "WARN", "5.6", "DM Segment: the Item Descriptive Metadata Plug-In ID", **item(sets_of.UL_DM_PLUG_IN, 0x41))
case("DM Scheme", "WARN", "5.6", "Descriptive Metadata Scheme", **item(sets_of.UL_DM_SCHEME, 0x41))
case("DM Environment", "WARN", "5.6", "Application Environment ID", **item(sets_of.UL_DM_ENVIRONMENT, 0x41))
case("Package Marker set", "WARN", "5.7", "the kind Package Marker", sets=[(0x60, {})])
case("Package Marker Item", "WARN", "5.7", "Item Package Marker", **item(sets_of.UL_PACKAGE_MARKER, 0x36))
case("Object Class", "WARN", "5.8", "Object Class", sets=[(0x37, {0x0101: bytes(16)})])
case("Application Plug-In Batch", "WARN", "5.8", "Application Plug-In Batch", **item(sets_of.UL_APPLICATION_PLUG_INS, 0x37))
case("Preceding Index Table", "WARN", "5.11", "Preceding Index Table", **item(m.UL_PRECEDING_INDEX, 0x23))
case("Following Index Table", "WARN", "5.11", "Following Index Table", **item(m.UL_FOLLOWING_INDEX, 0x23))
case("Singular Partition Usage", "WARN", "5.11", "Singular Partition Usage", **item(m.UL_SINGULAR_PARTITION, 0x23))
case("Is Sparse", "WARN", "5.11", "Is Sparse", **item(m.UL_SPARSE_INDEX, 0x23))
case("Coding Equations", "WARN", "5.13", "RGBA Descriptor: the Item Coding Equations", sets=[(0x29, {0x321A: bytes(16)})])
case("Color Primaries", "WARN", "5.13", "Color Primaries", sets=[(0x29, {0x3219: bytes(16)})])

# 5.14: a finding of ST 377-1 that ST 429-20 takes away; the others stay
OTHER = ("ERROR", "F.4.1", "RGBA Descriptor lacks Best Effort Stored Width (3203h), which shall always be encoded")
count += 2
if findings(before=[("ERROR", "F.4.1", "RGBA Descriptor lacks Best Effort Video Line Map (320Dh), which shall always be encoded")])[0][0] != "INFO":
    failures.append("the Video Line Map is not optional")
if findings(before=[OTHER]) != [OTHER]:
    failures.append("another Best Effort Item is optional")

# A pack that does not parse is a finding of ST 377-1, not of these checks
count += 1
rep = k.Report()
m._check_primer(rep, b"\0")
m._check_index(rep, INDEX, b"\0")
if rep.items:
    failures.append("malformed packs: %s" % rep.items)

if failures:
    print("\n".join(failures))
    print("%d of %d ST 429-20 cases failed" % (len(failures), count))
    sys.exit(1)
print("%d ST 429-20 cases passed" % count)
