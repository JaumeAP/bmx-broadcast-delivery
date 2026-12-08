#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 429-3 (D-Cinema Sound and Picture Track File) constraints of mxf_smpte_check.py.

Runs on request (--dcinema) and for every file that holds an ST 429-18 Immersive Audio Data Essence Descriptor.
bmx writes no D-Cinema Track File and OP-Atom files of other uses do not follow these rules, so there is no automatic
detection by label: the clauses are partitions (6.3.5), KAG (6.3.7), index (6.3.6), interleaving and System Items
(6.3.2, 6.3.3), edit rate (6.3.9), synthetic Time Code (9.2), essence kinds (6.3.8), the Package UID of the Top-Level File Package (9.3.2) and the DM Label (10).
"""

from mxf_klv import *  # noqa: F401,F403

TAG_PACKAGE_UID, TAG_TRACKS, TAG_DESCRIPTOR, TAG_EDIT_RATE, TAG_COMPONENTS = 0x4401, 0x4403, 0x4701, 0x4B01, 0x1001
TAG_SEQUENCE = 0x4803
PICTURE_DESCRIPTORS, SOUND_DESCRIPTORS = (0x28, 0x29, 0x51), (0x42, 0x47, 0x48)  # CDCI, RGBA, MPEG video; generic sound, AES3, Wave
TAG_PICTURE_CODING, TAG_SOUND_CODING, TAG_DM_SCHEMES = 0x3201, 0x3D06, 0x3B0B
KIND_DM_SEGMENT, KIND_PREFACE = 0x41, 0x2F
GC_ELEMENT_TYPES = (0x15, 0x16, 0x17, 0x18)  # picture, sound, data, compound essence element
GC_SYSTEM_ITEMS = (0x04, 0x14)


def _batch(value):
    if value is None or len(value) < 8:
        return []
    count, size = int.from_bytes(value[:4], "big"), int.from_bytes(value[4:8], "big")
    return [bytes(value[8 + i * size : 8 + (i + 1) * size]) for i in range(count)] if size == 16 and len(value) >= 8 + count * size else []


def _is_timecode(by_uid, track):
    sequence = by_uid.get(bytes(track.get(TAG_SEQUENCE, b"")))
    return sequence is not None and any(r in by_uid and by_uid[r][0] == KIND_TIMECODE for r in _batch(sequence[1].get(TAG_COMPONENTS)))


def check_st429_3(rep, partitions, sets, klvs, has_rip):
    rep.info("429-3:6", "D-Cinema Track File: ST 429-3 constraints apply")
    kinds = [p["kind"] for p in partitions]
    if kinds != [2, 3, 4]:
        rep.error("429-3:6.3.5", "partition kinds %s, a Track File has a Header, one Body and a Footer Partition" % kinds)
    for number, part in enumerate(partitions):
        if part["status"] != 4:
            rep.error("429-3:6.3.5", "partition %d is not closed and complete" % number)
        if part["kag"] != 1:
            rep.error("429-3:6.3.7", "partition %d has KAG %d, shall be 1" % (number, part["kag"]))
    if not has_rip:
        rep.error("429-3:6.3.5", "no Random Index Pack at the end of the file")
    if sum(1 for _, key, _, _ in klvs if key == PRIMER_KEY) > 1:
        rep.error("429-3:6.3.5", "Header Metadata outside the Header Partition")
    if len(partitions) == 3 and kinds == [2, 3, 4]:
        if partitions[1]["index_sid"] != 0 or partitions[0]["index_sid"] != 0:
            rep.error("429-3:6.3.6", "Index Table Segments outside the Footer Partition")
        if partitions[2]["index_sid"] == 0:
            rep.error("429-3:6.3.6", "the Footer Partition carries no Index Table")

    body = partitions[1] if len(partitions) > 1 else None
    if body is not None:
        stop = partitions[2]["klv_index"] if len(partitions) > 2 else len(klvs)
        tracks, system = set(), False
        for _, key, _, _ in klvs[body["klv_index"] + 1 : stop]:
            if key[8:12] != bytes.fromhex("0d010301") or is_fill(key):
                continue
            if key[12] in GC_SYSTEM_ITEMS:
                system = True
            elif key[4] == 1 and key[12] in GC_ELEMENT_TYPES:
                tracks.add(bytes(key[12:16]))
        if system:
            rep.error("429-3:6.3.3", "the Body Partition holds a System Item")
        if len(tracks) > 1:
            rep.error("429-3:6.3.2", "the Body Partition interleaves %d essence tracks" % len(tracks))

    for name, kinds, tag in (("Picture", PICTURE_DESCRIPTORS, TAG_PICTURE_CODING), ("Sound", SOUND_DESCRIPTORS, TAG_SOUND_CODING)):
        codings = {bytes(items[tag]) for kind, items in sets if kind in kinds and tag in items}
        if len(codings) > 1:
            rep.error("429-3:6.3.8", "%s essence of %d different types in one Track File" % (name, len(codings)))
    if any(kind == KIND_DM_SEGMENT for kind, _ in sets):
        prefaces = [items for kind, items in sets if kind == KIND_PREFACE]
        if not prefaces or not _batch(prefaces[0].get(TAG_DM_SCHEMES)):
            rep.error("429-3:10", "descriptive metadata without a DM Label in the Preface (DM Schemes)")

    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    for kind, items in sets:
        if kind in (KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE):
            rates = {bytes(by_uid[t][1].get(TAG_EDIT_RATE, b"")) for t in _batch(items.get(TAG_TRACKS)) if t in by_uid
                     and by_uid[t][0] == KIND_TIMELINE_TRACK and not _is_timecode(by_uid, by_uid[t][1])}
            if len(rates) > 1:
                rep.error("429-3:6.3.9", "the tracks of a package have %d different edit rates" % len(rates))
        if kind == KIND_SEQUENCE:
            refs = _batch(items.get(TAG_COMPONENTS))
            if any(r in by_uid and by_uid[r][0] == KIND_TIMECODE for r in refs) and len(refs) != 1:
                rep.error("429-3:9.2", "a Time Code Sequence holds %d components, shall hold one continuous segment" % len(refs))
        if kind == KIND_SOURCE_PACKAGE:
            descriptor = by_uid.get(bytes(items.get(TAG_DESCRIPTOR, b"")))
            uid = items.get(TAG_PACKAGE_UID)
            if descriptor is None or descriptor[0] not in FILE_DESCRIPTOR_KINDS or uid is None or len(uid) != 32:
                continue
            if bytes(uid[:7]) != bytes.fromhex("060a2b34010101") or bytes(uid[8:10]) != b"\x01\x01" or uid[12] != 0x13:
                rep.error("429-3:9.3.2", "Package UID %s is not a basic UMID (06.0a.2b.34.01.01.01.xx.01.01.0f.20.13)" % bytes(uid[:16]).hex(".")
                          )
            if uid[10] != 0x0F or uid[11] != 0x20:
                rep.error("429-3:9.3.2", "Package UID UL bytes 11 and 12 are %02x %02x, shall be 0f 20" % (uid[10], uid[11]))
            if any(uid[13:16]):
                rep.error("429-3:9.3.2", "Package UID instance number is not 0")
