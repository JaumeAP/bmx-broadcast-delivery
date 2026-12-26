# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""ITU-T H.264 Annex B byte stream reading for mxf_smpte_check.py."""

from collections import namedtuple
from fractions import Fraction

SLICES = (1, 2, 3, 4, 5)  # nal_unit_type of the coded slices
IDR_SLICE, SEI, SPS, PPS = 5, 6, 7, 8
FILLER = 12
RECOVERY_POINT = 6  # SEI payloadType
HIGH_PROFILES = (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135)  # 7.3.2.1.1: profiles with chroma_format_idc
P, B, I, SP, SI = 0, 1, 2, 3, 4  # slice_type modulo 5

# constraints: the byte with constraint_set0_flag in its first bit. width, height: the frame after cropping. frame_only:
# frame_mbs_only_flag. bit_rates: BitRate[SchedSelIdx] of the NAL and VCL HRD parameters, in bit/s. raw: the NAL unit.
# id: seq_parameter_set_id. order_type, order_bits: pic_order_cnt_type and the bits of pic_order_cnt_lsb. frame_rate: the
# fixed frame rate, or None.
SequenceParameters = namedtuple("SequenceParameters", "profile constraints level width height chroma depth frame_only max_ref_frames bit_rates "
                                "separate_planes frame_num_bits raw id order_type order_bits frame_rate")
# sps, pps: the NAL units of the access unit, [bytes]. fields: bottom_field_flag of each field, () for a frame. types: the slice
# types. idr: every slice is an IDR one. random_access: an IDR picture or an I picture with a recovery point.
AccessUnit = namedtuple("AccessUnit", "sps pps fields types idr random_access")
# A frame or a field. field: bottom_field_flag, None for a frame. type: P, B or I. reference: nal_ref_idc is not 0. order: the
# picture order count, None when it is of type 1. key: the values that change in the first slice of another picture
Picture = namedtuple("Picture", "field type idr reference order key")


class Bits:
    """The fields of an RBSP (7.2, 9.1). Reading after the end gives an IndexError."""

    def __init__(self, nal):
        self.data = nal[1:].replace(b"\0\0\x03", b"\0\0")
        self.at = 0

    def u(self, count):
        value = 0
        for _ in range(count):
            value = value << 1 | self.data[self.at >> 3] >> (7 - (self.at & 7)) & 1
            self.at += 1
        return value

    def ue(self):
        zeros = 0
        while not self.u(1):
            zeros += 1
        return (1 << zeros) - 1 + self.u(zeros)

    def se(self):
        value = self.ue()
        return (value + 1) // 2 if value & 1 else -(value // 2)


def _skip_scaling_lists(bits, count):
    for n in range(count):
        if bits.u(1):
            last = following = 8
            for _ in range(16 if n < 6 else 64):
                if following:
                    following = (last + bits.se()) % 256
                last = following or last


def _hrd_bit_rates(bits):
    """E.1.2 and equation E-37."""
    count, scale = bits.ue() + 1, bits.u(4)
    bits.u(4)
    rates = []
    for _ in range(count):
        rates.append((bits.ue() + 1) << (6 + scale))
        bits.ue()
        bits.u(1)
    bits.u(20)
    return rates


def _vui(bits):
    """E.1.1 as far as the HRD parameters: (bit rates, fixed frame rate or None)."""
    rate = None
    if bits.u(1) and bits.u(8) == 255:  # aspect_ratio_idc, Extended_SAR
        bits.u(32)
    if bits.u(1):  # overscan
        bits.u(1)
    if bits.u(1):  # video signal type
        bits.u(4)
        if bits.u(1):
            bits.u(24)
    if bits.u(1):  # chroma location
        bits.ue()
        bits.ue()
    if bits.u(1):  # timing
        ticks, scale = bits.u(32), bits.u(32)
        if bits.u(1) and ticks and scale:
            rate = Fraction(scale, 2 * ticks)
    return tuple(r for _ in ("NAL", "VCL") if bits.u(1) for r in _hrd_bit_rates(bits)), rate


