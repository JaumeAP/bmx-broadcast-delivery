# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Essence side of the delivery profile check (--profile NAME): video bit rate and coding, and Dolby E tracks.

mxf_profile.py compares the header metadata with the profile table; this module reads the essence itself. Dolby E is
looked for as SMPTE ST 337 data bursts (data type 28) in pairs of frame-wrapped 24-bit mono sound tracks. The Dolby E
frame is not decoded here: mxf_dolby_e_metadata.py checks its metadata when an external reader is available.
"""

from mxf_dolby_e_metadata import check_dolby_e_metadata
from mxf_avc import coded_frame_size
from mxf_klv import KIND_TIMELINE_TRACK
from mxf_profile import _non_audio

GC_PICTURE_FRAME, GC_SOUND_FRAME = 0x15, 0x16  # ST 379-1 Table 2 byte 13
SOUND_FRAME_TYPES = (0x01, 0x03)  # ST 382 Table 1 byte 15: Wave frame-wrapped, AES3 frame-wrapped
SAMPLE_RATE = 48000
SAMPLE_BYTES = 3
DATA_TYPE_DOLBY_E = 28  # ST 338

# ST 337 burst preamble words Pa and Pb per word length, left justified in 24 bits, as little endian sample bytes
PREAMBLES = {
    16: (bytes.fromhex("0072f8"), bytes.fromhex("001f4e")),
    20: (bytes.fromhex("20876f"), bytes.fromhex("f0e154")),
    24: (bytes.fromhex("72f896"), bytes.fromhex("1f4ea5")),
}
# RDD 33 Table 4: earliest and latest valid start of a burst after the start of the picture, in microseconds, and the
# ideal position (within 80 microseconds), for Dolby E at 25 frames per second
WINDOW_25 = (450, 1860)
IDEAL_25 = (650, 810)

SEQUENCE_HEADER = b"\x00\x00\x01\xb3"
SEQUENCE_EXTENSION = b"\x00\x00\x01\xb5"
RATE_TOLERANCE = 0.1  # of the measured mean
# A constant bit rate stream may run ahead of or behind its rate by its decoder buffer, which moves the mean of a short file
MPEG2_BUFFER = 47185920  # bits, 422P@HL (ISO/IEC 13818-2 Table 8-14)
LONG_GOP_BUFFER = 200000000  # bits, one second at 200 Mbps

# RDD 32 Tables 3 and 5: Picture Essence Coding (3201h) bytes 9 to 16 of 4:2:2 XAVC 4K
XAVC_LABELS = {"xavc-intra-300": bytes.fromhex("0401020201323001"), "xavc-longgop-200": bytes.fromhex("0401020201316001")}
INTRA_300_MAX_FRAME = 1250304  # RDD 32 Tables C.3 (CBG) and C.4 (VBR, the largest coded frame), slice data and padding
LONG_GOP_MBPS = 200  # RDD 32 Table C.11


def check_profile_essence(rep, profile, sets, klvs, data):
    """The columns video_mbps, video_coding and dolbye_tracks of the profile table row. Findings have the clause 'profile:NAME'."""
    clause = "profile:%s" % profile["profile"]
    rate = _picture_rate(sets)
    if profile.get("video_mbps") is not None:
        _check_bit_rate(rep, clause, profile["video_mbps"], rate, klvs, data)
    if profile.get("video_coding") is not None:
        _check_coding(rep, clause, profile["video_coding"], rate, sets, klvs, data)
    if profile.get("dolbye_tracks") == []:
        _check_no_dolby_e(rep, clause, sets, klvs, data)
    elif profile.get("dolbye_tracks") is not None:
        _check_dolby_e(rep, clause, profile, rate, sets, klvs, data)


def _picture_rate(sets):
    """Pictures per second from the picture descriptor's Sample Rate (3001h), or None."""
    for kind, items in sets:
        raw = items.get(0x3001)
        if kind in (0x28, 0x29, 0x51) and raw is not None and len(raw) == 8:
            num, den = int.from_bytes(raw[:4], "big"), int.from_bytes(raw[4:], "big")
            if num and den:
                return num / den
    return None


