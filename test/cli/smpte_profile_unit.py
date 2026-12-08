#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of the colour column of tools/smpte_check/mxf_profile.py, and of the profile table checks.
Picture descriptors are built by hand; the valid variant of each case must not raise the mismatch.
Usage: smpte_profile_unit.py CHECKER_DIR
"""

import os
import sys
import tempfile

sys.path.insert(0, sys.argv[1])
import mxf_profile as p  # noqa: E402
import mxf_smpte_check as c  # noqa: E402

failures = []
count = 0
OP = bytes.fromhex("060e2b34040101010d01020101010900")


def ul(tail):
    return bytes.fromhex("060e2b3404010101") + bytes.fromhex(tail)


BT709 = {0x3219: ul("0401010103030000"), 0x3210: ul("0401010101020000"), 0x321A: ul("0401010102020000")}
BT2020_HLG = {0x3219: ul("0401010103040000"), 0x3210: ul("04010101010b0000"), 0x321A: ul("0401010102060000")}


def profile(colour):
    return {"profile": "t", "clip": "op1a", "channels": None, "rates": None, "bits24": False, "kag": None, "colour": colour}


def run(colour, picture):
    rep = c.Report()
    p.check_profile(rep, profile(colour), [(0x51, dict(picture))], OP, [1])
    return rep


def expect(name, rep, text, present):
    global count
    count += 1
    hit = any(i[0] == "ERROR" and i[1] == "profile:t" and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %r %s\n    got: %s" % (name, text, "not raised" if present else "raised on valid input", [i[1:] for i in rep.items][:6]))


def case(name, colour, good, bad, text):
    expect(name + " (valid)", run(colour, good), text, False)
    expect(name, run(colour, bad), text, True)


def without(items, tag):
    return {k: v for k, v in items.items() if k != tag}


def replaced(items, tag, value):
    return {**items, tag: value}


for tag, what in ((0x3219, "Color Primaries"), (0x3210, "Transfer Characteristic"), (0x321A, "Coding Equations")):
    case("bt709 without " + what, "bt709", BT709, without(BT709, tag), "has no %s" % what)
    case("bt709 with a wrong " + what, "bt709", BT709, replaced(BT709, tag, BT2020_HLG[tag]), "%s %s" % (what, BT2020_HLG[tag].hex()))
    case("bt2020-hlg without " + what, "bt2020-hlg", BT2020_HLG, without(BT2020_HLG, tag), "has no %s" % what)
    case("bt2020-hlg with a wrong " + what, "bt2020-hlg", BT2020_HLG, replaced(BT2020_HLG, tag, BT709[tag]), "%s %s" % (what, BT709[tag].hex()))
case("colour item of 8 bytes", "bt709", BT709, replaced(BT709, 0x3219, bytes(8)), "has no Color Primaries")
expect("no colour requirement (valid)", run(None, {}), "Color", False)


def table(colour_value):
    f = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False)
    f.write("t\top1a\t*\t*\t0\t*\t%s\n" % colour_value)
    f.close()
    return f.name


for value, ok in (("*", True), ("bt709", True), ("bt2020-hlg", True), ("bt601", False), ("", False)):
    path = table(value)
    count += 1
    try:
        p.load_profile("t", path)
        loaded = True
    except ValueError:
        loaded = False
    os.unlink(path)
    if loaded != ok:
        failures.append("table colour %r: %s" % (value, "rejected" if ok else "accepted"))

short = tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False)
short.write("t\top1a\t*\t*\t0\t*\n")
short.close()
count += 1
try:
    p.load_profile("t", short.name)
    failures.append("a row without the colour column was accepted")
except ValueError:
    pass
os.unlink(short.name)

if failures:
    print("\n".join(failures))
    print("%d of %d profile cases failed" % (len(failures), count))
    sys.exit(1)
print("%d profile cases passed" % count)
