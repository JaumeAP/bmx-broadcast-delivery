# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Time code (SMPTE ST 12-1) and Ancillary Time Code packets (SMPTE ST 12-2) for mxf_smpte_check.py.

The time code of an MXF file is in the Timecode Components of the Header Metadata, in the System Items (SMPTE ST 385 System
Metadata Pack and Package Metadata Set, System Scheme 1 time code array), in the ANC packets and in the VI lines (SMPTE ST
436-1). Each place gives codewords of 64 bits, here eight bytes in the order of SMPTE ST 331 Figure 6."""

import datetime
import struct

from mxf_klv import *  # noqa: F401,F403
from mxf_essence import track_descriptors
from mxf_sdticp import METADATA_SET_PREFIX, SYSTEM_PACK_KEY, TIMECODE_TAG, Faults
from mxf_structure import KIND_TIMECODE, Model, _int_item
from mxf_vitc import SYSTEMS, codeword, crc_is_good, line_faults, pack_nibbles, read_line

SYSTEM_SCHEME_1 = bytes.fromhex("0d0103011402")  # bytes 9 to 14 of the key; byte 15: first or second element
SCHEME_1_TIMECODE = 0x0102
VBI_LINE, ANC_PACKET = 0x01, 0x02  # byte 15 of the key of a Data Element
PICTURE_KINDS = (0x27, 0x28, 0x29, 0x51)

COUNTS = {24: 24, 25: 25, 30: 30, 48: 24, 50: 25, 60: 30}  # nominal frame rate -> frame numbers in a second (5.2, 6.2, 7.2, 12.1)
COUNT_CLAUSES = {30: "12-1:5.2", 25: "12-1:6.2", 24: "12-1:7.2"}
TIME_ZONES = {code for tens in range(4) for code in range(tens * 16, tens * 16 + 16)} - {
    0x26, 0x27, 0x28, 0x29, 0x30, 0x31, 0x33, 0x34, 0x35, 0x36, 0x37}  # ST 309 Table 2: without the undefined and deprecated codes

ATC_LTC, ATC_VITC1, ATC_VITC2 = 0, 1, 2
ATC_NAMES = {ATC_LTC: "ATC_LTC", ATC_VITC1: "ATC_VITC1", ATC_VITC2: "ATC_VITC2"}
FIELD_OF_WRAPPING = {0x02: 1, 0x12: 1, 0x03: 2, 0x13: 2}


class Timebase:
    """What the frame rate says about the count. count: frame numbers in a second. pairs: each address names two frames."""

    def __init__(self, rate):
        self.rate = rate
        self.nominal = round(rate) if rate else None
        self.known = self.nominal in COUNTS
        self.count = COUNTS.get(self.nominal, 30)
        self.pairs = self.known and self.nominal > 30


class Codeword:
    """The fields of the eight bytes (8.2 to 8.4; the flag bits of Tables 3 and 7 depend on the count)."""

    def __init__(self, value, count):
        self.value = value
        self.units = [b & 15 for b in value[:4]]
        self.frame, self.second, self.minute, self.hour = (
            (b >> 4 & mask) * 10 + (b & 15) for b, mask in zip(value[:4], (3, 7, 7, 3)))
        self.drop, self.color = bool(value[0] & 0x40), bool(value[0] & 0x80)
        bit27, bit43, bit59 = value[1] >> 7, value[2] >> 7, value[3] >> 7
        self.mark = bit59 if count == 25 else bit27  # polarity correction in LTC, field mark in VITC
        bgf0, bgf2 = (bit27, bit43) if count == 25 else (bit43, bit59)
        self.groups = bgf2 << 2 | (value[3] >> 6 & 1) << 1 | bgf0
        self.address = (self.hour, self.minute, self.second, self.frame)

    def faults(self, base):
        """[(level, clause, text)] of the codeword alone."""
        out = []
        clause = COUNT_CLAUSES[base.count]
        if max(self.units) > 9:
            out.append(("error", "12-1:8.2", "a units digit of the time address is not decimal"))
        elif self.hour > 23 or self.minute > 59 or self.second > 59 or self.frame >= base.count:
            out.append(("error", clause, "the time address is above 23:59:59:%02d" % (base.count - 1)))
        elif self.drop and base.count == 30 and self.minute % 10 and self.second == 0 and self.frame < 2:
            out.append(("error", "12-1:5.2.2", "a drop frame time address that the count omits (frame 00 or 01 of a minute)"))
        if base.known and self.drop and base.count != 30:
            out.append(("warn", "12-1:8.3.1", "drop frame flag set at %s frames per second, which have no drop frame count" % base.nominal))
        elif base.known and self.drop and base.rate.denominator == 1:
            out.append(("warn", "12-1:5.2.2", "drop frame flag set at %s frames per second, which need no compensation" % base.rate))
        if base.known and self.color and base.count == 24:
            out.append(("warn", "12-1:9.2.2", "color frame flag set at 24 frames per second, where it is not used"))
        if self.groups == 3:
            out.append(("error", "12-1:8.4.4", "binary group flags 011, which are reserved"))
        elif self.groups in (4, 6):
            fault = _date_fault(self.value[4:8])
            if fault:
                out.append(("error", "12-1:8.4.5" if self.groups == 4 else "12-1:8.4.7", fault))
        return out

    def number(self, count):
        """Place of the address in the 24 hours, with the omitted numbers taken out."""
        minutes = self.hour * 60 + self.minute
        dropped = 2 * (minutes - minutes // 10) if self.drop and count == 30 else 0
        return (minutes * 60 + self.second) * count + self.frame - dropped


def _date_fault(groups):
    """ST 309 5.1 to 5.3: the binary groups with the flags of a date and time zone."""
    digits = [n for b in groups[:3] for n in (b & 15, b >> 4)]
    if max(digits) > 9:
        return "the date of the binary groups (ST 309) is not decimal"
    if groups[3] & 0x80 == 0:  # YYMMDD
        try:
            datetime.date(2000 + digits[5] * 10 + digits[4], digits[3] * 10 + digits[2], digits[1] * 10 + digits[0])
        except ValueError:
            return "the binary groups (ST 309) hold no date YYMMDD"
    if groups[3] & 0x3F not in TIME_ZONES:
        return "the time zone code of the binary groups (ST 309) is reserved or deprecated"
    return None


class Sequence:
    """The codewords of one carrier, one for each frame, in the order of the frames."""

    def __init__(self, name, base, faults):
        self.name, self.base, self.faults = name, base, faults
        self.previous = None  # (Codeword, step that led to it)

    def add(self, n, value):
        word = Codeword(value, self.base.count)
        found = word.faults(self.base)
        for level, clause, text in found:
            self.faults.add(level, clause, n, "%s: %s" % (self.name, text))
        self._follow(n, word if not any(level == "error" for level, _, _ in found) else None)
        return word

    def _follow(self, n, word):
        before, self.previous = self.previous, (word, None) if word else None
        if not (word and before and self.base.known):
            return
        last, last_step = before
        count = self.base.count
        step = (word.number(count) - last.number(count)) % _day(word.drop, count) if word.drop == last.drop else None
        self.previous = (word, step)
        clause = COUNT_CLAUSES[count]
        if count == 30 and not word.drop and not last.drop and _omits(last, word):
            self.faults.add("error", "12-1:8.3.1", n, "%s: the count omits frames 00 and 01 of a minute and the drop frame flag is zero" % self.name)
        elif self.base.pairs and step == 1 and last_step == 1:
            self.faults.add("error", "12-1:12.1", n, "%s: the count goes up in two frames that follow each other, shall be every other frame" % self.name)
        elif step == 0 and (not self.base.pairs or last_step == 0):
            self.faults.add("error", clause, n, "%s: the time address repeats, shall be unique for each frame%s" % (
                self.name, " pair" if self.base.pairs else ""))
        elif step not in (0, 1):
            self.faults.add("warn", clause, n, "%s: the time address does not follow the one before it" % self.name)


def _day(drop, count):
    """Number of addresses in 24 hours: a drop frame count omits 18 in ten minutes."""
    return 24 * 3600 * count - (24 * 6 * 18 if drop and count == 30 else 0)


def _omits(last, word):
    minutes = (last.hour * 60 + last.minute + 1) % 1440
    return last.second == 59 and last.frame == 29 and (word.hour * 60 + word.minute, word.second, word.frame) == (minutes, 0, 2) and minutes % 10


def check_st12(rep, sets, containers, data):
    """Every time code of the file."""
    _check_components(rep, sets)
    descriptors = track_descriptors(sets)
    for sid, packages in containers.items():
        views = [v for (body, _), v in descriptors.items() if body == sid]
        picture = next((v for v in views if v[0] in PICTURE_KINDS), None)
        rate = picture[2] if picture else next((v[2] for v in views if v[2]), None)
        _Carriers(rep, sid, Timebase(rate), picture[1] if picture else {}).check(packages, data)


def _check_components(rep, sets):
    """The Start Timecode and the Drop Frame flag of each Timecode Component."""
    model = Model(sets)
    found = {}  # finding -> None, once each: every Package repeats the same time code
    for _, package in model.packages.values():
        for view in model.tracks_of(package):
            for kind, items in view.comps:
                if kind == KIND_TIMECODE:
                    found.update(dict.fromkeys(component_findings(items, view.rate)))
    for level, clause, text in found:
        line = "Timecode Component: " + text
        if level == "error":
            rep.error(clause, line)
        elif level == "warn":
            rep.warn(clause, line)
        else:
            rep.info(clause, line)


def component_findings(items, rate):
    """[(level, clause, text)] of the Items of a Timecode Component on a Track of the Edit Rate."""
    start, nominal = _int_item(items, 0x1501, ">q", 8), _int_item(items, 0x1502, ">H", 2)
    drop = items.get(0x1503, b"\0") != b"\0"
    if start is None or nominal is None or start < 0:
        return []  # B.17
    if nominal not in COUNTS:
        return [("info", "12-1:1", "%d frames per second, ST 12-1 has no count for it" % nominal)]
    count, out = COUNTS[nominal], []
    if drop and count != 30:
        out.append(("error", "12-1:8.3.1", "Drop Frame at %d frames per second, which have no drop frame count" % nominal))
        drop = False
    elif drop and rate is not None and rate.denominator == 1:
        out.append(("warn", "12-1:5.2.2", "Drop Frame at %s frames per second, which need no compensation" % rate))
    frames = start * count // nominal
    if frames >= _day(drop, count):
        return out + [("error", COUNT_CLAUSES[count], "Start Timecode %d is after 23:59:59:%02d" % (start, count - 1))]
    if drop:
        tens, rest = divmod(frames, 17982)
        frames += 18 * tens + (2 * ((rest - 2) // 1798) if rest >= 2 else 0)
    seconds, frame = divmod(frames, count)
    return out + [("info", COUNT_CLAUSES[count], "starts at %02d:%02d:%02d%s%02d, %d frame numbers in a second%s" % (
        seconds // 3600, seconds // 60 % 60, seconds % 60, ";" if drop else ":", frame, count, " for pairs of frames" if nominal > 30 else ""))]


def _structures(value):
    """(Line Number, Wrapping Type, Payload Sample Coding, Payload Sample Count, Payload Array) of a VI or ANC Element."""
    at = 2
    for _ in range(int.from_bytes(value[:2], "big")):
        if at + 14 > len(value):
            return
        line, wrapping, coding, samples, count, size = struct.unpack(">HBBHII", value[at : at + 14])
        at += 14 + count * size
        if at > len(value):
            return
        yield line, wrapping, coding, samples, value[at - count * size : at]


def _local_items(value, header):
    """(tag, value) of the items of a set whose tag and length are of the struct format header."""
    at, size = 0, struct.calcsize(header)
    while at + size <= len(value):
        tag, length = struct.unpack(header, value[at : at + size])
        yield tag, value[at + size : at + size + length]
        at += size + length


def system_codewords(key, value):
    """[(carrier name, codeword)] of an element of the System Item."""
    out = []
    if key == SYSTEM_PACK_KEY and len(value) == 57:
        for name, stamp in (("System Item, creation date", value[23:40]), ("System Item, user date", value[40:57])):
            if stamp[0] == TIMECODE_TAG:
                out.append((name, stamp[1:9]))
    elif key[:14] == METADATA_SET_PREFIX:
        out = [("Package Metadata Set %02xh" % key[14], v[:8]) for tag, v in _local_items(value, ">BH") if tag == TIMECODE_TAG and len(v) == 16]
    elif key[8:14] == SYSTEM_SCHEME_1:
        for tag, v in _local_items(value, ">HH"):
            if tag == SCHEME_1_TIMECODE and len(v) >= 8 and v[4:8] == b"\0\0\0\x08":
                out += [("System Scheme 1 time code %d" % i, v[at : at + 8]) for i, at in enumerate(range(8, len(v) - 7, 8))]
    return out


class Atc:
    """An Ancillary Time Code packet: the user data words of ST 12-2 Table 1."""

    def __init__(self, coding, samples, payload):
        self.faults = []  # (clause, text)
        self.ten_bits = coding in (7, 8, 9)
        words = _anc_words(self.ten_bits, samples, payload)
        self.low = [w & 0xFF for w in words]
        self.found = self.low[:2] == [0x60, 0x60]
        self.kind = None
        if not self.found:
            return
        if len(words) < 3 or self.low[2] != 16 or len(words) < 19:
            self.faults.append(("12-2:5", "the data count is not 10h"))
            return
        if self.ten_bits:
            if any((w >> 8) != _parity(w) for w in words[:19]):
                self.faults.append(("12-2:6.1.1", "wrong parity bits b8 and b9"))
            if len(words) > 19 and (words[19] ^ _checksum(words[:19])) & 0x3FF:
                self.faults.append(("12-2:5", "wrong checksum (ST 291-1)"))
        data = self.low[3:19]
        if any(w & 7 for w in data):
            self.faults.append(("12-2:6.1.4", "bits b2 to b0 of the user data words are not zero"))
        self.kind = sum((w >> 3 & 1) << i for i, w in enumerate(data[:8]))
        self.dbb2 = sum((w >> 3 & 1) << i for i, w in enumerate(data[8:]))
        self.value = pack_nibbles([w >> 4 for w in data])
        if self.kind >= 0x80:
            self.faults.append(("12-2:6.2.1", "payload type %02xh is reserved" % self.kind))


def _anc_words(ten_bits, samples, payload):
    if not ten_bits:
        return list(payload[:samples])
    words = []
    for at in range(0, len(payload) - 3, 4):
        group = int.from_bytes(payload[at : at + 4], "big")
        words += [group >> 22, group >> 12 & 0x3FF, group >> 2 & 0x3FF]
    return words[:samples]


def _parity(word):
    """Bits b9 and b8 of a word: b8 is the even parity of b7 to b0, b9 is not b8."""
    return 1 if bin(word & 0xFF).count("1") % 2 else 2


def _checksum(words):
    total = sum(w & 0x1FF for w in words) & 0x1FF
    return total | (~total << 1 & 0x200)


class _Carriers:
    """The time codes inside the Content Packages of one Essence Container."""

    def __init__(self, rep, sid, base, picture):
        self.rep, self.base = rep, base
        self.faults = Faults("BodySID %d, Content Package" % sid)
        self.sequences = {}
        layout = picture.get(0x320C, b"\0")
        height = _int_item(picture, 0x3202, ">I", 4) or 0
        self.interlaced, self.segmented = layout in (b"\1", b"\3"), layout == b"\4"
        height *= 2 if layout in (b"\1", b"\4") else 1
        self.lines = 1125 if height in (1080, 1088) else 750 if height == 720 else None
        self.standard = height is not None and 0 < height <= 608
        self.atc = []  # for each ANC Element: (Content Package, {payload type: number of packets})
        self.marks = []  # (Content Package, address, field mark) of the VITC data above 30 frames per second

    def check(self, packages, data):
        for n, package in enumerate(packages):
            for element in package.elements:
                key = element.key
                if key[12] in (0x04, 0x14):
                    for name, value in system_codewords(key, bytes(data[element.vpos : element.vpos + element.length])):
                        self._sequence(name).add(n, value)
                elif key[12] == 0x17 and key[14] in (VBI_LINE, ANC_PACKET):
                    value = bytes(data[element.vpos : element.vpos + element.length])
                    (self._vi_element if key[14] == VBI_LINE else self._anc_element)(n, value)
        self._check_transmission()
        self._check_pairs()
        self.faults.finish(self.rep)
        for name in self.sequences:
            self.rep.info("12-2:5" if name in ATC_NAMES.values() else "12-1:8", "time code read: %s" % name)

    def _sequence(self, name):
        if name not in self.sequences:
            self.sequences[name] = Sequence(name, self.base, self.faults)
        return self.sequences[name]

    # --- Ancillary Time Code, ST 12-2

    def _anc_element(self, n, value):
        kinds, words = {}, {}
        for line, wrapping, coding, samples, payload in _structures(value):
            packet = Atc(coding, samples, payload)
            if not packet.found:
                continue
            for clause, text in packet.faults:
                self.faults.add("error", clause, n, "Ancillary Time Code: %s" % text)
            if packet.kind is None:
                continue
            kinds[packet.kind] = kinds.get(packet.kind, 0) + 1
            self._check_place(n, packet.kind, line, wrapping, coding)
            if packet.kind not in ATC_NAMES:
                continue
            name = ATC_NAMES[packet.kind]
            if packet.kind in words:
                if words[packet.kind].address != Codeword(packet.value, self.base.count).address:
                    self.faults.add("error", "12-2:9", n, "%s: two packets of one frame with different time addresses" % name)
                continue
            words[packet.kind] = word = self._sequence(name).add(n, packet.value)
            if packet.kind != ATC_LTC:
                self._check_vitc_packet(n, packet, word)
        self.atc.append((n, kinds))
        if ATC_LTC in words and any(words[k].address != words[ATC_LTC].address for k in (ATC_VITC1, ATC_VITC2) if k in words):
            self.faults.add("warn", "12-2:6.2.1", n, "the ATC_VITC and the ATC_LTC packets have different time addresses, they should match")

    def _check_place(self, n, kind, line, wrapping, coding):
        """8.2.1: high definition systems."""
        if self.lines is None:
            return
        if coding in (5, 8, 11):
            self.faults.add("error", "12-2:8.2.1", n, "Ancillary Time Code in the color difference stream, shall be in the Y stream")
        second_field = 571 if self.lines == 1125 and (self.interlaced or self.segmented) else 9
        wanted = {ATC_LTC: 10, ATC_VITC1: 9, ATC_VITC2: second_field}.get(kind)
        if wanted is None:
            if line in (9, 10, second_field):
                self.faults.add("warn", "12-2:8.2.1", n, "Ancillary Time Code of payload type %02xh on line %d, which is for LTC or VITC" % (kind, line))
        elif wrapping < 0x10 or line != wanted:
            self.faults.add("warn", "12-2:8.2.1", n, "%s in %s, line %d, should be in HANC, line %d" % (
                ATC_NAMES[kind], "HANC" if wrapping >= 0x10 else "VANC", line, wanted))

    def _check_vitc_packet(self, n, packet, word):
        name, second = ATC_NAMES[packet.kind], packet.kind == ATC_VITC2
        if self.interlaced and self.base.known and not self.base.pairs:
            if word.mark != second:
                self.faults.add("error", "12-2:9.1", n, "%s with the field mark flag %d" % (name, word.mark))
        elif self.base.known and not self.base.pairs and not self.segmented:
            if second or word.mark:
                self.faults.add("warn", "12-2:7.2", n, "%s with the field mark flag %d, a progressive system should use ATC_VITC1 with zero" % (name, word.mark))
        elif self.base.pairs:
            self.marks.append((n, word.address, word.mark))
            if word.mark != second:
                self.faults.add("warn", "12-2:7.2", n, "%s with the field mark flag %d, the two should go together" % (name, word.mark))
        select = packet.dbb2 & 0x1F
        if self.standard and select and self.base.count in SYSTEMS:
            system = SYSTEMS[self.base.count]
            if not system.first <= select <= system.last - (2 if packet.dbb2 & 0x20 else 0):
                self.faults.add("error", "12-2:6.2.2.1", n, "%s: VITC line select number %d is not in Table 4 for %s" % (name, select, system.name))

    def _check_transmission(self):
        """7.2: LTC data in every frame, VITC data in every field, once there is any."""
        kinds = [k for _, found in self.atc for k in found]
        for n, found in self.atc:
            vitc = found.get(ATC_VITC1, 0) + found.get(ATC_VITC2, 0)
            if ATC_LTC in kinds and ATC_LTC not in found:
                self.faults.add("error", "12-2:7.2", n, "no ATC_LTC packet, shall be in every frame")
            if (ATC_VITC1 in kinds or ATC_VITC2 in kinds) and vitc < (2 if self.interlaced or self.segmented else 1):
                self.faults.add("error", "12-2:7.2", n, "fewer ATC_VITC packets than one for each %s" % (
                    "field or segment" if self.interlaced or self.segmented else "frame"))

    def _check_pairs(self):
        """9.2: the field mark flag is zero in the first frame of a pair and one in the second, or always zero."""
        if not any(mark for _, _, mark in self.marks):
            return
        for before, after in zip(self.marks, self.marks[1:]):
            if before[1] == after[1] and after[0] == before[0] + 1 and (before[2], after[2]) != (0, 1):
                self.faults.add("error", "12-2:9.2", after[0], "field mark flags %d and %d in a pair of frames, shall be 0 and 1" % (before[2], after[2]))

    # --- Vertical Interval Time Code, ST 12-1 clause 10

    def _vi_element(self, n, value):
        system = SYSTEMS.get(self.base.count) if self.base.known and not self.base.pairs else None
        found = {1: [], 2: []}  # field -> [(line, Codeword)]
        for line, wrapping, coding, samples, payload in _structures(value):
            read = read_line(coding, samples, payload)
            if read is None:
                continue
            field = FIELD_OF_WRAPPING.get(wrapping) or (2 if system and line > system.field2 else 1)
            if coding in (2, 5, 8):
                self.faults.add("error", "12-1:10.6.3", n, "VITC in the color difference samples, shall be in the luma channel")
            if not crc_is_good(read.bits):
                self.faults.add("error", "12-1:10.2.6", n, "VITC on line %d: the CRC does not agree with the codeword" % line)
                continue
            if system:
                for clause, text in line_faults(system, read, samples, coding):
                    self.faults.add("warn", clause, n, text)
                if not system.first <= line - (system.field2 if field == 2 else 0) <= system.last:
                    self.faults.add("error", "12-1:10.6", n, "VITC on line %d, outside the lines of %s" % (line, system.name))
            found[field].append((line, codeword(read.bits)))
        for field, words in found.items():
            if words:
                self._check_field(n, field, words)
        if system and found[1] and found[2] and {at for at, _ in found[1]} != {at - system.field2 for at, _ in found[2]}:
            self.faults.add("error", "12-1:10.6", n, "the VITC is not on the same lines in each field")

    def _check_field(self, n, field, words):
        first = self._sequence("VITC, field %d" % field).add(n, words[0][1])
        if first.mark != field - 1:
            self.faults.add("error", "12-1:10.2.4", n, "VITC of field %d with the field mark flag %d" % (field, first.mark))
        for _, value in words[1:]:
            other = Codeword(value, self.base.count)
            if (other.address, other.drop, other.color) != (first.address, first.drop, first.color):
                self.faults.add("error", "12-1:10.7", n, "VITC lines of field %d with different time addresses or flags" % field)
