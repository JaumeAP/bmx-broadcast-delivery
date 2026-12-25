#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Changes the index table of an IMF IAB Track File written by raw2bmx, for the reader tests.

Usage: edit_iab_index.py CHECKER_DIR exclude-kl|remove INPUT OUTPUT
  exclude-kl  the Stream Offsets start at 0, as SMPTE ST 377-1 11.1.4 has them, and not at the KL size (ST 2067-201 5.7.2)
  remove      every Index Table Segment becomes a KLV Fill Item
"""

import struct
import sys

sys.path.insert(0, sys.argv[1])
from mxf_klv import FILL_KEY, INDEX_KEY_PREFIX, iter_klv  # noqa: E402

TAG_INDEX_ENTRY_ARRAY = 0x3F0A


def exclude_kl(data, pos, end):
    """Subtracts the first Stream Offset from all of the segment at pos. Returns the number of entries."""
    while pos < end:
        tag, length = struct.unpack_from(">HH", data, pos)
        pos += 4
        if tag == TAG_INDEX_ENTRY_ARRAY:
            count, size = struct.unpack_from(">II", data, pos)
            # an entry starts with Temporal Offset, Key-Frame Offset and Flags, 1 byte each
            offsets = [pos + 8 + i * size + 3 for i in range(count)]
            first = struct.unpack_from(">Q", data, offsets[0])[0]
            for at in offsets:
                struct.pack_into(">Q", data, at, struct.unpack_from(">Q", data, at)[0] - first)
            return count
        pos += length
    return 0


def main():
    mode, source, target = sys.argv[2:]
    if mode not in ("exclude-kl", "remove"):
        sys.exit(__doc__)
    with open(source, "rb") as f:
        data = bytearray(f.read())
    changed = 0
    for pos, key, value_pos, length in list(iter_klv(bytes(data), 0, len(data))):
        if key[: len(INDEX_KEY_PREFIX)] != INDEX_KEY_PREFIX:
            continue
        if mode == "remove":
            data[pos : pos + 16] = FILL_KEY
            changed += 1
        else:
            changed += exclude_kl(data, value_pos, value_pos + length)
    if not changed:
        sys.exit("no index table to change in %s" % source)
    with open(target, "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
