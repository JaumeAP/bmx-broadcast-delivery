# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Contents of the SDTI-CP compatible System Item (SMPTE ST 385, ST 326, ST 331) and of the ANC Frame Element (SMPTE ST
436-1), as SMPTE RDD 9 and RDD 32 use them, for mxf_smpte_check.py. The caller gives the clause each finding cites."""

import struct

from mxf_klv import *  # noqa: F401,F403

SYSTEM_PACK_KEY = bytes.fromhex("060e2b34020501010d01030104010100")
METADATA_SET_PREFIX = bytes.fromhex("060e2b34024301010d0103010401")  # byte 15 set type, byte 16 Metadata Block Count
SET_NAMES = {0x02: "Package", 0x03: "Picture", 0x04: "Sound", 0x05: "Data"}
CP_RATES = {24: 1, 25: 2, 30: 3, 48: 4, 50: 5, 60: 6, 72: 7, 75: 8, 90: 9, 96: 10, 100: 11, 120: 12}  # ST 326, bits 5 to 1
UMID_TAG, KLV_TAG, TIMECODE_TAG = 0x83, 0x88, 0x81
ANC_WRAPPINGS = (0x01, 0x02, 0x03, 0x04, 0x11, 0x12, 0x13, 0x14)
ANC_CODINGS = {4: 8, 5: 8, 6: 8, 7: 10, 8: 10, 9: 10, 10: 8, 11: 8, 12: 8}  # Payload Sample Coding -> bits


class Faults:
    """Findings of a rule that every Content Package repeats: one line for each, with the first place and the count."""

    def __init__(self, unit):
        self.unit = unit
        self.found = {}  # (report function, clause, text) -> [first, count]

    def add(self, report, clause, at, text):
        self.found.setdefault((report, clause, text), [at, 0])[1] += 1

    def finish(self, rep):
        for (report, clause, text), (first, count) in self.found.items():
            line = "%s %d%s: %s" % (self.unit, first, " and %d more" % (count - 1) if count > 1 else "", text)
            if report == "error":
                rep.error(clause, line)
            else:
                rep.warn(clause, line)


def cp_rate_byte(rate):
    """The Content Package rate byte of ST 326 for an Edit Rate, or None."""
    code = CP_RATES.get(round(rate)) if rate else None
    return None if code is None else code << 1 | (0 if rate.denominator == 1 else 1)


def multiple_descriptor_label(sets):
    for kind, items in sets:
        if kind == 0x44 and 0x3004 in items:
            return bytes(items[0x3004])
    return None


def check_system_packs(rep, clause, sets, klvs, data, has_data, rate):
    """The System Metadata Packs: length, Bitmap, Content Package rate, Continuity Count, Essence Container label, dates."""
    label = multiple_descriptor_label(sets)
    faults = Faults("System Item")
    previous = None
    packs = [k for k in klvs if bytes(k[1]) == SYSTEM_PACK_KEY]
    for n, (_, _, vpos, length) in enumerate(packs):
        if length != 57:
            faults.add("error", clause, n, "System Metadata Pack of %d bytes, the length shall be fixed at 57" % length)
            continue
        value = bytes(data[vpos : vpos + length])
        if len(value) != 57:
            faults.add("error", clause, n, "System Metadata Pack truncated: %d of 57 bytes present" % len(value))
            continue
        bitmap, count = value[0], struct.unpack(">H", value[5:7])[0]
        if previous is not None and not 1 <= (count - previous) % 65536 < 32768:
            faults.add("error", clause, n, "Continuity Count does not increase from the one before it")
        previous = count
        if label is not None and value[7:23] != label:
            faults.add("error", clause, n, "System Metadata Pack label %s differs from the Multiple Descriptor Essence Container %s" % (value[7:23].hex(), label.hex()))
        expected = 0x5E if has_data else 0x5C
        if bitmap != expected:
            faults.add("warn", clause, n, "System Metadata Bitmap %02xh, should be %02xh" % (bitmap, expected))
        wanted = cp_rate_byte(rate)
        if wanted is not None and value[1] != wanted:
            faults.add("error", clause, n, "Content Package rate %02xh, the Edit Rate %s is %02xh in SMPTE ST 326" % (value[1], rate, wanted))
        if any(value[23:40]):
            faults.add("warn", clause, n, "Package creation date is not blank, it should be")
        _check_timecode(faults, clause, n, value[40:57], rate)
    faults.finish(rep)


def _check_timecode(faults, clause, n, stamp, rate):
    """ST 331 9.2: type 81h, the ST 12-1 time code in eight bytes, eight bytes of zero."""
    if stamp[0] != TIMECODE_TAG:
        faults.add("error", clause, n, "the User Date starts with %02xh, the LTC shall be described there with 81h" % stamp[0])
        return
    if any(stamp[9:]):
        faults.add("error", clause, n, "the last eight bytes of the User Date are not zero")
    # From 48 frames per second on, the time code counts pairs of frames (ST 12-1)
    limits = (int(-(-(rate if rate <= 30 else rate / 2) // 1)) if rate else 30, 60, 60, 24)
    digits = [(b >> 4 & mask) * 10 + (b & 15) for b, mask in zip(stamp[1:5], (3, 7, 7, 3))]
    if any(b & 15 > 9 for b in stamp[1:5]) or any(d >= m for d, m in zip(digits, limits)):
        faults.add("error", clause, n, "the LTC is not a valid time code")


def check_metadata_sets(rep, clauses, klvs, data):
    """The Package, Picture, Sound and Data Metadata Sets. clauses: set type (02h to 05h) -> clause."""
    faults = Faults("Metadata Set")
    n = -1
    for _, key, vpos, length in klvs:
        if key[:14] != METADATA_SET_PREFIX or key[14] not in clauses:
            continue
        n += 1
        clause, name = clauses[key[14]], "%s Metadata Set" % SET_NAMES[key[14]]
        blocks = []
        value = bytes(data[vpos : vpos + length])
        at = 0
        while at + 3 <= len(value):
            size = value[at + 1] << 8 | value[at + 2]
            blocks.append((value[at], size))
            at += 3 + size
        if at != len(value):
            faults.add("error", clause, n, "%s: its Metadata Blocks do not end where the set ends" % name)
            continue
        if len([b for b in blocks if b[0] != 0x80]) != key[15] and len(blocks) != key[15]:
            faults.add("error", clause, n, "%s: the key says %d Metadata Blocks, the set has %d" % (name, key[15], len(blocks)))
        if key[14] != 0x02:
            continue
        for i, (tag, size) in enumerate(blocks):
            if tag == UMID_TAG and i > 0:
                faults.add("warn", clause, n, "%s: the UMID should be the first Metadata Block" % name)
            if tag == UMID_TAG and size not in (0, 32, 64):
                faults.add("error", clause, n, "%s: UMID of %d bytes, shall be 32 or 64" % (name, size))
    faults.finish(rep)


def check_anc_elements(rep, clause, values, wrappings=ANC_WRAPPINGS, codings=tuple(ANC_CODINGS), typical=None, alignment=None):
    """ST 436-1 7, Table 7: the ANC Packets of each element. values: the element values. wrappings and codings: the Wrapping
    Types and Payload Sample Codings the caller's document allows. typical: the (wrappings, codings) it only calls typical.
    alignment: the Payload Byte Arrays are padded to a multiple of it."""
    faults = Faults("Data Element")
    for n, value in enumerate(values):
        for text in _anc_faults(value, wrappings, codings):
            faults.add("error", clause, n, text)
        for wrapping, coding, size in _anc_packets(value):
            if typical and (wrapping not in typical[0] or coding not in typical[1]):
                faults.add("warn", clause, n, "Wrapping Type %02xh and Payload Sample Coding %d, not the typical settings" % (wrapping, coding))
            if alignment and size % alignment:
                faults.add("error", clause, n, "Payload Byte Array not padded to %d bytes" % alignment)
    faults.finish(rep)


def _anc_packets(value):
    """(Wrapping Type, Payload Sample Coding, bytes in the Payload Array) of the ANC Packets."""
    at = 2
    for _ in range(int.from_bytes(value[:2], "big")):
        if at + 14 > len(value):
            return
        wrapping, coding, _, count, size = struct.unpack(">BBHII", value[at + 2 : at + 14])
        yield wrapping, coding, count * size
        at += 14 + count * size


def _anc_faults(value, wrappings, codings):
    if len(value) < 2:
        return ["no Number of ANC Packets"]
    out = []
    at = 2
    for _ in range(value[0] << 8 | value[1]):
        if at + 14 > len(value):
            return out + ["the element ends inside an ANC Packet"]
        wrapping, coding, samples, count, size = struct.unpack(">BBHII", value[at + 2 : at + 14])
        payload = value[at + 14 : at + 14 + count * size]
        at += 14 + count * size
        if at > len(value):
            return out + ["the element ends inside an ANC Packet"]
        if size != 1:
            out.append("Payload Array Element Length %d, shall be 1" % size)
        if wrapping not in wrappings:
            out.append("Wrapping Type %02xh, shall be %s" % (wrapping, " or ".join("%02xh" % w for w in wrappings)))
        if coding not in codings:
            out.append("Payload Sample Coding %d, shall be %s" % (coding, " or ".join(str(c) for c in codings)))
        bits = ANC_CODINGS.get(coding)
        if bits is None:
            continue
        if count < (samples if bits == 8 else (samples + 2) // 3 * 4):
            out.append("Payload Sample Count %d does not fit in a Payload Array of %d bytes" % (samples, count))
            continue
        # The Data Count is the third word; the packet has the DID, SDID, DC, user data and, with 10 bits, the checksum.
        words = (payload[2] if bits == 8 and count > 2 else (payload[2] << 8 | payload[3]) >> 2 & 0xFF if bits == 10 and count > 3 else 0)
        expected = words + (3 if bits == 8 else 4)
        if samples != expected:
            out.append("Payload Sample Count %d, the Data Count %d of the packet gives %d" % (samples, words, expected))
    return out
