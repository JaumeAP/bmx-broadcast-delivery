# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 339 time stamps and V-sync bursts in ST 337 data, as SMPTE ST 382 section 8 and Annex F map them to the Header
Metadata, for mxf_smpte_check.py. Bursts of the 20-bit and 24-bit modes are not read: neither of the two may use them."""

import struct
from collections import namedtuple

from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items, _ul
from mxf_structure import _int_item

UL_LINKED_TIMECODE = _ul("060e2b34.01010105.04020501.07000000")
UL_STREAM_NUMBER = _ul("060e2b34.01010105.04020501.08000000")
PA, PB = 0xF872, 0x4E1F  # ST 337, 16-bit mode, which both bursts use (ST 339 5.1 and 7.1)
TIME_STAMP, UTILITY = 2, 26
NO_DELAY = -0x8000
NO_TIMECODE = 1 << 6  # flag f2 of word 5: words 0 to 5 are not defined
CHUNK_FRAMES = 1 << 20  # read at once

# at: AES3 frame of the word Pa in the element. type, dependent, stream: fields of Pc. payload: the words after Pd
Burst = namedtuple("Burst", "at type dependent stream payload")


def bursts(first, second, width):
    """The 16-bit mode bursts of a pair of subframes, each one a bytes object of samples of width bytes. The words go from one
    subframe to the other (frame mode); with second None, all in the first (subframe mode)."""
    word = bytes(width - 2) + struct.pack("<H", PA)
    at = first.find(word)
    while at >= 0:
        frame, rest = divmod(at, width)
        if rest == 0:
            def read(n):
                source, where = (first, frame + n) if second is None else ((first, second)[n % 2], frame + n // 2)
                raw = source[where * width + width - 2 : where * width + width]
                return struct.unpack("<H", raw)[0] if len(raw) == 2 else 0
            if read(1) == PB:
                info, size = read(2), read(3)
                yield Burst(frame, info & 31, info >> 8 & 31, info >> 13, [read(4 + n) for n in range(min(size // 16, 9))])
        at = first.find(word, at + 1)


def _pairs(sounds):
    """[(Sound, its subframe, Sound or None, its subframe)]: the AES3 pairs in the elements of several channels, or in two
    elements of one channel. A channel that is left over is alone, with None."""
    single = []
    for sound in sounds:
        width = (_int_item(sound.items, 0x3D01, ">I", 4) + 7) // 8
        channels = _int_item(sound.items, 0x3D0A, ">H", 2) // width if width else 0
        if width < 2:
            continue
        if channels == 1:
            single.append((sound, 0))
            continue
        yield from ((sound, n, sound, n + 1) for n in range(0, channels - 1, 2))
    if len(single) % 2:
        single.append((None, None))
    for a, b in zip(single[::2], single[1::2]):
        yield a + b


def _read(sound, n, channel, start, data):
    """The samples of a channel of element n, from the frame start."""
    width, block = (_int_item(sound.items, 0x3D01, ">I", 4) + 7) // 8, _int_item(sound.items, 0x3D0A, ">H", 2)
    e = sound.elements[n]
    raw = bytes(data[e.vpos + start * block : min(e.vpos + (start + CHUNK_FRAMES) * block, e.vpos + e.length)])
    if block == width:
        return raw
    out = bytearray(len(raw) // block * width)
    for i in range(width):
        out[i::width] = raw[channel * width + i :: block][: len(out) // width]
    return bytes(out)


def _pair_bursts(pair, data):
    """(element number, frames in the element, Burst) of a pair."""
    a, channel_a, b, channel_b = pair
    width, block = (_int_item(a.items, 0x3D01, ">I", 4) + 7) // 8, _int_item(a.items, 0x3D0A, ">H", 2)
    for n in range(len(a.elements) if b is None else min(len(a.elements), len(b.elements))):
        frames = a.elements[n].length // block
        for start in range(0, frames, CHUNK_FRAMES):
            first, second = _read(a, n, channel_a, start, data), _read(b, n, channel_b, start, data) if b is not None else None
            for samples in ((first, None),) if second is None else ((first, second), (first, None), (second, None)):
                for burst in bursts(*samples, width):
                    yield n, frames, burst._replace(at=start + burst.at)


def check_st339(rep, ul_tags, headers, sounds, data):
    """sounds: the Sounds (mxf_wave.py) that carry data."""
    for pair in _pairs(sounds):
        sound = pair[0]
        stamp, aligned, streams = None, {}, set()
        for n, frames, burst in _pair_bursts(pair, data):
            streams.add(burst.stream)
            if burst.type == TIME_STAMP and burst.stream == 7:
                stamp = stamp or burst
            elif burst.type == UTILITY and not burst.dependent & 16:
                aligned[n] = aligned.get(n, False) or burst.at <= 1 or burst.at >= frames - 1
        wrong = [n for n, ok in sorted(aligned.items()) if not ok]
        if wrong and sound.key[14] in (0x01, 0x03):
            rep.error("382:8", "%s: %d elements do not start at their V-sync burst, the first one is element %d" % (sound.where, len(wrong), wrong[0]))
        described = _Items(sound.items, ul_tags).get(UL_STREAM_NUMBER)
        if streams and described is not None and len(described) == 1 and described[0] not in streams:
            rep.error("382:F.1", "%s: ST 337 Data Stream Number %d, the data streams found are %s" % (sound.where, described[0], sorted(streams)))
        if stamp is not None:
            _check_stamp(rep, sound, stamp, headers[sound.body_sid].timecodes if sound.body_sid in headers else [], ul_tags)


def _check_stamp(rep, sound, stamp, timecodes, ul_tags):
    """8: a Timecode Track for the time stamps, and their offset in the Origin of the Sound Track. F.1: the link to the Track."""
    words = stamp.payload
    timecode = len(words) > 5 and not words[5] & NO_TIMECODE
    if timecode and not timecodes:
        rep.warn("382:8", "%s: ST 339 time stamps, the File Package should have a Timecode Track for them" % sound.where)
    if timecode and len(timecodes) > 1 and sound.kind == 0x47 and _Items(sound.items, ul_tags).get(UL_LINKED_TIMECODE) is None:
        rep.error("382:F.1", "%s: ST 339 time stamps and %d Timecode Tracks, the descriptor shall have the Linked Timecode Track ID" % (sound.where, len(timecodes)))
    offset = words[4] if timecode else 0
    delay = struct.unpack(">h", struct.pack(">H", words[8]))[0] if len(words) > 8 else NO_DELAY
    offset += 0 if delay == NO_DELAY else delay
    raw = sound.items.get(0x3D03)
    if sound.track is None or not sound.track.rate or raw is None or len(raw) != 8 or 0 in struct.unpack(">ii", raw):
        return
    num, den = struct.unpack(">ii", raw)
    wanted = offset * sound.track.rate * den / num
    if abs((sound.track.origin or 0) - wanted) >= 1:
        rep.error("382:8", "%s: Track Origin %s, the first ST 339 time stamp gives %s Edit Units (sample number and delay, %d samples)" % (
            sound.where, sound.track.origin, float(round(wanted, 3)), offset))
