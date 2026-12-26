# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Decodes an AudioDataDLC element, the lossless audio of SMPTE ST 2098-2:2022 (Table 10, 10.7 and Annex B)."""

from operator import mul

SUB_BLOCKS = {0: (10, 200), 1: (10, 192), 2: (8, 200), 3: (5, 200), 4: (5, 192), 5: (4, 200), 6: (5, 100), 7: (4, 120), 8: (4, 100)}  # Table 30, at 48 kHz
INTERPOLATION = (-138, 305, -618, 1128, -1952, 3377, -6450, 20688, 20688, -6450, 3377, -1952, 1128, -618, 305, -138)  # Table B.1, the odd indexes
ONE = 1 << 20


class DlcError(ValueError):
    """clause: the clause of the rule that the element breaks."""

    def __init__(self, clause, text):
        super().__init__(text)
        self.clause = clause


def _int32(value):
    return ((value + 0x80000000) & 0xFFFFFFFF) - 0x80000000


class _Reader:
    """The bits of the element as text: the residual has thousands of fields, and str.find reads a unary code at once."""

    def __init__(self, data):
        self.bits, self.pos = bin(int.from_bytes(b"\x01" + data, "big"))[3:], 0

    def read(self, size):
        end = self.pos + size
        if end > len(self.bits):
            raise DlcError("9.6", "ends inside a field of %d bits" % size)
        value = int(self.bits[self.pos : end], 2) if size else 0
        self.pos = end
        return value

    def unary(self):
        end = self.bits.find("0", self.pos)
        if end < 0:
            raise DlcError("9.6", "ends inside a unary code")
        value, self.pos = end - self.pos, end + 1
        return value


def _regions(reader, sub_blocks, name):
    """[(sub blocks, coefficients)] of the predictor: 10.7.5 to 10.7.8 or 10.7.16 to 10.7.19."""
    regions = []
    for _ in range(reader.read(2)):
        length, order = reader.read(4), reader.read(5)
        regions.append((length, [reader.read(10) for _ in range(order)]))
        if length == 0:
            raise DlcError("10.7.6", "RegionLength%s is 0" % name)
    if regions and sum(length for length, _ in regions) != sub_blocks:
        raise DlcError("10.7.6", "the RegionLength%s codes add up to %d, shall be %d" % (name, sum(length for length, _ in regions), sub_blocks))
    return regions


def _residual(reader, sub_blocks, size):
    """10.7.10 to 10.7.15: each sub block in PCM or in Rice/Golomb code, a sign after each value that is not 0."""
    out = []
    for _ in range(sub_blocks):
        rice, bits = reader.read(1), reader.read(5)
        for _ in range(size):
            value = reader.unary() << bits if rice else 0
            value += reader.read(bits)
            out.append(-value if value and reader.read(1) else value)
    return out


def _direct_form(codes):
    """B.7: the lattice coefficients to the coefficients of a direct form filter."""
    a = [ONE]
    for j, code in enumerate(codes, 1):
        k = (code - 512) << 11
        a.append(0)
        a = [ONE] + [a[i] + _int32((k * a[j - i]) >> 20) for i in range(1, j + 1)]
    return a[1:]


def _predict(residual, regions, size):
    """B.8: the filter keeps its memory from one region to the next."""
    if not regions:
        return residual
    out, at = [0] * 32, 0
    for length, codes in regions:
        order, reverse = len(codes), _direct_form(codes)[::-1]
        for value in residual[at : at + length * size]:
            total = -sum(map(mul, out[len(out) - order :], reverse))
            out.append(_int32(value + _int32(total >> 20)))
        at += length * size
    return out[32:]


def _upsample(pcm):
    """B.9: the base layer at 96 kHz."""
    padded, out = [0] * 15 + pcm, []
    for k in range(len(pcm)):
        window = padded[k : k + 16]
        out += [window[7], _int32(sum(map(mul, window, INTERPOLATION)) >> 15)]
    return out


def decode(data, frame_rate, sample_rate):
    """The samples of the element, left-justified in 32 bits as B.10 gives them. data: the bytes after DLCSize."""
    if frame_rate not in SUB_BLOCKS:
        raise DlcError("10.7", "the element is in an IAFrame with a frame rate that is not an integer")
    sub_blocks, size = SUB_BLOCKS[frame_rate]
    reader = _Reader(data)
    rate, shift = reader.read(2), reader.read(5)
    if rate != sample_rate:
        raise DlcError("10.2.2", "DLCSampleRate code %d, the SampleRate of the IAFrame is %d" % (rate, sample_rate))
    regions = _regions(reader, sub_blocks, "48")
    pcm = _predict(_residual(reader, sub_blocks, size), regions, size)
    if rate == 1:
        regions = _regions(reader, sub_blocks, "96")
        extension = _predict(_residual(reader, sub_blocks, size * 2), regions, size * 2)
        pcm = [a + b for a, b in zip(extension, _upsample(pcm))]
    rest = reader.bits[reader.pos :]
    if len(rest) >= 8 or "1" in rest:
        raise DlcError("9.6", "%d bits after the last sub block, shall be the AlignBits, set to 0" % len(rest))
    return [value << shift for value in pcm]