def sequence_bit_rate(picture):
    """bit_rate of the MPEG-2 sequence header of a coded picture in bit/s (ISO/IEC 13818-2 6.3.3 and 6.3.5), or None."""
    at = picture.find(SEQUENCE_HEADER)
    if at < 0 or at + 12 > len(picture):
        return None
    value = int.from_bytes(picture[at + 8 : at + 11], "big") >> 6
    ext = picture.find(SEQUENCE_EXTENSION, at)
    if ext >= 0 and ext + 8 <= len(picture) and picture[ext + 4] >> 4 == 1:
        value |= (int.from_bytes(picture[ext + 6 : ext + 8], "big") >> 1 & 0xFFF) << 18
    return value * 400


def _check_bit_rate(rep, clause, mbps, rate, klvs, data):
    """The rate the MPEG-2 sequence headers state, and the mean of the picture elements."""
    wanted = mbps * 1000000
    count = total = 0
    stated = set()
    for _pos, key, vpos, length in klvs:
        if key[:4] == b"\x06\x0e\x2b\x34" and key[4:6] == b"\x01\x02" and key[12] == GC_PICTURE_FRAME:
            count += 1
            total += length
            stated.add(sequence_bit_rate(data[vpos : vpos + min(length, 256)]))
    stated.discard(None)
    if not stated:
        rep.error(clause, "no MPEG-2 sequence header in the picture essence, the profile takes MPEG-2 at %d Mbps" % mbps)
        return
    for value in sorted(stated - {wanted}):
        rep.error(clause, "MPEG-2 sequence header states %.3f Mbps, the profile takes %d" % (value / 1e6, mbps))
    if rate is None:
        return
    mean = total * 8 * rate / count
    if abs(mean - wanted) > wanted * RATE_TOLERANCE + MPEG2_BUFFER * rate / count:
        rep.error(clause, "video essence runs at %.1f Mbps on average, the profile takes %d" % (mean / 1e6, mbps))


def _check_coding(rep, clause, codings, rate, sets, klvs, data):
    """The Picture Essence Coding label, and what tells the class: the largest frame (Intra) or the mean rate (Long GOP)."""
    labels = [bytes(items.get(0x3201, b"")[8:]) for kind, items in sets if kind in (0x28, 0x29, 0x51)]
    found = [name for name in codings if XAVC_LABELS[name] in labels]
    if not found:
        rep.error(clause, "Picture Essence Coding %s, the profile takes %s" % (
            " and ".join(label.hex() or "absent" for label in labels) or "absent", " or ".join(codings)))
        return
    elements = [(vpos, length) for _pos, key, vpos, length in klvs
                if key[:4] == b"\x06\x0e\x2b\x34" and key[4:6] == b"\x01\x02" and key[12] == GC_PICTURE_FRAME]
    if found[0] == "xavc-intra-300":
        # An element without slice data is not a picture of this coding: all of it counts
        largest = max((coded_frame_size(data, vpos, vpos + length) or length for vpos, length in elements), default=0)
        if largest > INTRA_300_MAX_FRAME:
            rep.error(clause, "a picture of %d bytes of slice data and padding, XAVC Intra Class 300 takes at most %d (RDD 32 Table C.4)" % (
                largest, INTRA_300_MAX_FRAME))
    elif rate is not None and elements:
        mean = sum(length for _, length in elements) * 8 * rate / len(elements) / 1e6
        if mean > LONG_GOP_MBPS * (1 + RATE_TOLERANCE) + LONG_GOP_BUFFER / 1e6 * rate / len(elements):
            rep.error(clause, "video essence runs at %.1f Mbps on average, XAVC Long GOP 200 takes at most %d" % (mean, LONG_GOP_MBPS))
        else:
            rep.info(clause, "XAVC Long GOP video at %.1f Mbps on average" % mean)


def _sound_tracks(sets):
    """[(essence element number bytes, descriptor set)] of the sound tracks in Track Number order. The descriptor is found
    with its Linked Track ID (3006h) and the Track ID and Track Number (4801h, 4804h) of the File Package."""
    numbers = {}
    for kind, items in sets:
        number = items.get(0x4804)
        if kind == KIND_TIMELINE_TRACK and number is not None and len(number) == 4 and number[0] == GC_SOUND_FRAME:
            numbers[items.get(0x4801)] = number
    tracks = [(numbers[items[0x3006]], kind, items) for kind, items in sets
              if kind in (0x42, 0x47, 0x48) and items.get(0x3006) in numbers]
    return sorted(tracks, key=lambda track: track[0][3])