def parse_sps(nal):
    """7.3.2.1.1. None when the NAL unit is cut."""
    try:
        bits = Bits(nal)
        profile, constraints, level = bits.u(8), bits.u(8), bits.u(8)
        sps_id = bits.ue()
        chroma, depth, separate = 1, 8, 0
        if profile in HIGH_PROFILES:
            chroma = bits.ue()
            separate = bits.u(1) if chroma == 3 else 0
            depth = 8 + bits.ue()
            bits.ue()
            bits.u(1)
            if bits.u(1):
                _skip_scaling_lists(bits, 12 if chroma == 3 else 8)
        frame_num_bits = 4 + bits.ue()
        order, order_bits = bits.ue(), 0
        if order == 0:
            order_bits = 4 + bits.ue()
        elif order == 1:
            bits.u(1)
            bits.se()
            bits.se()
            for _ in range(bits.ue()):
                bits.se()
        max_ref_frames = bits.ue()
        bits.u(1)
        width, units = (bits.ue() + 1) * 16, bits.ue() + 1
        frame_only = bits.u(1)
        height = units * 16 * (2 - frame_only)
        if not frame_only:
            bits.u(1)
        bits.u(1)
        if bits.u(1):  # frame cropping, 7.4.2.1.1
            x = 2 if chroma in (1, 2) and not separate else 1
            y = (2 if chroma == 1 else 1) * (2 - frame_only)
            width -= x * (bits.ue() + bits.ue())
            height -= y * (bits.ue() + bits.ue())
        bit_rates, frame_rate = _vui(bits) if bits.u(1) else ((), None)
    except IndexError:
        return None
    return SequenceParameters(profile, constraints, level, width, height, chroma, depth, bool(frame_only), max_ref_frames, bit_rates,
                              bool(separate), frame_num_bits, nal, sps_id, order, order_bits, frame_rate)


def has_sei_message(nal, payload_type):
    """7.3.2.3: the SEI NAL unit has a message of this type."""
    data, at = nal[1:].replace(b"\0\0\x03", b"\0\0"), 0
    while at + 2 < len(data):
        values = []
        for _ in ("type", "size"):
            value = 0
            while at < len(data) and data[at] == 0xFF:
                value += 255
                at += 1
            values.append(value + (data[at] if at < len(data) else 0))
            at += 1
        if values[0] == payload_type:
            return True
        at += values[1]
    return False


def read_access_unit(data, start, end, sps=None):
    """The AccessUnit in data[start:end]. sps: the SequenceParameters in force, for an access unit without them. None when the
    slices can not be read."""
    parameters = {SPS: [], PPS: []}
    fields, types, idr, recovery = [], set(), [], False
    for kind, at, size in nal_units(data, start, end):
        at = data.find(b"\x01", at) + 1
        if kind in parameters:
            nal = bytes(data[at : at + size]).split(b"\0\0\x01")[0].rstrip(b"\0")
            parameters[kind].append(nal)
            sps = parse_sps(nal) if kind == SPS else sps
        elif kind == SEI:
            recovery = recovery or has_sei_message(bytes(data[at : at + size]).split(b"\0\0\x01")[0].rstrip(b"\0"), RECOVERY_POINT)
        elif kind in SLICES:
            if sps is None:
                return None
            idr.append(kind == IDR_SLICE)
            if kind in (3, 4):
                continue
            try:
                bits = Bits(bytes(data[at : min(at + 40, end)]))
                bits.ue()
                types.add(bits.ue() % 5)
                bits.ue()
                bits.u((2 if sps.separate_planes else 0) + sps.frame_num_bits)
                if not sps.frame_only and bits.u(1):
                    bottom = bits.u(1)
                    if bottom not in fields:
                        fields.append(bottom)
            except IndexError:
                return None
    if not types:
        return None
    idr_picture = all(idr)
    intra = types == {I}
    first_field_intra = I in types and B not in types and bool(fields)  # an I field followed by a P field
    return AccessUnit(parameters[SPS], parameters[PPS], tuple(fields), frozenset(types), idr_picture,
                      any(idr) or recovery and (intra or first_field_intra))


