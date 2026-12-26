# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 410:2008 (Generic Stream Partition) checks of mxf_smpte_check.py.

ST 377-1 6.2.1 (Stream IDs) is checked in mxf_partitions.py and the Random Index Pack in mxf_smpte_check.py. What each payload
is belongs to its mapping document, such as ST 2131."""

from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items, _ul
from mxf_structure import batch_refs

UL_GENERIC_PAYLOADS = _ul("060e2b34.0101010c.06010104.03060000")
DATA_ELEMENT = bytes.fromhex("0d0105")  # bytes 9 to 11 of the key, Table 3
METADATA_PAYLOAD = bytes.fromhex("0d010501")  # Table 8, bytes 9 to 12
MAX_4_BYTE_LENGTH = 0xFFFFFF


def check_st410(rep, partitions, sets, ul_tags, klvs, data):
    streams = {}  # Stream ID -> [(partition, its KLVs)]
    for n, p in enumerate(partitions):
        if p["status"] != GENERIC_STREAM_STATUS:
            continue
        stop = partitions[n + 1]["klv_index"] if n + 1 < len(partitions) else len(klvs)
        streams.setdefault(p["body_sid"], []).append((p, [k for k in klvs[p["klv_index"] + 1 : stop] if k[1] != RIP_KEY]))
    if not streams:
        return
    rep.info("410:6", "%d Generic Streams: ST 410 applies" % len(streams))
    for sid, parts in sorted(streams.items()):
        for p, items in parts:
            _check_partition(rep, p, items)
        _check_repetitions(rep, sid, parts, data)
        _check_linkage(rep, sid, sets)
    _check_payload_labels(rep, sets, ul_tags)
    mixed = [p["offset"] for p in partitions if p["ibc"] and p.get("has_essence")]
    if mixed:
        rep.warn("410:6.6", "%d partitions, the first one at %d, have essence and an index table, should have one stream" % (len(mixed), mixed[0]))


def _check_partition(rep, p, items):
    """6.2.3 and 6.3: the Partition Pack values, the Data Element keys and their lengths."""
    where = "Generic Stream partition at %d" % p["offset"]
    if p["kind"] != 3:
        rep.error("410:6.2.1", "%s has the key of a %s partition, shall be a body partition" % (where, KIND_NAMES[p["kind"]]))
    for name, field in (("HeaderByteCount", "hbc"), ("IndexByteCount", "ibc"), ("IndexSID", "index_sid")):
        if p[field]:
            rep.error("410:6.2.3", "%s: %s is %d, shall be 0" % (where, name, p[field]))
    if p["body_sid"] == 0:
        rep.error("410:6.2.3", "%s: BodySID is 0, shall be the Stream ID" % where)
    elements = [k for k in items if not is_fill(k[1])]
    if not elements:
        rep.error("410:6.3", "%s holds no Generic Stream data" % where)
    if any(is_index(k[1]) for k in elements):
        rep.error("410:6.2.3", "%s holds an Index Table Segment" % where)
    reported = set()
    for pos, key, vpos, length in elements:
        if key[:7] == bytes.fromhex("060e2b34010101") and key[8:11] == DATA_ELEMENT:
            fault = _key_fault(key)
            if fault and fault not in reported:
                reported.add(fault)
                rep.error("410:6.3.2", "%s: Data Element key %s: %s" % (where, key.hex(), fault))
        size = vpos - pos - 16
        wanted = 4 if length <= MAX_4_BYTE_LENGTH else 8
        if size != wanted and "length" not in reported:
            reported.add("length")
            rep.warn("410:6.3.3", "%s: the length of a Data Element has %d bytes, should have %d" % (where, size, wanted))


def _key_fault(key):
    """6.3.2, Tables 3 to 5."""
    arrangement, wrapping = key[11], key[12]
    if arrangement & 0xF1 != 0x01 or wrapping & 0xF1 != 0x01:
        return "the marker bit of bytes 12 and 13 shall be 1 and their bits 4 to 7 shall be 0"
    if not arrangement & 0x0C:
        return "the byte order bits 00 of byte 12 are reserved"
    if wrapping & 0x06 == 0x04:
        return "bit 2 of byte 13 is 1 and bit 1 is 0"
    if any(key[13:16]):
        return "bytes 14 to 16 shall be 0"
    return None


def _check_repetitions(rep, sid, parts, data):
    """6.7 and 8: BodyOffset counts the bytes of the stream before the partition, or is 0 at the start of a repetition with
    the same bytes. New data may follow the end of a repetition."""
    copies = []  # bytes of each copy of the stream
    for p, items in parts:
        if items and is_fill(items[0][1]):
            items = items[1:]
        content = bytes(data[items[0][0] : items[-1][2] + items[-1][3]]) if items else b""
        if p["body_offset"] == 0:
            copies.append(b"")
        elif not copies or p["body_offset"] != len(copies[-1]):
            rep.error("410:6.2.3", "Generic Stream %d: BodyOffset %d of the partition at %d, the stream has %d bytes before it" % (
                sid, p["body_offset"], p["offset"], len(copies[-1]) if copies else 0))
            return
        copies[-1] += content
    if any(not later.startswith(first) for first, later in zip(copies, copies[1:])):
        rep.error("410:8", "Generic Stream %d: a repetition does not have the same bytes" % sid)


def _check_linkage(rep, sid, sets):
    """7.1: the Header Metadata links each Generic Stream by its Stream ID. The property depends on the mapping document, so
    any UInt32 Item with the value counts, or an array of them."""
    raw = sid.to_bytes(4, "big")
    for _, items in sets:
        for value in items.values():
            value = bytes(value)
            if value == raw:
                return
            if value[4:8] == b"\0\0\0\4" and raw in [value[i : i + 4] for i in range(8, len(value), 4)]:
                return
    rep.error("410:7.1", "Generic Stream %d is not linked from the Header Metadata by its Stream ID" % sid)


def _check_payload_labels(rep, sets, ul_tags):
    """7.1.2 and Table 8: the GenericPayloads Batch of the Preface."""
    for kind, items in sets:
        value = _Items(items, ul_tags).get(UL_GENERIC_PAYLOADS) if kind == 0x2F else None
        if value is None:
            continue
        labels = batch_refs(value)
        if labels is None:
            rep.error("410:7.1.2", "GenericPayloads is not a Batch of ULs")
        for label in labels or ():
            if label[8:12] != METADATA_PAYLOAD or not 1 <= label[12] <= 0x7F:
                rep.error("410:7.4", "GenericPayloads label %s is not a metadata payload label of Table 8" % bytes(label).hex())
