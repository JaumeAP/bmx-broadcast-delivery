# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The syntax elements of ITU-T H.264 7.3 and 9.1 as text of bits, for the unit tests that build AVC streams."""


def u(value, width):
    return format(value, "0%db" % width) if width else ""


def ue(value):
    text = format(value + 1, "b")
    return "0" * (len(text) - 1) + text


def se(value):
    return ue(2 * value - 1 if value > 0 else -2 * value)


def nal(header, bits):
    """A NAL unit without its start code, with the trailing bits and the emulation prevention bytes."""
    bits += "1"
    bits += "0" * (-len(bits) % 8)
    out, zeros = bytearray([header]), 0
    for at in range(0, len(bits), 8):
        byte = int(bits[at : at + 8], 2)
        if zeros >= 2 and byte <= 3:
            out.append(3)
            zeros = 0
        out.append(byte)
        zeros = zeros + 1 if byte == 0 else 0
    return bytes(out)


def hrd(*bit_rates):
    out = ue(len(bit_rates) - 1) + u(0, 4) + u(0, 4)
    for bit_rate in bit_rates:
        out += ue(bit_rate // 64 - 1) + ue(99) + u(0, 1)
    return out + u(0, 20)
