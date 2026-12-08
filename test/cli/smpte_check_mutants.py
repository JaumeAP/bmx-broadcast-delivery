#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative tests for tools/smpte_check/mxf_smpte_check.py.

Usage: smpte_check_mutants.py CHECKER VALID.mxf WORKDIR [VBE.mxf]

Writes byte-patched copies of VALID.mxf (a conforming OP1a file) into WORKDIR and
checks that the checker reports an ERROR for the expected clause. Mutants that need variable-size
Index Table Segments (VBE_MUTANTS) use VBE.mxf, a conforming file with variable-size frames (e.g. MPEG-2). Each mutant
changes exactly one thing and names the clause and message it must raise.
primer_item_length changes only the item length, so it exercises the Primer size check (9.2).
"""

import importlib.util
import os
import struct
import sys


CHECKER = None


def load_checker(path):
    spec = importlib.util.spec_from_file_location("mxf_smpte_check", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_klv(data, key_prefix):
    """Offset and length of the value of the first KLV whose key starts with key_prefix."""
    pos = data.find(key_prefix)
    if pos < 0:
        raise SystemExit("no KLV starting with %s in the valid file" % key_prefix.hex())
    length, vpos = CHECKER.read_ber(data, pos + 16)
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
    vpos, _ = find_klv(data, CHECKER.PRIMER_KEY)
    first = vpos + 8
    second = first + 18
    data[second : second + 2] = data[first : first + 2]
    return "9.2", "listed twice"


def mutate_primer_missing(data):
    vpos, _ = find_klv(data, CHECKER.PRIMER_KEY)
    first = vpos + 8
    data[first : first + 2] = b"\xff\xfe"
    return "9.2.1", "not in the Primer"


def mutate_primer_item_length(data):
    vpos, _ = find_klv(data, CHECKER.PRIMER_KEY)
    data[vpos + 4 : vpos + 8] = struct.pack(">I", 17)
    return "9.2", "Primer Pack is"


def mutate_primer_static_ul(data):
    """Instance UID (static 3C0A) mapped to a wrong UL in the Primer (Annex H)."""
    vpos, length = find_klv(data, CHECKER.PRIMER_KEY)
    count = struct.unpack(">I", data[vpos : vpos + 4])[0]
    for i in range(count):
        pos = vpos + 8 + i * 18
        if data[pos : pos + 2] == b"\x3c\x0a":
            data[pos + 17] ^= 0x01
            return "9.2.2", "Annex H says"
    raise SystemExit("static Local Tag 3C0Ah not in the Primer")


def mutate_content_storage_ref(data):
    """First Package reference of the Content Storage points to no Set (6.8)."""
    key = bytes.fromhex("060e2b34025301010d01010101011800")
    vpos, length = find_klv(data, key)
    pos = find_local_tag(data, vpos, length, 0x1901)
    refs = pos + 4 + 8
    data[refs + 15] ^= 0x01
    return "6.8", "no such Set"


IDENTIFICATION_KEY = bytes.fromhex("060e2b34025301010d01010101013000")
ESSENCE_CONTAINER_DATA_KEY = bytes.fromhex("060e2b34025301010d01010101012300")


def mutate_identification_product_name(data):
    vpos, length = find_klv(data, IDENTIFICATION_KEY)
    pos = find_local_tag(data, vpos, length, 0x3C02)
    data[pos : pos + 2] = b"\xff\xf0"
    return "A.3", "lacks required Product Name"


def mutate_essence_container_data_package(data):
    vpos, length = find_klv(data, ESSENCE_CONTAINER_DATA_KEY)
    pos = find_local_tag(data, vpos, length, 0x2701)
    data[pos : pos + 2] = b"\xff\xef"
    return "A.5", "lacks required Linked Package UID"


def mutate_instance_uid_duplicate(data):
    """Second Header Metadata Set gets the Instance UID of the first (9.3.3)."""
    pattern = b"\x3c\x0a\x00\x10"
    first = data.find(pattern)
    second = data.find(pattern, first + 1)
    if first < 0 or second < 0:
        raise SystemExit("fewer than two Instance UIDs in the valid file")
    data[second + 4 : second + 20] = data[first + 4 : first + 20]
    return "9.3.3", "used by more than one"


def mutate_operational_pattern_label(data):
    """Header Partition Pack Operational Pattern label outside the generic range (8.2)."""
    vpos, _ = find_klv(data, bytes.fromhex("060e2b34020501010d01020101") + b"\x02")
    data[vpos + 64] ^= 0x01
    return "8.2", "not in the generic OP label range"


def mutate_descriptor_essence_container(data):
    """First descriptor loses its Essence Container Item (F.2). The header precedes any essence."""
    pos = data.find(b"\x30\x04\x00\x10")
    if pos < 0:
        raise SystemExit("no Essence Container Item in the valid file")
    data[pos : pos + 2] = b"\xff\xee"
    return "F.2", "lacks required Essence Container"


def mutate_descriptor_sample_rate(data):
    """First descriptor loses its Sample Rate Item (F.2)."""
    pos = data.find(b"\x30\x01\x00\x08")
    if pos < 0:
        raise SystemExit("no Sample Rate Item in the valid file")
    data[pos : pos + 2] = b"\xff\xed"
    return "F.2", "lacks required Sample Rate"


def structure_key(kind):
    """Key of a Structural Metadata Set: 06.0E.2B.34.02.53.01.01.0D.01.01.01.01, byte 14 = 01h, byte 15 = kind."""
    return bytes.fromhex("060e2b34025301010d01010101") + bytes([0x01, kind, 0x00])


def mutate_track_sequence_ref(data):
    """First Timeline Track points to no Sequence Set (6.8)."""
    vpos, length = find_klv(data, structure_key(0x3B))
    pos = find_local_tag(data, vpos, length, 0x4803)
    data[pos + 4 + 15] ^= 0x01
    return "6.8", "Track Sequence reference"


def mutate_sequence_data_definition(data):
    """First Sequence loses its Data Definition (B.9)."""
    vpos, length = find_klv(data, structure_key(0x0F))
    pos = find_local_tag(data, vpos, length, 0x0201)
    data[pos : pos + 2] = b"\xff\xe0"
    return "B.9", "lacks required Data Definition"


def mutate_source_clip_track(data):
    """First Source Clip names a Track ID the referenced Package does not have (B.10)."""
    vpos, length = find_klv(data, structure_key(0x11))
    pos = find_local_tag(data, vpos, length, 0x1102)
    data[pos + 4] = 0x7F
    return "B.10", "not a Track of Package"


def mutate_frame_layout(data):
    """First picture descriptor gets Frame Layout 9 (G.2.1)."""
    pos = data.find(b"\x32\x0c\x00\x01")
    if pos < 0:
        raise SystemExit("no Frame Layout Item in the valid file")
    data[pos + 4] = 9
    return "G.2.1", "Frame Layout 9"


def mutate_aspect_ratio_denominator(data):
    """First picture descriptor gets an Aspect Ratio with zero denominator (G.2.4)."""
    pos = data.find(b"\x32\x0e\x00\x08")
    if pos < 0:
        raise SystemExit("no Aspect Ratio Item in the valid file")
    data[pos + 8 : pos + 12] = bytes(4)
    return "G.2.4", "zero denominator"


def mutate_index_duration(data):
    """Index Duration one longer than the Index Entry Array (11.1.4); needs a segment with Edit Unit Byte Count 0."""
    pos = 0
    while True:
        pos = data.find(CHECKER.INDEX_KEY_PREFIX, pos)
        if pos < 0:
            raise SystemExit("no variable-size Index Table Segment in the valid file")
        length, vpos = CHECKER.read_ber(data, pos + 16)
        eubc = find_local_tag(data, vpos, length, 0x3F05)
        if struct.unpack(">I", data[eubc + 4 : eubc + 8])[0] == 0:
            dpos = find_local_tag(data, vpos, length, 0x3F0D)
            data[dpos + 11] += 1
            return "11.1.4", "Index Entries for an Index Duration"
        pos += 16


def mutate_index_sid(data):
    vpos, length = find_klv(data, CHECKER.INDEX_KEY_PREFIX)
    pos = find_local_tag(data, vpos, length, 0x3F06)
    data[pos + 7] ^= 0x01
    return "11.2.1", "differs from the Partition Pack"


def mutate_index_missing_body_sid(data):
    vpos, length = find_klv(data, CHECKER.INDEX_KEY_PREFIX)
    pos = find_local_tag(data, vpos, length, 0x3F07)
    data[pos : pos + 2] = b"\xff\xf7"
    return "11.2.3", "lacks required Local Tag"


MUTANTS = {
    "primer_duplicate": mutate_primer_duplicate,
    "primer_missing": mutate_primer_missing,
    "primer_item_length": mutate_primer_item_length,
    "primer_static_ul": mutate_primer_static_ul,
    "content_storage_ref": mutate_content_storage_ref,
    "identification_product_name": mutate_identification_product_name,
    "essence_container_data_package": mutate_essence_container_data_package,
    "instance_uid_duplicate": mutate_instance_uid_duplicate,
    "operational_pattern_label": mutate_operational_pattern_label,
    "descriptor_essence_container": mutate_descriptor_essence_container,
    "descriptor_sample_rate": mutate_descriptor_sample_rate,
    "track_sequence_ref": mutate_track_sequence_ref,
    "sequence_data_definition": mutate_sequence_data_definition,
    "source_clip_track": mutate_source_clip_track,
    "frame_layout": mutate_frame_layout,
    "aspect_ratio_denominator": mutate_aspect_ratio_denominator,
    "index_duration": mutate_index_duration,
    "index_sid": mutate_index_sid,
    "index_missing_body_sid": mutate_index_missing_body_sid,
}


VBE_MUTANTS = ("index_duration",)


def main(argv):
    if len(argv) not in (4, 5):
        print("usage: smpte_check_mutants.py CHECKER VALID.mxf WORKDIR [VBE.mxf]", file=sys.stderr)
        return 2
    checker_path, valid, workdir = argv[1], argv[2], argv[3]
    vbe = argv[4] if len(argv) == 5 else None
    global CHECKER
    checker = load_checker(checker_path)
    CHECKER = checker
    with open(valid, "rb") as f:
        original = bytearray(f.read())
    vbe_original = None
    if vbe is not None:
        with open(vbe, "rb") as f:
            vbe_original = bytearray(f.read())

    failures = []
    for name, mutate in MUTANTS.items():
        if name in VBE_MUTANTS:
            if vbe_original is None:
                continue
            data = bytearray(vbe_original)
        else:
            data = bytearray(original)
        clause, fragment = mutate(data)
        out = os.path.join(workdir, "mutant_%s.mxf" % name)
        with open(out, "wb") as f:
            f.write(data)
        rep, _ = checker.check(out)
        errors = [(c, text) for level, c, text in rep.items if level == "ERROR"]
        if not any(clause in c.split("/") and fragment in text for c, text in errors):
            failures.append("%s: no ERROR for clause %s containing %r, got %s" % (name, clause, fragment, errors))
        else:
            print("ok   %s -> ERROR %s %r" % (name, clause, fragment))

    for failure in failures:
        print("FAIL " + failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
