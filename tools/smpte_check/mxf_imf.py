# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 2067-5:2020 (IMF Essence Component) and the Track File clauses of SMPTE ST 2067-2:2020 (IMF Core Constraints).

A file does not say that it is an IMF Track File, so the checks run for the files that ST 2067-201 labels, and on request
(mxf_smpte_check.py --imf, --imf-adm)."""

from fractions import Fraction

from mxf_container import CLIP, FRAME, PICTURE_ITEMS
from mxf_index import complete_tables, edit_units
from mxf_klv import *  # noqa: F401,F403
from mxf_mca import (KIND_AUDIO_CHANNEL, KIND_GROUP_OF_SOUNDFIELD_GROUPS, KIND_SOUNDFIELD_GROUP, MCA_KINDS, UL_CHANNEL_ID, UL_DICTIONARY_ID,
                     UL_LINK_ID, UL_SOUNDFIELD_GROUP_LINK, UL_TAG_SYMBOL, _Items, _ul, _ul_key, _utf16, is_language_tag)
from mxf_st429_6 import CONTEXT_ITEM_ULS, MIC_HMAC_SHA1
from mxf_structure import Model, _int_item, _track_view, batch_refs
from mxf_wave import KIND_AES3, WAVE_DESCRIPTOR_KINDS, audio_rate, is_pcm

UL_TAG_NAME = _ul("060e2b34.0101010e.01030701.03000000")
UL_TITLE = _ul("060e2b34.0101010e.01051000.00000000")
UL_TITLE_VERSION = _ul("060e2b34.0101010e.01051100.00000000")
UL_AUDIO_CONTENT_KIND = _ul("060e2b34.0101010e.03020102.20000000")
UL_AUDIO_ELEMENT_KIND = _ul("060e2b34.0101010e.03020102.21000000")
UL_REFERENCE_IMAGE_EDIT_RATE = _ul("060e2b34.0101010e.04020101.06000000")
UL_REFERENCE_AUDIO_LEVEL = _ul("060e2b34.0101010e.04020101.07000000")
CHANNEL_ASSIGNMENT = _ul("060e2b34.0401010d.04020210.04010000")  # ST 2067-2 Table 5
TRACK_FILE_UMID = bytes.fromhex("060a2b340101010501010f2013000000")  # ST 2067-2 5.1.5
FIRST_OTHER_CODING = 0x20  # byte 14 of the Picture Essence Coding labels: below are MPEG-1 and MPEG-2, above MPEG-4 and AVC
KIND_MPEG_VIDEO, KIND_VBI, KIND_ANC, KIND_MULTIPLE, KIND_GENERIC_SOUND, KIND_TIMED_TEXT = 0x51, 0x5B, 0x5C, 0x44, 0x42, 0x64
KIND_IDENTIFICATION, KIND_NETWORK_LOCATOR, KIND_TEXT_LOCATOR = 0x30, 0x32, 0x33
KIND_ESSENCE_CONTAINER_DATA, KIND_IAB_DESCRIPTOR = 0x23, 0x7B
MINIMUM_FILL = 8192  # ST 2067-5 5.1.1 item 14
# ST 2067-5 Table 9: Items of an MPEG Video Descriptor, static Local Tags or Item ULs
MPEG_STATIC_ITEMS = {0x3201: "Picture Essence Coding", 0x3209: "Display Width", 0x3208: "Display Height", 0x320E: "Aspect Ratio",
                     0x3308: "Vertical Subsampling"}
MPEG_DYNAMIC_ITEMS = {_ul("060e2b34.01010105.04010602.01030000"): "Constant B Frames", _ul("060e2b34.01010105.04010602.01080000"): "Max GOP",
                      _ul("060e2b34.01010105.04010602.01090000"): "B Picture Count", _ul("060e2b34.01010105.04010602.010b0000"): "Bit Rate",
                      _ul("060e2b34.01010105.04010602.010a0000"): "Profile And Level"}
# ST 2067-2 Annexes F, G and H
UL_CENTER_CUTS = _ul("060e2b34.0101010e.04010302.0b000000")
ACTIVE_AREA = {"Height": _ul("060e2b34.0101010e.04010501.13000000"), "Width": _ul("060e2b34.0101010e.04010501.14000000"),
               "X Offset": _ul("060e2b34.0101010e.04010501.15000000"), "Y Offset": _ul("060e2b34.0101010e.04010501.16000000")}
UL_LANGUAGE_TAG_LIST = _ul("060e2b34.0101010e.03010102.02160000")
# ST 2067-2 5.2.4: the key that the document publishes for the integrity check
INTEGRITY_KEY_ID = _ul("42b5ea14.233d415c.b7d88b2d.bd95ad39")
INTEGRITY_KEY = _ul("cdea9b5a.9bf00a0d.564dd5ff.0c19757d")
# ST 2067-2 5.3.6.6 and ST 2067-8 Tables 1, 3 and 5: byte 11 of the label (channel, group, group of groups) and byte 13 -> (Symbol, Name)
AUDIO_LABELS = {
    (1, 0x01): ("M1", "Mono One"), (1, 0x02): ("M2", "Mono Two"), (1, 0x03): ("Lt", "Left Total"), (1, 0x04): ("Rt", "Right Total"),
    (1, 0x05): ("Lst", "Left Surround Total"), (1, 0x06): ("Rst", "Right Surround Total"), (1, 0x07): ("S", "Surround"),
    (2, 0x01): ("ST", "Standard Stereo"), (2, 0x02): ("DM", "Dual Mono"), (2, 0x03): ("DNS", "Discrete Numbered Sources"), (2, 0x04): ("30", "3.0"),
    (2, 0x05): ("40", "4.0"), (2, 0x06): ("50", "5.0"), (2, 0x07): ("60", "6.0"), (2, 0x08): ("70", "7.0DS"), (2, 0x09): ("LtRt", "Lt-Rt"),
    (2, 0x0A): ("51EX", "5.1EX"), (2, 0x0B): ("HA", "Hearing Accessibility"), (2, 0x0C): ("VA", "Visual Accessibility"),
    (3, 0x01): ("MPg", "Main Program"), (3, 0x02): ("DVS", "Descriptive Video Service"), (3, 0x03): ("Dcm", "Dialog Centric Mix"),
}
LABEL_CLASSES = {KIND_AUDIO_CHANNEL: (1, "ch"), KIND_SOUNDFIELD_GROUP: (2, "sg"), KIND_GROUP_OF_SOUNDFIELD_GROUPS: (3, "gg")}


class _File:
    """What the rules look at, once."""

    def __init__(self, partitions, sets, ul_tags, klvs, containers, headers, index_segments):
        self.partitions, self.sets, self.ul_tags, self.klvs, self.index_segments = partitions, sets, ul_tags, klvs, index_segments
        self.model = Model(sets)
        self.containers, self.headers = containers, headers
        self.body_sid = next(iter(sorted(headers)), None)
        self.header = headers.get(self.body_sid)
        self.packages = containers.get(self.body_sid, [])
        self.wrapping = next(iter(self.header.wrappings)) if self.header is not None and len(self.header.wrappings) == 1 else None
        self.descriptor = self.header.descriptor if self.header is not None else None
        self.essence = [n for n, p in enumerate(partitions) if p.get("has_essence") and p["status"] != GENERIC_STREAM_STATUS]
        self.index = {}  # partition number -> the segments in it
        for n, segment in index_segments:
            self.index.setdefault(n, []).append(segment)

    def descriptors(self, kinds):
        return [items for kind, items in self.sets if kind in kinds]

    def stop(self, n):
        return self.partitions[n + 1]["klv_index"] if n + 1 < len(self.partitions) else len(self.klvs)


def _where(p):
    return "%s partition at %d" % (KIND_NAMES[p["kind"]], p["offset"])


def check_imf(rep, partitions, sets, ul_tags, klvs, containers, headers, index_segments, triplets, run_in, has_rip, adm=False):
    """triplets: [(BodySID, items)] of the parsed Encrypted Triplets. adm: the file is an ADM Audio Track File, whose sound labels ST 2067-204 replaces."""
    rep.info("2067-5:5", "IMF Track File: ST 2067-5 applies")
    rep.info("2067-2:5", "IMF Track File: ST 2067-2 clause 5 applies")
    f = _File(partitions, sets, ul_tags, klvs, containers, headers, index_segments)
    _check_container(rep, f)
    _check_partition_contents(rep, f)
    _check_file(rep, f, run_in, has_rip)
    _check_index_tables(rep, f)
    _check_spacing(rep, f)
    _check_header_metadata(rep, f)
    _check_descriptors(rep, f)
    _check_package(rep, f)
    _check_picture(rep, f)
    _check_integrity(rep, f, triplets)
    _check_timed_text(rep, f)
    _check_audio(rep, f, adm)


def _check_container(rep, f):
    """ST 2067-5 5.1.2 to 5.1.4, 5.1.7, 5.1.8, 5.2.2, 5.2.3: one Generic Container with one kind of essence, and its wrapping."""
    labels = sorted({bytes(ec) for p in f.partitions for ec in p["ecs"]})
    if len(labels) != 1:
        rep.error("2067-5:5.2.2", "%d Essence Container labels in the Partition Packs, shall be one" % len(labels))
    for label in labels:
        if label[8:13] != ESSENCE_ITEM_DESIGNATOR + b"\x02":
            rep.error("2067-5:5.1.2", "Essence Container label %s is not of the MXF Generic Container" % label.hex())
    if len(f.headers) != 1:
        rep.error("2067-5:5.1.4", "%d Essence Containers, shall be one" % len(f.headers))
    kinds = {e.key[12] & 0x0F for package in f.packages for e in package.elements if e.key[4] == 0x01 and e.key[12] != 0x04}
    if len(kinds) > 1:
        rep.error("2067-5:5.1.3", "the Essence Container has elements of %d essence types, shall be one" % len(kinds))
    if any(e.key[12] in (0x04, 0x14) for package in f.packages for e in package.elements):
        rep.warn("2067-5:5.2.3", "the Essence Container has System Items, should not be used")
    picture = any(e.key[12] in PICTURE_ITEMS for package in f.packages[:1] for e in package.elements)
    if picture and f.wrapping not in (FRAME, None):
        rep.error("2067-5:5.1.7", "the picture essence is %s-wrapped, shall be frame-wrapped" % f.wrapping)
    if 6 in kinds and f.wrapping not in (CLIP, None):
        rep.error("2067-5:5.1.8", "the audio essence is %s-wrapped, shall be clip-wrapped" % f.wrapping)
    if f.wrapping is None:
        rep.not_read("ST 2067-5", "the wrapping, the Essence Container label does not give it")


def _check_partition_contents(rep, f):
    """ST 2067-5 5.1.5: one type of data in each partition, and the partitions of a clip-wrapped file."""
    for n, p in enumerate(f.partitions):
        found = [name for name, there in (("Header Metadata", bool(p["hm"])), ("essence", n in f.essence), ("index tables", n in f.index)) if there]
        if len(found) > 1:
            rep.error("2067-5:5.1.5", "%s has %s, shall have one type of data" % (_where(p), " and ".join(found)))
    if f.wrapping == CLIP:
        body = [n for n, p in enumerate(f.partitions) if p["kind"] == 3 and p["status"] != GENERIC_STREAM_STATUS]
        essence, index = [n for n in body if n in f.essence], [n for n in body if n in f.index]
        if len(body) != 2 or len(essence) != 1 or len(index) != 1:
            rep.error("2067-5:5.1.5", "clip-wrapped file with %d body partitions, %d with essence and %d with an index table, shall be one of each" % (
                len(body), len(essence), len(index)))


def _check_file(rep, f, run_in, has_rip):
    """ST 2067-5 5.1.1 items 8, 12 and 14, 5.1.5, 5.2.1, 5.2.5, 5.3."""
    header = f.partitions[0]
    if run_in:
        rep.error("2067-5:5.3", "Run-In of %d bytes, the header partition shall start at the first byte" % run_in)
    if not any(p["kind"] in (2, 4) and p["hm"] and p["status"] == 4 for p in f.partitions):
        rep.error("2067-5:5.1.1", "neither the header nor the footer partition is closed and complete")
    footer = f.partitions[-1]
    if footer["kind"] != 4:
        rep.error("2067-5:5.3", "no footer partition")
    elif footer["hm"] and footer["status"] != 4:
        rep.error("2067-5:5.3", "the footer partition has Header Metadata and is not closed and complete")
    if not has_rip:
        rep.error("2067-5:5.1.5", "no Random Index Pack")
    kags = sorted({p["kag"] for p in f.partitions} - {1})
    if kags:
        rep.error("2067-5:5.2.5", "KAG size %d, shall be 1" % kags[0])
    if header["op"][12:14] != b"\x01\x01":
        rep.error("2067-5:5.2.1", "Operational Pattern %s is not OP1a" % header["op"].hex("."))
    elif header["op"][14] != 0x01:
        rep.error("2067-5:5.2.1", "Operational Pattern qualifiers %02xh, shall say internal, streamable and one track (01h)" % header["op"][14])
    fill = max((length for _, key, _, length in f.klvs[: f.stop(0)] if is_fill(key)), default=0)
    if fill < MINIMUM_FILL:
        rep.warn("2067-5:5.1.1", "the largest KLV Fill of the header partition has %d bytes, a new file shall have %d" % (fill, MINIMUM_FILL))


def _check_index_tables(rep, f):
    """ST 2067-5 5.1.1 item 9, 5.1.6, 5.1.8 and ST 2067-2 5.1.4: complete, distributed, each one after the essence that it indexes."""
    if not f.packages:
        return
    kind = f.descriptor[0] if f.descriptor is not None else None
    counted = kind == KIND_IAB_DESCRIPTOR  # mxf_iab.py counts the IAFrames
    segments = [(n, s) for n, s in f.index_segments if s["body_sid"] == f.body_sid]
    if not segments and counted:
        return
    if not segments:
        rep.error("2067-5:5.1.1", "no Index Table Segment, the index tables shall be complete")
        return
    units = edit_units(f.header, f.packages)  # ST 429-5 7.2: the index table of a timed text file has one entry
    if units is not None and not counted and kind != KIND_TIMED_TEXT and not complete_tables(segments, units):
        rep.error("2067-5:5.1.1", "the Index Table Segments do not index all the %d Edit Units" % units)
    if f.descriptor is not None and f.descriptor[0] in WAVE_DESCRIPTOR_KINDS and is_pcm(f.descriptor[1]) and any(not s["eubc"] for _, s in segments):
        rep.error("2067-5:5.1.8", "constant bit rate audio with an index table of Index Entries, shall be a calculated one")
    if f.wrapping == FRAME and all(s["eubc"] for _, s in segments):
        first = f.essence[0]  # one segment serves the whole container
        if not any(n > first for n, _ in segments):
            rep.error("2067-2:5.1.4", "the index table comes before the essence that it indexes, shall follow it")
        return
    late = []
    for at, n in enumerate(f.essence):
        until = f.essence[at + 1] if at + 1 < len(f.essence) else len(f.partitions)
        if not any(n < i < until for i, _ in segments):
            late.append(n)
    if late:
        rep.error("2067-2:5.1.4", "%d of the %d essence partitions, the first one at %d, have no index partition after them" % (
            len(late), len(f.essence), f.partitions[late[0]]["offset"]))


def _check_spacing(rep, f):
    """ST 2067-2 5.1.3, ST 2067-5 5.1.5: the essence partitions of a frame-wrapped file, but the last, have 60 +- 6 s; Table 3 sets 1 s of variation."""
    rate = next((v.rate for v in f.header.tracks if v.rate), None) if f.header is not None else None
    if f.wrapping != FRAME or rate is None or len(f.essence) < 2:
        if f.wrapping == FRAME and rate and Fraction(len(f.packages)) / rate > 66:
            rep.error("2067-2:5.1.3", "%.1f s of essence in one partition, there shall be one every 60 s" % float(len(f.packages) / rate))
        return
    starts = [f.partitions[n]["body_offset"] for n in f.essence]
    counts = [0] * len(starts)
    at = 0
    for package in f.packages:
        while at + 1 < len(starts) and package.start >= starts[at + 1]:
            at += 1
        counts[at] += 1
    seconds = [Fraction(c) / rate for c in counts]
    wrong = [(n, s) for n, s in zip(f.essence[:-1], seconds) if not 54 <= s <= 66]
    if wrong:
        rep.error("2067-2:5.1.3", "the essence partition at %d has %.2f s of essence, shall have 60 s, 6 s more or less" % (
            f.partitions[wrong[0][0]]["offset"], float(wrong[0][1])))
    elif seconds[-1] > 66:
        rep.error("2067-2:5.1.3", "the last essence partition has %.2f s of essence, there shall be one every 60 s" % float(seconds[-1]))
    elif max(seconds[:-1]) - min(seconds[:-1]) >= 1:
        rep.error("2067-5:5.1.5", "the duration of the essence partitions goes from %.2f to %.2f s, shall vary less than 1 s" % (
            float(min(seconds[:-1])), float(max(seconds[:-1]))))


def _check_header_metadata(rep, f):
    """ST 2067-5 5.1.3 and 5.3 Table 9: the Packages, the Tracks and the Essence Container Data."""
    materials = f.descriptors((KIND_MATERIAL_PACKAGE,))
    if len(materials) != 1:
        rep.error("2067-5:5.3", "%d Material Packages, shall be one" % len(materials))
    containers = f.descriptors((KIND_ESSENCE_CONTAINER_DATA,))
    # a Generic Stream has no Essence Container Data (ST 410), so the file has one
    if len(containers) != 1:
        rep.error("2067-5:5.3", "%d Essence Container Data sets, shall be one" % len(containers))
    for items in containers:
        body, index = _int_item(items, 0x3F07, ">I", 4), _int_item(items, 0x3F06, ">I", 4)
        if not body or not index or body == index:
            rep.error("2067-5:5.3", "Essence Container Data with BodySID %s and IndexSID %s, shall be present and different" % (body, index))
    for items in materials:
        essence = [v for v in f.model.tracks_of(items) if v.role == "essence"]
        if len(essence) != 1:
            rep.error("2067-5:5.3", "the Material Package has %d essence tracks, shall have one" % len(essence))
    preface = next(iter(f.descriptors((0x2F,))), {})
    primary = f.model.by_uid.get(preface.get(0x3B08))
    if primary is None or primary[1].get(0x4401) not in {items.get(0x2701) for items in containers}:
        rep.error("2067-5:5.1.1", "the Primary Package of the Preface is %s, shall be the top-level File Package" % (
            "absent" if primary is None else "another package"))
    clips = {clip.get(0x1101) for items in materials for v in f.model.tracks_of(items) for kind, clip in v.comps if kind == KIND_SOURCE_CLIP}
    if len(clips & set(f.model.packages)) > 1:
        rep.error("2067-5:5.3", "the Material Package refers to %d File Packages, shall be one" % len(clips & set(f.model.packages)))
    if f.header is not None and len(f.header.tracks) != 1:
        rep.error("2067-5:5.1.3", "the top-level File Package has %d essence tracks, shall have one" % len(f.header.tracks))
    static = [items for kind, items in f.sets if kind == KIND_STATIC_TRACK and not _is_crypto(f, items)]
    if static:
        rep.warn("2067-5:5.3", "%d Static Tracks, metadata should be on an Event Track with the duration of the file" % len(static))
    if f.descriptors((KIND_NETWORK_LOCATOR, KIND_TEXT_LOCATOR)):
        rep.warn("2067-5:5.3", "a Network Locator or a Text Locator is present, should not be")
    # "shall include a generation ID", under the rules of ST 377-1, where a Set without one belongs to the first Identification
    without = sum(1 for kind, items in f.sets if kind != KIND_IDENTIFICATION and 0x0102 not in items)
    if without:
        rep.warn("2067-5:5.3.1", "%d sets have no Generation UID: they count as written with the first Identification (ST 377-1 7.5.2)" % without)


def _is_crypto(f, track):
    """The Static Track has the Cryptographic Framework, which ST 429-6 10.2 puts there."""
    segments = _track_view(f.model.by_uid, track).comps
    return any(f.model.by_uid.get(items.get(0x6101), (None,))[0] == KIND_CRYPTO_FRAMEWORK for _, items in segments)


def _check_descriptors(rep, f):
    """ST 2067-5 5.3 Table 9: one Essence Descriptor, the Items of an MPEG one, the kind of the PCM and VBI ones; the Track Edit Rate."""
    if f.descriptor is None:
        return
    kind, items = f.descriptor
    if kind == KIND_MULTIPLE and not (f.descriptors((KIND_VBI,)) and f.descriptors((KIND_ANC,))):
        rep.error("2067-5:5.3", "the top-level File Package has a Multiple Descriptor, shall have one for VBI with ANC data only")
    for k, d in f.sets:
        coding = d.get(0x3201, b"")
        if k != KIND_MPEG_VIDEO or (len(coding) == 16 and coding[13] >= FIRST_OTHER_CODING):
            continue
        view = _Items(d, f.ul_tags)
        missing = [name for tag, name in MPEG_STATIC_ITEMS.items() if tag not in d]
        missing += [name for ul, name in MPEG_DYNAMIC_ITEMS.items() if not view.has(ul)]
        if missing:
            rep.error("2067-5:5.3", "MPEG Video Descriptor without %s, shall be present" % ", ".join(missing))
    if kind == KIND_GENERIC_SOUND and is_pcm(items):
        rep.error("2067-5:5.3", "PCM audio with a Generic Sound Essence Descriptor, shall have a Wave Audio Essence Descriptor")
    mapping = bytes(items.get(0x3004, b""))[8:14]
    for name, code, wanted in (("VBI", b"\x02\x0d", KIND_VBI), ("ANC", b"\x02\x0e", KIND_ANC)):
        if mapping == ESSENCE_ITEM_DESIGNATOR + code and kind != wanted:
            rep.error("2067-5:5.3", "%s essence without a%s Data Descriptor" % (name, "n ANC" if name == "ANC" else " VBI"))
    if kind in (KIND_VBI, KIND_ANC):
        rep.not_read("ST 2067-2", "the VBI lines and ANC packets (ST 436-1)")
    sample = _rational(items.get(0x3001))
    for view in f.header.tracks:
        if f.wrapping == FRAME and None not in (view.rate, sample) and view.rate != sample:
            rep.error("2067-5:5.3", "Track Edit Rate %s, the content packages have the rate %s, shall be equal" % (view.rate, sample))
        if f.wrapping == CLIP and kind in WAVE_DESCRIPTOR_KINDS and audio_rate(items) not in (None, view.rate):
            rep.error("2067-5:5.3", "Track Edit Rate %s of clip-wrapped audio, shall be the audio sampling rate %s" % (view.rate, audio_rate(items)))


def _rational(raw):
    if raw is None or len(raw) != 8:
        return None
    num, den = int.from_bytes(raw[:4], "big", signed=True), int.from_bytes(raw[4:], "big", signed=True)
    return Fraction(num, den) if num > 0 and den > 0 else None


def _check_package(rep, f):
    """ST 2067-2 5.1.5, 5.1.7, 5.1.8: the Package UID, the Origins and the components of the top-level File Package."""
    for items in f.descriptors((KIND_ESSENCE_CONTAINER_DATA,)):
        uid = bytes(items.get(0x2701, b""))
        if len(uid) == 32 and not any(uid[:8]):
            rep.not_read("ST 2067-2", "the Package UID, a counter of the test mode of the writer")
        elif len(uid) == 32 and uid[:16] != TRACK_FILE_UMID:
            rep.error("2067-2:5.1.5", "Package UID starts with %s, shall start with %s" % (uid[:16].hex(), TRACK_FILE_UMID.hex()))
        package = f.model.packages.get(items.get(0x2701))
        for view in f.model.tracks_of(package[1]) if package is not None else ():
            if view.origin:
                rep.error("2067-2:5.1.7", "a Track of the top-level File Package has Origin %d, shall be 0" % view.origin)
            if any(k == KIND_FILLER for k, _ in view.comps):
                rep.error("2067-2:5.1.8", "a Track of the top-level File Package has a Filler, shall not")


def _check_picture(rep, f):
    """ST 2067-2 Annexes F and G: the Alternative Center Cuts and the Active Area Rectangle."""
    if f.descriptor is None:
        return
    _, items = f.descriptor
    view = _Items(items, f.ul_tags)
    cuts = view.get(UL_CENTER_CUTS)
    if cuts is not None and batch_refs(cuts) is None:
        rep.error("2067-2:F", "Alternative Center Cuts is not a Batch of ULs")
    raw = {name: view.get(ul) for name, ul in ACTIVE_AREA.items()}
    if any(v is not None and len(v) != 4 for v in raw.values()):
        rep.error("2067-2:G", "an Item of the Active Area Rectangle does not have 4 bytes")
        return
    area = {name: int.from_bytes(v, "big") if v is not None else None for name, v in raw.items()}
    for size, offset, tag, stored in (("Width", "X Offset", 0x3209, 0x3203), ("Height", "Y Offset", 0x3208, 0x3202)):
        display = _int_item(items, tag, ">I", 4) or _int_item(items, stored, ">I", 4)
        if display is None or area[size] is area[offset] is None:
            continue
        start, length = area[offset] or 0, area[size] if area[size] is not None else display
        if start + length > display:
            rep.error("2067-2:G", "Active %s %d with Active %s %d goes past the Display %s %d" % (size, length, offset, start, size, display))


def _check_integrity(rep, f, triplets):
    """ST 2067-2 5.2.4: the ST 429-6 packets of an Image Track File only carry the integrity check."""
    contexts = f.descriptors((KIND_CRYPTO_CONTEXT,))
    if not contexts:
        return
    for items in contexts:
        view = _Items(items, f.ul_tags)
        for name, ul, want in (("Cipher Algorithm", "cipher", bytes(16)), ("MIC Algorithm", "mic", MIC_HMAC_SHA1), ("Cryptographic Key ID", "key_id", INTEGRITY_KEY_ID)):
            value = view.get(CONTEXT_ITEM_ULS[ul])
            if value is not None and value != want:
                rep.error("2067-2:5.2.4", "%s %s, shall be %s" % (name, value.hex(), want.hex()))
    without = sum(1 for _, t in triplets if t["mic"] is None)
    if without:
        rep.error("2067-2:5.2.4", "%d Triplets have no MIC, shall be present" % without)
    if any(t["plaintext_offset"] != t["source_length"] for _, t in triplets):
        rep.error("2067-2:5.2.4", "the Plaintext Offset of a Triplet is not its Source Length")


def _check_timed_text(rep, f):
    """ST 2067-2 5.4.1, 5.4.2 and Annex H: the Items of the Timed Text Descriptor."""
    for items in f.descriptors((KIND_TIMED_TEXT,)):
        rep.not_read("ST 2067-2", "the timed text document, its resources and the ST 429-5 rules")
        if 0x3E01 in items:
            rep.error("2067-2:5.4.1", "Timed Text Descriptor with a Data Essence Coding, shall not be present")
        tags = _Items(items, f.ul_tags).get(UL_LANGUAGE_TAG_LIST)
        if tags is not None and not all(is_language_tag(t) for t in (_utf16(tags) or "").split(",")):
            rep.error("2067-2:H", "RFC 5646 Language Tag List %r is not a list of language tags with commas" % _utf16(tags))


def _check_audio(rep, f, adm):
    """ST 2067-2 5.3: the sampling, the Wave descriptor and the labels of an Audio Track File."""
    if f.descriptor is None or f.descriptor[0] not in WAVE_DESCRIPTOR_KINDS:
        return
    kind, items = f.descriptor
    rate, bits, channels = audio_rate(items), _int_item(items, 0x3D01, ">I", 4), _int_item(items, 0x3D07, ">I", 4)
    if rate not in (48000, 96000):
        rep.error("2067-2:5.3.2.2", "audio sampling rate %s, shall be 48000 or 96000 Hz" % rate)
    if bits != 24:
        rep.error("2067-2:5.3.2.3", "%s bits per sample, shall be 24" % bits)
    if not is_pcm(items):
        rep.error("2067-2:5.3.2.1", "Sound Essence Coding %s is not of uncompressed audio" % bytes(items[0x3D06]).hex())
    if kind == KIND_AES3 or any(e.key[14] != 0x02 for package in f.packages for e in package.elements if e.key[12] == 0x16):
        rep.error("2067-2:5.3.3", "the audio essence is not a Wave Clip-Wrapped Element")
    align = _int_item(items, 0x3D0A, ">H", 2)
    if None not in (align, channels) and align != 3 * channels:
        rep.error("2067-2:5.3.3", "Block Align %d for %d channels of 24 bits, the samples shall be packed (%d)" % (align, channels, 3 * channels))
    sample = _rational(items.get(0x3001))
    if sample != rate:
        rep.error("2067-2:5.3.4.1", "Sample Rate %s, shall be the audio sampling rate %s" % (sample, rate))
    view = _Items(items, f.ul_tags)
    for name, ul, size in (("Reference Audio Alignment Level", UL_REFERENCE_AUDIO_LEVEL, 1), ("Reference Image Edit Rate", UL_REFERENCE_IMAGE_EDIT_RATE, 8)):
        if not view.has(ul):
            rep.warn("2067-2:5.3.5", "no %s, should be present" % name)
        elif len(view.get(ul)) != size:
            rep.error("2067-2:E", "%s has %d bytes, shall have %d" % (name, len(view.get(ul)), size))
    if adm:
        return  # ST 2067-204 5.1 and 5.4 replace the Channel Assignment and the labels
    assignment = items.get(0x3D32)
    if assignment is None or _ul_key(assignment) != _ul_key(CHANNEL_ASSIGNMENT):
        rep.error("2067-2:5.3.4.2", "Channel Assignment %s, shall be %s" % (bytes(assignment).hex() if assignment is not None else "absent", CHANNEL_ASSIGNMENT.hex()))
    _check_labels(rep, f, channels or 0)


def _check_labels(rep, f, channels):
    """ST 2067-2 5.3.6: one label for each channel, one Soundfield Group, and the Items of Table 7."""
    labels = {kind: [_Items(items, f.ul_tags) for items in f.descriptors((kind,))] for kind in LABEL_CLASSES}
    owned = {}
    for view in labels[KIND_AUDIO_CHANNEL]:
        raw = view.get(UL_CHANNEL_ID)
        number = int.from_bytes(raw, "big") if raw is not None else 1  # Table 7: 1 when it is left out
        owned[number] = owned.get(number, 0) + 1
    right = sum(1 for n, labels_of_it in owned.items() if 1 <= n <= channels and labels_of_it == 1)
    if right != channels:  # a broken file can give any number of channels: only the first ones are looked at
        first = next(n for n in range(1, len(owned) + 2) if owned.get(n, 0) != 1)
        rep.error("2067-2:5.3.6.2", "channel %d has %d AudioChannelLabelSubDescriptors, shall have one%s" % (
            first, owned.get(first, 0), "; %d channels like it" % (channels - right - 1) if channels - right > 1 else ""))
    beyond = sorted(n for n in owned if not 1 <= n <= channels)
    if beyond:
        rep.error("2067-2:5.3.6.2", "an AudioChannelLabelSubDescriptor is for channel %d, the file has %d" % (beyond[0], channels))
    groups = labels[KIND_SOUNDFIELD_GROUP]
    if len(groups) != 1:
        rep.error("2067-2:5.3.6.3", "%d SoundfieldGroupLabelSubDescriptors, shall be one" % len(groups))
    links = {g.get(UL_LINK_ID) for g in groups}
    if any(view.get(UL_SOUNDFIELD_GROUP_LINK) not in links for view in labels[KIND_AUDIO_CHANNEL]):
        rep.error("2067-2:5.3.6.3", "an AudioChannelLabelSubDescriptor does not refer to the SoundfieldGroupLabelSubDescriptor")
    if len(labels[KIND_GROUP_OF_SOUNDFIELD_GROUPS]) > 1:
        rep.error("2067-2:5.3.6.4", "%d GroupOfSoundfieldGroupsLabelSubDescriptors, shall be one at most" % len(labels[KIND_GROUP_OF_SOUNDFIELD_GROUPS]))
    for kind, views in labels.items():
        for view in views:
            _check_label_items(rep, kind, view)


def _check_label_items(rep, kind, view):
    symbol = _utf16(view.get(UL_TAG_SYMBOL) or b"")
    where = "%s %s" % (MCA_KINDS[kind], symbol or "?")
    required = [("MCA Tag Name", UL_TAG_NAME)]
    if kind != KIND_AUDIO_CHANNEL:
        required += [("MCA Audio Content Kind", UL_AUDIO_CONTENT_KIND), ("MCA Audio Element Kind", UL_AUDIO_ELEMENT_KIND),
                     ("MCA Title", UL_TITLE), ("MCA Title Version", UL_TITLE_VERSION)]
    missing = [name for name, ul in required if not view.has(ul)]
    if missing:
        rep.error("2067-2:5.3.6.5", "%s: %s shall be present" % (where, ", ".join(missing)))
    label = bytes(view.get(UL_DICTIONARY_ID) or b"")
    number, prefix = LABEL_CLASSES[kind]
    if len(label) != 16 or _ul_key(label)[:9] != _ul_key(CHANNEL_ASSIGNMENT)[:7] + b"\x03\x02" or label[10] != number:
        return
    if label[11] == 0x20:
        known = AUDIO_LABELS.get((number, label[12]))
        if (number, label[12]) == (1, 0x08) and 1 <= label[13] <= 127:
            known = ("NSC%03d" % label[13], "Numbered Source Channel %03d" % label[13])
        if known is None:
            rep.error("2067-2:5.3.6.6", "%s: MCA Label Dictionary ID %s is not a label of ST 2067-8" % (where, label.hex()))
            return
        name = _utf16(view.get(UL_TAG_NAME) or b"")
        if symbol != prefix + known[0] or (view.has(UL_TAG_NAME) and name != known[1]):
            rep.error("2067-2:5.3.6.6", "%s: MCA Tag Symbol %r and MCA Tag Name %r, the label has %r and %r" % (where, symbol, name, prefix + known[0], known[1]))
