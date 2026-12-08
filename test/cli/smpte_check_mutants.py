#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative tests for tools/smpte_check/mxf_smpte_check.py.

Usage: smpte_check_mutants.py CHECKER VALID.mxf WORKDIR

Writes byte-patched copies of VALID.mxf (a conforming OP1a file) into WORKDIR and
checks that the checker reports an ERROR for the expected clause. Each mutant
changes exactly one thing.
"""

import importlib.util
import os
import struct
import sys


PRIMER_KEY = bytes.fromhex("060e2b34020501010d01020101050100")
INDEX_KEY_PREFIX = bytes.fromhex("060e2b34025301010d0102010110")


def load_checker(path):
    spec = importlib.util.spec_from_file_location("mxf_smpte_check", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_ber(data, pos):
    first = data[pos]
    if first < 0x80:
        return first, pos + 1
    n = first & 0x7F
    return int.from_bytes(data[pos + 1 : pos + 1 + n], "big"), pos + 1 + n


def find_klv(data, key_prefix):
    """Offset and length of the value of the first KLV whose key starts with key_prefix."""
    pos = data.find(key_prefix)
    if pos < 0:
        raise SystemExit("no KLV starting with %s in the valid file" % key_prefix.hex())
    length, vpos = read_ber(data, pos + 16)
    return vpos, length


def find_local_tag(data, start, length, tag):
    """Offset of a 2-byte Local Tag inside a 2-byte-length Local Set value."""
    pos = start
    end = start + length
    while pos + 4 <= end:
        t, ln = struct.unpack(">HH", data[pos : pos + 4])
        if t == tag:
            return pos
        pos += 4 + ln
    raise SystemExit("Local Tag %04Xh not found" % tag)


def mutate_primer_duplicate(data):
    vpos, _ = find_klv(data, PRIMER_KEY)
    first = vpos + 8
    second = first + 18
    data[second : second + 2] = data[first : first + 2]
    return "9.2"


def mutate_primer_missing(data):
    vpos, _ = find_klv(data, PRIMER_KEY)
    first = vpos + 8
    data[first : first + 2] = b"\xff\xfe"
    return "9.2.1"


def mutate_primer_item_length(data):
    vpos, _ = find_klv(data, PRIMER_KEY)
    data[vpos + 4 : vpos + 8] = struct.pack(">I", 17)
    return "9.2"


def mutate_primer_static_ul(data):
    """Instance UID (static 3C0A) mapped to a wrong UL in the Primer (Annex H)."""
    vpos, length = find_klv(data, PRIMER_KEY)
    count = struct.unpack(">I", data[vpos : vpos + 4])[0]
    for i in range(count):
        pos = vpos + 8 + i * 18
        if data[pos : pos + 2] == b"\x3c\x0a":
            data[pos + 17] ^= 0x01
            return "9.2.2"
    raise SystemExit("static Local Tag 3C0Ah not in the Primer")


def mutate_content_storage_ref(data):
    """First Package reference of the Content Storage points to no Set (6.8)."""
    key = bytes.fromhex("060e2b34025301010d01010101011800")
    vpos, length = find_klv(data, key)
    pos = find_local_tag(data, vpos, length, 0x1901)
    refs = pos + 4 + 8
    data[refs + 15] ^= 0x01
    return "6.8"


def mutate_index_sid(data):
    vpos, length = find_klv(data, INDEX_KEY_PREFIX)
    pos = find_local_tag(data, vpos, length, 0x3F06)
    data[pos + 7] ^= 0x01
    return "11.2.1"


def mutate_index_missing_body_sid(data):
    vpos, length = find_klv(data, INDEX_KEY_PREFIX)
    pos = find_local_tag(data, vpos, length, 0x3F07)
    data[pos : pos + 2] = b"\xff\xf7"
    return "11.2.3"


MUTANTS = {
    "primer_duplicate": mutate_primer_duplicate,
    "primer_missing": mutate_primer_missing,
    "primer_item_length": mutate_primer_item_length,
    "primer_static_ul": mutate_primer_static_ul,
    "content_storage_ref": mutate_content_storage_ref,
    "index_sid": mutate_index_sid,
    "index_missing_body_sid": mutate_index_missing_body_sid,
}


def main(argv):
    if len(argv) != 4:
        print("usage: smpte_check_mutants.py CHECKER VALID.mxf WORKDIR", file=sys.stderr)
        return 2
    checker_path, valid, workdir = argv[1], argv[2], argv[3]
    checker = load_checker(checker_path)
    with open(valid, "rb") as f:
        original = bytearray(f.read())

    failures = []
    for name, mutate in MUTANTS.items():
        data = bytearray(original)
        clause = mutate(data)
        out = os.path.join(workdir, "mutant_%s.mxf" % name)
        with open(out, "wb") as f:
            f.write(data)
        rep, _ = checker.check(out)
        errors = [c for level, c, _ in rep.items if level == "ERROR"]
        if not any(clause in c.split("/") for c in errors):
            failures.append("%s: no ERROR for clause %s, got %s" % (name, clause, errors))
        else:
            print("ok   %s -> ERROR %s" % (name, clause))

    for failure in failures:
        print("FAIL " + failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