def _find_burst(first, second):
    """(sample index, word length) of the first Dolby E burst (ST 337, data type 28) of a pair of mono elements, or None."""
    best = None
    for width, (pa, pb) in PREAMBLES.items():
        at = first.find(pa)
        while at >= 0 and (best is None or at < best[0] * SAMPLE_BYTES):
            # Pc is a 16-bit value in the most significant bits of its word, for every word length; bits 0 to 4 are the data type
            pc = first[at + SAMPLE_BYTES : at + 2 * SAMPLE_BYTES]
            if at % SAMPLE_BYTES == 0 and second[at : at + SAMPLE_BYTES] == pb and len(pc) == SAMPLE_BYTES \
                    and pc[1] & 0x1F == DATA_TYPE_DOLBY_E:
                best = (at // SAMPLE_BYTES, width)
                break
            at = first.find(pa, at + 1)
    return best


class _Pair:
    """What the essence of two consecutive tracks holds."""

    def __init__(self):
        self.silent = True
        self.bursts = 0
        self.missing = []  # Dolby E frame periods with no Dolby E burst
        self.outside = []  # (picture, microseconds) of the bursts outside the window
        self.far = 0  # bursts in the window, more than 80 microseconds from the ideal position
        self.second_picture = []  # pictures of the bursts that start in the second picture of a period
        self.widths = set()

    def feed(self, picture, per_frame, first, second):
        if self.silent and (first.count(0) != len(first) or second.count(0) != len(second)):
            self.silent = False
        burst = _find_burst(first, second)
        if picture % per_frame:
            if burst is not None:
                self.second_picture.append(picture)
            return
        if burst is None:
            self.missing.append(picture)
            return
        self.bursts += 1
        self.widths.add(burst[1])
        start = burst[0] * 1000000 / SAMPLE_RATE
        if not WINDOW_25[0] <= start <= WINDOW_25[1]:
            self.outside.append((picture, start))
        elif not IDEAL_25[0] <= start <= IDEAL_25[1]:
            self.far += 1

    @property
    def dolby_e(self):
        return bool(self.bursts or self.second_picture)


class _UnreadableSound(Exception):
    """A sound element that is not frame-wrapped 24-bit mono."""


def _pair_elements(tracks, klvs, data):
    """(index of the first track, first element, second element) of the tracks 1-2, 3-4 and so on, in file order."""
    numbers = {number: index for index, (number, _kind, _items) in enumerate(tracks)}
    paired = len(tracks) - len(tracks) % 2
    waiting = {}
    for _pos, key, vpos, length in klvs:
        index = numbers.get(key[12:16])
        if index is None or key[4:6] != b"\x01\x02" or index >= paired:
            continue
        if key[14] not in SOUND_FRAME_TYPES or length % SAMPLE_BYTES:
            raise _UnreadableSound
        element = data[vpos : vpos + length]
        first = index - index % 2
        if index == first:
            waiting[first] = element
        else:
            yield first, waiting.pop(first, b""), element


def _read_pairs(tracks, klvs, data, per_frame):
    """{index of the first track: _Pair} of the tracks 1-2, 3-4 and so on, and whether every element could be read."""
    pairs = {index: _Pair() for index in range(0, len(tracks) - 1, 2)}
    pictures = dict.fromkeys(pairs, 0)
    try:
        for first, element, other in _pair_elements(tracks, klvs, data):
            pairs[first].feed(pictures[first], per_frame, element, other)
            pictures[first] += 1
    except _UnreadableSound:
        return pairs, False
    return pairs, True


def _name(first):
    return "tracks %d-%d" % (first + 1, first + 2)


def _expand(layout):
    """'3-8' as the set of track indexes 2 to 7."""
    low, high = (int(v) for v in layout.split("-"))
    return set(range(low - 1, high))


def _check_dolby_e(rep, clause, profile, rate, sets, klvs, data):
    per_frame = {25: 1, 50: 2}.get(rate)
    if per_frame is None:
        rep.error(clause, "Dolby E at 25 frames per second does not fit pictures at %s per second" % rate)
        return
    tracks = _sound_tracks(sets)
    pairs, readable = _read_pairs(tracks, klvs, data, per_frame)
    if not readable:
        rep.error(clause, "sound essence is not frame-wrapped 24-bit mono: the Dolby E tracks cannot be read")
        return
    marked = {i for i, (_number, kind, items) in enumerate(tracks) if kind == 0x47 and _non_audio(items)}
    silent = {i for first, pair in pairs.items() if pair.silent for i in (first, first + 1)}
    # RTVE 1.3 and 2.3: a track may be empty, so a layout holds when what is not marked in it is silent
    layouts = [_expand(layout) for layout in profile["dolbye_tracks"]]
    if not any(marked <= layout and layout - marked <= silent for layout in layouts):
        rep.error(clause, "tracks marked as non-audio (Dolby E): %s, the profile takes %s" % (
            ",".join(str(i + 1) for i in sorted(marked)) or "none", " or ".join(profile["dolbye_tracks"])))
    for first, pair in sorted(pairs.items()):
        _check_pair(rep, clause, profile, _name(first), pair, bool({first, first + 1} & marked))


def check_dolby_e(rep, profile, sets, klvs, data):
    """The metadata of the Dolby E pairs: those marked as non-audio, and those the profile (None without one) has a rule for."""
    tracks = _sound_tracks(sets)
    rules = (profile or {}).get("dolbye_metadata") or {}
    pairs = []
    for index in range(0, len(tracks) - 1, 2):
        marked = any(kind == 0x47 and _non_audio(items) for _number, kind, items in tracks[index : index + 2])

        def elements(wanted=index):
            return ((first, second) for at, first, second in _pair_elements(tracks, klvs, data) if at == wanted)

        try:
            if (marked or index in rules) and any(_find_burst(first, second) for first, second in elements()):
                pairs.append((_name(index), rules.get(index), elements))
        except _UnreadableSound:
            return
    rate = _picture_rate(sets)
    if rate is not None and rate > 30:
        rate /= 2  # RDD 19: Dolby E runs at half the rate of 50, 59.94 and 60 pictures per second
    check_dolby_e_metadata(rep, rate, "profile:%s" % profile["profile"] if profile else None, pairs)


def _check_no_dolby_e(rep, clause, sets, klvs, data):
    """Every sound track is PCM: none is marked as non-audio, and no pair carries Dolby E."""
    tracks = _sound_tracks(sets)
    marked = [i + 1 for i, (_number, kind, items) in enumerate(tracks) if kind == 0x47 and _non_audio(items)]
    if marked:
        rep.error(clause, "tracks marked as non-audio: %s, the profile takes PCM only" % ",".join(str(i) for i in marked))
    pairs, readable = _read_pairs(tracks, klvs, data, 1)
    if not readable:
        rep.info(clause, "sound essence is not frame-wrapped 24-bit mono: Dolby E is not looked for")
        return
    for first, pair in sorted(pairs.items()):
        if pair.dolby_e:
            rep.error(clause, "%s carry Dolby E, the profile takes PCM only" % _name(first))


def _check_pair(rep, clause, profile, name, pair, marked):
    if not marked:
        if pair.dolby_e:
            rep.error(clause, "%s carry Dolby E and are not marked as non-audio (ST 337 6.2)" % name)
        return
    if pair.silent:
        rep.info(clause, "%s are marked as Dolby E and are silent" % name)
        return
    if not pair.dolby_e:
        rep.error(clause, "%s are marked as Dolby E and carry none (no ST 337 burst of data type 28)" % name)
        return
    if pair.second_picture:
        rep.error(clause, "%s: %d Dolby E bursts start in the second picture of their pair, the first in picture %d (RDD 19)" % (
            name, len(pair.second_picture), pair.second_picture[0]))
    if pair.missing:
        rep.error(clause, "%s: %d Dolby E frames have no burst, the first at picture %d" % (name, len(pair.missing), pair.missing[0]))
    if pair.outside:
        rep.error(clause, "%s: %d Dolby E bursts are not aligned with the picture, the first in picture %d at %d microseconds; RDD 33 Table 4 takes %d to %d" % (
            (name, len(pair.outside), pair.outside[0][0], round(pair.outside[0][1])) + WINDOW_25))
    if pair.far:
        rep.warn(clause, "%s: %d Dolby E bursts are more than 80 microseconds from the ideal position of RDD 33 Table 4" % (name, pair.far))
    wanted = profile.get("dolbye_bits")
    if wanted is not None and pair.widths - {wanted}:
        rep.error(clause, "%s: Dolby E bursts of %s bits, the profile takes %d" % (
            name, ",".join(str(w) for w in sorted(pair.widths)), wanted))
