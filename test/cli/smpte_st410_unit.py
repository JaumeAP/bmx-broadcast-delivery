#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_st410.py (ST 410 Generic Stream Partition).

The partitions, KLVs and sets are built by hand, checked once as valid and then broken one rule at a time.
Usage: smpte_st410_unit.py CHECKER_DIR
"""

import copy
import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_klv as k  # noqa: E402
import mxf_st410 as m  # noqa: E402
from mxf_mca import _ul, _ul_key  # noqa: E402

failures = []
count = 0
KEY = _ul("060e2b34.01010112.0d010509.01000000")
INDEX = _ul("060e2b34.02530101.0d010201.01100100")
LABEL = _ul("060e2b34.0401010c.0d010501.01000000")
TAG = 0x9000


class State:
    """Stream 5 in two partitions, its repetition in one, and the Header Metadata that links it. Each KLV: (key, value, length of the length)."""

    def __init__(self):
        self.streams = [(0, [(KEY, b"abcd", 4)]), (24, [(KEY, b"efgh", 4)]), (0, [(KEY, b"abcd", 4), (KEY, b"efgh", 4)])]
        self.changes, self.footer_index = {}, 0
        self.sets = [(0x2F, {0x9001: struct.pack(">I", 5), TAG: struct.pack(">II", 1, 16) + LABEL})]

    def run(self):
        partitions, klvs, data = [], [], b""
        for n, (offset, items) in enumerate(self.streams):
            at = len(data)
            partitions.append({"kind": 3, "status": k.GENERIC_STREAM_STATUS, "hbc": 0, "ibc": 0, "index_sid": 0, "body_sid": 5, "body_offset": offset,
                               "klv_index": len(klvs), "offset": at, **(self.changes if n == 0 else {})})
            klvs.append((at, bytes(16), at, 0))
            for key, value, size in items:
                klvs.append((len(data), key, len(data) + 16 + size, len(value)))
                data += key + bytes([0x80 | (size - 1)]) + len(value).to_bytes(size - 1, "big") + value
        partitions.append({"kind": 4, "status": 4, "ibc": self.footer_index, "has_essence": True, "klv_index": len(klvs), "offset": len(data)})
        klvs.append((len(data), bytes(16), len(data), 0))
        rep = k.Report()
        m.check_st410(rep, partitions, self.sets, {_ul_key(m.UL_GENERIC_PAYLOADS): TAG}, klvs, data)
        return rep


def expect(rep, name, clause, text, present):
    global count
    count += 1
    if any(i[1] == clause and text in i[2] for i in rep.items) != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def clean(name, change):
    global count
    count += 1
    st = State()
    change(st)
    raised = [i[1:] for i in st.run().items if i[0] != "INFO"]
    if raised:
        failures.append("%s raised: %s" % (name, raised))


def case(name, change, clause, text):
    st = State()
    change(st)
    expect(st.run(), name, clause, text, True)


def pack(**changes):
    return lambda st: st.changes.update(changes)


def first(*items):
    """The content of the first partition, and a stream without the other ones."""
    return lambda st: setattr(st, "streams", [(0, list(items))])


def key(at, value):
    return first((KEY[:at] + bytes([value]) + KEY[at + 1 :], b"abcd", 4))


def item(tag, value):
    return lambda st: st.sets[0][1].update({tag: value})


clean("valid", lambda st: None)
clean("Fill Items", first((k.FILL_KEY, b"\0", 4), (KEY, b"abcd", 4), (k.FILL_KEY, b"\0", 4)))
clean("new data after a repetition", lambda st: st.streams[2][1].append((KEY, b"ijkl", 4)))
clean("array of Stream IDs", item(0x9001, struct.pack(">IIII", 2, 4, 7, 5)))
clean("no GenericPayloads", lambda st: st.sets[0][1].pop(TAG))
clean("key of another mapping", first((_ul("060e2b34.01020101.0d010301.15010500"), b"abcd", 4)))
rep = k.Report()
m.check_st410(rep, [{"status": 4}], [], {}, [], b"")
count += 1
if rep.items:
    failures.append("a file without Generic Streams raised %s" % rep.items)

case("partition kind", pack(kind=2), "410:6.2.1", "shall be a body partition")
for field, name in (("hbc", "HeaderByteCount"), ("ibc", "IndexByteCount"), ("index_sid", "IndexSID")):
    case(name, pack(**{field: 1}), "410:6.2.3", "%s is 1, shall be 0" % name)
case("BodySID", pack(body_sid=0), "410:6.2.3", "BodySID is 0")
case("no data", first((k.FILL_KEY, b"\0", 4)), "410:6.3", "holds no Generic Stream data")
case("index table", first((KEY, b"abcd", 4), (INDEX, b"", 4)), "410:6.2.3", "holds an Index Table Segment")
case("byte 12 marker", key(11, 0x08), "410:6.3.2", "the marker bit of bytes 12 and 13")
case("byte 13 reserved bits", key(12, 0x11), "410:6.3.2", "the marker bit of bytes 12 and 13")
case("byte order", key(11, 0x01), "410:6.3.2", "byte order bits 00")
case("access units", key(12, 0x05), "410:6.3.2", "bit 2 of byte 13 is 1 and bit 1 is 0")
case("byte 14", key(13, 0x01), "410:6.3.2", "bytes 14 to 16 shall be 0")
case("length bytes", first((KEY, b"abcd", 9)), "410:6.3.3", "has 9 bytes, should have 4")
case("BodyOffset", lambda st: st.streams.__setitem__(1, (25, st.streams[1][1])), "410:6.2.3", "BodyOffset 25")
case("no start", lambda st: st.streams.pop(0), "410:6.2.3", "the stream has 0 bytes before it")
case("repetition", lambda st: st.streams[2][1].__setitem__(1, (KEY, b"xxxx", 4)), "410:8", "does not have the same bytes")
case("not linked", item(0x9001, struct.pack(">I", 6)), "410:7.1", "is not linked from the Header Metadata")
case("GenericPayloads", item(TAG, b"\0"), "410:7.1.2", "is not a Batch of ULs")
case("essence and index table", lambda st: setattr(st, "footer_index", 80), "410:6.6", "1 partitions, the first one at")
case("payload label", item(TAG, struct.pack(">II", 1, 16) + bytes(16)), "410:7.4", "is not a metadata payload label")
case("payload label number", item(TAG, struct.pack(">II", 1, 16) + LABEL[:12] + bytes(4)), "410:7.4", "is not a metadata payload label")

if failures:
    print("\n".join(failures))
    print("%d of %d ST 410 cases failed" % (len(failures), count))
    sys.exit(1)
print("%d ST 410 cases passed" % count)
