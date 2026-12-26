# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""MPEG-2 video elementary stream headers (ISO/IEC 13818-2) and the rules of SMPTE ST 381-1:2005 that need them, for
mxf_smpte_check.py: access unit per element, MPEG Video Descriptor values and Index Entry flags."""

import struct
from collections import namedtuple
from fractions import Fraction

from mxf_essence import track_descriptors
from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items
from mxf_packages import delta_entries, index_entries

SEQUENCE_HEADER, EXTENSION, SEQUENCE_END, GROUP, PICTURE = 0xB3, 0xB5, 0xB7, 0xB8, 0x00
I, P, B = 1, 2, 3  # picture_coding_type
FRAME_RATES = {1: Fraction(24000, 1001), 2: Fraction(24), 3: Fraction(25), 4: Fraction(30000, 1001), 5: Fraction(30),
               6: Fraction(50), 7: Fraction(60000, 1001), 8: Fraction(60)}
PROFILE_LEVEL_CODINGS = {0x48: 0x01, 0x85: 0x02, 0x44: 0x03, 0x82: 0x04, 0x46: 0x05}  # -> Picture Essence Coding byte 14
CODING_PREFIX = bytes.fromhex("0401020201")
INTRA_CODINGS = (0x02, 0x10)  # Picture Essence Coding byte 15: I-frame only (HL and 422P, MP@ML)
SUBSAMPLING = {1: (2, 2), 2: (2, 1), 3: (1, 1)}  # chroma_format -> Horizontal, Vertical Subsampling
UL_ITEM = "060e2b34010101050401060201%s0000"
ITEMS = {name: bytes.fromhex(UL_ITEM % last) for name, last in (
    ("SingleSequence", "02"), ("ConstantBframes", "03"), ("CodedContentType", "04"), ("LowDelay", "05"), ("ClosedGOP", "06"),
    ("IdenticalGOP", "07"), ("MaxGOP", "08"), ("BPictureCount", "09"), ("ProfileAndLevel", "0a"), ("BitRate", "0b"))}
MAX_FAULTS = 5

# raw: the bytes of the header and its extension. mpeg2: it has a sequence extension
Sequence = namedtuple("Sequence", "raw mpeg2 width height rate_code bit_rate profile_level progressive chroma low_delay")
# sequence: the header at the access unit or None. closed: closed_gop, None without a GOP header. start: offset
Frame = namedtuple("Frame", "start type temporal sequence closed progressive ended")


def parse_sequence(header, extension):
    """The Sequence of a sequence_header and its sequence_extension (b"" in MPEG-1), both from their start code."""
    if len(header) < 12:
        return None
    word = int.from_bytes(header[4:12], "big")
    width, height, rate_code, bit_rate = word >> 52, word >> 40 & 0xFFF, word >> 32 & 0xF, word >> 14 & 0x3FFFF
    if len(extension) < 10:
        return Sequence(header, False, width, height, rate_code, bit_rate * 400, None, False, 1, False)
    word = int.from_bytes(extension[4:10], "big")
    return Sequence(header + extension, True, width | (word >> 31 & 3) << 12, height | (word >> 29 & 3) << 12, rate_code,
                    (bit_rate | (word >> 17 & 0xFFF) << 18) * 400, word >> 36 & 0xFF, bool(word >> 35 & 1), word >> 33 & 3, bool(word >> 7 & 1))


def read_frames(data, start, end):
    """([Frame], first start code, faults) of the elementary stream in data[start:end]. The two field pictures of a frame
    are one Frame, an access unit."""
    frames, faults = [], []
    first_code = None
    header, extension = b"", b""
    sequence, closed, field = None, None, None
    at = data.find(b"\0\0\x01", start, end)
    if at < 0 or data[start:at].strip(b"\0"):
        faults.append("does not start with a start code")
    while 0 <= at < end - 3:
        code = data[at + 3]
        first_code = code if first_code is None else first_code
        following = data.find(b"\0\0\x01", at + 3, end)
        stop = following if following >= 0 else end
        if code == SEQUENCE_HEADER:
            header, extension = bytes(data[at : min(stop, at + 140)]), b""
            sequence = parse_sequence(header, extension)
        elif code == EXTENSION and at + 4 < end:
            if data[at + 4] >> 4 == 1 and header:
                extension = bytes(data[at : at + 10])
                sequence, header = parse_sequence(header, extension), b""
            elif data[at + 4] >> 4 == 8 and frames and stop - at >= 9:
                structure = data[at + 6] & 3
                if structure == field and field is not None:
                    faults.append("two fields of the same parity in a frame")
                frames[-1] = frames[-1]._replace(progressive=bool(data[at + 8] & 0x80))
                field = structure if structure in (1, 2) and field is None else None
        elif code == GROUP and at + 8 <= end:
            closed = bool(data[at + 7] & 0x40)
        elif code == PICTURE and at + 6 <= end:
            if field is None:
                word = data[at + 4] << 8 | data[at + 5]
                frames.append(Frame(at, word >> 3 & 7, word >> 6, sequence, closed, None, False))
                sequence, closed = None, None
            elif sequence or closed is not None:
                faults.append("a sequence or GOP header between the two fields of a frame")
                sequence, closed = None, None
        elif code == SEQUENCE_END and frames:
            frames[-1] = frames[-1]._replace(ended=True)
        at = following
    if field is not None:
        faults.append("a frame with one field picture")
    return frames, first_code, faults


def read_streams(rep, sets, containers, data):
    """5.1.2, 6.1.5: (BodySID, element key) -> [Frame] of the MPEG-2 Picture Elements. A frame wrapped element is one access
    unit. Other MPEG streams (PES, program and transport streams, MPEG-1 and MPEG-4 video) are not read."""
    streams, faults, skipped = {}, {}, set()
    descriptors = track_descriptors(sets)
    for sid, packages in containers.items():
        for n, package in enumerate(packages):
            for element in package.elements:
                key = element.key
                if key[12] not in (0x15, 0x16, 0x17) or key[14] not in (0x05, 0x06, 0x07) or (sid, key) in skipped:
                    continue
                found = descriptors.get((sid, int.from_bytes(key[12:16], "big")))
                label = found[1].get(0x3004, b"") if found else b""
                if label[8:14] != ESSENCE_ITEM_DESIGNATOR + b"\x02\x04" or key[12] != 0x15 or key[14] == 0x07:
                    skipped.add((sid, key))  # AVC uses the same element types
                    if label[8:13] == ESSENCE_ITEM_DESIGNATOR + b"\x02" and label[13] in (0x04, 0x07, 0x08, 0x09):
                        rep.not_read("ST 381-1", "MPEG streams other than a video elementary stream, and custom wrapping")
                    continue
                end = min(element.vpos + element.length, len(data))
                frames, first_code, bad = read_frames(data, element.vpos, end)
                if (sid, key) not in streams and (not frames or frames[0].sequence is None or not frames[0].sequence.mpeg2):
                    skipped.add((sid, key))
                    rep.not_read("ST 381-1", "a Picture Element that does not start with an MPEG-2 sequence header")
                    continue
                if key[14] == 0x05 and len(frames) != 1:
                    bad.append("%d video access units, shall be one" % len(frames))
                if first_code not in (SEQUENCE_HEADER, GROUP, PICTURE):
                    bad.append("does not start with a sequence, GOP or picture header")
                for text in bad:
                    first, count = faults.setdefault((sid, key), {}).get(text, (n, 0))
                    faults[(sid, key)][text] = (first, count + 1)
                streams.setdefault((sid, key), []).extend(frames[:1] if key[14] == 0x05 else frames)
    for (sid, key), texts in sorted(faults.items()):
        for text, (first, count) in list(texts.items())[:MAX_FAULTS]:
            rep.error("381-1:6.1.5", "BodySID %d element %s: Content Package %d%s: %s" % (
                sid, key.hex(), first, " and %d more" % (count - 1) if count > 1 else "", text))
    return streams


def groups(frames):
    """[(first frame, frame after the last)] of the GOPs. The frames before the first GOP header are left out."""
    starts = [n for n, f in enumerate(frames) if f.closed is not None]
    return list(zip(starts, starts[1:] + [len(frames)]))


def b_runs(frames):
    """Lengths of the runs of B pictures in coded order."""
    runs, length = [], 0
    for frame in frames:
        if frame.type == B:
            length += 1
        elif length:
            runs.append(length)
            length = 0
    return runs + [length] if length else runs


def check_descriptor(rep, where, items, ul_tags, rate, frames):
    """8.1, Table 7: the values of the MPEG Video Descriptor, and of the Picture Descriptor it extends, against the stream."""
    sequences = [f.sequence for f in frames if f.sequence and f.sequence.mpeg2]
    faults = []
    view = _Items(items, ul_tags)
    values = {}
    for name, ul in ITEMS.items():
        raw = view.get(ul)
        if raw is not None:
            values[name] = int.from_bytes(raw, "big")

    def differs(name, expected):
        if name in values and values[name] != expected:
            faults.append("%s is %d, the stream has %d" % (name, values[name], expected))

    differs("ProfileAndLevel", sequences[0].profile_level)
    differs("BitRate", max(s.bit_rate for s in sequences))
    differs("LowDelay", int(any(s.low_delay for s in sequences)))
    if values.get("SingleSequence") and any(s.raw != sequences[0].raw for s in sequences):
        faults.append("SingleSequence is TRUE, the sequence headers differ")
    content = values.get("CodedContentType")
    if content == 1 and any(f.progressive is False for f in frames):
        faults.append("CodedContentType is Progressive, the stream has interlaced frames")
    if content == 2 and all(s.progressive for s in sequences):
        faults.append("CodedContentType is Interlaced, the stream is a progressive sequence")
    gops = groups(frames)
    if values.get("ClosedGOP") and any(frames[a].closed is False for a, _ in gops):
        faults.append("ClosedGOP is TRUE, the stream has open GOPs")
    shapes = [[f.type for f in frames[a:b]] for a, b in gops]
    if values.get("IdenticalGOP") and any(s != shapes[0][: len(s)] or (len(s) != len(shapes[0]) and n < len(shapes) - 1) for n, s in enumerate(shapes)):
        faults.append("IdenticalGOP is TRUE, the GOPs differ")
    runs = b_runs(frames)
    if values.get("ConstantBframes") and len(set(runs[:-1])) > 1:
        faults.append("ConstantBframes is TRUE, the stream has runs of %s B pictures" % sorted(set(runs[:-1])))
    if "BPictureCount" in values and runs and max(runs) > values["BPictureCount"]:
        faults.append("BPictureCount is %d, the stream has %d B pictures between P or I pictures" % (values["BPictureCount"], max(runs)))
    intra = [n for n, f in enumerate(frames) if f.type == I]
    spacing = max((b - a for a, b in zip(intra, intra[1:])), default=0)
    if values.get("MaxGOP") and spacing > values["MaxGOP"]:
        faults.append("MaxGOP is %d, the stream has I pictures %d frames apart" % (values["MaxGOP"], spacing))

    coding = items.get(0x3201, b"")
    if coding[8:13] == CODING_PREFIX:
        expected = PROFILE_LEVEL_CODINGS.get(sequences[0].profile_level)
        if expected is not None and coding[13] != expected:
            faults.append("Picture Essence Coding %s is not the label of profile and level %02xh" % (coding.hex(), sequences[0].profile_level))
        if coding[14] in INTRA_CODINGS and len(intra) != len(frames):
            faults.append("Picture Essence Coding %s is I-frame only, the stream has P or B pictures" % coding.hex())
    faults += _raster_faults(items, sequences)
    for text in faults:
        rep.error("381-1:8.1", "%s: %s" % (where, text))
    declared = FRAME_RATES.get(sequences[0].rate_code)
    if declared is not None and rate and rate != declared:
        rep.warn("381-1:8.1", "%s: the Edit Rate is %s, the stream declares %s frames per second" % (where, rate, declared))


def _raster_faults(items, sequences):
    """The CDCI Descriptor Items that Table 7 includes: size and subsampling."""
    def item(tag):
        value = items.get(tag)
        return int.from_bytes(value, "big") if value is not None and len(value) == 4 else None

    faults = []
    fields = 2 if items.get(0x320C) in (b"\x01", b"\x02", b"\x04") else 1  # Frame Layout: the heights are of one field
    for s in {(s.width, s.height, s.chroma): s for s in sequences}.values():
        wide, high = (s.width + 15) // 16 * 16, (s.height + 31) // 32 * 32 if not s.progressive else (s.height + 15) // 16 * 16
        for tag, name, unit, legal in ((0x3203, "Stored Width", 1, (s.width, wide)), (0x3202, "Stored Height", fields, (s.height, high)),
                                       (0x3205, "Sampled Width", 1, (s.width,)), (0x3204, "Sampled Height", fields, (s.height,))):
            value = item(tag)
            if value is not None and value * unit not in legal:
                faults.append("%s is %d, the stream has %d%s" % (name, value, s.width if unit == 1 and "Width" in name else s.height,
                                                               " lines in two fields" if unit == 2 else ""))
        for tag, name, expected in zip((0x3302, 0x3308), ("Horizontal", "Vertical"), SUBSAMPLING.get(s.chroma, (None, None))):
            if item(tag) not in (None, expected):
                faults.append("%s Subsampling is %d, the stream has %s" % (name, item(tag), expected))
    return faults


def expected_offsets(frames):
    """For each frame, in coded order: (Temporal Offset or None when the GOP does not give it, allowed Key Frame Offsets,
    leading B picture of a GOP)."""
    temporal = [None] * len(frames)
    for a, b in groups(frames):
        order = {frames[n].temporal: n for n in range(a, b)}
        if sorted(order) == list(range(b - a)):
            for n in range(a, b):
                temporal[n] = order[n - a] - n
    out = []
    last, previous, closed = None, None, None
    for n, f in enumerate(frames):
        closed = f.closed if f.closed is not None else closed
        leading = False
        if f.type == I:
            previous, last = last, n
            keys = (0,)
        else:
            leading = f.type == B and last is not None and f.temporal < frames[last].temporal and all(x.type == B for x in frames[last + 1 : n])
            sources = (last, previous) if leading and not closed else (last,)
            keys = tuple(m - n for m in sources if m is not None)
        out.append((temporal[n], keys, leading, bool(closed)))
    return out


def check_index_entries(rep, streams, containers, index_segments):
    """A.2: each Index Entry against the picture it indexes. A.3: a Delta Entry Array has an entry for every element."""
    names = {I: "I", P: "P", B: "B"}
    types = {I: 0, P: 2, B: 3}
    offsets = {}
    for _, seg in index_segments:
        keys = sorted(k for k in streams if k[0] == seg["body_sid"])
        if not keys or seg["eubc"]:
            continue
        elements = sum(1 for e in containers[seg["body_sid"]][0].elements if e.key[12] in (0x15, 0x16, 0x17))
        deltas = delta_entries(seg)
        if deltas and len(deltas) < elements:
            rep.error("381-1:A.3", "%s: %d Delta Entries for a Content Package of %d elements" % (seg["tag"], len(deltas), elements))
        frames = streams[keys[0]]
        if keys[0] not in offsets:
            offsets[keys[0]] = expected_offsets(frames)
        faults = {}
        for n, temporal, key_frame, flags, _, _ in index_entries(seg):
            if not 0 <= n < len(frames) or frames[n].type not in types:
                continue
            f = frames[n]
            wanted_temporal, wanted_keys, _, _ = offsets[keys[0]][n]
            found = []
            if flags & 3 != types[f.type]:
                found.append("picture type bits %d for a %s picture" % (flags & 3, names[f.type]))
            if bool(flags & 0x40) != (f.sequence is not None):
                found.append("Sequence Header bit is %d, the picture has %s sequence header" % (flags >> 6 & 1, "a" if f.sequence else "no"))
            if flags & 0x80 and (f.sequence is None or f.closed is False or f.type != I):
                found.append("Random Access bit is set without a sequence header and a closed GOP")
            if not flags & 0x80 and f.sequence is not None and f.closed and f.type == I:
                found.append("Random Access bit is not set at a sequence header and a closed GOP")
            if f.type == I and flags & 0x30 or f.type == P and flags & 0x10:
                found.append("prediction bits %d for a %s picture" % (flags >> 4 & 3, names[f.type]))
            if not flags & 0x08:
                if wanted_temporal is not None and temporal != wanted_temporal:
                    found.append("Temporal Offset does not lead to the picture displayed at this position")
                if wanted_keys and key_frame not in wanted_keys:
                    found.append("Key Frame Offset does not lead to the I picture of a %s picture" % names[f.type])
            for text in found:
                first, count = faults.get(text, (n, 0))
                faults[text] = (first, count + 1)
        for text, (first, count) in faults.items():
            rep.error("381-1:A.2", "%s: Edit Unit %d%s: %s" % (seg["tag"], first, " and %d more" % (count - 1) if count > 1 else "", text))


def check_mpeg2(rep, sets, containers, index_segments, ul_tags, data):
    """Reads the MPEG-2 video of the file and checks its descriptors and Index Entries. Returns the streams (read_streams)."""
    streams = read_streams(rep, sets, containers, data)
    descriptors = track_descriptors(sets)
    for (sid, key), frames in sorted(streams.items()):
        kind, items, rate = descriptors[(sid, int.from_bytes(key[12:16], "big"))]
        where = "BodySID %d element %s" % (sid, key.hex())
        if kind != 0x51 and any(f.type != I for f in frames):
            rep.error("381-1:8.1", "%s: long GOP video with set kind %02xh, shall use the MPEG Video Descriptor (51h)" % (where, kind))
        check_descriptor(rep, where, items, ul_tags, rate, frames)
    check_index_entries(rep, streams, containers, index_segments)
    return streams
