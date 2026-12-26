# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""AES3 and Broadcast Wave sound in the Generic Container (SMPTE ST 382), for mxf_smpte_check.py: labels, elements, samples and
the Wave and AES3 Audio Essence Descriptors. The peak envelope, the physical descriptor and the unknown chunks are in
mxf_wave_chunks.py, the ST 339 time stamps in mxf_st337.py."""

import struct
from collections import namedtuple
from fractions import Fraction

from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items
from mxf_st337 import UL_LINKED_TIMECODE, UL_STREAM_NUMBER, check_st339
from mxf_structure import Model, _int_item, batch_refs
from mxf_wave_chunks import CHUNK_KINDS, UNKNOWN_POSITION, check_chunks, check_peak_envelope

KIND_AES3, KIND_WAVE = 0x47, 0x48
WAVE_DESCRIPTOR_KINDS = (KIND_AES3, KIND_WAVE)
WAVE_ITEM_LENGTHS = {0x3D0A: 2, 0x3D0B: 1, 0x3D09: 4, 0x3D32: 16, 0x3D0D: 1, 0x3D0F: 2, 0x3D08: 1}
# Byte 15 of the Sound Element key (Table 1) -> Content Kinds, byte 15 of the label (Table 6)
CONTENT_KINDS = {0x01: (0x01,), 0x02: (0x02,), 0x03: (0x03,), 0x04: (0x04,), 0x0B: (0x08, 0x0A), 0x0C: (0x09, 0x0B)}
FRAME_ELEMENTS, CLIP_ELEMENTS = (0x01, 0x03), (0x02, 0x04)
CONSTANT_DURATION = (0x0A, 0x0B)
LENGTH_FIELDS = {0x01: 4, 0x03: 4, 0x02: 8, 0x04: 8}  # 6.5.5; custom wrapping: any
MAX_VARIATION = 5  # samples, 6.2
LABEL_PREFIX = bytes.fromhex("060e2b340401")
UNCOMPRESSED, IN_AES3 = bytes.fromhex("04020201"), bytes.fromhex("0402020203")
FRAME_FREQUENCIES = {0b10: 48000, 0b01: 44100, 0b11: 32000}  # AES3 byte 0: bit 7, bit 6
PULL_RANGE = Fraction(1, 100)  # a pulled-down rate keeps the bits of the nominal one
MODE_FIXED, MODE_RESERVED, MODE_LAST = 3, 4, 5
CHUNK = 1 << 24

# One Sound Element of the File Package: its elements, the Descriptor (kind, Items) or None, the Track and the Container
Sound = namedtuple("Sound", "body_sid key elements kind items track where")


def is_pcm(items):
    """7.2.1: no Sound Essence Coding, or a label of uncompressed sound."""
    coding = items.get(0x3D06)
    return coding is None or coding[8:12] == UNCOMPRESSED


def has_samples(items):
    """PCM, or the ST 338 data types that ST 337 carries in the samples of an AES3 stream."""
    return is_pcm(items) or items[0x3D06][8:13] == IN_AES3


def marked_data(items):
    """The Fixed Channel Status Data says that the first channel is not PCM (Table 5, byte 0, bit 1)."""
    raw = items.get(0x3D11, b"")
    return len(raw) >= 9 and bool(raw[8] & 0x02)


def sample_bytes(items):
    bits = _int_item(items, 0x3D01, ">I", 4)
    return (bits + 7) // 8 if bits else None


def audio_rate(items):
    raw = items.get(0x3D03)
    if raw is None or len(raw) != 8:
        return None
    num, den = struct.unpack(">ii", raw)
    return Fraction(num, den) if num > 0 and den > 0 else None


def sound_elements(containers, headers, descriptors):
    """[Sound] of the Wave and AES3 elements in the file. descriptors: track_descriptors()."""
    found = {}
    for body_sid, packages in containers.items():
        for package in packages:
            for e in package.elements:
                if e.key[12] == 0x16 and e.key[14] in CONTENT_KINDS:
                    found.setdefault((body_sid, e.key), []).append(e)
    out = []
    for (body_sid, key), elements in sorted(found.items()):
        number = int.from_bytes(key[12:16], "big")
        kind, items, _ = descriptors.get((body_sid, number), (None, None, None))
        header = headers.get(body_sid)
        track = next((v for v in header.tracks if _int_item(v.items, 0x4804, ">I", 4) == number), None) if header else None
        out.append(Sound(body_sid, key, elements, kind, items, track, "BodySID %d Sound Element %s" % (body_sid, key.hex())))
    return out


def check_wave(rep, sets, ul_tags, all_ecs, containers, headers, descriptors, header_hm, data):
    """all_ecs: the labels of the Partition Packs. headers: essence_containers(). header_hm: KLVs of the Header Metadata."""
    labels = [ec for ec in all_ecs if len(ec) == 16 and ec[8:12] == ESSENCE_ITEM_DESIGNATOR and ec[12] == 0x02 and ec[13] == 0x06]
    waves = [(kind, items) for kind, items in sets if kind in WAVE_DESCRIPTOR_KINDS]
    for kind, items in waves:
        check_descriptor(rep, "382:A.2" if kind == KIND_AES3 else "382:A.1", kind, items)
        if kind == KIND_AES3:
            check_aes3_items(rep, items)
    check_set_lengths(rep, header_hm)
    check_chunks(rep, sets)
    for ec in sorted(labels):
        if ec[14] not in [n for kinds in CONTENT_KINDS.values() for n in kinds] or ec[15] != 0:
            rep.error("382:10", "Essence Container label %s: Content Kind %02xh and byte 16 %02xh are not in Table 6" % (ec.hex(), ec[14], ec[15]))
    model = Model(sets)
    check_channel_ids(rep, model, sets, headers, descriptors)
    if not labels:
        return
    sounds = sound_elements(containers, headers, descriptors)
    for sound in sounds:
        check_elements(rep, sound, {ec[14] for ec in labels}, len(containers[sound.body_sid][0].elements) > 1)
        if sound.items is None:
            rep.not_read("ST 382", "the samples of %s, no Descriptor was found for them" % sound.where)
        else:
            check_sample_bits(rep, sound, data)
            check_peak_envelope(rep, sound.items, sample_count(sound))
            check_peak_position(rep, sound, data)
    check_sample_rate(rep, sounds, containers)
    check_timecode_links(rep, model, sets, ul_tags)
    check_st339(rep, ul_tags, headers, [s for s in sounds if s.items is not None and has_samples(s.items)
                                                      and (not is_pcm(s.items) or marked_data(s.items))], data)


def check_descriptor(rep, clause, kind, items):
    """A.1, A.2: required Items and lengths. 7.2: Block Align and Average Bytes Per Second. 7.2.1: the coding label."""
    for tag, name in ((0x3D0A, "Block Align"), (0x3D09, "Average Bytes Per Second")):
        if tag not in items:
            rep.error(clause, "Audio Essence Descriptor lacks required %s (%04Xh)" % (name, tag))
    for tag, size in WAVE_ITEM_LENGTHS.items():
        if tag in items and len(items[tag]) != size:
            rep.error(clause, "Local Tag %04Xh is %d bytes, shall be %d" % (tag, len(items[tag]), size))
    offset = _int_item(items, 0x3D0B, ">B", 1)
    if offset is not None and offset > 4:
        rep.error("382:6.2", "Sequence Offset %d is not the number of a frame in a five-frame sequence" % offset)
    for tag, name, where in ((0x3D06, "Sound Essence Coding", "382:7.2.1"), (0x3D32, "Channel Assignment", "382:6")):
        if len(items.get(tag, b"")) == 16 and items[tag][:6] != LABEL_PREFIX:
            rep.error(where, "%s %s is not a SMPTE label" % (name, items[tag].hex()))
    if 0x3D06 in items and is_pcm(items):
        rep.info("382:7.2.1", "Sound Essence Coding present for uncompressed sound, it should be absent")
    channels, bits = _int_item(items, 0x3D07, ">I", 4), _int_item(items, 0x3D01, ">I", 4)
    block, average, rate = _int_item(items, 0x3D0A, ">H", 2), _int_item(items, 0x3D09, ">I", 4), audio_rate(items)
    if None in (channels, bits, block) or not has_samples(items):
        return
    if is_pcm(items) and block != channels * ((bits + 7) // 8):
        rep.error("382:7.2", "Block Align %d, but %d channels of %d bits need %d" % (block, channels, bits, channels * ((bits + 7) // 8)))
    elif not is_pcm(items) and (block == 0 or bits == 0 or block % ((bits + 7) // 8)):
        rep.error("382:7.2", "Block Align %d is not a number of AES3 subframes of %d bits" % (block, bits))
    elif average is not None and rate is not None and average != int(rate * block):
        rep.error("382:7.2", "Average Bytes Per Second %d, but %s Hz and Block Align %d give %d" % (average, rate, block, int(rate * block)))


def _status_array(rep, items, tag, name, size, channels):
    """The entries of an array Item of A.2 with one entry of size bytes for each channel, or None."""
    raw = items.get(tag)
    if raw is None:
        return None
    count, length = struct.unpack(">II", raw[:8]) if len(raw) >= 8 else (0, 0)
    if length != size or len(raw) != 8 + count * size or (channels is not None and count != channels):
        rep.error("382:A.2", "%s (%04Xh) has %d entries of %d bytes, shall be %s of %d" % (name, tag, count, length, channels, size))
        return None
    return [raw[8 + n * size : 8 + (n + 1) * size] for n in range(count)]


def check_aes3_items(rep, items):
    """9.2, 9.3.5 with Tables 4 and 5, 9.4 and Table A.3."""
    count = _int_item(items, 0x3D07, ">I", 4)
    size = sample_bytes(items)
    block = _int_item(items, 0x3D0A, ">H", 2)
    if not is_pcm(items) and size and block:
        count = block // size  # the channels of an AES3 stream with ST 337 data are its subframes (7.2)
    modes = _status_array(rep, items, 0x3D10, "Channel Status Mode", 1, count)
    fixed = _status_array(rep, items, 0x3D11, "Fixed Channel Status Data", 24, count)
    user = _status_array(rep, items, 0x3D12, "User Data Mode", 1, count)
    _status_array(rep, items, 0x3D13, "Fixed User Data", 24, count)
    start = _int_item(items, 0x3D0F, ">H", 2)
    if start is not None and start > 191:
        rep.error("382:9.2", "Block Start Offset %d, a block has 192 frames" % start)
    for tag, name, last in ((0x3D0D, "Emphasis", 7), (0x3D08, "Auxiliary Bits Mode", 7)):
        value = _int_item(items, tag, ">B", 1)
        if value is not None and value > last:
            rep.error("382:9.3.5", "%s %02xh does not fit in the bits of the channel status" % (name, value))
    if user and any(u[0] > 15 for u in user):
        rep.error("382:9.4", "User Data Mode over 0Fh, it is four bits of the channel status")
    if modes and any(m[0] == MODE_RESERVED or m[0] > MODE_LAST for m in modes):
        rep.error("382:9.3.5", "Channel Status Mode %s, not a value of Table 4" % sorted({m[0] for m in modes}))
    if modes and any(m[0] == MODE_FIXED for m in modes) and 0x3D11 not in items:
        rep.error("382:9.3.5", "Channel Status Mode FIXED without Fixed Channel Status Data")
    for channel, status in enumerate(fixed or []):
        if modes and modes[channel][0] == MODE_FIXED:
            for text in _status_faults(items, status, user[channel][0] if user else None):
                rep.error("382:9.3.5", "Fixed Channel Status Data of channel %d: %s" % (channel + 1, text))


def _status_faults(items, status, user_mode):
    """Table 5: the bits of the channel status that the Items of the descriptor give. Bit 0 is the least significant."""
    if not status[0] & 0x01:
        yield "byte 0 bit 0 is 0, shall be 1 (professional use)"
    if 0x3D06 in items and bool(status[0] & 0x02) == is_pcm(items):
        yield "byte 0 bit 1 is %d, the Sound Essence Coding says %s" % (status[0] >> 1 & 1, "PCM" if is_pcm(items) else "data")
    pcm = not status[0] & 0x02
    emphasis = _int_item(items, 0x3D0D, ">B", 1)
    if pcm and emphasis is not None and status[0] >> 2 & 7 != emphasis:
        yield "the emphasis bits are %d, Emphasis is %d" % (status[0] >> 2 & 7, emphasis)
    if not pcm and status[0] >> 2 & 7:
        yield "the emphasis bits are %d, shall be 0 for data" % (status[0] >> 2 & 7)
    locked = _int_item(items, 0x3D02, ">B", 1)
    if locked is not None and bool(status[0] & 0x20) == bool(locked):
        yield "byte 0 bit 5 is %d, Locked is %s" % (status[0] >> 5 & 1, bool(locked))
    rate = audio_rate(items)
    if status[0] >> 6 and rate is not None and abs(rate / FRAME_FREQUENCIES[status[0] >> 6] - 1) > PULL_RANGE:
        yield "the frame frequency bits say %d Hz, the Audio Sampling Rate is %s" % (FRAME_FREQUENCIES[status[0] >> 6], rate)
    electrospatial = _int_item(items, 0x3D05, ">B", 1)
    if (not pcm or electrospatial is not None) and status[1] & 15 != (electrospatial if pcm else 0):
        yield "the channel mode bits are %d, shall be %d" % (status[1] & 15, electrospatial if pcm else 0)
    if user_mode is not None and status[1] >> 4 != user_mode:
        yield "the user bits mode is %d, User Data Mode is %d" % (status[1] >> 4, user_mode)
    auxiliary = _int_item(items, 0x3D08, ">B", 1)
    if auxiliary is not None and status[2] & 7 != auxiliary:
        yield "the auxiliary bits are %d, Auxiliary Bits Mode is %d" % (status[2] & 7, auxiliary)
    if status[2] >> 6:
        yield "byte 2 bits 6 and 7 are %d, shall be 0" % (status[2] >> 6)


def check_set_lengths(rep, header_hm):
    """Tables A.1, A.3, A.5 and A.7: the length of the sets is a BER length of 4 bytes."""
    for pos, key, vpos, _ in header_hm:
        if key[:5] == LOCAL_SET_PREFIX and key[8:14] == b"\x0d\x01\x01\x01\x01\x01" and key[14] in WAVE_DESCRIPTOR_KINDS + CHUNK_KINDS and vpos - pos != 20:
            rep.warn("382:A", "set of kind 01.%02xh with a length field of %d bytes, 4 in the tables" % (key[14], vpos - pos - 16))


def sample_count(sound):
    """The samples of each channel in the elements, None when the Descriptor does not tell."""
    block = _int_item(sound.items, 0x3D0A, ">H", 2)
    if not block or not has_samples(sound.items):
        return None
    return sum(e.length for e in sound.elements) // block


def check_peak_position(rep, sound, data):
    """G.2: the Peak Of Peaks Position is the first sample frame with the largest absolute value."""
    position, block = _int_item(sound.items, 0x3D2F, ">Q", 8), _int_item(sound.items, 0x3D0A, ">H", 2)
    width = sample_bytes(sound.items)
    if position is None or position in UNKNOWN_POSITION or not is_pcm(sound.items) or not block or width not in (2, 3, 4) or block % width:
        return
    best, first, frame = 0, 0, 0
    for e in sound.elements:
        for at in range(e.vpos, e.vpos + e.length // block * block, CHUNK // block * block):
            raw = bytes(data[at : min(at + CHUNK // block * block, e.vpos + e.length // block * block)])
            for channel in range(0, block, width):
                words = bytearray(len(raw) // block * 4)
                for n in range(width):
                    words[4 - width + n :: 4] = raw[channel + n :: block]
                samples = struct.unpack("<%di" % (len(words) // 4), words)
                high, low = max(samples), min(samples)
                peak = max(high, -low)
                if peak >= best and peak:
                    index = frame + min(samples.index(v) for v in (peak, -peak) if v in (high, low))
                    first = index if peak > best else min(first, index)
                    best = peak
            frame += len(raw) // block
    if position != first:
        rep.error("382:G.2", "%s: Peak Of Peaks Position %d, the first sample with the largest value is %d" % (sound.where, position, first))


def check_elements(rep, sound, listed, interleaved):
    """6.2 to 6.5: label, length fields, number and size of the elements. listed: the Content Kinds in the Partition Packs."""
    where, content = sound.where, sound.key[14]
    kinds = CONTENT_KINDS[content]
    names = " or ".join("%02xh" % k for k in kinds)
    if not listed & set(kinds):
        rep.error("382:10", "%s: no Essence Container label with Content Kind %s" % (where, names))
    label = sound.items.get(0x3004, b"") if sound.items else b""
    if len(label) == 16 and label[12:14] == b"\x02\x06" and label[14] not in kinds:
        rep.error("382:10", "%s: Content Kind %02xh in the label of its Descriptor, shall be %s" % (where, label[14], names))
    fields = {e.vpos - e.pos - 16 for e in sound.elements}
    if content in LENGTH_FIELDS and fields != {LENGTH_FIELDS[content]}:
        rep.error("382:6.5.5", "%s: KLV length field of %s bytes, shall be %d" % (where, "/".join(str(n) for n in sorted(fields)), LENGTH_FIELDS[content]))
    if content in CLIP_ELEMENTS and len(sound.elements) > 1:
        rep.error("382:6.3", "%s: clip wrapping with %d elements, all the sound shall be in one" % (where, len(sound.elements)))
    block = _int_item(sound.items, 0x3D0A, ">H", 2) if sound.items else None
    if not block or not has_samples(sound.items):
        return
    if any(e.length % block for e in sound.elements):
        rep.error("382:6.2", "%s: an element is not a whole number of samples of %d bytes" % (where, block))
        return
    sizes = [e.length // block for e in sound.elements]
    if len(label) == 16 and label[14] in CONSTANT_DURATION and len(set(sizes[1:-1])) > 1:
        rep.error("382:6.4", "%s: constant duration custom wrapping with elements of %d to %d samples" % (where, min(sizes[1:-1]), max(sizes[1:-1])))
    rate = audio_rate(sound.items)
    if rate is not None and sound.track is not None and sound.track.rate:
        _check_durations(rep, sound, sizes, rate / sound.track.rate, interleaved)


def _check_durations(rep, sound, sizes, per_unit, interleaved):
    """6.2: elements of the same duration, within 5 samples, that keep the aggregate rate. 6.5.6: a clip holds all the sound."""
    where, track = sound.where, sound.track
    if sound.key[14] in CLIP_ELEMENTS:
        if track.duration is not None and track.duration >= 0 and sizes[0] < int(((track.origin or 0) + track.duration) * per_unit):
            rep.error("382:6.5.6", "%s: the clip has %d samples, its Track %d" % (where, sizes[0], int(((track.origin or 0) + track.duration) * per_unit)))
        return
    if sound.key[14] not in FRAME_ELEMENTS or len(sizes) < 2:
        return
    locked = _int_item(sound.items, 0x3D02, ">B", 1) == 1
    if max(sizes) - min(sizes) > 2 * MAX_VARIATION:
        rep.error("382:6.2", "%s: element sizes differ by %d samples, shall be constant within +-5" % (where, max(sizes) - min(sizes)))
        return
    if locked and per_unit.denominator == 1 and max(sizes) != min(sizes):
        rep.error("382:6.2", "%s: Locked and sample rate is a multiple of the Edit Rate, so every element shall have the same size" % where)
    # An element may hold several frames when the container has other elements
    units = max(1, round(Fraction(sum(sizes), len(sizes)) / per_unit)) if interleaved else 1
    wanted = per_unit * units * len(sizes)
    drift = 0 if locked else wanted / 5000
    if abs(sum(sizes) - wanted) > MAX_VARIATION + drift:
        rep.error("382:6.2", "%s: %d samples in %d elements, the sample rate and the Edit Rate give %d" % (where, sum(sizes), len(sizes), int(wanted)))


def check_sample_bits(rep, sound, data):
    """6: a sample is aligned to the most significant bit, and the unused bits are zero."""
    bits, size = _int_item(sound.items, 0x3D01, ">I", 4), sample_bytes(sound.items)
    block = _int_item(sound.items, 0x3D0A, ">H", 2)
    if not size or not has_samples(sound.items) or bits % 8 == 0 or not block or block % size:
        return
    zero = bytes(b for b in range(256) if not b & (1 << 8 - bits % 8) - 1)
    for n, e in enumerate(sound.elements):
        step = CHUNK // size * size
        for at in range(e.vpos, e.vpos + e.length, step):
            if bytes(data[at : min(at + step, e.vpos + e.length)])[::size].translate(None, zero):
                rep.error("382:6", "%s: a sample of element %d has a bit set below its %d bits" % (sound.where, n, bits))
                return


def check_sample_rate(rep, sounds, containers):
    """7.2: in a file with sound only, the Sample Rate of the descriptor should be the Audio Sampling Rate."""
    others = {e.key[12] for packages in containers.values() for e in packages[0].elements} - {0x16, 0x04, 0x14}
    if others:
        return
    for sound in sounds:
        if sound.items is not None and 0x3001 in sound.items and 0x3D03 in sound.items and sound.items[0x3001] != sound.items[0x3D03]:
            report = rep.warn if sound.key[14] in CLIP_ELEMENTS else rep.info
            report("382:7.2", "%s: the Sample Rate should be the Audio Sampling Rate in a file with sound only" % sound.where)


def check_channel_ids(rep, model, sets, headers, descriptors):
    """Annex E: the Channel IDs of the Material Package Source Clips that point at Wave or AES3 sound."""
    sids = {items.get(0x2701): _int_item(items, 0x3F07, ">I", 4) for kind, items in sets if kind == 0x23}
    for kind, package in model.packages.values():
        if kind != KIND_MATERIAL_PACKAGE:
            continue
        for clip in [c for view in model.tracks_of(package) for k, c in view.comps if k == KIND_SOURCE_CLIP and 0x1103 in c]:
            sid = sids.get(clip.get(0x1101))
            tracks = headers[sid].tracks if sid in headers else []
            number = next((_int_item(v.items, 0x4804, ">I", 4) for v in tracks if v.items.get(0x4801) == clip.get(0x1102)), None)
            found = descriptors.get((sid, number))
            if found is None or found[0] not in WAVE_DESCRIPTOR_KINDS:
                continue
            for text in _channel_id_faults(found[1], clip[0x1103]):
                rep.error("382:E", "Source Clip to Track Number %08x: %s" % (number, text))


def _channel_id_faults(items, raw):
    count, size = struct.unpack(">II", raw[:8]) if len(raw) >= 8 else (0, 0)
    if size != 4 or len(raw) != 8 + 4 * count:
        yield "Channel IDs is not an array of 4-byte values"
        return
    channels, width, block = _int_item(items, 0x3D07, ">I", 4), sample_bytes(items), _int_item(items, 0x3D0A, ">H", 2)
    if not is_pcm(items) and width and block:
        channels = block // width
    for value in struct.unpack(">%dI" % count, raw[8:]):
        if value & 0xFFFF == 0 or (channels is not None and value & 0xFFFF > channels):
            yield "Channel ID %08xh, the essence has the channels 1 to %s" % (value, channels)
        elif value >> 16 and is_pcm(items):
            yield "Channel ID %08xh selects an ST 337 stream of PCM sound" % value
        elif value >> 16 & 0x7F and not value & 0x800000:
            yield "Channel ID %08xh has a stream number without the Stream Flag" % value


def check_timecode_links(rep, model, sets, ul_tags):
    """Table A.3 and Annex F.1: the Linked Timecode Track ID and the ST 337 Data Stream Number."""
    for _, package in (p for p in model.packages.values() if p[0] == KIND_SOURCE_PACKAGE):
        top = model.by_uid.get(package.get(0x4701))
        if top is None:
            continue
        timecodes = {v.items.get(0x4801) for v in model.tracks_of(package) if v.role == "timecode"}
        nested = [model.by_uid[r] for r in batch_refs(top[1].get(0x3F01, b"")) or [] if r in model.by_uid]
        aes3 = [i for kind, i in [top] + nested if kind == KIND_AES3]
        linked_tracks = [i.get(0x3006) for i in aes3]
        for items in aes3:
            linked, stream = (_Items(items, ul_tags).get(ul) for ul in (UL_LINKED_TIMECODE, UL_STREAM_NUMBER))
            if linked is not None and linked not in timecodes:
                rep.error("382:F.1", "Linked Timecode Track ID %s is not a Timecode Track of the File Package" % linked.hex())
            if stream is not None and (len(stream) != 1 or stream[0] > 6):
                rep.error("382:F.1", "ST 337 Data Stream Number %s, shall be one byte from 0 to 6" % stream.hex())
            if stream is None and items.get(0x3006) is not None and linked_tracks.count(items[0x3006]) > 1:
                rep.error("382:F.1", "several descriptors of the data streams of one Track, one has no ST 337 Data Stream Number")
