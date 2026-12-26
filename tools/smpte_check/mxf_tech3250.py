# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The digital audio interface of EBU Tech 3250 (the AES/EBU interface, third edition), for mxf_smpte_check.py.

An MXF file has the 24 bytes of channel status in the Fixed Channel Status Data of an AES3 Audio Descriptor (SMPTE ST 382),
and the whole sub-frames, without their preambles, in the 8-channel AES3 element of SMPTE ST 331 (D-10)."""

import struct
from fractions import Fraction

from mxf_klv import *  # noqa: F401,F403
from mxf_sdticp import Faults
from mxf_structure import _int_item
from mxf_wave import KIND_AES3, MODE_FIXED, audio_rate, is_pcm, sample_bytes, sound_elements

BLOCK = 192  # frames (2.1.11)
PROFESSIONAL, DATA = 0x01, 0x02  # byte 0
AES3_ELEMENT = 0x10  # byte 15 of the key of a Sound Element of a CP Sound Item (byte 13: 06h)
MODE_STANDARD = 2  # Channel Status Mode of ST 382 Table 4


def _states(*rows):
    """The states of a table as numbers: a table shows the lowest bit first."""
    return {sum(int(b) << i for i, b in enumerate(row)) for row in rows}


# Clause 4, the states that are not reserved. (byte, shift, mask, states, name)
FIELDS = (
    (0, 2, 7, _states("000", "100", "110", "111"), "emphasis (byte 0 bits 2 to 4)"),
    (1, 0, 15, _states("0000", "0001", "0010", "0011", "0100", "0101", "0110", "0111", "1000", "1001", "1111"), "channel mode (byte 1 bits 0 to 3)"),
    (1, 4, 15, _states("0000", "0001", "0010", "0011", "0100", "0101"), "user bits management (byte 1 bits 4 to 7)"),
    (2, 0, 7, _states("000", "001", "010", "011"), "use of the auxiliary bits (byte 2 bits 0 to 2)"),
    (2, 3, 7, _states("000", "001", "010", "011", "100", "101"), "word length (byte 2 bits 3 to 5)"),
    (2, 6, 3, _states("00", "01", "10"), "alignment level (byte 2 bits 6 and 7)"),
    (4, 0, 3, _states("00", "01", "10"), "reference signal (byte 4 bits 0 and 1)"),
    (4, 2, 1, {0}, "byte 4 bit 2"),
    (4, 3, 15, _states("0000", "1000", "0100", "1100", "1001", "0101", "1101", "1111"), "sampling frequency (byte 4 bits 3 to 6)"),
    (5, 0, 255, {0}, "byte 5"),
    (22, 0, 15, {0}, "reliability flags (byte 22 bits 0 to 3)"),
)
MULTICHANNEL_MODES = _states("000", "100", "010", "110", "111")  # byte 3 bits 4 to 6, when bit 7 is one
FREQUENCIES_0 = {2: 48000, 1: 44100, 3: 32000}  # byte 0 bits 6 and 7
FREQUENCIES_4 = {1: 24000, 2: 96000, 3: 192000, 9: 22050, 10: 88200, 11: 176400}  # byte 4 bits 3 to 6
MONOPHONIC = 4  # byte 1 bits 0 to 3: 0010
DOUBLE_RATE = _states("0111", "1000", "1001")
WORD_LENGTHS = {4: 1, 2: 2, 6: 3, 1: 4, 5: 0}  # byte 2 bits 3 to 5 -> bits below the longest word (0: the longest)
RATE_TOLERANCE = Fraction(1, 5000)  # between a frequency and 1/1.001 of it

PARITY = bytes(bin(n).count("1") & 1 for n in range(256))
HIGH_NIBBLE = bytes(n & 0xF0 for n in range(256))
BLOCK_START = bytes(n >> 3 & 1 for n in range(256))
STATUS_BIT = bytes(n >> 6 & 1 for n in range(256))


def crcc(status):
    """Appendix 1: the check character of bytes 0 to 22, X^8 + X^4 + X^3 + X^2 + 1 with all ones at the start."""
    register = 0xFF
    for byte in status[:23]:
        register ^= byte
        for _ in range(8):
            register = register >> 1 ^ (0xB8 if register & 1 else 0)
    return register


def is_ard_crcc(status):
    """The value of ARD_ZDF_HDF01a: the same polynomial with the bits of each byte taken in the other order."""
    register = 0xFF
    for byte in status[:23]:
        register ^= byte
        for _ in range(8):
            register = (register << 1 ^ (0x1D if register & 0x80 else 0)) & 0xFF
    return status[23] == register


def status_faults(status, standard=False):
    """[(clause, text)] of the 24 bytes of a channel status block. standard: it says it is a standard implementation (5.2.2)."""
    if not status[0] & PROFESSIONAL:
        return [("3250:5.2.1", "byte 0 bit 0 is 0, shall be 1 (professional use)")]
    out = [("3250:4", "%s has the reserved state %d" % (name, status[byte] >> shift & mask))
           for byte, shift, mask, states, name in FIELDS if status[byte] >> shift & mask not in states]
    if status[3] & 0x80 and status[3] >> 4 & 7 not in MULTICHANNEL_MODES:
        out.append(("3250:4", "multichannel mode (byte 3 bits 4 to 6) has the reserved state %d" % (status[3] >> 4 & 7)))
    for name, text in (("origin (bytes 6 to 9)", status[6:10]), ("destination (bytes 10 to 13)", status[10:14])):
        if any(c != 0 and not 0x20 <= c <= 0x7E for c in text):
            out.append(("3250:4", "channel %s has a character that is not printable ISO 646" % name))
    if status[23] != crcc(status):
        if status[23]:
            out.append(("3250:4", "the CRCC (byte 23) does not agree with bytes 0 to 22"))
        elif standard:
            out.append(("3250:5.2.2", "no CRCC (byte 23), a standard implementation shall have it"))
    first, second = FREQUENCIES_0.get(status[0] >> 6), FREQUENCIES_4.get(status[4] >> 3 & 15)
    double = status[1] & 15 in DOUBLE_RATE
    if first and second and (not double or second != 2 * first):
        out.append(("3250:4", "bytes 0 and 4 give the sampling frequencies %d and %d Hz" % (first, second)))
    return out


def rate_fault(status, rate):
    """Byte 4: the sampling frequency, with its scaling flag, against the rate of the samples. None, or the text."""
    second, scaled = FREQUENCIES_4.get(status[4] >> 3 & 15), bool(status[4] & 0x80)
    first = FREQUENCIES_0.get(status[0] >> 6)
    said = Fraction(second or (first if scaled and first else 0))
    if not said or not rate:
        return None
    if scaled:
        said = said * 1000 / 1001
    allowed = [rate, 2 * rate] if status[1] & 15 in DOUBLE_RATE else [rate]
    if any(abs(said / r - 1) <= RATE_TOLERANCE for r in allowed):
        return None
    return "the sampling frequency is %.2f Hz, the sound has %.2f Hz" % (said, rate)


def unused_mask(status):
    """2.2.1 and byte 2: the bits of a 24-bit sample that the word length says are zero. The auxiliary bits are left out."""
    if status[0] & DATA or status[2] >> 3 & 7 not in WORD_LENGTHS:
        return 0
    unused = (1 << WORD_LENGTHS[status[2] >> 3 & 7]) - 1
    return unused if status[2] & 7 == 4 else unused << 4  # 001: words of 24 bits, else of 20 bits


def check_tech3250(rep, sets, containers, headers, descriptors, data):
    """descriptors: track_descriptors(). headers: essence_containers(). Returns {(BodySID, channel): channel status blocks} of the
    8-channel AES3 elements."""
    fixed = 0
    for kind, items in sets:
        statuses = _entries(items, 0x3D11, 24) if kind == KIND_AES3 else []
        check_fixed_status(rep, statuses, _entries(items, 0x3D10, 1), audio_rate(items))
        fixed += sum(1 for s in statuses if any(s))
    if fixed:
        rep.info("3250:4", "channel status of %d channels read in the descriptors" % fixed)
        for sound in sound_elements(containers, headers, descriptors):
            statuses = _entries(sound.items, 0x3D11, 24) if sound.kind == KIND_AES3 and is_pcm(sound.items) else []
            width = sample_bytes(sound.items) if statuses else None
            if width in (2, 3, 4) and _int_item(sound.items, 0x3D0A, ">H", 2) == width * len(statuses):
                check_status_samples(rep, sound.where, sound.elements, statuses, width, data)
    return check_aes3_elements(rep, containers, _generic_rate(sets), data)


# --- The Fixed Channel Status Data of an AES3 Audio Descriptor


def _entries(items, tag, size):
    """The entries of an array Item; none when it is not one of entries of that size (ST 382 reports it)."""
    raw = items.get(tag, b"")
    count, length = struct.unpack(">II", raw[:8]) if len(raw) >= 8 else (0, 0)
    return [bytes(raw[8 + n * size : 8 + (n + 1) * size]) for n in range(count)] if length == size and len(raw) == 8 + count * size else []


def check_fixed_status(rep, statuses, modes, rate):
    """statuses: the entries of 24 bytes, one for each channel. modes: the entries of Channel Status Mode."""
    for channel, status in enumerate(statuses):
        if status[23] != crcc(status) and is_ard_crcc(status):
            rep.warn("3250:4", "Fixed Channel Status Data of channel %d: the CRCC (byte 23) is the %02xh of ARD_ZDF_HDF01a, EBU Tech 3250 gives %02xh" % (
                channel + 1, status[23], crcc(status)))
            rep.departures["EBU Tech 3250"] = "the CRCC is the one that ARD_ZDF_HDF01a gives"
            status = status[:23] + bytes([crcc(status)])
        mode = modes[channel][0] if channel < len(modes) else None
        if not any(status) and mode != MODE_FIXED:
            continue
        faults = status_faults(status, mode == MODE_STANDARD)
        text = rate_fault(status, rate) if status[0] & PROFESSIONAL else None
        for clause, fault in faults + ([("3250:4", text)] if text else []):
            rep.error(clause, "Fixed Channel Status Data of channel %d: %s" % (channel + 1, fault))
    for channel in range(0, len(statuses) - 1, 2):
        one, two = (s[0] >> 6 if s[0] & PROFESSIONAL else 0 for s in statuses[channel : channel + 2])
        if one and two and one != two:
            rep.error("3250:2.1.1", "channels %d and %d of one interface have different sampling frequencies" % (channel + 1, channel + 2))


def check_status_samples(rep, where, elements, statuses, width, data):
    """2.2.1 and 2.2.2 c: the samples against the word length and the monophonic mode of their channel status. width: bytes of
    a sample, with one sample of each status in turn."""
    block = width * len(statuses)
    masks = [unused_mask(s).to_bytes(3, "little")[-width:] if width <= 3 else bytes(1) + unused_mask(s).to_bytes(3, "little") for s in statuses]
    mono = [c for c in range(0, len(statuses) - 1, 2) if statuses[c][0] & PROFESSIONAL and statuses[c][1] & 15 == MONOPHONIC]
    bad_words, bad_pairs = set(), set()
    if not mono and not any(any(m) for m in masks):
        return
    for e in elements:
        for at in range(e.vpos, e.vpos + e.length // block * block, (1 << 22) // block * block):
            raw = bytes(data[at : min(at + (1 << 22) // block * block, e.vpos + e.length // block * block)])
            for channel, mask in enumerate(masks):
                if any(m and any(v & m for v in set(raw[channel * width + n :: block])) for n, m in enumerate(mask)):
                    bad_words.add(channel)
            for channel in mono:
                planes = [(raw[channel * width + n :: block], raw[(channel + 1) * width + n :: block]) for n in range(width)]
                if any(a != b for a, b in planes) and any(any(b) for _, b in planes):
                    bad_pairs.add(channel)
    for channel in sorted(bad_words):
        rep.error("3250:2.2.1", "%s: channel %d has samples with bits set below the word length of its channel status" % (where, channel + 1))
    for channel in sorted(bad_pairs):
        rep.error("3250:2.2.2", "%s: monophonic mode, and channel %d is not equal to channel %d or zero" % (where, channel + 2, channel + 1))


# --- The 8-channel AES3 element of ST 331 7.1


class _Channel:
    """The channel status blocks of one channel, from the C bits of its sub-frames."""

    def __init__(self):
        self.bits = None  # the C bits since the last block start, None before the first one
        self.blocks = {}  # 24 bytes -> first element with them
        self.wrong = None  # the first element with a block of another length

    def add(self, n, starts, bits):
        last, at = 0, starts.find(1)
        while at >= 0:
            if self.bits is not None:
                self._close(n, self.bits + bits[last:at])
            self.bits, last = b"", at
            at = starts.find(1, at + 1)
        if self.bits is not None:
            self.bits = (self.bits + bits[last:])[: BLOCK + 1]

    def _close(self, n, bits):
        if len(bits) != BLOCK:
            self.wrong = n if self.wrong is None else self.wrong
        else:
            self.blocks.setdefault(bytes(sum(bits[i + b] << b for b in range(8)) for i in range(0, BLOCK, 8)), n)


def check_aes3_elements(rep, containers, sound_rate, data):
    """The sub-frames of the 8-channel AES3 elements. sound_rate: the Audio Sampling Rate, or None."""
    found = {}
    for sid, packages in containers.items():
        elements = [e for p in packages for e in p.elements if e.key[12] == 0x06 and e.key[14] == AES3_ELEMENT]
        if elements:
            blocks = _check_stream(rep, "BodySID %d, 8-channel AES3" % sid, elements, sound_rate, data)
            found.update({(sid, c): statuses for c, statuses in enumerate(blocks)})
    return found


def _check_stream(rep, where, elements, sound_rate, data):
    faults = Faults(where + " element")
    channels = [_Channel() for _ in range(8)]
    used = [0] * 8
    active, static = False, False
    for n, e in enumerate(elements):
        value = bytes(data[e.vpos : e.vpos + e.length])
        if len(value) < 4 or not value[0] & 0x80 or (len(value) - 4) % 32:
            continue  # ST 331 7.1: bit b7 says that the F, V, U, C and P bits are there
        active = True
        planes = [value[4 + k :: 4] for k in range(4)]
        sums = [int.from_bytes(p, "big") for p in (planes[0].translate(HIGH_NIBBLE), *planes[1:])]
        odd = (sums[0] ^ sums[1] ^ sums[2] ^ sums[3]).to_bytes(len(planes[0]), "big").translate(PARITY)
        starts, bits = planes[0].translate(BLOCK_START), planes[3].translate(STATUS_BIT)
        for c in range(8):
            if not value[3] >> c & 1:
                continue
            if 1 in odd[c::8]:
                faults.add("error", "3250:2.1.7", n, "channel %d has sub-frames with odd parity" % (c + 1))
            for k, (mask, shift) in enumerate(((0xF0, -4), (0xFF, 4), (0xFF, 12), (0x0F, 20))):
                for v in set(planes[k][c::8]):
                    used[c] |= (v & mask) << shift if shift >= 0 else (v & mask) >> 4
            if b"\1\1" in starts[c::8]:
                static = True  # the earlier definition of the F bit, which does not mark a block
            else:
                channels[c].add(n, starts[c::8], bits[c::8])
    if not active:
        rep.not_read("EBU Tech 3250", "the channel status of the D-10 sound, its elements say that they have none")
        return []
    if static:
        rep.not_read("EBU Tech 3250", "the channel status of a D-10 sound with an F bit that does not mark the blocks")
    for c, channel in enumerate(channels):
        if channel.wrong is not None:
            faults.add("error", "3250:2.1.11", channel.wrong, "channel %d has a block that is not 192 frames" % (c + 1))
        for status, n in channel.blocks.items():
            for clause, text in status_faults(status):
                faults.add("error", clause, n, "channel %d: %s" % (c + 1, text))
            text = rate_fault(status, sound_rate) if status[0] & PROFESSIONAL else None
            if text:
                faults.add("error", "3250:4", n, "channel %d: %s" % (c + 1, text))
        unused = used[c]
        for status in channel.blocks:
            unused &= unused_mask(status) if status[0] & PROFESSIONAL else 0
        if channel.blocks and unused:
            faults.add("error", "3250:2.2.1", 0, "channel %d has samples with bits set below the word length of its channel status" % (c + 1))
    faults.finish(rep)
    rep.info("3250:2", "%s: %d channel status blocks read" % (where, sum(len(ch.blocks) for ch in channels)))
    return [list(ch.blocks) for ch in channels]


def _generic_rate(sets):
    """The Audio Sampling Rate of the Generic Sound Essence Descriptor, when all of them have the same."""
    rates = {audio_rate(items) for kind, items in sets if kind == 0x42}
    return rates.pop() if len(rates) == 1 else None
