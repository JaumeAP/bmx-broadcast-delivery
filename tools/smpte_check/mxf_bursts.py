# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The data bursts of SMPTE ST 337 and the data types of SMPTE ST 338 in the sound of an MXF file, for mxf_smpte_check.py.

The sound is read from the first element to the last one, in pairs of channels as they are in an AES3 interface. The bursts
use both subframes of a frame (frame mode) or one channel (subframe mode), with words of 16, 20 or 24 bits."""

from collections import namedtuple

from mxf_ed2 import block_words
from mxf_klv import *  # noqa: F401,F403
from mxf_sdticp import Faults
from mxf_st337 import _pairs, _read, CHUNK_FRAMES
from mxf_structure import _int_item
from mxf_tech3250 import AES3_ELEMENT, crcc, is_ard_crcc
from mxf_wave import IN_AES3, KIND_AES3, audio_rate, has_samples, is_pcm, sample_bytes, sound_elements

MODES = (16, 20, 24)  # Table 8: data_mode 0 to 2
SYNC = {16: (0xF872, 0x4E1F), 20: (0x6F872, 0x54E1F), 24: (0x96F872, 0xA54E1F)}  # Table 6
SPACING = 4096  # 7.4
TIME_STAMP, DOLBY_E, EXTENDED = 2, 28, 31
TIME_STAMP_STREAM = 7
RESERVED_TYPES = (8, 9, *range(12, 16), *range(18, 24), 25)  # ST 338 Table 1
DATA_TYPES = {0: "null data", 1: "AC-3", 2: "time stamp", 3: "pause", 4: "MPEG-1 Layer I", 5: "MPEG Layer II or III", 6: "MPEG-2 with extension",
              7: "MPEG-2 AAC", 10: "MPEG-4 AAC", 11: "MPEG-4 HE-AAC", 16: "Enhanced AC-3", 17: "DTS", 24: "AC-4", 26: "V sync", 27: "KLV data",
              28: "Dolby E", 29: "captioning", 30: "user defined", 31: "extended"}
EXTENDED_TYPES = {1: "Serial ADM"}  # ST 338 Table 2 with Amendment 1:2019
DETECTION_FRAMES = 1 << 17  # a PCM channel is searched for bursts up to here

# at: AES3 frame of Pa from the start of the sound. bits: data mode. type, dependent, stream, error: fields of Pc.
# length: length_code. words: subframes of the preamble and the payload. first: the first payload words. block: words of the ED2
# metadata block that ends the payload of a Dolby E burst
Burst = namedtuple("Burst", "at bits type dependent stream error length words first block", defaults=(0,))
# One channel of the sound: where it is, bytes of a sample, function: () -> (samples of consecutive parts), its different channel
# status words, the file says that it is data, data type of its ST 338 label or None, Audio Sampling Rate or None
Channel = namedtuple("Channel", "where width parts statuses marked label rate")


class Stream:
    """The bursts in a sequence of subframe samples: of one channel, or of the two in turn (frame mode)."""

    def __init__(self, width, step, faults):
        self.width, self.step, self.faults = width, step, faults  # step: subframes of a frame that the data uses
        self.buffer, self.base = b"", 0  # base: subframe number of the start of the buffer, a multiple of step
        self.history = b""  # the four subframes before the buffer
        self.bursts, self.marks = [], []  # marks: for each burst, it starts with the extended sync code
        self.stray, self.leading = 0, False
        self.cut = False

    def feed(self, samples, last=False):
        self.buffer += samples
        at, hits = 0, {}
        while True:
            hit = self._sync(at, hits)
            if hit is None:
                keep = 0 if last else 2 * self.width * self.step
                end = max(at, (len(self.buffer) - keep) // (self.width * self.step) * self.width * self.step)
                self._gap(self.buffer[at:end])
                return self._drop(end)
            start, bits = hit
            words = self._words(start, 10, bits)
            payload = -(-(words[3] or 0) // bits) if len(words) > 3 else 0
            end = start + -(-(4 + payload) // self.step) * self.step * self.width
            follow = self._next_code(start + 4 * self.width, min(end, len(self.buffer))) if len(words) > 3 else None
            if follow is not None:
                self.faults.add("error", "337:7.2.5", len(self.bursts), "length_code %d goes past the start of the next burst" % words[3])
                end = follow
            if len(words) < 4 or end > len(self.buffer):
                self._gap(self.buffer[at:start])
                self.cut = last
                return self._drop(start if not last else len(self.buffer))
            self._gap(self.buffer[at:start])
            self._burst(start, bits, words, payload, end)
            at = end

    def _drop(self, end):
        self.history = (self.history + self.buffer[max(0, end - 4 * self.width) : end])[-4 * self.width :]
        self.base += end // self.width
        self.buffer = self.buffer[end:]

    def _sync(self, at, hits):
        """(byte offset, data mode) of the next Pa and Pb from the byte offset at. hits: the next place of each mode, kept."""
        for bits in MODES[: 1 if self.width == 2 else 3]:
            if bits not in hits or (hits[bits] is not None and hits[bits] < at):
                hits[bits] = self._find(at, bits)
        found = [(place, bits) for bits, place in hits.items() if place is not None]
        return min(found) if found else None

    def _next_code(self, at, end):
        """The first extended sync code (four subframes of zeros, Pa and Pb) that starts between two byte offsets."""
        hits = {}
        while True:
            hit = self._sync(at, hits)
            if hit is None or hit[0] >= end:
                return None
            if hit[0] >= at + 4 * self.width and self._zeros(self.buffer[hit[0] - 4 * self.width : hit[0]]):
                return hit[0]
            hits[hit[1]] = self._find(hit[0] + self.width * self.step, hit[1])

    def _zeros(self, samples):
        """Whether time slots 8 to 27 are zero."""
        return not any(b & (0xF0 if self.width == 3 and i % 3 == 0 else 0xFF) for i, b in enumerate(samples))

    def _find(self, at, bits):
        width, stride = self.width, self.width * self.step
        pa = (SYNC[bits][0] << 8 * width - bits).to_bytes(width, "little")
        low = 1 if width == 3 and bits < 24 else 0  # the lowest byte may have bits that the mode does not use
        place = self.buffer.find(pa[low:], at + low)
        while place >= 0:
            start = place - low
            if start % stride == 0 and tuple(self._words(start, 2, bits)) == SYNC[bits]:
                return start
            place = self.buffer.find(pa[low:], place + 1)
        return None

    def _word(self, at, bits):
        return int.from_bytes(self.buffer[at : at + self.width], "little") >> 8 * self.width - bits

    def _words(self, start, count, bits):
        return [self._word(start + n * self.width, bits) for n in range(count) if start + (n + 1) * self.width <= len(self.buffer)]

    def _gap(self, samples):
        if samples.count(0) != len(samples):
            if self.bursts:
                self.stray += 1
            else:
                self.leading = True

    def _burst(self, start, bits, words, payload, end):
        n, shift = len(self.bursts), bits - 16
        info, length = words[2] >> shift, words[3]
        block = block_words(self.buffer[start + 4 * self.width : start + (4 + payload) * self.width], self.width, bits) if info & 31 == DOLBY_E else 0
        burst = Burst((self.base + start // self.width) // self.step, bits, info & 31, info >> 8 & 31, info >> 13, info >> 7 & 1, length,
                      4 + payload, words[4 : 4 + payload], block)
        before = (self.history + self.buffer[max(0, start - 4 * self.width) : start])[-4 * self.width :]
        self.marks.append(len(before) < 4 * self.width or self._zeros(before))
        self.bursts.append(burst)
        for level, clause, text in _burst_faults(burst, words, self.buffer[start:end], self.width):
            self.faults.add(level, clause, n, text)

    def spacing_fault(self):
        """7.4: whether 4096 frames in a row have a burst and none that starts with the extended sync code."""
        total = self.base // self.step
        marked = [-1] + [b.at for b, mark in zip(self.bursts, self.marks) if mark] + [total]
        others = [b for b, mark in zip(self.bursts, self.marks) if not mark]
        place = 0
        for b in others:
            while marked[place + 1] <= b.at:
                place += 1
            if marked[place + 1] - marked[place] > SPACING:
                return True
        return False


def _burst_faults(burst, words, samples, width):
    """[(level, clause, text)] of one burst. words: Pa to the first payload words. samples: its subframes."""
    out = []
    data_mode, reserved = words[2] >> burst.bits - 16 >> 5 & 3, words[2] & (1 << burst.bits - 16) - 1
    if data_mode == 3 or MODES[data_mode] != burst.bits:
        out.append(("error", "337:7.2.4.3", "data_mode %d in a burst with a preamble of %d bits" % (data_mode, burst.bits)))
    if reserved:
        out.append(("error", "337:7.2.4.1", "reserved bits of burst_info are not zero"))
    if burst.error:
        out.append(("warn", "337:7.2.4.4", "the error_flag says that the data may have errors"))
    if (burst.type == TIME_STAMP) != (burst.stream == TIME_STAMP_STREAM):
        out.append(("error", "337:7.2.4.6", "data_type %d with data_stream_number %d, number 7 is for the time stamps" % (burst.type, burst.stream)))
    if burst.type == EXTENDED and burst.length < 2 * burst.bits:
        out.append(("error", "337:7.2.1", "data_type 31 without the six subframe preamble"))
    elif burst.type == EXTENDED:
        extended = burst.first[0]
        if extended > 0xFFFF:
            out.append(("error", "337:7.2.1", "the high bits of extended_data_type are not zero"))
        elif extended not in EXTENDED_TYPES:
            out.append(("error", "338:5", "extended_data_type %04Xh is %s" % (extended, "forbidden" if extended in SYNC[16] else "reserved")))
    if burst.type in RESERVED_TYPES:
        out.append(("error", "338:4", "data_type %d is reserved" % burst.type))
    if width == 3 and burst.bits < 24:
        low = samples[::3]
        unused = 0xFF if burst.bits == 16 else 0x0F
        if any(v & (0xF0 if unused == 0xFF else 0) for v in low[:4]):
            out.append(("error", "337:7.2.1", "time slots 8 to 11 of the preamble are not zero"))
        elif any(v & 0x0F for v in low[:4]):
            out.append(("warn", "337:7.2.1", "time slots 4 to 7 of the preamble are not zero, they should be"))
        if any(v & unused for v in set(low[4 : burst.words])):
            out.append(("error", "337:7.2.4.3", "unused time slots of the payload are not zero"))
    tail = samples[4 * width + burst.length // burst.bits * width :]
    rest = burst.length % burst.bits
    if rest and tail:
        last = int.from_bytes(tail[:width], "little") >> 8 * width - burst.bits
        if last & (1 << burst.bits - rest) - 1:
            out.append(("error", "337:7.3", "unused bits after the end of the payload are not zero"))
            return out
        tail = tail[width:]
    if tail.count(0) != len(tail):
        out.append(("error", "337:7.3", "unused bits after the end of the payload are not zero"))
    return out


# --- The channels of the file


def _sound_channels(containers, headers, descriptors, data):
    """[(Channel, Channel or None)]: the pairs of the Wave and AES3 elements."""
    sounds = [s for s in sound_elements(containers, headers, descriptors)
              if s.items is not None and has_samples(s.items) and sample_bytes(s.items) in (2, 3) and _int_item(s.items, 0x3D0A, ">H", 2)]
    for a, channel_a, b, channel_b in _pairs(sounds):
        yield sound_channel(a, channel_a, data), sound_channel(b, channel_b, data) if b is not None else None


def sound_channel(sound, channel, data):
    items = sound.items
    width, block = sample_bytes(items), _int_item(items, 0x3D0A, ">H", 2)
    raw = items.get(0x3D11, b"") if sound.kind == KIND_AES3 else b""
    entry = raw[8 + 24 * channel : 32 + 24 * channel] or raw[8:32]
    statuses = [bytes(entry)] if len(entry) == 24 and any(entry) else []

    def parts():
        for n, e in enumerate(sound.elements):
            for start in range(0, e.length // block, CHUNK_FRAMES):
                yield _read(sound, n, channel, start, data)
    label = items.get(0x3D06, b"")
    kind = label[14] if label[8:13] == IN_AES3 and label[13] == 2 else None
    return Channel("%s, channel %d" % (sound.where, channel + 1), width, parts, statuses, not is_pcm(items) or _says_data(statuses), kind, audio_rate(items))


def _says_data(statuses):
    return any(s[0] & 3 == 3 for s in statuses)


def _d10_channels(containers, d10_statuses, data):
    """The pairs of the 8-channel AES3 elements (ST 331 7.1). d10_statuses: (BodySID, channel) -> channel status words."""
    for sid, packages in containers.items():
        elements = [e for p in packages for e in p.elements if e.key[12] == 0x06 and e.key[14] == AES3_ELEMENT and e.length > 4]
        valid = data[elements[0].vpos + 3] if elements else 0
        for c in range(0, 8, 2):
            if valid >> c & 3:
                yield tuple(Channel("BodySID %d, 8-channel AES3, channel %d" % (sid, n + 1), 3, _d10_parts(elements, n, data), statuses,
                                    _says_data(statuses), None, 48000) for n in (c, c + 1) for statuses in [list(d10_statuses.get((sid, n), ()))])


def _d10_parts(elements, channel, data):
    def parts():
        for e in elements:
            raw = bytes(data[e.vpos + 4 : e.vpos + e.length])
            planes = [raw[4 * channel + k :: 32] for k in range(4)]
            count = len(planes[3])
            words = bytearray(4 * count)
            for k in range(4):
                words[k::4] = planes[k][:count]
            shifted = (int.from_bytes(words, "little") >> 4).to_bytes(4 * count, "little")
            out = bytearray(3 * count)
            for k in range(3):
                out[k::3] = shifted[k::4]
            yield bytes(out)
    return parts


def _interleave(a, b, width):
    count = min(len(a), len(b)) // width
    out = bytearray(2 * count * width)
    for k in range(width):
        out[k :: 2 * width] = a[k::width][:count]
        out[width + k :: 2 * width] = b[k::width][:count]
    return bytes(out)


def _detect(pair):
    """'frame', 'subframe' or None: the way of the first burst of the pair. A pair of PCM channels is not read to its end."""
    a, b = pair
    marked = a.marked or (b is not None and b.marked)
    seen, silent = 0, True
    for first, second in zip(a.parts(), b.parts() if b is not None else iter(lambda: b"", None)):
        silent = silent and first.count(0) == len(first) and second.count(0) == len(second)
        tries = [("subframe", first, a.width, 1)]
        if b is not None:
            tries += [("subframe", second, b.width, 1)] + ([("frame", _interleave(first, second, a.width), a.width, 2)] if a.width == b.width else [])
        for way, samples, width, step in tries:
            stream = Stream(width, step, None)
            stream.buffer = samples
            if stream._sync(0, {}) is not None:
                return way, silent
        seen += len(first) // a.width
        if not marked and seen >= DETECTION_FRAMES:
            break
    return None, silent


def check_bursts(rep, containers, headers, descriptors, d10_statuses, data):
    """[(names of the channels, Stream)] of the sound that has bursts, for the documents of the data types."""
    found = []
    for pair in [*_sound_channels(containers, headers, descriptors, data), *_d10_channels(containers, d10_statuses, data)]:
        way, silent = _detect(pair)
        channels = [c for c in pair if c is not None]
        if way is None:
            for c in channels:
                if c.marked:
                    _check_status(rep, c, None)
                    if not silent:
                        _no_burst(rep, c)
            continue
        groups = [channels] if way == "frame" else [[c] for c in channels]
        for group in groups:
            stream = _read_stream(rep, group)
            if stream is not None:
                found.append((group, stream))
    return found


def _no_burst(rep, channel):
    """The Sound Essence Coding of ST 338 says that the data is ST 337. The non-audio mark alone may be for other data."""
    (rep.error if channel.label is not None else rep.warn)(
        "337:7.1", "%s: marked as data, and it has samples and no data burst" % channel.where)


def _read_stream(rep, group):
    where = group[0].where + (" and the next one" if len(group) == 2 else "")
    faults = Faults(where + ", burst")
    stream = Stream(group[0].width, len(group), faults)
    for parts in zip(*(c.parts() for c in group)):
        stream.feed(parts[0] if len(parts) == 1 else _interleave(*parts, group[0].width))
    stream.feed(b"", last=True)
    if stream.cut:
        rep.warn("337:7.1", "%s: the sound ends inside a burst" % where)
    if not stream.bursts:
        if group[0].marked and stream.leading:
            _no_burst(rep, group[0])
        return None  # the other channel of a pair in subframe mode, with PCM
    if stream.stray:
        rep.error("337:6.1", "%s: subframes between the bursts are not zero, in %d places" % (where, stream.stray))
    if stream.leading:
        rep.warn("337:7.1", "%s: the sound starts with data that belongs to no burst" % where)
    if not any(b.stream == 0 for b in stream.bursts):
        rep.error("337:7.2.4.6", "%s: no burst with data_stream_number 0, one stream shall have it" % where)
    if stream.spacing_fault():
        rep.error("337:7.4", "%s: more than 4096 frames with bursts, none of them after four subframes of zeros" % where)
    faults.finish(rep)
    kinds = sorted({(b.type, b.bits, b.stream) for b in stream.bursts})
    for c in group:
        _check_status(rep, c, max(b.bits for b in stream.bursts))
        if c.label is not None and c.label not in [k[0] for k in kinds]:
            rep.error("338:4", "%s: the Sound Essence Coding is of data type %d, the bursts are of %s" % (
                c.where, c.label, ", ".join(str(t) for t in sorted({k[0] for k in kinds}))))
    rep.info("337:7", "%s: %d bursts in %s mode" % (where, len(stream.bursts), "frame" if len(group) == 2 else "subframe"))
    for kind, bits, number in kinds:
        rep.info("338:4", "%s: data type %d (%s) of %d bits, stream %d" % (where, kind, DATA_TYPES.get(kind, "reserved"), bits, number))
    return stream


def _check_status(rep, channel, bits):
    """6.2: the channel status of a channel with data. bits: the longest data word, None when there are no bursts."""
    faults = Faults(channel.where + ", channel status")
    for n, status in enumerate(channel.statuses):
        for level, text in _status_faults(rep, status, bits):
            faults.add(level, "337:6.2", n, text)
    faults.finish(rep)


def _status_faults(rep, status, bits):
    faults = []
    if not status[0] & 1:
        return [("error", "byte 0 bit 0 is 0, shall be 1 (professional use)")]
    if not status[0] & 2:
        faults.append("byte 0 bit 1 is 0, shall be 1 (non-audio)")
    if status[0] >> 2 & 7:
        faults.append("byte 0 bits 2 to 4 are not zero")
    if status[1] & 15:
        faults.append("byte 1 bits 0 to 3 are not zero")
    if status[2] >> 6:
        faults.append("byte 2 bits 6 and 7 are not zero")
    longest, said = (24 if status[2] & 7 == 4 else 20), {4: 1, 2: 2, 6: 3, 1: 4, 5: 0}.get(status[2] >> 3 & 7)
    if bits is not None and (longest < bits or (said is not None and longest - said != bits)):
        faults.append("byte 2 gives words of %s bits, the data mode is of %d" % ("at most %d" % longest if said is None else longest - said, bits))
    if is_ard_crcc(status) and status[23] != crcc(status):
        rep.departures["ST 337"] = "the CRCC of the channel status is the one that ARD_ZDF_HDF01a gives"
    elif status[23] != crcc(status):
        faults.append("byte 23 is not a valid CRCC")
    advice = ["bytes 3 to 22 are not zero, they should be"] if any(status[3:23]) else []
    return [("error", text) for text in faults] + [("warn", text) for text in advice]
