#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""VC-3 frames with the header and the End-Of-Frame signature of SMPTE ST 2019-1:2016, and a payload of zeros that no
decoder can show. The values come from its Tables 8, 9, C.1 and C.2, not from the checker.
Usage: vc3_essence.py COMPRESSION_ID FRAMES OUTPUT
"""

import struct
import sys

# Compression ID -> (bytes of a frame, samples per line, active lines, bit depth, interlaced, coding units, header version, SSC)
STREAMS = {
    1235: (917504, 1920, 1080, 10, 0, 1, 1, 0), 1238: (917504, 1920, 1080, 8, 0, 1, 1, 0),
    1242: (606208, 1920, 540, 8, 1, 2, 1, 0), 1244: (606208, 1440, 540, 8, 1, 2, 1, 0),
    1256: (1835008, 1920, 1080, 10, 0, 1, 2, 2), 1260: (417792, 1440, 1080, 8, 1, 1, 2, 0),
    1270: (7286784, 3840, 2160, 12, 0, 1, 3, 2), 1272: (3641344, 3840, 2160, 8, 0, 1, 3, 0),
}


def unit(cid, size, width, height, depth, interlaced, ffc, version, ssc, header_size=640, vbr=0, crc=0, alpha=0, par=(0, 0),
         eof=bytes.fromhex("600dc0de")):
    """One coding unit of `size` bytes."""
    raw = bytearray(size)
    raw[0:5] = struct.pack(">IB", header_size, version)
    raw[5:8] = bytes([vbr << 4 | ffc, 0x80 | crc << 4, 0xA0 | alpha])
    raw[0x18:0x1C] = struct.pack(">HH", height, width)
    raw[0x1C] = (par[0] >> 8) << 2 | par[1] >> 8
    raw[0x1D:0x21] = struct.pack(">H", height) + bytes([par[0] & 0xFF, par[1] & 0xFF])
    raw[0x21] = {8: 1, 10: 2, 12: 3}[depth] << 5 | 0x18
    raw[0x22] = 0x88 | interlaced << 2
    raw[0x28:0x2C] = struct.pack(">I", cid)
    raw[0x2C] = ssc << 5
    raw[-4:] = eof
    return bytes(raw)


def frame(stream, **changes):
    """A frame of a Compression ID in STREAMS; `changes` replace arguments of unit(), or the bytes of the whole frame (frame_size)."""
    size, width, height, depth, interlaced, units, version, ssc = STREAMS[stream]
    size = changes.pop("frame_size", size)
    fields = {"cid": stream, "size": size // units, "width": width, "height": height, "depth": depth, "interlaced": interlaced,
              "version": version, "ssc": ssc, "header_size": 640 if height <= 1088 else 640 + 4 * ((height - 1088 + 15) // 16)}
    fields.update(changes)
    return b"".join(unit(**{"ffc": n + 2 if units == 2 else 1, **fields}) for n in range(units))


if __name__ == "__main__":
    with open(sys.argv[3], "wb") as out:
        for _ in range(int(sys.argv[2])):
            out.write(frame(int(sys.argv[1])))
