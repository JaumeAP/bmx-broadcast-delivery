# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The FSK synchronization signal of SMPTE ST 430-12:2023 in a channel of a D-Cinema Sound Track File, for dcp_iab_check.py."""

import math
from fractions import Fraction

from mxf_sdticp import Faults

SYMBOL_RATE = 12000  # clause 5: 4 samples of each symbol at 48 kHz, 8 at 96 kHz
EDIT_RATES = {24: (0, 4), 25: (1, 4), 30: (2, 4), 48: (3, 2), 50: (4, 2), 60: (5, 2), 96: (6, 1), 100: (7, 1), 120: (8, 1)}  # Tables 2 and 3
SYNC_WORD = 0x4D56
PEAK, TOLERANCE = 0.1, 0.001  # the values of Figure 2 have three decimals


def crc16(value, bits):
    """6.2.6: x16 + x12 + x5 + 1, registers at zero, the first bit of the packet first."""
    crc = 0
    for n in range(bits - 1, -1, -1):
        feedback = crc >> 15 ^ value >> n & 1
        crc = (crc << 1 ^ (0x1021 if feedback else 0)) & 0xFFFF
    return crc


def symbols(samples):
    """{(bit, first sign): the samples of the symbol}, Figure 2."""
    return {(bit, sign): [sign * PEAK * math.sin(math.pi * (1 + bit) * (k + 0.5) / samples) for k in range(samples)] for bit in (0, 1) for sign in (1, -1)}


class _Reader:
    """Reads the symbols of an Edit Unit. A symbol that is seen again is not compared again."""

    def __init__(self, width, samples):
        self.width, self.samples = width, samples
        self.table, self.known = symbols(samples), {}

    def read(self, raw):
        """[(bit, first sign)], with None for what is not a symbol."""
        size = self.width * self.samples
        out = []
        for at in range(0, len(raw), size):
            part = raw[at : at + size]
            if part not in self.known:
                self.known[part] = self._match(part)
            out.append(self.known[part])
        return out

    def _match(self, part):
        scale = 1 << 8 * self.width - 1
        values = [int.from_bytes(part[n : n + self.width], "little", signed=True) / scale for n in range(0, len(part), self.width)]
        return next((name for name, wanted in self.table.items() if all(abs(v - w) <= TOLERANCE for v, w in zip(values, wanted))), None)


def _units(parts, size):
    """The bytes of each whole Edit Unit from the parts of a channel."""
    held = b""
    for part in parts:
        held += part
        whole = len(held) // size * size
        for at in range(0, whole, size):
            yield held[at : at + size]
        held = held[whole:]


def check_fsk(rep, where, parts, width, sound_rate, edit_rate, uuid):
    """parts: the samples of the channel, of width bytes. uuid: the 16 bytes that identify the Track File. Returns whether the
    channel has a synchronization signal."""
    code, packets = EDIT_RATES.get(edit_rate, (None, None))
    if code is None or sound_rate not in (48000, 96000):
        rep.error("430-12:6.2.2", "%s: Edit Rate %s and %s Hz, the signal does not have them" % (where, edit_rate, sound_rate))
        return False
    samples = sound_rate // SYMBOL_RATE
    per_unit = int(Fraction(sound_rate) / edit_rate)
    reader, faults = _Reader(width, samples), Faults(where + ", Edit Unit")
    last, found = None, False
    for n, raw in enumerate(_units(parts, per_unit * width)):
        read = reader.read(raw)
        if None in read:
            if not any(raw):
                faults.add("error", "430-12:5", n, "silence, no synchronization signal")
            else:
                faults.add("error", "430-12:5", n, "samples that are not those of Figure 2")
            last = None
            continue
        found = True
        signs = [sign for _, sign in read]
        # a zero ends half a cycle and a one a whole cycle: the next symbol goes on with the slope
        follows = [-sign if bit == 0 else sign for bit, sign in read]
        if signs[1:] != follows[:-1] or (last is not None and last != signs[0]):
            faults.add("error", "430-12:5", n, "the polarity of a symbol does not follow the one before it")
        last = follows[-1]
        length = len(read) // packets
        for p in range(packets):
            bits = int("".join(str(bit) for bit, _ in read[p * length : (p + 1) * length]), 2)
            for clause, text in _packet_faults(bits, length, code, (n * packets + p) % 4, n, uuid):
                faults.add("error", "430-12:" + clause, n, text)
    faults.finish(rep)
    return found


def _packet_faults(bits, length, code, index, unit, uuid):
    """(clause, text) of a SyncPacket, Table 1. index: the UUIDSubIndex that it has to have. unit: the number of the Edit Unit."""
    def field(at, size):
        return bits >> length - at - size & (1 << size) - 1

    if field(0, 16) != SYNC_WORD:
        yield "7.2.1", "no SyncWord at the start of a packet"
        return
    if field(80, 16) != crc16(field(0, 80), 80):
        yield "6.2.6", "the CRC of a packet is not valid"
        return
    if field(16, 4) != code:
        yield "6.2.2", "EditRate code %d, shall be %d" % (field(16, 4), code)
    if field(20, 2) or field(96, 4):
        yield "6.2.7", "reserved bits are not zero"
    if field(22, 2) != index:
        yield "6.2.3", "UUIDSubIndex %d, shall be %d" % (field(22, 2), index)
    if field(24, 32) != int.from_bytes(uuid[4 * field(22, 2) :][:4], "big"):
        yield "8", "the UUID is not that of the Track File"
    if field(56, 24) != unit & 0xFFFFFF:
        yield "7.2.2" if unit == 0 else "6.2.5", "the EditUnitIndex is not the number of the Edit Unit"
    if bits & (1 << length - 100) - 1:
        yield "6.2.8", "RemBits is not zero"
