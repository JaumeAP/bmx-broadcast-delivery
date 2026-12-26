#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Immersive Audio Bitstream (IAB) checks of mxf_smpte_check.py: ST 2067-201 (IMF, MXF part), ST 429-18 (D-Cinema)
and RDD 60 (frame-wrapped IAB in the Generic Container).

Structure and labels, plus the IAFrame level of the Immersive Audio Bitstream (ST 2098-2 clauses 8 to 10: tags, lengths,
Plex fields, frame header, element tree, PCM sizes, Bed and Object metadata). Audio samples and the DLC payload are not
decoded.
RDD 60 applies when a partition or the IAB Essence Descriptor (set kind 7Bh) carries the Frame-Wrapped IAB Essence
Container label. ST 2067-201 applies otherwise when the Header Metadata holds an IAB Essence Descriptor or the file
lists the IMF IAB Essence Container label. ST 429-18 applies when it holds an Immersive Audio Data Essence Descriptor (key
060e2b34.0253.0105.0e090603) or lists the Immersive Audio Data Essence Container label.
"""

from fractions import Fraction

from mxf_klv import *  # noqa: F401,F403
from mxf_mca import (  # noqa: F401
    KIND_AUDIO_CHANNEL, KIND_GROUP_OF_SOUNDFIELD_GROUPS, KIND_SOUNDFIELD_GROUP, UL_CHANNEL_ID, UL_DICTIONARY_ID,
    UL_SUB_DESCRIPTORS, UL_TAG_SYMBOL, _Items, _ul, _ul_key, _utf16,
)
from mxf_st429_6 import is_encrypted_label, is_encrypted_triplet
from mxf_structure import Model, _track_view, batch_refs

KIND_IAB_DESCRIPTOR, KIND_IAB_SOUNDFIELD = 0x7B, 0x7C
KIND_PREFACE = 0x2F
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


FRAME_RATES = {0: (24, 1), 1: (25, 1), 2: (30, 1), 3: (48, 1), 4: (50, 1), 5: (60, 1), 6: (96, 1), 7: (100, 1), 8: (120, 1),
               9: (24000, 1001)}  # ST 2098-2 Table 17
SAMPLE_COUNT = {0: 2000, 1: 1920, 2: 1600, 3: 1000, 4: 960, 5: 800, 6: 500, 7: 480, 8: 400, 9: 2002}  # Table 18, at 48 kHz
SAMPLE_RATES = {0: 48000, 1: 96000}  # Table 15
ID_FRAME, ID_BED, ID_BED_REMAP, ID_OBJECT, ID_DLC, ID_PCM = 0x08, 0x10, 0x20, 0x40, 0x200, 0x400  # Table 14
ALWAYS_USE = 0xFF  # Table 1
NO_INDEX = "no readable index table, shall be complete"  # ST 2067-5 5.1.1 item 9


class _Bits:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def left(self):
        return len(self.data) * 8 - self.pos

    def read(self, n):
        if n > self.left():
            raise ValueError("ends inside a %d-bit field" % n)
        value = 0
        for _ in range(n):
            value = (value << 1) | ((self.data[self.pos >> 3] >> (7 - (self.pos & 7))) & 1)
            self.pos += 1
        return value

    def plex(self, n):
        """ST 2098-2 5.2: a field of n bits, all ones escapes to a field of twice the size."""
        size = n
        while True:
            value = self.read(size)
            if value != (1 << size) - 1:
                return value
            if size >= 32:
                raise ValueError("Plex(%d) value above 0xFFFFFFFE" % n)
            size *= 2

    def align(self):
        self.pos = (self.pos + 7) & ~7


ID_ZONE19, ID_TOOL, ID_USER = 0x80, 0x100, 0x101
SUB_BLOCKS = {0: 8, 1: 8, 2: 8, 3: 4, 4: 4, 5: 4, 6: 2, 7: 2, 8: 2, 9: 8}  # Table 23, by FrameRate code


def _description(bits):
    """AudioDescription and its optional NULL-terminated text (Tables 6 and 8)."""
    bits.align()
    description = bits.read(8)
    text = b""
    if description & 0x80:
        while True:
            c = bits.read(8)
            if c == 0:
                break
            text += bytes([c])
    return description, text


def _gain(bits, limit=1):
    if bits.read(2) > limit:
        bits.read(10)


def _bed(sub):
    element = {"meta_id": sub.plex(8), "conditional": sub.read(1)}
    element["use_case"] = sub.read(8) if element["conditional"] else None
    element["channels"] = sub.plex(4)
    element["channel_ids"] = []
    for _ in range(element["channels"]):
        element["channel_ids"].append(sub.plex(4))
        sub.plex(8)
        _gain(sub)
        if sub.read(1):
            if sub.read(4) != 0:
                raise ValueError("BedDefinition: reserved ChannelDecor bits are not 0")
            if sub.read(2) > 1:
                sub.read(8)
    if sub.read(10) != 0x180:
        raise ValueError("BedDefinition: reserved field is not 0x180")
    element["description"] = _description(sub)
    return element


def _object(sub, blocks):
    element = {"meta_id": sub.plex(8)}
    sub.plex(8)
    element["conditional"] = sub.read(1)
    if element["conditional"]:
        if sub.read(1) != 1:
            raise ValueError("ObjectDefinition: reserved bit after ConditionalObject is not 1")
        element["use_case"] = sub.read(8)
    else:
        element["use_case"] = None
    if sub.read(1) != 0:
        raise ValueError("ObjectDefinition: reserved bit is not 0")
    for number in range(blocks):
        if number and not sub.read(1):
            continue
        _gain(sub)
        if sub.read(3) != 1:
            raise ValueError("ObjectDefinition: reserved field is not 0b001")
        sub.read(48)  # ObjectPosX, Y, Z
        if sub.read(1):  # ObjectSnap
            if sub.read(1):
                sub.read(12)
            sub.read(1)
        if sub.read(1):  # ObjectZoneControl: nine zones
            for _ in range(9):
                _gain(sub)
        mode = sub.read(2)
        if mode == 0:
            sub.read(8)
        elif mode == 2:
            sub.read(12)
        elif mode == 3:
            sub.read(36)
        sub.read(4)
        if sub.read(2) > 1:
            sub.read(8)
    element["description"] = _description(sub)
    return element


def _children(bits, count, blocks, parent):
    elements = []
    for _ in range(count):
        element_id, element_size = bits.plex(8), bits.plex(8)
        bits.align()
        start = bits.pos // 8
        if element_size > bits.left() // 8:
            raise ValueError("element %#x of %d bytes runs past its parent" % (element_id, element_size))
        element = {"id": element_id, "size": element_size, "children": []}
        element.update(_element(element_id, bits.data[start : start + element_size], blocks, parent))
        bits.pos += element_size * 8
        elements.append(element)
    return elements


def _element(element_id, payload, blocks, parent):
    """Fields of one element used by the checks; its own children are read too. ValueError names the element."""
    sub = _Bits(payload)
    out = {}
    try:
        if element_id == ID_BED_REMAP:
            if parent != "bed":
                raise ValueError("BedRemap outside a BedDefinition")
            out["meta_id"] = sub.plex(8)
        elif element_id == ID_ZONE19 and parent != "object":
            raise ValueError("ObjectZoneDefinition19 outside an ObjectDefinition")
        elif element_id == ID_BED:
            out.update(_bed(sub))
            out["children"] = _children(sub, sub.plex(8), blocks, "bed")
            if sub.left() >= 8:
                raise ValueError("%d bytes after the last sub-element" % (sub.left() // 8))
        elif element_id == ID_OBJECT and blocks is None:  # reserved FrameRate: reported elsewhere, content unreadable
            out.update({"meta_id": sub.plex(8), "conditional": 0, "use_case": None, "description": (0, b"")})
        elif element_id == ID_OBJECT:
            out.update(_object(sub, blocks))
            out["children"] = _children(sub, sub.plex(8), blocks, "object")
            if sub.left() >= 8:
                raise ValueError("%d bytes after the last sub-element" % (sub.left() // 8))
        elif element_id == ID_PCM:
            sub.plex(8)
            sub.align()
            out["pcm_bytes"] = sub.left() // 8
    except ValueError as e:
        raise ValueError("element %#x: %s" % (element_id, e))
    return out


def parse_iaframe(body):
    """The IAFrame element of one IABitstream frame (Tables 3 and 5): header fields and the tree of its sub-elements.
    Raises ValueError with the reason when the bytes do not follow ST 2098-2."""
    bits = _Bits(body)
    if bits.plex(8) != ID_FRAME:
        raise ValueError("first element is not the IAFrame (ElementID 0x08)")
    size = bits.plex(8)
    bits.align()
    if size != bits.left() // 8:
        raise ValueError("IAFrame ElementSize %d, %d bytes follow" % (size, bits.left() // 8))
    frame = {"version": bits.read(8), "sample_rate": bits.read(2), "bit_depth": bits.read(2), "frame_rate": bits.read(4)}
    bits.plex(8)  # MaxRendered
    bits.align()
    count = bits.plex(8)
    frame["elements"] = _children(bits, count, SUB_BLOCKS.get(frame["frame_rate"]), "frame")
    if bits.left() >= 8:
        raise ValueError("%d bytes after the last of %d sub-elements" % (bits.left() // 8, count))
    return frame


def walk(elements):
    """Every element of a frame, children included."""
    for e in elements:
        yield e
        yield from walk(e["children"])


def parse_bitstream(value):
    """Frames of one Generic Container element value: Preamble (tag 1) and IAFrame (tag 2) pairs, Table 2. "offset" is the
    position of the frame's Preamble in the value."""
    frames, pos = [], 0
    while pos < len(value):
        offset = pos
        for tag, name in ((1, "Preamble"), (2, "IAFrame")):
            if pos + 5 > len(value):
                raise ValueError("frame %d ends inside the %s header" % (len(frames) + 1, name))
            if value[pos] != tag:
                raise ValueError("frame %d: %sTag is %#x, shall be %#x" % (len(frames) + 1, name, value[pos], tag))
            length = int.from_bytes(value[pos + 1 : pos + 5], "big")
            if pos + 5 + length > len(value):
                raise ValueError("frame %d: %sLength %d runs past the element" % (len(frames) + 1, name, length))
            body = value[pos + 5 : pos + 5 + length]
            pos += 5 + length
        try:
            frames.append(dict(parse_iaframe(body), offset=offset))
        except ValueError as e:
            raise ValueError("frame %d: %s" % (len(frames) + 1, e))
    return frames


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
    rep.info("2067-201:5", "IAB Track File: ST 2067-201 applies (audio samples not decoded)")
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
                 "429-18": {"constant": "12.2", "version": "12.2", "depth": "7.2.3", "rates": "13.2"},
                 "rdd60": {"constant": "4.6", "version": None, "depth": None, "rates": None}}


