#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""KLV, Partition Pack and Local Set parsing, shared constants and the Report class of mxf_smpte_check.py."""

import functools
import os
import struct



class NotMXF(Exception):
    """The file is not an MXF file that can be parsed; reported as exit status 2."""

PARTITION_PREFIX = bytes.fromhex("060e2b34020501010d01020101")  # 13 bytes, see 7.2.1
PRIMER_KEY = bytes.fromhex("060e2b34020501010d01020101050100")
RIP_KEY = bytes.fromhex("060e2b34020501010d01020101110100")
FILL_KEY = bytes.fromhex("060e2b34010101010301021001000000")
PREFACE_KEY = bytes.fromhex("060e2b34025301010d01010101012f00")
INDEX_KEY_PREFIX = bytes.fromhex("060e2b34025301010d0102010110")
OP_GENERIC_PREFIX = bytes.fromhex("060e2b34040101")  # Table 9 bytes 1-7
OP_GENERIC_SUFFIX = bytes.fromhex("0d010201")  # Table 9 bytes 9-12
# Annex F descriptor Items with a fixed length: static Local Tag -> bytes (Tables F.2, F.4.1, F.4.2, F.4.3, F.5)
DESCRIPTOR_ITEM_LENGTHS = {
    0x3006: 4, 0x3001: 8, 0x3002: 8, 0x3004: 16, 0x3005: 16,
    0x3215: 1, 0x320C: 1, 0x3203: 4, 0x3202: 4, 0x3216: 4, 0x3205: 4, 0x3204: 4, 0x3206: 4, 0x3207: 4, 0x3208: 4,
    0x3209: 4, 0x320A: 4, 0x320B: 4, 0x3217: 4, 0x320E: 8, 0x3218: 1, 0x320F: 1, 0x3210: 16, 0x3211: 4, 0x3213: 4,
    0x3214: 4, 0x3212: 1, 0x3201: 16, 0x321A: 16, 0x3219: 16,
    0x3301: 4, 0x3302: 4, 0x3308: 4, 0x3303: 1, 0x330B: 1, 0x3307: 2, 0x3309: 4, 0x3304: 4, 0x3305: 4, 0x3306: 4,
    0x3406: 4, 0x3407: 4, 0x3408: 4, 0x3409: 4, 0x3405: 1, 0x3401: 16,
    0x3D03: 8, 0x3D02: 1, 0x3D04: 1, 0x3D05: 1, 0x3D07: 4, 0x3D01: 4, 0x3D0C: 1, 0x3D06: 16,
}
DESCRIPTOR_CLAUSES = {0x30: "F.2", 0x32: "F.4.1", 0x33: "F.4.2", 0x34: "F.4.3", 0x3D: "F.5"}
# Set kinds of the File Descriptor family defined by ST 377-1 (Table 17): File, Generic Picture, CDCI, RGBA, Generic Sound, Generic Data, Multiple
KIND_CRYPTO_CONTEXT = -2  # ST 429-6 Cryptographic Context Set (key 060e2b34.02530101.0d010401.02020000)
KIND_CRYPTO_FRAMEWORK = -3  # ST 429-6 Cryptographic Framework Set (key 060e2b34.02530101.0d010401.02010000)
KIND_EXTENSION = -1  # set kind of a Local Set outside the structural metadata registry (private or extension key)
FILE_DESCRIPTOR_KINDS = (0x25, 0x27, 0x28, 0x29, 0x42, 0x43, 0x44)
# Annex B structural metadata Items with a fixed length: static Local Tag -> bytes
STRUCTURE_ITEM_LENGTHS = {
    0x4401: 32, 0x4405: 8, 0x4404: 8, 0x4801: 4, 0x4804: 4, 0x4803: 16, 0x4B01: 8, 0x4B02: 8, 0x4901: 8, 0x4902: 8,
    0x0201: 16, 0x0202: 8, 0x1201: 8, 0x1101: 32, 0x1102: 4, 0x1501: 8, 0x1502: 2, 0x1503: 1,
}
STRUCTURE_CLAUSES = {0x44: "B.1", 0x48: "B.6", 0x4B: "B.12", 0x49: "B.13", 0x02: "B.8", 0x12: "B.10", 0x11: "B.10", 0x15: "B.17"}
# Set kinds (Table 17)
KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE = 0x36, 0x37
KIND_TIMELINE_TRACK, KIND_EVENT_TRACK, KIND_STATIC_TRACK = 0x3B, 0x39, 0x3A
KIND_SEQUENCE, KIND_SOURCE_CLIP, KIND_TIMECODE, KIND_FILLER = 0x0F, 0x11, 0x14, 0x09
TRACK_KINDS = (KIND_TIMELINE_TRACK, KIND_EVENT_TRACK, KIND_STATIC_TRACK)
LOCAL_SET_PREFIX = bytes.fromhex("060e2b3402")  # Local Sets: 06.0E.2B.34.02, byte 6 is 53h or 13h (see parse_set_items)
ESSENCE_ITEM_DESIGNATOR = bytes.fromhex("0d010301")  # ST 379-1 GC elements and system items

