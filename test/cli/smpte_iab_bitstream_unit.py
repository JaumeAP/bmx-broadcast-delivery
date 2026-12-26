#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Unit test of the SMPTE ST 2098-2 checks: mxf_iab_bitstream.py, mxf_iab_rules.py and mxf_iab_dlc.py.

One IAFrame with every kind of element is built from the tables of the document, and it has no finding. Each case breaks one
rule. The lossless audio is encoded here with a literal copy of the pseudocode of Annex B, and the decoder must give the same
samples back.
Usage: smpte_iab_bitstream_unit.py CHECKER_DIR"""

import math
import os
import struct
import sys

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from create_test_iab import Bits, bitstream_frame, element, plex8  # noqa: E402
import mxf_iab_bitstream as b  # noqa: E402
import mxf_iab_dlc as dlc  # noqa: E402
import mxf_iab_rules as rules  # noqa: E402
from mxf_klv import Report  # noqa: E402

failures = []
count = 0


def align(bits, value):
    """AlignBits, with the last one set to value."""
    free = -len(bits.bits) % 8
    if free:
        bits.put(free, value)


def tail(bits, description, text, kids):
    bits.put(8, description | (0x80 if text is not None else 0))
    out = bits.bytes() + (text + b"\0" if text is not None else b"")
    return out + plex8(len(kids)) + b"".join(element(i, p) for i, p in kids)


def prefix(bits, value, size, code=0):
    bits.put(2, value)
    if value > 1:
        bits.put(size, code)


def bed(meta=1, channels=((0, 1), (2, 2), (4, 3)), use_case=None, gain=2, decor=2, padding=0, description=0x02, text=None, kids=()):
    """BedDefinition, Table 6. channels: (ChannelID, AudioDataID)."""
    bits = Bits()
    bits.plex(8, meta)
    bits.put(1, use_case is not None)
    if use_case is not None:
        bits.put(8, use_case)
    bits.plex(4, len(channels))
    for channel, audio in channels:
        bits.plex(4, channel)
        bits.plex(8, audio)
        prefix(bits, gain, 10, 64)
        bits.put(1, 1)
        bits.put(4, 0)
        prefix(bits, decor, 8, 128)
    bits.put(10, 0x180)
    align(bits, padding)
    return b.ID_BED, tail(bits, description, text, kids)


def remap(meta=1, use_case=0x30, source=3, outputs=(0, 4), gain=2, padding=0, reserved=0):
    """BedRemap, Table 7, with a matrix in the first two of the eight sub blocks."""
    bits = Bits()
    bits.plex(8, meta)
    bits.put(8, use_case)
    bits.plex(4, source)
    bits.plex(4, len(outputs))
    for block in range(8):
        if block:
            bits.put(1, block == 1)
        if block < 2:
            for output in outputs:
                bits.plex(4, output)
                for _ in range(source):
                    prefix(bits, gain, 10, 100)
    align(bits, padding)
    bits.plex(8, reserved)
    return b.ID_BED_REMAP, bits.bytes()


def obj(meta=1, audio=4, use_case=None, x=0x7FFF, y=0xFFFF, gain=2, snap=0, zone=2, spread=0, decor=2, padding=0, description=0x10, text=None, kids=()):
    """ObjectDefinition, Table 8, with panning information in the first two of the eight sub blocks."""
    bits = Bits()
    bits.plex(8, meta)
    bits.plex(8, audio)
    bits.put(1, use_case is not None)
    if use_case is not None:
        bits.put(1, 1)
        bits.put(8, use_case)
    bits.put(1, 0)
    for block in range(8):
        if block:
            bits.put(1, block == 1)
        if block < 2:
            prefix(bits, gain, 10, 64)
            bits.put(3, 1)
            for position in (x, y, 0):
                bits.put(16, position)
            bits.put(1, 1)  # ObjectSnap, with a tolerance
            bits.put(1, 1)
            bits.put(12, 0x800)
            bits.put(1, snap)
            bits.put(1, 1)  # ObjectZoneControl
            for _ in range(9):
                prefix(bits, zone, 10, 512)
            bits.put(2, 3)  # ObjectSpreadMode: 3D
            bits.put(36, 0)
            bits.put(4, spread)
            prefix(bits, decor, 8, 1)
    align(bits, padding)
    return b.ID_OBJECT, tail(bits, description, text, kids)


def zones(gain=2, padding=0):
    """ObjectZoneDefinition19, Table 9."""
    bits = Bits()
    for block in range(8):
        if block:
            bits.put(1, block == 7)
        if block in (0, 7):
            for _ in range(19):
                prefix(bits, gain, 10, 3)
    align(bits, padding)
    return b.ID_ZONE19, bits.bytes()


# Annex B, as the document writes it
def int32(value):
    return struct.unpack(">i", struct.pack(">I", value & 0xFFFFFFFF))[0]


def lattice_to_direct(codes):
    order = len(codes)
    a, temp = [1048576] + [0] * order, [0] * (order + 1)
    for j in range(1, order + 1):
        k_coefficient = (codes[j - 1] - 512) << 11
        a[j] = 0
        for k in range(1, j + 1):
            temp[k] = a[k] + int32((k_coefficient * a[j - k]) >> 20)
        a[1 : j + 1] = temp[1 : j + 1]
    return a


def residual_of(pcm, regions, size):
    """The encoder side of B.8: each residual is the sample less the output of the predictor, with the same ring buffer."""
    if not regions:
        return list(pcm)
    ring, index1, n, out = [0] * 64, 0, 0, []
    for length, codes in regions:
        a = lattice_to_direct(codes)
        for _ in range(length * size):
            index2, accumulator = index1, 0
            for p in range(1, len(codes) + 1):
                accumulator -= ring[index2] * a[p]
                index2 = (index2 - 1) & 63
            out.append(pcm[n] - int32(accumulator >> 20))
            index1 = (index1 + 1) & 63
            ring[index1] = pcm[n]
            n += 1
    return out


INTERP = {1: -138, 3: 305, 5: -618, 7: 1128, 9: -1952, 11: 3377, 13: -6450, 15: 20688, 17: 20688, 19: -6450, 21: 3377, 23: -1952, 25: 1128, 27: -618, 29: 305, 31: -138}


def interpolate(pcm48):
    ring, index1, out = [0] * 64, 0, []
    for sample in pcm48:
        ring[index1] = sample
        out.append(ring[(index1 - 8) & 63])
        index2, accumulator = index1, 0
        for i in range(1, 33, 2):
            accumulator += ring[index2] * INTERP[i]
            index2 = (index2 - 1) & 63
        out.append(int32(accumulator >> 15))
        index1 = (index1 + 1) & 63
    return out


SUB = {0: (10, 200), 1: (10, 192), 2: (8, 200), 3: (5, 200), 4: (5, 192), 5: (4, 200), 6: (5, 100), 7: (4, 120), 8: (4, 100)}


def put_layer(bits, pcm, regions, blocks, size, rice):
    bits.put(2, len(regions))
    for length, codes in regions:
        bits.put(4, length)
        bits.put(5, len(codes))
        for code in codes:
            bits.put(10, code)
    residual = residual_of(pcm, regions, size)
    for block in range(blocks):
        part = residual[block * size : (block + 1) * size]
        use_rice = rice and block % 2 == 0
        depth = max(max(abs(v) for v in part).bit_length() - (3 if use_rice else 0), 0)
        bits.put(1, use_rice)
        bits.put(5, depth)
        for value in part:
            magnitude = abs(value)
            if use_rice:
                bits.bits.extend([1] * (magnitude >> depth) + [0])
                magnitude &= (1 << depth) - 1
            bits.put(depth, magnitude)
            if value:
                bits.put(1, value < 0)


def dlc_payload(pcm, frame_rate=0, sample_rate=0, shift=8, regions=(), regions96=(), rice=True, padding=0, rate_code=None):
    """Table 10 from DLCSampleRate on. pcm: samples at 48 kHz, or at 96 kHz with sample_rate 1."""
    blocks, size = SUB[frame_rate]
    bits = Bits()
    bits.put(2, sample_rate if rate_code is None else rate_code)
    bits.put(5, shift)
    base = pcm[::2] if sample_rate else pcm
    put_layer(bits, base, regions, blocks, size, rice)
    if sample_rate:
        put_layer(bits, [x - y for x, y in zip(pcm, interpolate(base))], regions96, blocks, size * 2, rice)
    align(bits, padding)
    return bits.bytes()


def tone(samples, level=0x3FFFFF, step=0.05):
    return [int(level * math.sin(step * n)) for n in range(samples)]


def audio_dlc(audio=4, payload=None, size=None):
    payload = dlc_payload([0] * 2000) if payload is None else payload
    return b.ID_DLC, plex8(audio) + struct.pack(">H", len(payload) if size is None else size) + payload


def audio_pcm(audio, samples=2000):
    return b.ID_PCM, plex8(audio) + bytes(samples * 3)


TOOL = b"https://www.example.com:443/tool/1.0?build=2"
USER_ID = bytes.fromhex("060e2b34040101010e0a000000000000")


def tool(text=TOOL, end=b"\0"):
    return b.ID_TOOL, text + end


def user(user_id=USER_ID):
    return b.ID_USER, user_id + b"data"


def frame(elements, rendered=5, sample_rate=0, frame_rate=0, version=1, depth=1, max_field=None):
    body = bytes([version, sample_rate << 6 | depth << 4 | frame_rate]) + (plex8(rendered) if max_field is None else max_field)
    body += plex8(len(elements)) + b"".join(element(i, p) for i, p in elements)
    return bitstream_frame(b"", element(b.ID_FRAME, body))


def parts():
    """Two Beds of which one replaces the other, a Bed with a downmix, and an Object that another one replaces."""
    return {"bed": bed(kids=[bed(2, channels=((0, 1), (4, 0)), use_case=0x01), remap()]), "bed2": bed(3, channels=((13, 5),), description=0x81, text=b"LFE"),
            "object": obj(kids=[obj(2, audio=0, use_case=0x01), zones()]), "tool": tool(), "user": user(),
            "pcm1": audio_pcm(1), "pcm2": audio_pcm(2), "pcm3": audio_pcm(3), "dlc": audio_dlc(), "pcm5": audio_pcm(5)}


def run(data):
    rep = Report()
    try:
        rules.check_bitstream(rep, b.parse_bitstream(data))
    except ValueError as e:
        rep.error("2098-2:8.1", str(e))
    return rep


def case(name, clause, message, level="ERROR", options=None, **changes):
    """The frame of parts() with other elements. None removes an element, a list puts several."""
    global count
    count += 1
    elements = []
    for value in {**parts(), **changes}.values():
        elements += value if isinstance(value, list) else [value] if value is not None else []
    rep = run(frame(elements, **(options or {})))
    if not any(i[0] == level and i[1] == "2098-2:" + clause and message in i[2] for i in rep.items):
        failures.append("%s: no %s %s '%s'; found %s" % (name, level, clause, message, rep.items))


def clean(name, data):
    global count
    count += 1
    rep = run(data)
    if rep.items or rep.unread:
        failures.append("%s: %s %s" % (name, rep.items, rep.unread))


clean("every element", frame(list(parts().values())))
clean("an escaped Plex field", frame([bed(255), audio_pcm(1), audio_pcm(2), audio_pcm(3)], rendered=3))
clean("Always Use", frame([bed(use_case=0xFF), audio_pcm(1), audio_pcm(2), audio_pcm(3)], rendered=3))
clean("a downmix to more channels", frame([bed(channels=((2, 1),), kids=[remap(source=1, outputs=(0, 4))]), audio_pcm(1)], rendered=2))
clean("audio without a reference", frame([audio_pcm(9)], rendered=0))

# clauses 5 and 9: fields
case("Plex size", "5.2", "a Plex field of 16 bits holds 5", options={"max_field": b"\xff\x00\x05"})
case("Plex size of 32 bits", "5.2", "a Plex field of 32 bits holds 256", options={"max_field": b"\xff\xff\xff\x00\x00\x01\x00"})
case("UseCase", "5.3", "UseCase 0x7 is reserved", object=obj(use_case=0x07), options={"rendered": 4})
case("position X", "5.4", "ObjectPosX is 0x7ffe", object=obj(x=0x7FFE))
case("position Y", "5.4", "ObjectPosY is 0x0", object=obj(y=0))
for name, change in (("bed", bed(padding=1)), ("object", obj(padding=1)), ("bed2", bed(3, channels=((0, 1), (2, 2), (4, 3)), kids=[remap(padding=1)]))):
    case("AlignBits of " + name, "9", "the AlignBits of an element are not 0", **{name: change})
case("AlignBits of the zones", "9", "the AlignBits of an element are not 0", object=obj(kids=[zones(padding=1)]))
case("child of another kind", "9", "element 0x40 is a child of a bed", bed=bed(kids=[obj(7)]))
case("two tools", "9", "more than one AuthoringToolInfo", tool=[tool(), tool()])
case("two zone definitions", "9", "more than one ObjectZoneDefinition19", object=obj(kids=[zones(), zones()]))
case("reserved ElementID", "10.1.1", "ElementID 0x300 is reserved", level="WARN", user=(0x300, b"x"))
case("reserved bit after the snap tolerance", "9.4", "the reserved bit after ObjectSnapTolerance", object=obj(snap=1))
case("reserved bits after the spread", "9.4", "the reserved bits after ObjectSpread", object=obj(spread=1))
case("reserved field of the remap", "9.3", "the reserved field of a BedRemap", bed=bed(kids=[remap(reserved=1)]))
case("bytes after the remap", "8.1", "1 bytes after the last", bed=bed(kids=[(b.ID_BED_REMAP, remap()[1] + b"\0")]))
case("bytes after the zones", "8.1", "1 bytes after the last", object=obj(kids=[(b.ID_ZONE19, zones()[1] + b"\0")]))

# clause 10: codes and references
case("Version", "10.2.1", "Version is 2", options={"version": 2})
case("SampleRate", "10.2.2", "SampleRate code 2", options={"sample_rate": 2})
case("BitDepth", "10.2.3", "BitDepth code 3", options={"depth": 3})
case("FrameRate", "10.2.4", "FrameRate code 11", options={"frame_rate": 11})
case("MaxRendered", "10.2.5", "MaxRendered is 6, the elements give 5", options={"rendered": 6})
case("MetaID", "10.3.1", "two elements 0x10 with MetaID 1", bed2=bed(1, channels=((13, 5),)))
case("two Beds for one environment", "10.3.2", "more than one child of element 0x10, MetaID 1", bed=bed(kids=[bed(2, channels=(), use_case=0x01), remap(use_case=0x01)]))
case("two Objects for one environment", "10.5.1", "more than one child of element 0x40, MetaID 1", object=obj(kids=[obj(2), obj(3)]))
case("ChannelID twice", "10.3.5", "ChannelID 2 twice", bed=bed(channels=((0, 1), (2, 2), (2, 3))))
case("reserved ChannelID", "10.3.5", "ChannelID 0x18 is reserved", bed=bed(channels=((0, 1), (2, 2), (0x18, 3))))
case("channels of two configurations", "10.3.5", "the ChannelID codes 0x0, 0x2, 0x5, 0x6 are not of one", bed=bed(channels=((0, 1), (2, 2), (5, 3), (6, 0))))
case("channels of sound system H", "10.3.5", "the ChannelID codes 0x0, 0x2, 0x84", level="WARN", bed=bed(channels=((0, 1), (2, 2), (0x84, 3))))
case("no audio for a channel", "10.3.6", "AudioDataID 9 of element 0x10", bed=bed(channels=((0, 1), (2, 2), (4, 9))))
case("no audio for an Object", "10.3.6", "AudioDataID 9 of element 0x40", object=obj(audio=9))
case("ChannelGainPrefix", "10.3.7", "ChannelGainPrefix 3", bed=bed(gain=3))
case("ChannelDecorCoefPrefix", "10.3.10", "ChannelDecorCoefPrefix 3", bed=bed(decor=3))
case("AudioDescription", "10.3.12", "AudioDescription 0x42 has the reserved bit", bed=bed(description=0x42))
case("AudioDescriptionText", "10.3.13", "AudioDescriptionText is not ASCII", bed=bed(text=b"\xe9"))
case("SourceChannels", "10.4.2", "SourceChannels is 2, the Bed has 3", bed=bed(kids=[remap(source=2)]))
case("DestinationChannelID twice", "10.4.4", "DestinationChannelID 4 twice", bed=bed(kids=[remap(outputs=(4, 4))]))
case("destination of two configurations", "10.4.4", "the DestinationChannelID codes 0x5, 0x6", bed=bed(kids=[remap(outputs=(5, 6))]))
case("RemapGainPrefix", "10.4.5", "RemapGainPrefix 3", bed=bed(kids=[remap(gain=3)]))
case("ObjectGainPrefix", "10.5.5", "ObjectGainPrefix 3", object=obj(gain=3))
case("ZoneGainPrefix", "10.5.13", "ZoneGainPrefix 3", object=obj(zone=3))
case("ObjectDecorCoefPrefix", "10.5.18", "ObjectDecorCoefPrefix 3", object=obj(decor=3))
case("ZoneGainPrefix of the 19 zones", "10.6.2", "ZoneGainPrefix 3", object=obj(kids=[zones(gain=3)]))
case("AudioDataID 0", "10.7.1", "the AudioDataID of an audio element is 0", pcm5=[audio_pcm(5), audio_pcm(0)])
case("AudioDataID twice", "10.7.1", "two audio elements with AudioDataID 4", pcm5=[audio_pcm(5), audio_pcm(4)])
case("DLCSize", "10.7.2", "DLCSize is 7, 134 bytes follow", dlc=audio_dlc(size=7))
case("PCM size", "9.7", "AudioDataPCM holds 5997 bytes of samples, Table 18 gives 6000", pcm5=audio_pcm(5, 1999))
case("AuthoringToolURI without its end", "9.8", "AuthoringToolURI does not end", tool=tool(end=b""))
case("AuthoringToolURI in ASCII", "10.9.1", "AuthoringToolURI is not ASCII", tool=tool(TOOL + b"\xe9"))
for text in (b"urn:uuid:1", b"http:///tool", b"http://localhost/tool", b"www.example.com", b"http://www.example.com/a b"):
    case("AuthoringToolURI %r" % text, "10.9.1", "is not a URI with a fully qualified", tool=tool(text))
case("UserID", "10.10.1", "UserID 0000", user=user(bytes(16)))

# Annex C
case("MaxRendered at 48 kHz", "C.1", "MaxRendered is 129, shall not exceed 128", options={"rendered": 129})
case("MaxRendered at 96 kHz", "C.1", "MaxRendered is 65, shall not exceed 64", options={"rendered": 65, "sample_rate": 1})
clean("64 bytes of text", frame([bed(channels=(), text=b"x" * 63)], rendered=0))
case("65 bytes of text", "C.1", "AudioDescriptionText has 65 bytes", bed=bed(text=b"x" * 64))
case("three levels of Beds", "C.1", "a child of element 0x10 has a child", bed=bed(kids=[bed(2, use_case=0x01, channels=(), kids=[bed(4, use_case=0x01, channels=())])]))
case("three levels of Objects", "C.1", "a child of element 0x40 has a child", object=obj(kids=[obj(2, use_case=0x01, kids=[obj(3, use_case=0x01)])]))

# Annex B: every frame rate, with and without prediction, in both codes and at both sample rates
CODES = [300, 700, 512, 600, 450]
for frame_rate, (blocks, size) in SUB.items():
    regions = [(1, CODES), (blocks - 2, [900] + [500] * 30), (1, [])]
    for sample_rate in (0, 1):
        for chosen in ((), regions):
            count += 1
            pcm = tone(blocks * size * (sample_rate + 1))
            pcm[3:6] = [-0x800000, 0x7FFFFF, 0]
            data = dlc_payload(pcm, frame_rate, sample_rate, regions=chosen, regions96=chosen, rice=bool(chosen))
            if dlc.decode(data, frame_rate, sample_rate) != [v << 8 for v in pcm]:
                failures.append("the decoded samples differ: FrameRate %d, SampleRate %d, %d regions" % (frame_rate, sample_rate, len(chosen)))


def raw_bits(*fields):
    bits = Bits()
    for size, value in fields:
        bits.put(size, value)
    return bits.bytes()


LONG = tone(2000)
for name, clause, message, payload in (
        ("a sample above 24 bits", "10.2.3", "a sample is outside the range", dlc_payload([0x800000] + [0] * 1999)),
        ("a sample below 24 bits", "10.2.3", "a sample is outside the range", dlc_payload([-0x800001] + [0] * 1999)),
        ("DLCSampleRate", "10.2.2", "DLCSampleRate code 1, the SampleRate of the IAFrame is 0", dlc_payload(LONG, rate_code=1)),
        ("sum of the regions", "10.7.6", "the RegionLength48 codes add up to 9, shall be 10", raw_bits((2, 0), (5, 8), (2, 1), (4, 9), (5, 0), (16, 0))),
        ("region of no length", "10.7.6", "RegionLength48 is 0", raw_bits((2, 0), (5, 8), (2, 1), (4, 0), (5, 0), (16, 0))),
        ("the element ends in a field", "9.6", "ends inside a field", dlc_payload(LONG, rice=False)[:-9]),
        ("the element ends in a unary code", "9.6", "ends inside a unary code", raw_bits((2, 0), (5, 8), (2, 0), (1, 1), (5, 0), (17, 0x1FFFF))),
        ("bytes after the audio", "9.6", "bits after the last sub block", dlc_payload(LONG) + b"\0"),
        ("AlignBits of the audio", "9.6", "bits after the last sub block", dlc_payload([0] * 2000, padding=1))):
    case(name, clause, message, dlc=audio_dlc(payload=payload))
case("lossless audio at 24000/1001", "10.7", "a frame rate that is not an integer", options={"frame_rate": 9})

# the audio is decoded up to a limit, and the report says what was left out
count += 1
rules.MAX_DECODED = 3
rep = run(frame(list(parts().values())) * 5)
if rep.items or rep.unread != {"ST 2098-2": "the audio of 2 AudioDataDLC elements, after the first 3"}:
    failures.append("limit of the decoded audio: %s %s" % (rep.items, rep.unread))

for line in failures:
    print("FAIL " + line[:900])
print("%d cases, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
