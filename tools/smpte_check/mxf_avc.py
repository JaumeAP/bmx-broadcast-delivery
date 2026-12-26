# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""ITU-T H.264 Annex B byte stream reading for mxf_smpte_check.py."""

from collections import namedtuple

SLICES = (1, 2, 3, 4, 5)  # nal_unit_type of the coded slices
IDR_SLICE, SEI, SPS, PPS = 5, 6, 7, 8
FILLER = 12
RECOVERY_POINT = 6  # SEI payloadType
HIGH_PROFILES = (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135)  # 7.3.2.1.1: profiles with chroma_format_idc
P, B, I = 0, 1, 2  # slice_type modulo 5

# constraints: the byte with constraint_set0_flag in its first bit. width, height: the frame after cropping. frame_only:
# frame_mbs_only_flag. bit_rates: BitRate[SchedSelIdx] of the NAL and VCL HRD parameters, in bit/s. raw: the NAL unit.
SequenceParameters = namedtuple("SequenceParameters", "profile constraints level width height chroma depth frame_only max_ref_frames bit_rates "
                                "separate_planes frame_num_bits raw")
# sps, pps: the NAL units of the access unit, [bytes]. fields: bottom_field_flag of each field, () for a frame. types: the slice
# types. idr: every slice is an IDR one. random_access: an IDR picture or an I picture with a recovery point.
AccessUnit = namedtuple("AccessUnit", "sps pps fields types idr random_access")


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


def _vui_bit_rates(bits):
    """E.1.1 as far as the HRD parameters."""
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
        bits.u(65)
    return tuple(rate for _ in ("NAL", "VCL") if bits.u(1) for rate in _hrd_bit_rates(bits))


def parse_sps(nal):
    """7.3.2.1.1. None when the NAL unit is cut."""
    try:
        bits = Bits(nal)
        profile, constraints, level = bits.u(8), bits.u(8), bits.u(8)
        bits.ue()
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
        order = bits.ue()
        if order == 0:
            bits.ue()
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
        bit_rates = _vui_bit_rates(bits) if bits.u(1) else ()
    except IndexError:
        return None
    return SequenceParameters(profile, constraints, level, width, height, chroma, depth, bool(frame_only), max_ref_frames, bit_rates,
                              bool(separate), frame_num_bits, nal)


def _has_recovery_point(nal):
    """7.3.2.3: the SEI NAL unit has a recovery point message."""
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
        if values[0] == RECOVERY_POINT:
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
            recovery = recovery or _has_recovery_point(bytes(data[at : at + size]).split(b"\0\0\x01")[0].rstrip(b"\0"))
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