KIND_CONTAINER_CONSTRAINTS = 0x67  # ST 379-2 section 7, set kind 01.67h
KIND_NAMES = {2: "header", 3: "body", 4: "footer"}
STATUS_NAMES = {1: "open incomplete", 2: "closed incomplete", 3: "open complete", 4: "closed complete"}
# ST 410 Generic Stream Partition Pack: Body Partition key (byte 13 03h) with byte 14 11h
GENERIC_STREAM_STATUS = 0x11


class Report:
    def __init__(self):
        self.items = []
        self.unread = {}  # document -> what this file has that the checker does not read
        self.departures = {}  # document -> what this file does otherwise because a delivery specification says so

    def error(self, clause, text):
        self.items.append(("ERROR", clause, text))

    def warn(self, clause, text):
        self.items.append(("WARN", clause, text))

    def info(self, clause, text):
        self.items.append(("INFO", clause, text))

    def not_read(self, document, text):
        self.unread.setdefault(document, text)

    def errors(self):
        return sum(1 for i in self.items if i[0] == "ERROR")


def standard_of(clause):
    """Standard a clause string belongs to: 'NNN:x' and '379-2:x' prefixes, ST 377-1 otherwise."""
    if ":" in clause:
        head = clause.split(":")[0]
        return {"12-1": "ST 12-1", "12-2": "ST 12-2", "377-4": "ST 377-4", "378": "ST 378", "381-1": "ST 381-1", "381-3": "ST 381-3", "379-1": "ST 379-1", "379-2": "ST 379-2", "382": "ST 382", "430-12": "ST 430-12", "429-19": "ST 429-19", "rdd6": "RDD 6", "rdd19": "RDD 19", "rdd33": "RDD 33", "rdd9": "RDD 9", "rdd57": "RDD 57", "rdd60": "RDD 60", "2067-2": "ST 2067-2", "2067-5": "ST 2067-5", "rdd32": "RDD 32", "2019-4": "ST 2019-4", "2131": "ST 2131", "410": "ST 410", "2067-204": "ST 2067-204", "390": "ST 390", "429-6": "ST 429-6", "429-20": "ST 429-20", "429-18": "ST 429-18", "429-3": "ST 429-3", "2067-201": "ST 2067-201", "2098-2": "ST 2098-2", "r128": "EBU R 128", "3250": "EBU Tech 3250", "337": "ST 337", "338": "ST 338", "profile": "profile table"}.get(head, "ST 377-1")
    return "ST 377-1"


def read_ber(data, pos):
    first = data[pos]
    if first < 0x80:
        return first, pos + 1
    n = first & 0x7F
    if n == 0 or n > 8:
        raise ValueError("bad BER length at offset %d" % pos)
    return int.from_bytes(data[pos + 1 : pos + 1 + n], "big"), pos + 1 + n


