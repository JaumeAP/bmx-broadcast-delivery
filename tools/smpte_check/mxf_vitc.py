# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The Vertical Interval Time Code of SMPTE ST 12-1 clause 10, read from the samples of a VI line (SMPTE ST 436-1), for
mxf_st12.py."""

from collections import namedtuple

BITS = 90  # 10.2: nine groups of a synchronization bit pair and eight bits
ACTIVE_SAMPLES = 720
LUMA_THRESHOLD = 90  # between the logical zero and the logical one of Table 10, as an 8-bit sample
SEARCH_SAMPLES = 100  # bit 0 is in the first samples of the line (10.5)
# lines: total samples of a line at 13.5 MHz, samples from the line synchronizing pulse to the first active sample (ITU-R
# BT.601), 10.5 earliest bit 0 and latest end of bit 89 in microseconds, 10.6 first and last line, line offset of field 2,
# 10.8.1 limits of the logical one and highest logical zero as a part of the white level
System = namedtuple("System", "name samples blanking earliest latest first last field2 one zero")
SYSTEMS = {
    30: System("525/59.94", 858, 122, 10.0, 2.1, 10, 20, 263, (0.70, 0.90), 0.10),
    25: System("625/50", 864, 132, 11.2, 1.9, 6, 22, 313, (500 / 700, 600 / 700), 25 / 700),
}
# start, end: first sample of bit 0 and sample after bit 89. one, zero: mean 8-bit level of the bits, None for 1-bit samples
Line = namedtuple("Line", "bits period start end one zero")


def luma_reader(coding, count, payload):
    """(function: sample number -> 8-bit value, number of samples) of the luma samples of a line, or of the only samples
    there are. None when the coding is not one of ST 436-1 Table 4 or the payload is short."""
    both = coding in (3, 6, 9)
    step, first = (2, 1) if both else (1, 0)  # CB Y CR Y
    if coding in (1, 2, 3) and len(payload) * 8 >= count:
        def read(i):
            i = i * step + first
            return 235 if payload[i >> 3] >> (7 - (i & 7)) & 1 else 16
    elif coding in (4, 5, 6) and len(payload) >= count:
        def read(i):
            return payload[i * step + first]
    elif coding in (7, 8, 9) and len(payload) >= (count + 2) // 3 * 4:
        def read(i):
            word, place = divmod(i * step + first, 3)
            return (int.from_bytes(payload[word * 4 : word * 4 + 4], "big") >> (24 - 10 * place)) & 0xFF
    else:
        return None
    return read, count // step


def read_line(coding, count, payload):
    """The VITC codeword of a VI line, or None when the line has none: the nine synchronization bit pairs tell."""
    reader = luma_reader(coding, count, payload)
    if reader is None:
        return None
    read, samples = reader
    start = next((i for i in range(min(SEARCH_SAMPLES, samples)) if read(i) >= LUMA_THRESHOLD), None)
    if start is None or start == 0:
        return None
    # A nominal bit is 1/115 of a line (10.4); the edge of each synchronization bit pair corrects the place of the next ones
    period = 7.5 * samples / ACTIVE_SAMPLES
    bits, levels, edge = [], ([], []), float(start)
    for group in range(9):
        if edge + 10 * period > samples + 1:
            return None
        for bit in range(10):
            level = read(min(samples - 1, int(edge + (bit + 0.5) * period)))
            bits.append(int(level >= LUMA_THRESHOLD))
            levels[bits[-1]].append(level)
        if bits[-10:-8] != [1, 0]:
            return None
        if group < 8:
            at = int(edge + 10 * period)
            rises = [i for i in range(at - 2, at + 4) if 0 < i < samples and read(i - 1) < LUMA_THRESHOLD <= read(i)]
            edge = float(rises[0]) if rises else edge + 10 * period
    measured = (edge - start) / 80
    one, zero = (None, None) if coding <= 3 else (sum(levels[1]) / len(levels[1]), sum(levels[0]) / len(levels[0]))
    return Line(bits, measured, start, start + BITS * measured, one, zero)


def crc_is_good(bits):
    """10.2.6: the remainder of bits 0 to 89 with the polynomial X^8 + 1 is zero."""
    return all(sum(bits[r::8]) % 2 == 0 for r in range(8))


def codeword(bits):
    """The 64 information bits as eight bytes in the order of SMPTE ST 331 Figure 6."""
    nibbles = [sum(b << i for i, b in enumerate(bits[at : at + 4])) for g in range(8) for at in (10 * g + 2, 10 * g + 6)]
    return pack_nibbles(nibbles)


def pack_nibbles(nibbles):
    """Sixteen groups of four bits in the order of the codeword (time address and binary group in turn, ST 12-2 Table 6) to the
    eight bytes of ST 331 Figure 6: frames, seconds, minutes, hours, binary groups 1 to 8."""
    address, groups = nibbles[0::2], nibbles[1::2]
    return bytes(part[i] | part[i + 1] << 4 for part in (address, groups) for i in range(0, 8, 2))


def line_faults(system, line, count, coding):
    """[(clause, text)] of the timing and the levels of a codeword in a line of 720 luma samples."""
    out = []
    nominal = system.samples / 115
    if abs(line.period - nominal) > 0.02 * nominal + 1 / 80:
        out.append(("12-1:10.4", "a VITC bit is not 1/115 of the line within 2 %"))
    if count // (2 if coding in (3, 6, 9) else 1) == ACTIVE_SAMPLES:
        if line.start + 1 < system.earliest * 13.5 - system.blanking:
            out.append(("12-1:10.5", "the VITC starts less than %s us after the line synchronizing pulse" % system.earliest))
        if line.end - 1 > system.samples - system.latest * 13.5 - system.blanking:
            out.append(("12-1:10.5", "the VITC ends less than %s us before the next line synchronizing pulse" % system.latest))
    if line.one is not None:
        low, high = (16 + 219 * v for v in system.one)
        if not low - 1 <= line.one <= high + 1:
            out.append(("12-1:10.8.1", "the VITC logical one is outside the range of Table 10"))
        if line.zero > 16 + 219 * system.zero + 1:
            out.append(("12-1:10.8.1", "the VITC logical zero is outside the range of Table 10"))
    return out
