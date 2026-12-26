# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""ITU-T H.264 Annex B byte stream reading for mxf_smpte_check.py."""

SLICES = (1, 2, 3, 4, 5)  # nal_unit_type of the coded slices
FILLER = 12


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