def _check_frames(rep, prefix, element_frames, descriptors):
    """Rules shared by ST 2067-201 5.6, ST 429-18 7.2 and 13 and RDD 60 4.6: constant header, codes, sizes, descriptor
    rates."""
    frames = [f for _, fs in element_frames for f in fs]
    if not frames:
        return
    first = frames[0]
    clauses = FRAME_CLAUSES[prefix]
    rep.info(prefix + ":bitstream", "%d IAFrames read down to Bed and Object metadata" % len(frames))
    for key, text, clause in (("bit_depth", "BitDepth", clauses["constant"]), ("frame_rate", "FrameRate", clauses["constant"]),
                              ("sample_rate", "SampleRate", clauses["constant"]), ("version", "Version", clauses["version"])):
        other = next((f for f in frames if f[key] != first[key]), None)
        if other is not None and clause is not None:
            rep.error(prefix + ":" + clause, "%s changes in the Essence Container: %d, then %d" % (text, first[key], other[key]))
    wrong = next((f for f in frames if f["version"] != 1), None)
    if wrong is not None:
        rep.error("2098-2:10.2.1", "Version is %d, shall be 1" % wrong["version"])
    if first["sample_rate"] not in SAMPLE_RATES:
        rep.error("2098-2:10.2.2", "SampleRate code %d is reserved" % first["sample_rate"])
    if clauses["depth"] is None:
        if first["bit_depth"] > 1:
            rep.error("2098-2:10.2.3", "BitDepth code %d is reserved" % first["bit_depth"])
    elif first["bit_depth"] != 1:
        rep.error(prefix + ":" + clauses["depth"], "BitDepth code %d, the bit depth shall be 24 bits (code 1)" % first["bit_depth"])
    if first["frame_rate"] not in FRAME_RATES:
        rep.error("2098-2:10.2.4", "FrameRate code %d is reserved" % first["frame_rate"])
    else:
        count = SAMPLE_COUNT[first["frame_rate"]] * (2 if first["sample_rate"] == 1 else 1)
        width = 3 if first["bit_depth"] == 1 else 2
        for frame in frames:
            for e in walk(frame["elements"]):
                if e["id"] == ID_PCM and first["sample_rate"] in SAMPLE_RATES and e["pcm_bytes"] != count * width:
                    rep.error("2098-2:9.7", "AudioDataPCM holds %d bytes of samples, Table 18 gives %d" % (e["pcm_bytes"], count * width))
                    break
            else:
                continue
            break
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
    """ST 2067-201 5.6.2, 5.6.3 and 5.8.2, ST 2098-2 10.3.1: AudioDataPCM only, BedRemap absent, same Beds in all frames, no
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
    for number, elements in enumerate(flat):
        seen = set()
        for e in elements:
            if "meta_id" in e:
                if (e["id"], e["meta_id"]) in seen:
                    rep.error("2098-2:10.3.1", "IAFrame %d: two elements %#x with MetaID %d" % (number + 1, e["id"], e["meta_id"]))
                    break
                seen.add((e["id"], e["meta_id"]))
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


def _check_dci(rep, raw_sets, ul_tags, klvs, partitions, data=b""):
    """Checks of an ST 429-18 file. Returns what the cinema profiles read: the frames and the SubDescriptor items."""
    rep.info("429-18:5", "Immersive Audio Track File: ST 429-18 applies (audio samples not decoded)")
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
    return {"frames": frames, "sub": _Items(next(iter(subdescriptors.values())), ul_tags) if len(subdescriptors) == 1 else None}


def _is_gc_sound_element(key, element_type):
    """A Generic Container sound element key 060E2B34.01020101.0D010301.16xx<element type>xx."""
    return (key[:4] == bytes.fromhex("060e2b34") and key[4] == 1 and key[8:12] == bytes.fromhex("0d010301")
            and key[12] == 0x16 and key[14] == element_type)


IMF_ELEMENT_TYPE, RDD60_ELEMENT_TYPE = 0x0D, 0x10  # ST 2067-201 Table 2, RDD 60 Table 1


def _check_rdd60(rep, sets, klvs, partitions, data=b""):
    """Checks of a frame-wrapped IAB track per SMPTE RDD 60. The file may hold other essence, so only the elements under
    the Table 1 key are read."""
    rep.info("rdd60:4", "frame-wrapped IAB: SMPTE RDD 60 applies (audio samples not decoded)")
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
        facts.update(_check_dci(rep, raw_sets, ul_tags, klvs, partitions, data))
    return facts
