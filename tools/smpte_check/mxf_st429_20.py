# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 429-20 (D-Cinema Packaging, MXF Constraints) for mxf_smpte_check.py: what a D-Cinema file keeps of SMPTE 377M-2004
where ST 377-1 changed it. Runs with the ST 429-3 checks."""

from mxf_index import UL_FOLLOWING_INDEX, UL_PRECEDING_INDEX, UL_SINGULAR_PARTITION, UL_SPARSE_INDEX
from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items
from mxf_sets import (
    KIND_APPLICATION_PLUG_IN, KIND_APPLICATION_REFERENCED, KIND_PACKAGE_MARKER, SET_NAMES, UL_APPLICATION_PLUG_INS, UL_APPLICATION_SCHEMES,
    UL_DM_ENVIRONMENT, UL_DM_PLUG_IN, UL_DM_SCHEME, UL_LINKED_FRAMEWORK, UL_LINKED_OBJECT, UL_PACKAGE_MARKER, UL_RIP_PRESENT,
)

# Items that 377M-2004 does not have: clause -> [(Item, UL or static Local Tag)]. Their ULs name one Item of one class.
LATER_ITEMS = {
    "5.2.2": (("Application Schemes Batch", UL_APPLICATION_SCHEMES), ("Is RIP Present", UL_RIP_PRESENT)),
    "5.6": (("Linked Descriptive Framework Plug-In ID", UL_LINKED_FRAMEWORK), ("Linked Descriptive Object Plug-In ID", UL_LINKED_OBJECT),
            ("Descriptive Metadata Plug-In ID", UL_DM_PLUG_IN), ("Descriptive Metadata Scheme", UL_DM_SCHEME),
            ("Descriptive Metadata Application Environment ID", UL_DM_ENVIRONMENT)),
    "5.7": (("Package Marker", UL_PACKAGE_MARKER),),
    "5.8": (("Object Class", 0x0101), ("Application Plug-In Batch", UL_APPLICATION_PLUG_INS)),
    "5.11": (("Preceding Index Table", UL_PRECEDING_INDEX), ("Following Index Table", UL_FOLLOWING_INDEX),
             ("Singular Partition Usage", UL_SINGULAR_PARTITION), ("Is Sparse", UL_SPARSE_INDEX)),
    "5.13": (("Coding Equations", 0x321A), ("Color Primaries", 0x3219)),
}
LATER_INDEX_ITEMS = ((0x3F11, "Single Index Location"), (0x3F12, "Single Essence Location"), (0x3F13, "Forward Index Direction"))
LATER_SETS = {KIND_APPLICATION_PLUG_IN: "5.6", KIND_APPLICATION_REFERENCED: "5.6", KIND_PACKAGE_MARKER: "5.7"}
# 5.14: ST 377-1 asks for these Best Effort Items, a D-Cinema file may leave them out
OPTIONAL_ITEMS = (("F.4.1", "lacks Best Effort Video Line Map"),)


def check_st429_20(rep, partitions, sets, klvs, ul_tags, header_hm, data):
    for number, part in enumerate(partitions):
        if part["minor"] != 2:
            rep.error("429-20:5.1", "partition %d has Minor Version %d, shall be 2" % (number, part["minor"]))
        if part["op"][7] != 2:
            rep.warn("429-20:6", "partition %d: byte 8 of the Operational Pattern label is %02xh, should be 02h" % (number, part["op"][7]))
        if part["index_sid"] and part["index_sid"] in {p["body_sid"] for p in partitions}:
            rep.warn("429-20:5.9", "partition %d: IndexSID %d is a BodySID too" % (number, part["index_sid"]))
    for kind, items in sets:
        if kind == 0x2F and items.get(0x3B05) != b"\x01\x02":
            rep.error("429-20:5.2.1", "the Preface Version is %s, shall be 258" % (int.from_bytes(items[0x3B05], "big") if 0x3B05 in items else "absent"))
        if kind == KIND_FILLER:
            rep.error("429-20:5.5", "the file has a Filler set")
        if kind in LATER_SETS:
            rep.warn("429-20:" + LATER_SETS[kind], "the file has a set of the kind %s, which SMPTE ST 377:2004 does not have" % SET_NAMES[kind])
        view = _Items(items, ul_tags)
        for clause, later in LATER_ITEMS.items():
            for name, item in later:
                if (items.get(item) if isinstance(item, int) else view.get(item)) is not None:
                    rep.warn("429-20:" + clause, "%s: the Item %s is not in SMPTE ST 377:2004" % (SET_NAMES.get(kind, "a set"), name))
    for _, key, vpos, length in header_hm:
        if key == PRIMER_KEY:
            _check_primer(rep, data[vpos : vpos + length])
    for _, key, vpos, length in klvs:
        if is_index(key):
            _check_index(rep, key, data[vpos : vpos + length])
    rep.items = [("INFO", clause, text + "; ST 429-20 5.14 allows it") if any(clause == c and t in text for c, t in OPTIONAL_ITEMS) else (level, clause, text)
                 for level, clause, text in rep.items]


def _check_primer(rep, value):
    try:
        others = [tag for tag, ul in parse_primer(value)[1] if ul[:4] != b"\x06\x0e\x2b\x34"]
    except ValueError:
        return  # reported by check_primer
    if others:
        rep.warn("429-20:5.3", "the Primer Pack gives %d Local Tags a UUID, should be a UL (first %04Xh)" % (len(others), others[0]))


def _check_index(rep, key, value):
    if key[5] != 0x53:
        rep.error("429-20:5.4", "an Index Table Segment has the key byte 6 %02xh, its Items shall have 2-byte lengths (53h)" % key[5])
    try:
        items = dict(parse_set_items(key, value))
    except ValueError:
        return  # reported by check_index_segment
    for tag, name in LATER_INDEX_ITEMS:
        if tag in items:
            rep.warn("429-20:5.4", "Index Table Segment: the Item %s is not in SMPTE ST 377:2004" % name)
