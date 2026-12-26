#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Immersive Audio Bitstream (IAB) checks of mxf_smpte_check.py: ST 2067-201 (IMF, MXF part), ST 429-18 (D-Cinema)
and RDD 60 (frame-wrapped IAB in the Generic Container).

Structure and labels, and the rules of each mapping on the Immersive Audio Bitstream. The rules of the bitstream itself, ST
2098-2, are in mxf_iab_bitstream.py, mxf_iab_rules.py and mxf_iab_dlc.py.
RDD 60 applies when a partition or the IAB Essence Descriptor (set kind 7Bh) carries the Frame-Wrapped IAB Essence
Container label. ST 2067-201 applies otherwise when the Header Metadata holds an IAB Essence Descriptor or the file
lists the IMF IAB Essence Container label. ST 429-18 applies when it holds an Immersive Audio Data Essence Descriptor (key
060e2b34.0253.0105.0e090603) or lists the Immersive Audio Data Essence Container label.
"""

from fractions import Fraction

from mxf_iab_bitstream import *  # noqa: F401,F403
from mxf_iab_rules import check_bitstream
from mxf_klv import *  # noqa: F401,F403
from mxf_mca import (  # noqa: F401
    KIND_AUDIO_CHANNEL, KIND_GROUP_OF_SOUNDFIELD_GROUPS, KIND_SOUNDFIELD_GROUP, UL_CHANNEL_ID, UL_DICTIONARY_ID,
    UL_CONTENT, UL_SUB_DESCRIPTORS, UL_TAG_SYMBOL, UL_USE_CLASS, _Items, _ul, _ul_key, _utf16,
)
from mxf_st377_41 import content_faults
from mxf_st429_6 import is_encrypted_triplet
from mxf_structure import Model, _track_view, batch_refs, is_encrypted_label

KIND_IAB_DESCRIPTOR, KIND_IAB_SOUNDFIELD = 0x7B, 0x7C
KIND_PREFACE = 0x2F
KIND_IAB_CHANNEL = 0x8115  # ST 2067-201 Table E.2
UL_BED_META_ID = _ul("060e2b34.0101010e.0402030c.01000000")  # Table E.1
UL_IAB_CHANNEL_ID = _ul("060e2b34.0101010e.0402030c.02000000")
UL_IAB_DESCRIPTION = _ul("060e2b34.0101010e.0402030c.03000000")
UL_IAB_DESCRIPTION_TEXT = _ul("060e2b34.0101010e.0402030c.04000000")
UL_TITLE = _ul("060e2b34.0101010e.01051000.00000000")
UL_TITLE_VERSION = _ul("060e2b34.0101010e.01051100.00000000")
UL_REFERENCE_IMAGE_EDIT_RATE = _ul("060e2b34.0101010e.04020101.06000000")  # ST 2067-2 Annex E
UL_REFERENCE_AUDIO_LEVEL = _ul("060e2b34.0101010e.04020101.07000000")
UL_TAG_NAME = _ul("060e2b34.0101010e.01030701.03000000")
UL_CONFORMS_TO = _ul("060e2b34.0101010e.01020210.02040000")
IMF_IAB_FILE_LABEL = _ul("060e2b34.0401010d.01010201.02000000")  # ST 2067-201 Table 1
IMF_IAB_CONTAINER = _ul("060e2b34.0401010d.0d010301.021d0101")  # Table 5
IMF_IAB_CODING = _ul("060e2b34.04010105.0e090604.00000000")  # Table 6
IAB_SOUNDFIELD = _ul("060e2b34.0401010d.03020221.00000000")  # Table 9
RDD60_CONTAINER = _ul("060e2b34.0401010d.0d010301.021d0102")  # RDD 60 Table 2, frame wrapped
RDD60_CODING = _ul("060e2b34.04010105.0e090604.00000000")  # RDD 60 Table 4
DCI_CONTAINER = _ul("060e2b34.04010105.0e090605.00000000")  # ST 429-18 Table 2
DCI_CODING = _ul("060e2b34.04010105.0e090604.00000000")  # Table 4
DCI_ELEMENT_KEY = _ul("060e2b34.01020105.0e090601.00000001")  # 6.1
DCI_DESCRIPTOR_KEY = _ul("060e2b34.02530105.0e090603.00000000")  # Table 3
DCI_SUBDESCRIPTOR_KEY = _ul("060e2b34.02530105.0e090606.00000000")  # Table 5


NO_INDEX = "no readable index table, shall be complete"  # ST 2067-5 5.1.1 item 9


def _same(a, b):
    """ULs equal, ignoring byte 8 (registry version)."""
    return a is not None and len(a) == 16 and _ul_key(a) == _ul_key(b)


def _raw_sets(header_hm, data):
    """(key, items) of every Local Set of the Header Metadata, whatever its kind."""
    out = []
    for _, key, vpos, length in header_hm:
        if key[:5] != LOCAL_SET_PREFIX or key[5] not in (0x13, 0x53) or is_fill(key):
            continue
        try:
            out.append((bytes(key), dict(parse_set_items(key, data[vpos : vpos + length]))))
        except ValueError:
            continue
    return out


def _check_imf(rep, sets, ul_tags, klvs, partitions, data, index_segments):
    descriptors = [items for kind, items in sets if kind == KIND_IAB_DESCRIPTOR]
    labels = [items for kind, items in sets if kind == KIND_IAB_SOUNDFIELD]
    rep.info("2067-201:5", "IAB Track File: ST 2067-201 applies")
    if len(descriptors) != 1:
        rep.error("2067-201:5.9", "%d IAB Essence Descriptors, shall be 1" % len(descriptors))
    for raw in descriptors:
        container = raw.get(0x3004)
        if not _same(container, IMF_IAB_CONTAINER):
            rep.error("2067-201:5.9", "IAB Essence Descriptor Essence Container label %s, Table 5 sets %s" % (
                bytes(container).hex() if container is not None else "absent", IMF_IAB_CONTAINER.hex()))
        if 0x3005 in raw:
            rep.error("2067-201:5.9", "IAB Essence Descriptor carries a Codec item, shall not")
        if not _same(raw.get(0x3D06), IMF_IAB_CODING):
            rep.error("2067-201:5.9", "IAB Essence Descriptor Sound Essence Coding %s, Table 6 sets %s" % (
                bytes(raw[0x3D06]).hex() if 0x3D06 in raw else "absent", IMF_IAB_CODING.hex()))
        bits = raw.get(0x3D01)
        if bits is None or int.from_bytes(bits, "big") != 24:
            rep.error("2067-201:5.6.2", "IAB Essence Descriptor Quantization Bits %s, shall be 24" % (
                int.from_bytes(bits, "big") if bits is not None else "absent"))
        if 0x3D03 not in raw:
            rep.error("2067-201:5.9", "IAB Essence Descriptor without the Audio Sampling Rate, shall be present")
        missing = [name for name, ul in (("Reference Image Edit Rate", UL_REFERENCE_IMAGE_EDIT_RATE), ("Reference Audio Alignment Level", UL_REFERENCE_AUDIO_LEVEL))
                   if not _Items(raw, ul_tags).has(ul)]
        if missing:
            rep.warn("2067-201:5.9", "IAB Essence Descriptor without %s, should be present" % " and ".join(missing))
        if 0x3D05 in raw and int.from_bytes(raw[0x3D05], "big") != 15:
            rep.error("2067-201:5.9", "IAB Essence Descriptor Electro-Spatial Formulation %d, shall be 15" % int.from_bytes(raw[0x3D05], "big"))
    if len(labels) != 1:
        rep.error("2067-201:5.10.2", "%d IAB Soundfield Label SubDescriptors, shall be 1" % len(labels))
    for kind, name in ((KIND_AUDIO_CHANNEL, "AudioChannelLabelSubDescriptor"),
                       (KIND_SOUNDFIELD_GROUP, "SoundfieldGroupLabelSubDescriptor"),
                       (KIND_GROUP_OF_SOUNDFIELD_GROUPS, "GroupOfSoundfieldGroupsLabelSubDescriptor")):
        if any(k == kind for k, _ in sets):
            rep.error("2067-201:5.10.2", "IAB Track File holds a %s, shall not" % name)
    for raw in labels:
        items = _Items(raw, ul_tags)
        if not _same(items.get(UL_DICTIONARY_ID), IAB_SOUNDFIELD):
            rep.error("2067-201:5.10.4", "IAB Soundfield Label MCA Label Dictionary ID is not the Table 9 label")
        for what, ul in (("Tag Symbol", UL_TAG_SYMBOL), ("Tag Name", UL_TAG_NAME)):
            value = items.get(ul)
            if value is None:
                rep.error("2067-201:5.10.3" if what == "Tag Name" else "2067-201:5.10.4", "IAB Soundfield Label MCA %s missing" % what)
            elif _utf16(value) != "IAB":
                rep.error("2067-201:5.10.4", "IAB Soundfield Label MCA %s %r, Table 8 sets 'IAB'" % (what, _utf16(value)))
        missing = [name for name, ul in (("MCA Title", UL_TITLE), ("MCA Title Version", UL_TITLE_VERSION), ("MCA Content", UL_CONTENT),
                                          ("MCA Use Class", UL_USE_CLASS)) if not items.has(ul)]
        if missing:
            rep.warn("2067-201:5.10.3", "IAB Soundfield Label without %s, should be present" % ", ".join(missing))
        for fault in content_faults(items):
            rep.error("2067-201:5.10.3", "IAB Soundfield Label: %s" % fault)
        if items.has(UL_CHANNEL_ID):
            rep.error("2067-201:C.2", "IAB Soundfield Label carries an MCA Channel ID, shall not")
    prefaces = [items for kind, items in sets if kind == KIND_PREFACE]
    conforms = _Items(prefaces[0], ul_tags).get(UL_CONFORMS_TO) if prefaces else None
    batch = (batch_refs(conforms) if conforms is not None else None) or []  # None: absent or malformed
    if not any(_same(b, IMF_IAB_FILE_LABEL) for b in batch):
        rep.error("2067-201:5.2", "Preface ConformsToSpecifications does not list the IMF IAB Track File Level 0 label")
    elements = [k for _, k, _, _ in klvs if k[:4] == bytes.fromhex("060e2b34") and k[4] == 1 and k[8:12] == bytes.fromhex("0d010301")
                and k[12] != 0x7E and not is_fill(k)]
    if not elements and not any(is_encrypted_triplet(k) for _, k, _, _ in klvs):
        rep.error("2067-201:5.5", "no Generic Container element: the IAB Sound Element is missing")
    if len(elements) > 1:
        rep.error("2067-201:5.5", "%d Generic Container elements, shall be a single IAB Sound Element" % len(elements))
    for key in {bytes(k) for k in elements}:
        if not _is_gc_sound_element(key, IMF_ELEMENT_TYPE):
            rep.error("2067-201:5.5", "Essence Element Key %s is not the IMF IAB element key of Table 2 (0d010301.16cc0Dnn)" % key.hex())
    entries = [e for e in klvs if _is_gc_sound_element(bytes(e[1]), IMF_ELEMENT_TYPE)]
    if entries:
        index_segments = _segments_of(index_segments, _body_sid(partitions, entries[0][0]))
    element_frames = _read_frames(rep, entries, data)
    _check_frames(rep, "2067-201", element_frames, descriptors)
    _imf_rate_rules(rep, sets, descriptors, index_segments)
    if element_frames:
        _imf_frame_rules(rep, [f for _, fs in element_frames for f in fs], descriptors, ul_tags)
        _imf_channel_rules(rep, [_Items(items, ul_tags) for kind, items in sets if kind == KIND_IAB_CHANNEL], element_frames)
        if len(entries) == 1:
            _imf_index_rule(rep, entries[0][2] - entries[0][0], element_frames[0][1], index_segments)
        elif not index_segments:
            rep.error("2067-5:5.1.1", NO_INDEX)


def _body_sid(partitions, position):
    """BodySID of the partition that holds the KLV at a file position, None when no partition starts before it."""
    base = partitions[0].get("base", 0) if partitions else 0
    before = [p for p in partitions if "offset" in p and p["offset"] + base <= position]
    return before[-1]["body_sid"] if before else None


def _segments_of(index_segments, body_sid):
    """The Index Table Segments of one Essence Container; a segment without a BodySID is kept."""
    return [(n, s) for n, s in index_segments if body_sid is None or s.get("body_sid") in (None, body_sid)]


def _rate(raw):
    """A Rational item as a Fraction, None when it is absent or no rate."""
    if raw is None or len(raw) != 8:
        return None
    num, den = int.from_bytes(raw[:4], "big", signed=True), int.from_bytes(raw[4:], "big", signed=True)
    return Fraction(num, den) if num > 0 and den > 0 else None


def _imf_rate_rules(rep, sets, descriptors, index_segments):
    """ST 2067-201 5.4 and 5.9: the Edit Rate of the essence Tracks equals the descriptor Sample Rate. 5.7.1: the Index
    Edit Rate equals it too."""
    by_uid = Model(sets).by_uid
    views = [_track_view(by_uid, items) for kind, items in sets if kind == KIND_TIMELINE_TRACK]
    tracks = {v.rate for v in views if v.role == "essence" and v.rate is not None}
    samples = {_rate(raw.get(0x3001)) for raw in descriptors} - {None}
    indexes = {_rate(segment.get("edit_rate")) for _, segment in index_segments} - {None}
    for track in sorted(tracks):
        for sample in sorted(samples - {track}):
            rep.error("2067-201:5.9", "Track Edit Rate %s, the descriptor Sample Rate is %s, shall be equal" % (track, sample))
        for index in sorted(indexes - {track}):
            rep.error("2067-201:5.7.1", "Index Edit Rate %s, the Track Edit Rate is %s, shall be equal" % (index, track))


def _imf_index_rule(rep, kl_size, frames, index_segments):
    """ST 2067-201 5.7.2: each Stream Offset marks the start of an IAFrame's Edit Unit and counts the KL of the element.
    ST 2067-5 5.1.1 item 9, which ST 2067-2 5.1 applies to Track Files: the index tables are complete."""
    indexed = set()
    for _, segment in index_segments:
        size = segment["entry_len"]
        if (segment["start"] or 0) < 0:
            rep.error("2067-201:5.7.2", "Index Start Position is %d, shall not be negative" % segment["start"])
            return
        if segment.get("eubc") and not segment["entries"]:
            # ST 377-1 11.1.9: the offsets are multiples of the Edit Unit Byte Count from 0, so they leave the KL out
            rep.error("2067-201:5.7.2", "Index Table Segment with an Edit Unit Byte Count of %d and no Index Entries: its "
                      "Stream Offsets do not count the %d bytes of the KL" % (segment["eubc"], kl_size))
            return
        for i in range(len(segment["entries"]) // size if size >= 11 else 0):
            position = (segment["start"] or 0) + i
            offset = int.from_bytes(segment["entries"][i * size + 3 : i * size + 11], "big")
            if position >= len(frames):
                rep.error("2067-201:5.7.2", "index entry of Edit Unit %d, the element holds %d IAFrames" % (position, len(frames)))
                return
            want = kl_size + frames[position]["offset"]
            if offset != want:
                rep.error("2067-201:5.7.2", "Stream Offset of Edit Unit %d is %d, shall be %d, with the %d bytes of the KL" % (
                    position, offset, want, kl_size))
                return
            indexed.add(position)
    if not index_segments:
        rep.error("2067-5:5.1.1", NO_INDEX)
    elif len(indexed) != len(frames):
        rep.error("2067-5:5.1.1", "the index entries mark %d of the %d IAFrames" % (len(indexed), len(frames)))


def _read_frames(rep, entries, data):
    """Frames of the given (offset, key, value position, length) KLVs: [(klv number, frames)]. Stops at the first malformed one."""
    out = []
    for number, (_, _, vpos, length) in enumerate(entries):
        try:
            out.append((number, parse_bitstream(data[vpos : vpos + length])))
        except ValueError as e:
            rep.error("2098-2:8.1", "element %d of the Essence Container: %s" % (number + 1, e))
            break
    return out


# Clauses of the frame rules, by document: constant header fields, constant Version, 24-bit only, descriptor rates.
# None: the document has no such rule. RDD 60 4.6 names FrameRate, BitDepth and SampleRate only.
FRAME_CLAUSES = {"2067-201": {"constant": "5.6.1", "version": "5.6.1", "depth": "5.6.2", "rates": "5.9"},
                 "429-18": {"constant": "7.2.1", "version": "12.2", "depth": "7.2.3", "rates": "13.2"},
                 "rdd60": {"constant": "4.6", "version": None, "depth": None, "rates": None}}


def _check_frames(rep, prefix, element_frames, descriptors):
    """Rules shared by ST 2067-201 5.6, ST 429-18 7.2 and 13 and RDD 60 4.6: constant header, codes, sizes, descriptor
    rates."""
    frames = [f for _, fs in element_frames for f in fs]
    if not frames:
        return
    first = frames[0]
    clauses = FRAME_CLAUSES[prefix]
    rep.info(prefix + ":bitstream", "%d IAFrames read" % len(frames))
    for key, text, clause in (("bit_depth", "BitDepth", clauses["constant"]), ("frame_rate", "FrameRate", clauses["constant"]),
                              ("sample_rate", "SampleRate", clauses["constant"]), ("version", "Version", clauses["version"])):
        other = next((f for f in frames if f[key] != first[key]), None)
        if other is not None and clause is not None:
            rep.error(prefix + ":" + clause, "%s changes in the Essence Container: %d, then %d" % (text, first[key], other[key]))
    if clauses["depth"] is not None and first["bit_depth"] != 1:
        rep.error(prefix + ":" + clauses["depth"], "BitDepth code %d, the bit depth shall be 24 bits (code 1)" % first["bit_depth"])
    check_bitstream(rep, frames)
    if clauses["rates"] is None:
        return
    for raw in descriptors:
        rate = raw.get(0x3001)
        if rate is not None and len(rate) == 8 and first["frame_rate"] in FRAME_RATES:
            num, den = int.from_bytes(rate[:4], "big", signed=True), int.from_bytes(rate[4:], "big", signed=True)
            want = FRAME_RATES[first["frame_rate"]]
            if den == 0 or num * want[1] != want[0] * den:
                rep.error(prefix + ":" + clauses["rates"],
                          "descriptor Sample Rate %d/%d, the IAFrame FrameRate gives %d/%d" % (num, den, want[0], want[1]))
        audio = raw.get(0x3D03)
        if audio is not None and len(audio) == 8 and first["sample_rate"] in SAMPLE_RATES:
            num, den = int.from_bytes(audio[:4], "big", signed=True), int.from_bytes(audio[4:], "big", signed=True)
            if den != 1 or num != SAMPLE_RATES[first["sample_rate"]]:
                rep.error(prefix + ":" + clauses["rates"],
                          "descriptor Audio Sampling Rate %d/%d, the IAFrame SampleRate gives %d" % (num, den, SAMPLE_RATES[first["sample_rate"]]))


UL_MAX_OBJECT_COUNT = _ul("060e2b34.0101010e.0402030c.05000000")  # ST 2067-201 Table 3


def _first_changed(flat, element_id, fields):
    """MetaID of the first element of a kind whose fields differ from those of the first element with its MetaID, or None."""
    first = {}
    for elements in flat:
        for e in elements:
            if e["id"] == element_id:
                values = [e[field] for field in fields]
                if first.setdefault(e["meta_id"], values) != values:
                    return e["meta_id"]
    return None


def _imf_frame_rules(rep, frames, descriptors=(), ul_tags=None):
    """ST 2067-201 5.6.2, 5.6.3 and 5.8.2: AudioDataPCM only, BedRemap absent, same Beds in all frames, no
    child elements, conditional elements Always Use, same Object attributes per MetaID, Max Object Count."""
    flat = [list(walk(f["elements"])) for f in frames]
    kinds = {e["id"] for elements in flat for e in elements}
    if ID_DLC in kinds:
        rep.error("2067-201:5.6.2", "AudioDataDLC element present, shall not be")
    if ID_BED_REMAP in kinds:
        rep.error("2067-201:5.6.3.3", "BedRemap element present, shall not be")
    beds = {tuple(sorted(e["meta_id"] for e in elements if e["id"] == ID_BED)) for elements in flat}
    if len(beds) > 1:
        rep.error("2067-201:5.6.3.2", "the BedDefinition elements (MetaIDs) differ between IAFrames")
    changed = _first_changed(flat, ID_BED, ("conditional", "use_case", "channel_ids", "description"))
    if changed is not None:
        rep.error("2067-201:5.6.3.2", "BedDefinition MetaID %d changes ConditionalBed, BedUseCase, ChannelID or AudioDescription" % changed)
    parent = next((e for elements in flat for e in elements if e["id"] in (ID_BED, ID_OBJECT) and e["children"]), None)
    if parent is not None:
        rep.error("2067-201:5.6.3.2", "%s MetaID %d has a child element, shall not" % (
            "BedDefinition" if parent["id"] == ID_BED else "ObjectDefinition", parent["meta_id"]))
    flat = [list(walk(f["elements"])) for f in frames if f["frame_rate"] in SUB_BLOCKS]  # reserved rate: Objects unread
    for elements in flat:
        bad = next((e for e in elements if e["id"] in (ID_BED, ID_OBJECT) and e["conditional"] and e["use_case"] != ALWAYS_USE), None)
        if bad is not None:
            rep.error("2067-201:5.6.3.4", "conditional %s with UseCase %#x, shall be 0xFF (Always Use)" % (
                "BedDefinition" if bad["id"] == ID_BED else "ObjectDefinition", bad["use_case"]))
            break
    changed = _first_changed(flat, ID_OBJECT, ("conditional", "use_case", "description"))
    if changed is not None:
        rep.error("2067-201:5.6.3.5", "ObjectDefinition MetaID %d changes ConditionalObject, UseCase or AudioDescription" % changed)
    most = max((sum(1 for e in elements if e["id"] == ID_OBJECT) for elements in flat), default=0)
    for raw in descriptors:
        value = _Items(raw, ul_tags or {}).get(UL_MAX_OBJECT_COUNT)
        if value is not None and len(value) == 2 and int.from_bytes(value, "big") != most:
            rep.error("2067-201:5.8.2", "IAB Max Object Count %d, the largest IAFrame holds %d ObjectDefinition elements" % (int.from_bytes(value, "big"), most))


UL_IA_VERSION = _ul("060e2b34.01010105.0e090506.00000000")  # ST 429-18 Table 5
UL_MAX_CHANNEL_COUNT = _ul("060e2b34.01010105.0e090507.00000000")
UL_IA_ID = _ul("060e2b34.01010105.0e090509.00000000")
UL_FIRST_FRAME = _ul("060e2b34.01010105.0e09050a.00000000")
UL_IAB_SAMPLE_RATE = _ul("060e2b34.0101010e.04020301.0f000000")
DCI_ITEMS = {UL_IA_VERSION: ("Immersive Audio Version", 1), UL_MAX_CHANNEL_COUNT: ("Max Channel Count", 2),
             _ul("060e2b34.01010105.0e090508.00000000"): ("Max Object Count", 2), UL_IA_ID: ("Immersive Audio ID", 16),
             UL_FIRST_FRAME: ("First Frame", 4), UL_IAB_SAMPLE_RATE: ("IAB Sample Rate", 8)}  # lengths of Table 5
DCI_CODING_ITEM = _ul("060e2b34.01010105.04030302.00000000")  # 10: the item UL of Local Tag 3E01h, with version 05h
DCI_MAX_FRAME = {0: 781250, 1: 750000, 2: 625000, 3: 390625, 4: 375000, 5: 312500, 6: 195313, 7: 187500, 8: 156250}  # Table 1, by FrameRate code


def _imf_channel_rules(rep, channels, element_frames):
    """ST 2067-201 5.10.2 and Annex E: the IAB Channel SubDescriptors repeat what the BedDefinitions of the bitstream say."""
    beds = {}  # (MetaID, ChannelID) -> (AudioDescription, text); 5.6.3.2 keeps them the same in all the IAFrames
    for _, frames in element_frames:
        for e in walk(frames[0]["elements"]) if frames else ():
            if e["id"] == ID_BED:
                beds.update({(e["meta_id"], channel): e["description"] for channel in e["channel_ids"]})
    described = set()
    for view in channels:
        raw = [view.get(ul) for ul in (UL_BED_META_ID, UL_IAB_CHANNEL_ID, UL_IAB_DESCRIPTION)]
        if [len(v) if v is not None else None for v in raw] != [4, 4, 1]:
            rep.error("2067-201:E.2", "IAB Channel SubDescriptor without a valid Bed MetaID, Channel ID or Audio Description")
            continue
        meta_id, channel, description = (int.from_bytes(v, "big") for v in raw)
        where = "IAB Channel SubDescriptor of Bed MetaID %d, Channel ID %d" % (meta_id, channel)
        if (meta_id, channel) not in beds:
            rep.error("2067-201:E.2", "%s: no BedDefinition has this channel" % where)
            continue
        described.add((meta_id, channel))
        want, text = beds[meta_id, channel]
        if description != want:
            rep.error("2067-201:E.2.4", "%s: Audio Description %#x, the bitstream has %#x" % (where, description, want))
        stored = view.get(UL_IAB_DESCRIPTION_TEXT)
        if (stored is not None) != bool(want & 0x80) or (stored is not None and _utf16(stored) != bytes(text).rstrip(b"\0").decode("utf-8", "replace")):
            rep.error("2067-201:E.2.5", "%s: the Audio Description Text is not the one of the bitstream" % where)
    if len(described) < len(beds):
        rep.warn("2067-201:5.10.2", "%d of the %d channels of the Beds have an IAB Channel SubDescriptor, all should" % (len(described), len(beds)))


def _check_dci_frames(rep, frames):
    """7.2.4 to 7.2.7: the size of the frames and what a D-Cinema bitstream leaves out."""
    for number, frame in enumerate(frames, 1):
        limit = DCI_MAX_FRAME.get(frame["frame_rate"])
        elements = list(walk(frame["elements"]))
        use_case = next((e["use_case"] for e in elements if e.get("conditional") and 0x30 <= e["use_case"] <= 0xFE), None)
        channel = next((c for e in elements for ids in [e.get("channel_ids", ())] + e.get("outputs", []) for c in ids if c > 0x7F), None)
        found = [text for bad, text in (
            (limit is not None and frame["size"] > limit, "7.2.4 the frame has %d bytes, Table 1 allows %s" % (frame["size"], limit)),
            (any(e["id"] == ID_USER for e in elements), "7.2.5 UserData element present, shall not be used"),
            (use_case is not None, "7.2.6 UseCase %#x, the codes 0x30 to 0xFE shall not be used" % (use_case or 0)),
            (channel is not None, "7.2.7 ChannelID %#x, the codes above 0x7F shall not be used" % (channel or 0))) if bad]
        for text in found:
            clause, _, text = text.partition(" ")
            rep.error("429-18:" + clause, "IAFrame %d: %s" % (number, text))
        if found:
            break


def _check_dci_items(rep, items, frames, duration):
    """12.2 to 12.7: the items of the SubDescriptor against the bitstream."""
    for item, (name, size) in DCI_ITEMS.items():
        value = items.get(item)
        if value is not None and len(value) != size:
            rep.error("429-18:12.1", "%s is %d bytes, Table 5 sets %d" % (name, len(value), size))
    if items.get(UL_IA_ID) is not None:
        rep.warn("429-18:12.5", "Immersive Audio ID is deprecated, should not be present")
    first = items.get(UL_FIRST_FRAME)
    if first is not None and duration is not None and int.from_bytes(first, "big") >= duration:
        rep.error("429-18:12.6", "First Frame %d is not an Edit Unit of the Track, which has %d" % (int.from_bytes(first, "big"), duration))
    if not frames:
        return
    version, rate = items.get(UL_IA_VERSION), items.get(UL_IAB_SAMPLE_RATE)
    if version is not None and int.from_bytes(version, "big") != frames[0]["version"]:
        rep.error("429-18:12.2", "Immersive Audio Version %d, the IAFrames have %d" % (int.from_bytes(version, "big"), frames[0]["version"]))
    want = SAMPLE_RATES.get(frames[0]["sample_rate"])
    if rate is not None and len(rate) == 8 and want is not None and _rate(rate) != want:
        rep.error("429-18:12.7", "IAB Sample Rate %s, the SampleRate of the IAFrames is %d" % (_rate(rate), want))


def _check_dci_file(rep, sets, klvs, data, element_frames):
    """5.1, 5.4, 10 and 13.1: frame wrapping, Data Elements only, the Primer Pack and the Edit Rate. Returns the Track duration."""
    others = {bytes(k) for _, k, _, _ in klvs if k[:4] == DCI_ELEMENT_KEY[:4] and k[4:6] in (b"\x01\x02", b"\x02\x53", b"\x02\x05")
              and k[8:12] == b"\x0d\x01\x03\x01"}
    for key in sorted(others):
        rep.error("429-18:5.4", "element %s, only Immersive Audio Data Elements shall be carried" % key.hex())
    for _, key, vpos, length in klvs:
        if key == PRIMER_KEY:
            for at in range(vpos + 8, vpos + length - 17, 18):
                if data[at : at + 2] == b"\x3e\x01" and data[at + 2 : at + 18] != DCI_CODING_ITEM:
                    rep.error("429-18:10", "the Primer Pack gives Local Tag 3E01h the UL %s, shall be %s" % (data[at + 2 : at + 18].hex(), DCI_CODING_ITEM.hex()))
    by_uid = Model(sets).by_uid
    views = [v for v in (_track_view(by_uid, items) for kind, items in sets if kind == KIND_TIMELINE_TRACK) if v.role == "essence"]
    duration = next((v.duration for v in views if v.duration is not None and v.duration >= 0), None)
    if element_frames and duration is not None and duration != len(element_frames):
        rep.error("429-18:5.1", "%d Data Elements for a Track of %d Edit Units, each Edit Unit shall have one" % (len(element_frames), duration))
    code = next((f["frame_rate"] for _, frames in element_frames for f in frames), None)
    if code in FRAME_RATES:
        want = Fraction(*FRAME_RATES[code])
        for rate in sorted({v.rate for v in views} - {None, want}):
            rep.error("429-18:13.1", "Track Edit Rate %s, the IAFrame FrameRate is %s" % (rate, want))
    return duration


def _check_dci(rep, raw_sets, ul_tags, klvs, partitions, data=b"", sets=()):
    """Checks of an ST 429-18 file. Returns what the cinema profiles read: the frames and the SubDescriptor items."""
    rep.info("429-18:5", "Immersive Audio Track File: ST 429-18 applies")
    descriptors = [(k, i) for k, i in raw_sets if _same(k, DCI_DESCRIPTOR_KEY)]
    subdescriptors = {i.get(0x3C0A): i for k, i in raw_sets if _same(k, DCI_SUBDESCRIPTOR_KEY)}
    if len(descriptors) != 1:
        rep.error("429-18:9", "%d Immersive Audio Data Essence Descriptors, shall be 1" % len(descriptors))
    sub_tag = ul_tags.get(_ul_key(UL_SUB_DESCRIPTORS))
    for _, raw in descriptors:
        if not _same(raw.get(0x3004), DCI_CONTAINER):
            rep.error("429-18:8", "Descriptor Essence Container label %s, Table 2 sets %s" % (
                bytes(raw[0x3004]).hex() if 0x3004 in raw else "absent", DCI_CONTAINER.hex()))
        if not _same(raw.get(0x3E01), DCI_CODING):
            rep.error("429-18:11", "Descriptor Data Essence Coding %s, Table 4 sets %s" % (
                bytes(raw[0x3E01]).hex() if 0x3E01 in raw else "absent", DCI_CODING.hex()))
        links = batch_refs(raw[sub_tag]) if sub_tag in raw else []
        found = [bytes(link) for link in links if bytes(link) in subdescriptors]
        if len(found) != 1:
            rep.error("429-18:12.1", "Descriptor references %d Immersive Audio Data Essence SubDescriptors (key ...0e090606), shall be 1" % len(found))
    for number, part in enumerate(partitions):
        # ST 429-6 6: an encrypted file lists the Encrypted Essence Container label instead (the descriptor keeps ours)
        if not any(_same(e, DCI_CONTAINER) or is_encrypted_label(e) for e in part["ecs"]):
            rep.error("429-18:8", "partition %d does not list the Immersive Audio Data Essence Container label" % number)
    # every KLV under the Immersive Audio Data Element key family (060e2b34.0102.0105.0e09.....) must use the exact key
    keys = {bytes(k) for _, k, _, _ in klvs if bytes(k[:4]) == bytes(DCI_ELEMENT_KEY[:4]) and bytes(k[8:12]) == bytes(DCI_ELEMENT_KEY[8:12])
            and k[4] == 1}
    if not keys and not any(is_encrypted_triplet(k) for _, k, _, _ in klvs):
        rep.error("429-18:6.1", "no Immersive Audio Data Element (key %s)" % DCI_ELEMENT_KEY.hex())
    for key in keys:
        if key != bytes(DCI_ELEMENT_KEY):
            rep.error("429-18:6.1", "Data Element key %s, shall be %s" % (key.hex(), DCI_ELEMENT_KEY.hex()))
    element_frames = _read_frames(rep, [e for e in klvs if bytes(e[1]) == bytes(DCI_ELEMENT_KEY)], data)
    for number, frames in element_frames:
        if len(frames) != 1:
            rep.error("429-18:6.3", "element %d holds %d IABitstream frames, shall hold one" % (number + 1, len(frames)))
            break
    _check_frames(rep, "429-18", element_frames, [i for _, i in raw_sets if _same(_, DCI_DESCRIPTOR_KEY)])
    frames = [f for _, fs in element_frames for f in fs]
    if any(e["id"] == ID_PCM for f in frames for e in walk(f["elements"])):
        rep.error("429-18:7.2.2", "AudioDataPCM element present, AudioDataDLC shall be used for all audio")
    _check_dci_frames(rep, frames)
    duration = _check_dci_file(rep, sets, klvs, data, element_frames)
    sub = _Items(next(iter(subdescriptors.values())), ul_tags) if len(subdescriptors) == 1 else None
    if sub is not None:
        _check_dci_items(rep, sub, frames, duration)
    return {"frames": frames, "sub": sub}


def _is_gc_sound_element(key, element_type):
    """A Generic Container sound element key 060E2B34.01020101.0D010301.16xx<element type>xx."""
    return (key[:4] == bytes.fromhex("060e2b34") and key[4] == 1 and key[8:12] == bytes.fromhex("0d010301")
            and key[12] == 0x16 and key[14] == element_type)


IMF_ELEMENT_TYPE, RDD60_ELEMENT_TYPE = 0x0D, 0x10  # ST 2067-201 Table 2, RDD 60 Table 1


def _check_rdd60(rep, sets, klvs, partitions, data=b""):
    """Checks of a frame-wrapped IAB track per SMPTE RDD 60. The file may hold other essence, so only the elements under
    the Table 1 key are read."""
    rep.info("rdd60:4", "frame-wrapped IAB: SMPTE RDD 60 applies")
    descriptors = [items for kind, items in sets if kind == KIND_IAB_DESCRIPTOR]
    entries = [e for e in klvs if _is_gc_sound_element(bytes(e[1]), RDD60_ELEMENT_TYPE)]
    # one descriptor for each IAB track: the tracks of a file differ in the last byte of the element key
    tracks = sorted({bytes(e[1]) for e in entries})
    # Encrypted Triplets (ST 429-6) hide the element keys, so the number of tracks is unknown
    hidden = not entries and any(is_encrypted_triplet(k) for _, k, _, _ in klvs)
    if not descriptors or (not hidden and len(descriptors) != max(1, len(tracks))):
        rep.error("rdd60:4.8", "%d IAB Essence Descriptors, shall be %d" % (len(descriptors), max(1, len(tracks))))
    for raw in descriptors:
        if not _same(raw.get(0x3004), RDD60_CONTAINER):
            rep.error("rdd60:4.8", "IAB Essence Descriptor Essence Container label %s, Table 2 sets %s" % (
                bytes(raw[0x3004]).hex() if 0x3004 in raw else "absent", RDD60_CONTAINER.hex()))
        if not _same(raw.get(0x3D06), RDD60_CODING):
            rep.error("rdd60:4.9", "IAB Essence Descriptor Sound Essence Coding %s, Table 4 sets %s" % (
                bytes(raw[0x3D06]).hex() if 0x3D06 in raw else "absent", RDD60_CODING.hex()))
    if not any(_same(e, RDD60_CONTAINER) or (hidden and is_encrypted_label(e)) for p in partitions for e in p["ecs"]):
        rep.error("rdd60:4.7", "no partition lists the Frame-Wrapped IAB Essence Container label")
    if not entries and not hidden:
        rep.error("rdd60:4.5.1", "no Frame-Wrapped IAB Sound Element (key 0d010301.16kk10nn)")
    if any(_is_gc_sound_element(bytes(e[1]), IMF_ELEMENT_TYPE) for e in klvs):
        rep.error("rdd60:4.3", "clip-wrapped IAB Sound Element (key 0d010301.16kk0Dnn), Clip Wrapping shall not be used")
    by_uid = Model(sets).by_uid
    views = [_track_view(by_uid, items) for kind, items in sets if kind == KIND_TIMELINE_TRACK]
    for track in tracks:
        element_frames = _read_frames(rep, [e for e in entries if bytes(e[1]) == track], data)
        code = next((f["frame_rate"] for _, frames in element_frames for f in frames), None)
        if code in FRAME_RATES:
            want = Fraction(*FRAME_RATES[code])
            rates = {v.rate for v in views if v.role == "essence" and v.items.get(0x4804) == track[12:16]} - {None, want}
            for rate in sorted(rates):
                rep.error("rdd60:4.2", "Track Edit Rate %s, the IAFrame FrameRate is %s: an IAFrame shall last one Edit Unit" % (rate, want))
        for number, frames in element_frames:
            if len(frames) != 1:
                rep.error("rdd60:4.5.3", "element %d holds %d IAFrames, shall hold one" % (number + 1, len(frames)))
                break
        _check_frames(rep, "rdd60", element_frames, ())


def check_iab(rep, header_hm, data, sets, ul_tags, partitions, klvs, index_segments):
    raw_sets = _raw_sets(header_hm, data)
    # RDD 60 and ST 2067-201 share the IAB Essence Descriptor; the Essence Container label tells them apart
    rdd60 = any(_same(e, RDD60_CONTAINER) for p in partitions for e in p["ecs"]) or any(
        kind == KIND_IAB_DESCRIPTOR and _same(items.get(0x3004), RDD60_CONTAINER) for kind, items in sets)
    imf = not rdd60 and (any(kind == KIND_IAB_DESCRIPTOR for kind, _ in sets) or any(
        _same(e, IMF_IAB_CONTAINER) for p in partitions for e in p["ecs"]))
    dci = any(_same(k, DCI_DESCRIPTOR_KEY) for k, _ in raw_sets) or any(
        _same(e, DCI_CONTAINER) for p in partitions for e in p["ecs"])
    if imf:
        _check_imf(rep, sets, ul_tags, klvs, partitions, data, index_segments)
    if rdd60:
        _check_rdd60(rep, sets, klvs, partitions, data)
    facts = {"dci": dci, "imf": imf, "rdd60": rdd60, "frames": [], "sub": None}
    if dci:
        facts.update(_check_dci(rep, raw_sets, ul_tags, klvs, partitions, data, sets))
    return facts
