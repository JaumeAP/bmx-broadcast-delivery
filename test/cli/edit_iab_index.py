#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Changes the index table or the element of an IMF IAB Track File written by raw2bmx, for the reader and checker tests.

Usage: edit_iab_index.py CHECKER_DIR exclude-kl|remove|two-elements INPUT OUTPUT
  exclude-kl  the Stream Offsets start at 0, as SMPTE ST 377-1 11.1.4 has them, and not at the KL size (ST 2067-201 5.7.2)
  remove      every Index Table Segment becomes a KLV Fill Item
  two-elements  the last IAFrame gets a Sound Element of its own (ST 2067-201 5.5 allows one). It moves over the IAFrame
              before it, which is lost, and a KLV Fill Item takes the rest: the file size and the partitions stay
"""

import struct
import sys

sys.path.insert(0, sys.argv[1])
from mxf_iab import IMF_ELEMENT_TYPE, _is_gc_sound_element, parse_bitstream  # noqa: E402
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


def klv(key, value):
    return key + b"\x87" + len(value).to_bytes(7, "big") + value


def two_elements(data):
    """Splits the only IAB element of the file in two. Returns the number of elements, 0 when there is none to split."""
    for pos, key, value_pos, length in list(iter_klv(bytes(data), 0, len(data))):
        if not _is_gc_sound_element(key, IMF_ELEMENT_TYPE):
            continue
        value = bytes(data[value_pos : value_pos + length])
        offsets = [frame["offset"] for frame in parse_bitstream(value)]
        if len(offsets) < 3:
            return 0
        first = value[: offsets[-2]]
        # the length field keeps its size, so the frames of the first element keep their positions
        length_size = value_pos - pos - 17
        head = key + bytes([0x80 | length_size]) + len(first).to_bytes(length_size, "big") + first
        second = klv(key, value[offsets[-1] :])
        fill = value_pos + length - pos - len(head) - len(second) - 24
        if fill < 0:
            return 0
        data[pos : value_pos + length] = head + second + klv(FILL_KEY, bytes(fill))
        return 2
    return 0


def main():
    mode, source, target = sys.argv[2:]
    if mode not in ("exclude-kl", "remove", "two-elements"):
        sys.exit(__doc__)
    with open(source, "rb") as f:
        data = bytearray(f.read())
    changed = two_elements(data) if mode == "two-elements" else 0
    for pos, key, value_pos, length in list(iter_klv(bytes(data), 0, len(data))):
        if mode == "two-elements" or key[: len(INDEX_KEY_PREFIX)] != INDEX_KEY_PREFIX:
            continue
        if mode == "remove":
            data[pos : pos + 16] = FILL_KEY
            changed += 1
        else:
            changed += exclude_kl(data, value_pos, value_pos + length)
    if not changed:
        sys.exit("nothing to change in %s" % source)
    with open(target, "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
