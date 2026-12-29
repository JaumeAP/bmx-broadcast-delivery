# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The metadata block that ED2 (Dolby Atmos over Dolby E) puts after the Dolby E frame, in the same data burst, for
mxf_bursts.py. No public document gives its place: File_DolbyE.cpp of MediaInfoLib reads it there. The metadata is not decoded.

The block, in whole words of the burst: 16 bits of marker, 3 reserved, 1 escape flag, 12 of escape code, 8 of element, 16 of
length in bytes, the element, and 16 of CRC (0x8005 from the element on). At a multiple of four bits the escape code stands for
the start of the Dolby E sync word."""

MARKER = b"\x38\x58"  # 0x5838, as the high bits of a little-endian subframe
HEADER, ELEMENT, SYNC_START = 8, "bb", "078"  # HEADER: hexadecimal digits before the element


def block_words(payload, width, bits):
    """Words of the ED2 block that ends the payload of a burst, or 0. payload: its subframes, of width bytes."""
    at = payload.find(MARKER, width - 2)
    while at >= 0:
        start = at - (width - 2)
        if start % width == 0 and _is_block(_digits(payload[start:], width, bits)):
            return (len(payload) - start) // width
        at = payload.find(MARKER, at + 1)
    return 0


def _digits(samples, width, bits):
    """The words of the burst one after the other, in hexadecimal."""
    return "".join(samples[n : n + width][::-1].hex()[: bits // 4] for n in range(0, len(samples), width))


def _is_block(digits):
    """Whether a whole block with a correct CRC starts here, and only zeros follow it."""
    body = digits[HEADER:]
    if int(digits[4:5] or "0", 16) & 1:
        body = body.replace(digits[5:HEADER], SYNC_START)
    if body[:2] != ELEMENT or len(body) < 6:
        return False
    size = 2 * (3 + int(body[2:6], 16) + 2)
    return len(body) >= size and not body[size:].strip("0") and _remainder(bytes.fromhex(body[:size])) == 0


def _remainder(data):
    """The CRC with the polynomial 0x8005 and the initial value 0; it is 0 over data that ends in its own CRC."""
    value = 0
    for byte in data:
        value ^= byte << 8
        for _ in range(8):
            value = (value << 1 ^ (0x18005 if value & 0x8000 else 0)) & 0xFFFF
    return value
