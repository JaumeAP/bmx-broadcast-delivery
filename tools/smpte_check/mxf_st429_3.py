#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 429-3 (D-Cinema Sound and Picture Track File) constraints of mxf_smpte_check.py.

Runs on request (--dcinema) and for every file that holds an ST 429-18 Immersive Audio Data Essence Descriptor.
bmx writes no D-Cinema Track File and OP-Atom files of other uses do not follow these rules, so there is no automatic
detection by label. mxf_st429_20.py has the constraints of ST 429-20, which 6.1 requires.
"""

import struct

from mxf_klv import *  # noqa: F401,F403
from mxf_st429_6 import is_encrypted_triplet
from mxf_structure import Model, _int_item, batch_refs

TAG_PACKAGE_UID, TAG_TRACKS, TAG_DESCRIPTOR, TAG_EDIT_RATE, TAG_COMPONENTS = 0x4401, 0x4403, 0x4701, 0x4B01, 0x1001
TAG_SEQUENCE, TAG_DESCRIPTOR_LINK = 0x4803, 0x3004
PICTURE_DESCRIPTORS, SOUND_DESCRIPTORS = (0x28, 0x29, 0x51), (0x42, 0x47, 0x48)  # CDCI, RGBA, MPEG video; generic sound, AES3, Wave
TAG_PICTURE_CODING, TAG_SOUND_CODING, TAG_DM_SCHEMES = 0x3201, 0x3D06, 0x3B0B
KIND_DM_SEGMENT, KIND_PREFACE, KIND_STEREOSCOPIC = 0x41, 0x2F, 0x63  # the last, the SubDescriptor of ST 429-10
TIMECODE_STREAMS = (0x15, 0x16)  # Timecode Stream sets, which ST 377-1 does not have
GC_ELEMENT_TYPES = (0x15, 0x16, 0x17, 0x18)  # picture, sound, data, compound essence element
GC_SYSTEM_ITEMS = (0x04, 0x14)


def _refs(value):
    return batch_refs(value or b"") or []


def _is_timecode(by_uid, track):
    sequence = by_uid.get(bytes(track.get(TAG_SEQUENCE, b"")))
    return sequence is not None and any(r in by_uid and by_uid[r][0] == KIND_TIMECODE for r in _refs(sequence[1].get(TAG_COMPONENTS)))


def check_st429_3(rep, partitions, sets, klvs, has_rip, triplets=(), data=b""):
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
        if not prefaces or not _refs(prefaces[0].get(TAG_DM_SCHEMES)):
            rep.error("429-3:10", "descriptive metadata without a DM Label in the Preface (DM Schemes)")

    if partitions[0]["op"][12] != 0x10:
        rep.error("429-3:6.2", "the Operational Pattern is not OP-Atom")
    elif partitions[0]["op"][13] & 1:
        rep.error("429-3:7", "bit 0 of byte 14 of the Operational Pattern label is 1, shall be 0")
    if [p["kind"] for p in partitions] == [2, 3, 4]:
        _check_essence(rep, sets, klvs[body["klv_index"] + 1 : stop], dict((t["at"], t) for _, t in triplets), data)
    _check_timecode(rep, sets)
    _check_descriptive_tracks(rep, sets)

    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    for kind, items in sets:
        if kind in (KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE):
            rates = {bytes(by_uid[t][1].get(TAG_EDIT_RATE, b"")) for t in _refs(items.get(TAG_TRACKS)) if t in by_uid
                     and by_uid[t][0] == KIND_TIMELINE_TRACK and not _is_timecode(by_uid, by_uid[t][1])}
            if len(rates) > 1:
                rep.error("429-3:6.3.9", "the tracks of a package have %d different edit rates" % len(rates))
        if kind == KIND_SEQUENCE:
            refs = _refs(items.get(TAG_COMPONENTS))
            if any(r in by_uid and by_uid[r][0] == KIND_TIMECODE for r in refs) and len(refs) != 1:
                rep.error("429-3:9.2", "a Time Code Sequence holds %d components, shall hold one continuous segment" % len(refs))
        if kind == KIND_SOURCE_PACKAGE:
            descriptor = by_uid.get(bytes(items.get(TAG_DESCRIPTOR, b"")))
            uid = items.get(TAG_PACKAGE_UID)
            if descriptor is None or descriptor[0] not in FILE_DESCRIPTOR_KINDS or uid is None or len(uid) != 32:
                continue
            if bytes(uid[:10]) != bytes.fromhex("060a2b34010101050101") or uid[12] != 0x13:
                rep.error("429-3:9.3.2", "Package UID %s is not a basic UMID (06.0a.2b.34.01.01.01.05.01.01.0f.20.13)" % bytes(uid[:16]).hex("."))
            if uid[10] != 0x0F or uid[11] != 0x20:
                rep.error("429-3:9.3.2", "Package UID UL bytes 11 and 12 are %02x %02x, shall be 0f 20" % (uid[10], uid[11]))
            if any(uid[13:16]):
                rep.error("429-3:9.3.2", "Package UID instance number is not 0")
            if not any(uid[16:]):
                rep.error("429-3:9.3.2", "the material number of the Package UID is 0, shall be a UUID")


def _file_packages(model):
    """The Source Packages with a File Descriptor."""
    return [items for kind, items in model.packages.values() if kind == KIND_SOURCE_PACKAGE and items.get(TAG_DESCRIPTOR) in model.by_uid
            and TAG_DESCRIPTOR_LINK in model.by_uid[items[TAG_DESCRIPTOR]][1]]


def _check_essence(rep, sets, body, triplets, data):
    """6.3.1, 8.2 and 8.3: frame wrapping with one element in each Edit Unit, of the kind that the File Descriptor says, all pictures
    of one structure and all samples of one kind. body: the KLV packets of the Body Partition; triplets: by the place of their value.
    Other packets are dark (6.1)."""
    essence = [(bytes(key), vpos, length) for _, key, vpos, length in body if key[8:12] == ESSENCE_ITEM_DESIGNATOR]
    model = Model(sets)
    keys = {triplets[vpos]["source_key"] if vpos in triplets else key for key, vpos, _ in essence if vpos in triplets or not is_encrypted_triplet(key)}
    pair = 2 if any(kind == KIND_STEREOSCOPIC for kind, _ in sets) else 1  # ST 429-10: one element for each eye
    for package in _file_packages(model):
        kind = model.by_uid[package[TAG_DESCRIPTOR]][0]
        if kind not in PICTURE_DESCRIPTORS + SOUND_DESCRIPTORS:
            continue  # ST 429-18 has its own element
        for name, clause, kinds, item in (("Picture", "8.2.1", PICTURE_DESCRIPTORS, 0x15), ("Sound", "8.3.1", SOUND_DESCRIPTORS, 0x16)):
            if kind in kinds and any(key[8:12] != ESSENCE_ITEM_DESIGNATOR or key[12] != item for key in keys):
                rep.error("429-3:" + clause, "a %s Track File with an element that is not a Generic Container %s Element" % (name, name))
        durations = {view.duration for view in model.tracks_of(package) if view.role == "essence"} - {None}
        if len(durations) == 1 and len(essence) != pair * min(durations):
            rep.error("429-3:6.3.1", "the Essence Container has %d elements and the Track %d Edit Units, shall have %s element in each (frame wrapping)" % (
                len(essence), min(durations), "one" if pair == 1 else "two (stereoscopic)"))
        if kind in PICTURE_DESCRIPTORS:
            _check_structure(rep, essence, triplets, data)
    sound = {tuple(items.get(tag) for tag in (0x3D03, 0x3D01)) for kind, items in sets if kind in SOUND_DESCRIPTORS}
    if len(sound) > 1:
        rep.error("429-3:8.3.2", "%d different sample rates or bit depths in one Track File" % len(sound))


def _check_structure(rep, essence, triplets, data):
    """8.2.2, from the SIZ marker segment of each JPEG 2000 codestream (ISO/IEC 15444-1 A.5.1)."""
    structures = set()
    for _, vpos, length in essence:
        clear = length
        if vpos in triplets:
            triplet = triplets[vpos]
            vpos, clear = vpos + triplet["source_value"][0] + 32, triplet["plaintext_offset"]
        start = bytes(data[vpos : vpos + min(clear, 65536)])
        size = struct.unpack(">H", start[4:6])[0] if start[:4] == b"\xff\x4f\xff\x51" and len(start) > 5 else 0
        if not size or len(start) < 4 + size:
            rep.not_read("ST 429-3", "the image structure of the pictures (8.2.2), which are encrypted or not JPEG 2000")
            return
        structures.add(start[8 : 4 + size])  # after Rsiz: the sizes of the image and tiles, and the components
    if len(structures) > 1:
        rep.error("429-3:8.2.2", "the pictures have %d different image structures, shall have one" % len(structures))


def _check_timecode(rep, sets):
    """9.2: a Timecode Track in each Package, and the start of the one of the Track File."""
    if any(kind in TIMECODE_STREAMS for kind, _ in sets):
        rep.error("429-3:9.2.1", "the file has a Timecode Stream")
    model = Model(sets)
    files = _file_packages(model)
    for kind, package in model.packages.values():
        starts = _starts(model, package)
        if kind == KIND_MATERIAL_PACKAGE and not starts:
            rep.error("429-3:9.2.2", "the Material Package has no Timecode Track")
        if package not in files:
            continue
        if not starts:
            rep.error("429-3:9.2.3", "the Top-Level File Package has no Timecode Track")
            continue
        for view in model.tracks_of(package):
            clip = next((items for k, items in view.comps if k == KIND_SOURCE_CLIP), {})
            source = model.packages.get(clip.get(0x1101))
            if source is None or source[1] is package or not _starts(model, source[1]):
                continue
            (rate, start), (source_rate, source_start) = starts[0], _starts(model, source[1])[0]
            if rate == source_rate == view.rate and start != source_start + (_int_item(clip, 0x1201, ">q", 8) or 0):
                rep.error("429-3:9.2.3", "the Timecode of the File Package starts at frame %d, the one of its Source Package at %d" % (
                    start, source_start + (_int_item(clip, 0x1201, ">q", 8) or 0)))


def _starts(model, package):
    """[(Edit Rate, Start Timecode)] of the Timecode Tracks of a Package."""
    return [(view.rate, _int_item(items, 0x1501, ">q", 8)) for view in model.tracks_of(package) for kind, items in view.comps if kind == KIND_TIMECODE]


def _check_descriptive_tracks(rep, sets):
    """10: Descriptive Metadata is in a DM Segment of a Static Track."""
    model = Model(sets)
    kinds = {id(items): kind for kind, items in sets}
    for _, package in model.packages.values():
        for view in model.tracks_of(package):
            if any(kind == KIND_DM_SEGMENT for kind, _ in view.comps) and kinds[id(view.items)] != KIND_STATIC_TRACK:
                rep.error("429-3:10", "Track %s has a DM Segment and is not a Static Track" % _int_item(view.items, 0x4801, ">I", 4))
