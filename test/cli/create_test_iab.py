#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Writes a synthetic Immersive Audio Bitstream (SMPTE ST 2098-2) for the IAB tests.

Each frame is a Preamble (tag 0x01) and an IAFrame (tag 0x02). The IAFrame holds one BedDefinition, one AudioDataPCM
element per Bed channel and one UserData element, and with --objects also ObjectDefinition elements. The Preamble and
UserData sizes change from frame to frame, so the frames have different sizes. The bytes are a function of the arguments
only.

Usage: create_test_iab.py [--frames N] [--frame-rate-code C] [--sample-rate-code C] [--bit-depth-code C]
                          [--channels N] [--objects N] [--fault NAME] OUTPUT

Faults, for the negative tests:
  rate-change    the third frame has another FrameRate code
  depth-change   the third frame has another BitDepth code
  bad-tag        the third frame starts with tag 0x03 instead of the Preamble tag
  bad-version    the third frame has Version 2
  short-element  the BedDefinition of the third frame has an ElementSize past the end of the IAFrame
  truncated      the last frame lacks its last 10 bytes

Faults that ST 2098-2 allows and an IMF IAB Track File does not (SMPTE ST 2067-201 5.6), all in the third frame:
  dlc            an AudioDataDLC element
  bed-remap      the BedDefinition has a BedRemap child element
  bed-change     the BedDefinition has other ChannelID values
  use-case       the BedDefinition is conditional, with a UseCase other than Always Use
  object-change  the first ObjectDefinition has another AudioDescription (needs --objects)