class Decoder:
    """The parameter sets in force and the state of the picture order count, from one picture to the next in decoding order."""

    def __init__(self):
        self.sps, self.pps = {}, {}  # id -> SequenceParameters; id -> seq_parameter_set_id
        self.msb, self.lsb, self.offset, self.frame_num = 0, 0, 0, 0

    def parameter_set(self, kind, nal):
        """Returns the id, None for a parameter set that is cut."""
        if kind == SPS:
            sps = parse_sps(nal)
            if sps is not None:
                self.sps[sps.id] = sps
            return sps.id if sps is not None else None
        try:
            bits = Bits(nal)
            pps_id = bits.ue()
            self.pps[pps_id] = bits.ue()
        except IndexError:
            return None
        return pps_id

    def picture(self, nal, previous):
        """7.3.3, 7.4.1.2.4: the Picture that a slice starts, or previous when it is another slice of it. None when the slice
        can not be read. nal: the first bytes of the slice."""
        reference, idr = nal[0] >> 5 & 3 != 0, nal[0] & 0x1F == IDR_SLICE
        try:
            bits = Bits(nal)
            bits.ue()
            kind = bits.ue() % 5
            kind, pps_id = {SP: P, SI: I}.get(kind, kind), bits.ue()
            sps = self.sps[self.pps[pps_id]]
            if sps.separate_planes:
                bits.u(2)
            frame_num = bits.u(sps.frame_num_bits)
            field = bits.u(1) if not sps.frame_only and bits.u(1) else None
            idr_id = bits.ue() if idr else None
            lsb = bits.u(sps.order_bits) if sps.order_type == 0 else None
        except (IndexError, KeyError):
            return None
        key = (frame_num, field, reference, idr_id, lsb)
        if previous is not None and key == previous.key:
            if kind != previous.type and I in (kind, previous.type) or kind == B:  # a picture with slices of several types
                kind = B if B in (kind, previous.type) else P
                return previous._replace(type=kind)
            return previous
        return Picture(field, kind, idr, reference, self._order(sps, idr, reference, frame_num, lsb), key)

    def _order(self, sps, idr, reference, frame_num, lsb):
        """8.2.1.1 and 8.2.1.3, without memory_management_control_operation 5."""
        if sps.order_type == 0:
            size = 1 << sps.order_bits
            msb, last = (0, 0) if idr else (self.msb, self.lsb)
            if lsb < last and last - lsb >= size // 2:
                msb += size
            elif lsb > last and lsb - last > size // 2:
                msb -= size
            if reference:
                self.msb, self.lsb = msb, lsb
            return msb + lsb
        if sps.order_type == 1:
            return None
        self.offset = 0 if idr else self.offset + (1 << sps.frame_num_bits if self.frame_num > frame_num else 0)
        self.frame_num = frame_num
        return 2 * (self.offset + frame_num) - (0 if reference else 1)


def nal_units(data, start, end):
    """[(nal_unit_type, offset, size)] of an access unit in data[start:end]. The size goes from the start code, with its
    zero_byte, to the next one, so it has the zero bytes that follow the NAL unit."""
    starts = []
    at = data.find(b"\0\0\x01", start, end)
    while 0 <= at < end - 3:
        starts.append((data[at + 3] & 0x1F, at - 1 if at > start and data[at - 1] == 0 else at))
        at = data.find(b"\0\0\x01", at + 3, end)
    stops = [at for _, at in starts[1:]] + [end]
    return [(kind, at, stop - at) for (kind, at), stop in zip(starts, stops)]


def coded_frame_size(data, start, end):
    """The coded frame size of SMPTE RDD 32 C.1.1: "the total length of the slice data and the padding bytes". The other NAL
    units (access unit delimiter, parameter sets, SEI) are not counted. None when there is no slice."""
    units = nal_units(data, start, end)
    first = next((n for n, unit in enumerate(units) if unit[0] in SLICES), None)
    if first is None:
        return None
    return sum(size for kind, _, size in units[first:] if kind in SLICES or kind == FILLER)