def iter_klv(data, start, end):
    pos = start
    while pos + 17 <= end:
        key = data[pos : pos + 16]
        length, vpos = read_ber(data, pos + 16)
        yield pos, key, vpos, length
        pos = vpos + length


def is_fill(key):
    # Byte 8 (registry version) is ignored for KLV Fill (ST 377-1 6.3.9).
    return key[:7] == FILL_KEY[:7] and key[8:] == FILL_KEY[8:]


def is_index(key):
    """An Index Table Segment; byte 6 of its key is 53h (2-byte lengths) or 13h (BER lengths, ST 377-1 Table 25)."""
    return key[:5] == INDEX_KEY_PREFIX[:5] and key[5] in (0x13, 0x53) and key[6:14] == INDEX_KEY_PREFIX[6:]


def parse_partition(key, value):
    if len(value) < 88:
        raise NotMXF("Partition Pack of %d bytes is shorter than its fixed part" % len(value))
    (major, minor, kag, this_p, prev_p, footer_p, hbc, ibc, index_sid, body_offset, body_sid) = struct.unpack(
        ">HHIQQQQQIQI", value[:64]
    )
    op = value[64:80]
    count, item_len = struct.unpack(">II", value[80:88])
    if count * item_len > len(value) - 88:
        raise NotMXF("EssenceContainers batch of %d items does not fit in its Partition Pack" % count)
    ecs = [value[88 + i * item_len : 88 + (i + 1) * item_len] for i in range(count)]
    return {
        "kind": key[13],
        "status": key[14],
        "major": major,
        "minor": minor,
        "kag": kag,
        "this": this_p,
        "prev": prev_p,
        "footer": footer_p,
        "hbc": hbc,
        "ibc": ibc,
        "index_sid": index_sid,
        "body_offset": body_offset,
        "body_sid": body_sid,
        "op": op,
        "ec_count": count,
        "ec_item_len": item_len,
        "ecs": ecs,
    }


def parse_set_items(key, value):
    """(tag, bytes) pairs of a Local Set. Key byte 6 (index 5) is 53h for 2-byte lengths, 13h for BER lengths (ST 377-1 Table 25)."""
    items = []
    pos = 0
    while pos < len(value):
        if pos + 2 > len(value):
            raise ValueError("truncated local tag")
        tag = struct.unpack(">H", value[pos : pos + 2])[0]
        if key[5] == 0x13:
            try:
                length, vpos = read_ber(value, pos + 2)
            except (IndexError, ValueError):
                raise ValueError("truncated BER length of local tag %04Xh" % tag)
        else:
            if pos + 4 > len(value):
                raise ValueError("truncated local length")
            length = struct.unpack(">H", value[pos + 2 : pos + 4])[0]
            vpos = pos + 4
        if vpos + length > len(value):
            raise ValueError("local item overruns its set")
        items.append((tag, value[vpos : vpos + length]))
        pos = vpos + length
    return items


def parse_primer(value):
    """Returns (item_length, [(local tag, UL bytes)]). Raises ValueError when the batch does not fit its pack."""
    if len(value) < 8:
        raise ValueError("Primer Pack shorter than its batch header")
    count, item_len = struct.unpack(">II", value[:8])
    if len(value) != 8 + count * item_len:
        raise ValueError("Primer Pack is %d bytes, %d items of %d bytes need %d" % (len(value), count, item_len, 8 + count * item_len))
    entries = []
    if item_len == 18:
        for i in range(count):
            pos = 8 + i * 18
            entries.append((struct.unpack(">H", value[pos : pos + 2])[0], value[pos + 2 : pos + 18]))
    return item_len, entries


@functools.lru_cache(maxsize=None)
def load_annex_h():
    """Static Local Tag to UL map from Annex H, Table H.1 (tools/smpte_check/annex_h_static_tags.tsv)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "annex_h_static_tags.tsv")
    table = {}
    with open(path) as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            tag, ul = line.split()
            table[int(tag, 16)] = bytes.fromhex(ul)
    return table