"""

import argparse
import struct

SAMPLE_COUNT = {0: 2000, 1: 1920, 2: 1600, 3: 1000, 4: 960, 5: 800, 6: 500, 7: 480, 8: 400, 9: 2002}  # at 48 kHz
ID_FRAME, ID_BED, ID_BED_REMAP, ID_OBJECT, ID_USER, ID_DLC, ID_PCM = 0x08, 0x10, 0x20, 0x40, 0x101, 0x200, 0x400
PAN_SUB_BLOCKS = {0: 8, 1: 8, 2: 8, 3: 4, 4: 4, 5: 4, 6: 2, 7: 2, 8: 2, 9: 8}
FAULTS = ("rate-change", "depth-change", "bad-tag", "bad-version", "short-element", "truncated",
          "dlc", "bed-remap", "bed-change", "use-case", "object-change")
CHANNEL_IDS = (0x0, 0x4, 0x2, 0xD, 0x5, 0x9, 0x7, 0x8, 0xB, 0xC)  # the channels of 9.1OH
FAULT_FRAME = 2  # the third frame
USER_ID = bytes.fromhex("060e2b34040101010e0a000000000000")  # any Universal Label


class Bits:
    def __init__(self):
        self.bits = []

    def put(self, size, value):
        if value >> size:
            raise ValueError("%d does not fit in %d bits" % (value, size))
        self.bits.extend((value >> (size - 1 - i)) & 1 for i in range(size))

    def plex(self, size, value):
        """Plex(size): the value with all bits set escapes to a field of twice the size."""
        while value >= (1 << size) - 1:
            self.put(size, (1 << size) - 1)
            size *= 2
        self.put(size, value)

    def align(self):
        self.bits.extend([0] * (-len(self.bits) % 8))

    def bytes(self):
        self.align()
        return bytes(int("".join(map(str, self.bits[i : i + 8])), 2) for i in range(0, len(self.bits), 8))


def plex8(value):
    bits = Bits()
    bits.plex(8, value)
    return bits.bytes()


def element(element_id, payload, size=None):
    """An element: ElementID, ElementSize (the payload size unless size is given) and the payload."""
    return plex8(element_id) + plex8(len(payload) if size is None else size) + payload


def bitstream_frame(preamble, iaframe, preamble_tag=0x01, iaframe_tag=0x02, preamble_length=None, iaframe_length=None):
    """A Preamble and IAFrame pair, each with its tag and 32-bit length (the real length unless one is given)."""
    return (bytes([preamble_tag]) + struct.pack(">I", len(preamble) if preamble_length is None else preamble_length) + preamble
            + bytes([iaframe_tag]) + struct.pack(">I", len(iaframe) if iaframe_length is None else iaframe_length) + iaframe)


def bed_remap(channels, frame_rate):
    """A BedRemap for a 5.1 environment that keeps the first channel, and mutes the others."""
    bits = Bits()
    bits.plex(8, 1)  # MetaID
    bits.put(8, 0x01)  # RemapUseCase
    bits.plex(4, channels)  # SourceChannels
    bits.plex(4, 1)  # DestinationChannels
    bits.plex(4, 0)  # DestinationChannelID
    for channel in range(channels):
        bits.put(2, 1 if channel else 0)  # RemapGainPrefix
    bits.put(PAN_SUB_BLOCKS[frame_rate] - 1, 0)  # RemapInfoExists
    bits.align()
    bits.plex(8, 0)  # reserved
    return bits.bytes()


def bed_definition(channels, frame_rate, fault=None):
    bits = Bits()
    bits.plex(8, 1)  # MetaID
    bits.put(1, 1 if fault == "use-case" else 0)  # ConditionalBed
    if fault == "use-case":
        bits.put(8, 0x01)  # BedUseCase
    bits.plex(4, channels)
    for channel in range(channels):
        bits.plex(4, CHANNEL_IDS[(channel + (fault == "bed-change")) % len(CHANNEL_IDS)])  # ChannelID
        bits.plex(8, channel + 1)  # AudioDataID
        bits.put(2, 0)  # ChannelGainPrefix
        bits.put(1, 0)  # ChannelDecorInfoExists
    bits.put(10, 0x180)  # reserved
    bits.align()
    bits.put(8, 0)  # AudioDescription
    if fault == "bed-remap":
        return bits.bytes() + plex8(1) + element(ID_BED_REMAP, bed_remap(channels, frame_rate))
    bits.plex(8, 0)  # SubElementCount
    return bits.bytes()


def object_definition(meta_id, frame_rate, audio_description):
    bits = Bits()
    bits.plex(8, meta_id)
    bits.plex(8, 1)  # AudioDataID
    bits.put(1, 0)  # ConditionalObject
    bits.put(1, 0)  # reserved
    for block in range(PAN_SUB_BLOCKS[frame_rate]):
        if block:
            bits.put(1, 1)  # PanInfoExists
        bits.put(2, 0)  # ObjectGainPrefix
        bits.put(3, 1)  # reserved
        for position in (0x8000 + 0x1000 * block, 0xA000, 0x3000):  # ObjectPosX, Y, Z: X and Y start at 0x7FFF
            bits.put(16, position)
        bits.put(1, 0)  # ObjectSnap
        bits.put(1, 0)  # ObjectZoneControl
        bits.put(2, 0)  # ObjectSpreadMode
        bits.put(8, block)  # ObjectSpread
        bits.put(4, 0)  # reserved
        bits.put(2, 0)  # ObjectDecorCoefPrefix
    bits.align()
    bits.put(8, audio_description)
    bits.plex(8, 0)  # SubElementCount
    return bits.bytes()


def audio_data_pcm(audio_data_id, sample_count, sample_size, seed):
    return plex8(audio_data_id) + bytes((seed + i * 7) & 0xFF for i in range(sample_count * sample_size))


def frame(number, args, fault):
    frame_rate, sample_rate, bit_depth, version = args.frame_rate_code, args.sample_rate_code, args.bit_depth_code, 1
    if fault == "rate-change":
        frame_rate = (frame_rate + 1) % 10
    elif fault == "depth-change":
        bit_depth ^= 1
    elif fault == "bad-version":
        version = 2

    sample_count = SAMPLE_COUNT[frame_rate] * (sample_rate + 1)
    bed = bed_definition(args.channels, frame_rate, fault)
    subs = [element(ID_BED, bed, len(bed) + 100000 if fault == "short-element" else None)]
    for number_of_object in range(args.objects):
        description = 2 if fault == "object-change" and number_of_object == 0 else 1
        subs.append(element(ID_OBJECT, object_definition(10 + number_of_object, frame_rate, description)))
    if fault == "dlc":
        subs.append(element(ID_DLC, plex8(100) + struct.pack(">H", 9) + bytes(9)))
    for channel in range(args.channels):
        subs.append(element(ID_PCM, audio_data_pcm(channel + 1, sample_count, 2 + bit_depth, number + channel)))
    subs.append(element(ID_USER, USER_ID + bytes((number + i) & 0xFF for i in range(3 + number * 5))))

    head = Bits()
    head.put(8, version)
    head.put(2, sample_rate)
    head.put(2, bit_depth)
    head.put(4, frame_rate)
    head.plex(8, args.channels + args.objects)  # MaxRendered
    head.plex(8, len(subs))
    iaframe = element(ID_FRAME, head.bytes() + b"".join(subs))

    preamble = bytes((number * 3 + i) & 0xFF for i in range(4 + number % 3))
    return bitstream_frame(preamble, iaframe, preamble_tag=0x03 if fault == "bad-tag" else 0x01)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=5)
    parser.add_argument("--frame-rate-code", type=int, default=0, choices=range(10))
    parser.add_argument("--sample-rate-code", type=int, default=0, choices=range(2))
    parser.add_argument("--bit-depth-code", type=int, default=1, choices=range(2))
    parser.add_argument("--channels", type=int, default=2)
    parser.add_argument("--objects", type=int, default=0)
    parser.add_argument("--fault", choices=FAULTS)
    parser.add_argument("output")
    args = parser.parse_args()

    data = b""
    for number in range(args.frames):
        in_frame = args.fault if number == FAULT_FRAME and args.fault != "truncated" else None
        data += frame(number, args, in_frame)
    if args.fault == "truncated":
        data = data[:-10]
    with open(args.output, "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
