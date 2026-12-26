#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Unit test of tools/smpte_check/mxf_verdict.py, and of its tables against the status column of the README.

Usage: smpte_verdict_unit.py CHECKER_DIR README.md"""

import re
import sys

sys.path.insert(0, sys.argv[1])

from mxf_klv import standard_of  # noqa: E402
from mxf_verdict import PARTIAL, VERIFIED, verdicts  # noqa: E402

OP1A = bytes.fromhex("060e2b34040101010d01020101010900")
OP_ATOM = bytes.fromhex("060e2b34040101020d01020110000000")
OP2A = bytes.fromhex("060e2b34040101010d01020102010900")
WAVE = bytes.fromhex("060e2b34040101010d01030102060100")
VC3 = bytes.fromhex("060e2b340401010a0d01030102110100")
failures = []


def expect(name, got, wanted):
    if got != wanted:
        failures.append("%s: %r, expected %r" % (name, got, wanted))


def lines(op, labels, *items):
    return dict(verdicts([(level, clause, "") for level, clause in items], op, labels))


ok = "verified against SMPTE "
expect("OP1a", lines(OP1A, [])["ST 378"], ok + "ST 378")
expect("OP1a is not OP-Atom", "ST 390" in lines(OP1A, []), False)
expect("OP-Atom", lines(OP_ATOM, [])["ST 390"], ok + "ST 390")
expect("OP2a", set(lines(OP2A, [])), {"ST 377-1"})
expect("wave", set(lines(OP2A, [WAVE])), {"ST 377-1", "ST 379-1", "ST 382"})
expect("a label that is not of the Generic Container", "ST 379-1" in lines(OP2A, [bytes.fromhex("060e2b34010101ff4b464141000d4d4f")]), False)
expect("encrypted container", lines(OP2A, [WAVE], ("INFO", "429-6:9"))["ST 379-1"], "no mismatch found; the essence is encrypted and was not read")
expect("a warning does not change the line", lines(OP1A, [VC3], ("INFO", "2019-4:7"), ("WARN", "2019-4:6.2"))["ST 2019-4"], ok + "ST 2019-4")
expect("an error", lines(OP1A, [], ("ERROR", "378:7.1"), ("ERROR", "378:6.5"))["ST 378"], "2 mismatches")
expect("an error of another document", lines(OP1A, [VC3], ("ERROR", "2019-4:7"))["ST 378"], ok + "ST 378")
expect("an error of the base document", lines(OP1A, [], ("ERROR", "7.1"))["ST 378"], "no mismatch found, but the file does not follow ST 377-1")
expect("the base document", lines(OP1A, [])["ST 377-1"], ok + "ST 377-1")
expect("an error of the base document, its own line", lines(OP1A, [], ("ERROR", "7.1"))["ST 377-1"], "1 mismatches")
expect("IAB", set(lines(OP1A, [], ("INFO", "rdd60:4"))), {"ST 377-1", "ST 378", "RDD 60", "ST 2098-2"})
expect("encrypted IAB", lines(OP1A, [], ("INFO", "rdd60:4"), ("INFO", "429-6:9"))["RDD 60"],
       "no mismatch found; the essence is encrypted and was not read")
expect("encrypted container of a file with errors", lines(OP2A, [WAVE], ("INFO", "429-6:9"), ("ERROR", "7.1"))["ST 382"],
       "no mismatch found; the essence is encrypted and was not read")
expect("D-Cinema", set(lines(OP_ATOM, [], ("INFO", "429-3:6"))), {"ST 377-1", "ST 390", "ST 429-3", "ST 429-20"})
expect("loudness", lines(OP1A, [], ("WARN", "r128:loudness"))["EBU R 128"],
       "no mismatch found, checked in part; not checked: " + PARTIAL["EBU R 128"])
expect("loudness, unread", dict(verdicts([("INFO", "r128:measurement", "")], OP1A, [], {"EBU R 128": "a thing"}))["EBU R 128"],
       "no mismatch found, checked in part; not checked: %s; a thing" % PARTIAL["EBU R 128"])
expect("a profile is not a document", set(lines(OP2A, [], ("ERROR", "profile:hd"))), {"ST 377-1"})
expect("a delivery specification asks for another value", dict(verdicts([("WARN", "3250:4", "")], OP1A, [], None, {"EBU Tech 3250": "a value"}))["EBU Tech 3250"],
       "not followed in one point: a value")
expect("order", [name for name, _ in verdicts([("INFO", "rdd60:4", "")], OP1A, [])], ["ST 377-1", "ST 2098-2", "ST 378", "RDD 60"])

# The tables name the same documents as the README
status = {}
with open(sys.argv[2], encoding="utf-8") as f:
    for row in f:
        cells = [c.strip() for c in row.split("|")]
        found = [c for c in cells if c in ("Verified", "Partial", "Implemented")]
        if len(cells) > 4 and found:
            for name in re.findall(r"\b((?:ST|RDD|EBU R|EBU Tech) \d+(?:-\d+)?)", cells[1]):
                status.setdefault(name, found[0])
expect("README, Verified", sorted(n for n, s in status.items() if s == "Verified"), sorted(VERIFIED))
for document in PARTIAL:
    expect("README, " + document, status.get(document), "Partial")

# Every document that a clause can name has a line
for prefix in ("12-1", "12-2", "377-4", "378", "381-1", "381-3", "379-1", "379-2", "382", "rdd9", "rdd60", "2067-5", "rdd32", "2019-4", "2131",
               "2067-204", "390", "429-6", "429-18", "429-3", "429-20", "410", "2067-2", "2067-201", "2098-2", "r128", "3250", "337", "338", "rdd19", "rdd33", "rdd57", "429-19"):
    name = standard_of(prefix + ":1")
    expect("line for " + prefix, name in PARTIAL or name in VERIFIED, True)

for line in failures:
    print("FAIL " + line)
print("%d failures" % len(failures))
sys.exit(1 if failures else 0)
