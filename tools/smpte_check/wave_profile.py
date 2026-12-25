# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Delivery profile check of a sound file (--profile NAME): the rows of the profile table with the clip wave or bwf.

The chunks of a RIFF, RF64 or BW64 file are read (EBU Tech 3285, EBU Tech 3306, ITU-R BS.2088): coding, channels, sample
rate, bits and, for bwf, the bext chunk of a Broadcast Wave file. The sound itself is not read: levels, loudness and what
each channel holds are not checked.
"""

import os
import struct

FORMAT_PCM, FORMAT_EXTENSIBLE = 0x0001, 0xFFFE
PCM_SUBFORMAT = bytes.fromhex("0100000000001000800000aa00389b71")  # KSDATAFORMAT_SUBTYPE_PCM
SAMPLE_RATE = 48000
BEXT_SIZE = 602  # EBU Tech 3285: the bext chunk without its Coding History
SIZE_IN_DS64 = 0xFFFFFFFF


class NotWave(Exception):
    pass


def _chunks(f, size):
    """{chunk name: (position of the data, stated size)} of the first chunk of each name. The size of a large data chunk is
    in the ds64 chunk."""
    chunks, large = {}, None
    at = 12
    while at + 8 <= size:
        f.seek(at)
        name, length = struct.unpack("<4sI", f.read(8))
        if name == b"ds64":
            table = f.read(16)
            large = int.from_bytes(table[8:16], "little") if len(table) == 16 else None
        if length == SIZE_IN_DS64 and name == b"data" and large is not None:
            length = large
        chunks.setdefault(name, (at + 8, length))
        at += 8 + length + length % 2
    return chunks


def check_wave_profile(rep, profile, path):
    """Compare a WAVE file with one table row. Every finding has the clause 'profile:NAME'."""
    clause = "profile:%s" % profile["profile"]
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(12)
        if len(head) < 12 or head[:4] not in (b"RIFF", b"RF64", b"BW64") or head[8:] != b"WAVE":
            raise NotWave("no RIFF, RF64 or BW64 WAVE header")
        chunks = _chunks(f, size)
        at, length = chunks.get(b"fmt ", (0, 0))
        f.seek(at)
        fmt = f.read(min(length, 40))
    if len(fmt) < 16:
        raise NotWave("no fmt chunk")
    tag, channels, rate, byte_rate, align, bits = struct.unpack("<HHIIHH", fmt[:16])

    if tag != FORMAT_PCM and not (tag == FORMAT_EXTENSIBLE and fmt[24:40] == PCM_SUBFORMAT):
        rep.error(clause, "format tag %04Xh is not PCM" % tag)
    if rate != SAMPLE_RATE:
        rep.error(clause, "sample rate %d Hz, the profile takes %d" % (rate, SAMPLE_RATE))
    if profile["wave_bits"] is not None and bits != profile["wave_bits"]:
        rep.error(clause, "%d bits per sample, the profile takes %d" % (bits, profile["wave_bits"]))
    if profile["channels"] is not None and str(channels) not in profile["channels"]:
        rep.error(clause, "%d channels, the profile takes %s" % (channels, " or ".join(profile["channels"])))
    if align != channels * ((bits + 7) // 8) or byte_rate != rate * align:
        rep.error(clause, "the fmt chunk states %d bytes per sample frame and %d bytes per second, which do not fit its other values" % (
            align, byte_rate))
    else:
        rep.info(clause, "PCM at %d kbps, constant" % (byte_rate * 8 // 1000))

    at, length = chunks.get(b"data", (0, 0))
    if length == 0:
        rep.error(clause, "no sound: the data chunk is absent or empty")
    elif at + length > size:
        rep.error(clause, "the file is cut off: the data chunk states %d bytes, %d are left" % (length, size - at))
    elif align and length % align:
        rep.error(clause, "the data chunk does not end with a whole sample frame")
    if profile["clip"] == "bwf" and chunks.get(b"bext", (0, 0))[1] < BEXT_SIZE:
        rep.error(clause, "no bext chunk: not a Broadcast Wave file (EBU Tech 3285)")
    return rep
