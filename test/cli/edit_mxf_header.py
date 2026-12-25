#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Changes the header metadata of an MXF file written by raw2bmx, for the reader tests. The file size stays the same.

Usage: edit_mxf_header.py CHECKER_DIR wave-label|text-in-file-package|broken-sequence|
                          first-index-offset INPUT OUTPUT
  wave-label            the IAB Essence Descriptor gets the Essence Container label of clip-wrapped Wave essence
  text-in-file-package  the Static Tracks of the Material Package change places with Tracks of the File Package
  broken-sequence       the Static Tracks refer to a Sequence that is not in the file
  first-index-offset    the first entry of every Index Table Segment that has entries gets the Stream Offset 24
"""

import sys

sys.path.insert(0, sys.argv[1])
from mxf_klv import (  # noqa: E402
    INDEX_KEY_PREFIX, KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE, KIND_STATIC_TRACK, LOCAL_SET_PREFIX, iter_klv,
    parse_set_items,
)
from mxf_structure import batch_refs  # noqa: E402

KIND_IAB_DESCRIPTOR = 0x7B
TAG_INSTANCE_UID, TAG_CONTAINER, TAG_TRACKS, TAG_SEQUENCE = 0x3C0A, 0x3004, 0x4403, 0x4803
TAG_INDEX_ENTRIES = 0x3F0A
WAVE_CLIP_LABEL = bytes.fromhex("060e2b34040101010d01030102060200")


def local_sets(data):
    """(kind, items, value position, length) of every Local Set."""
    for _, key, value_pos, length in iter_klv(bytes(data), 0, len(data)):
        if key[: len(LOCAL_SET_PREFIX)] == LOCAL_SET_PREFIX and key[5] == 0x53 and key[13] == 0x01:
            yield key[14], dict(parse_set_items(key, bytes(data[value_pos : value_pos + length]))), value_pos, length


def replace_in(data, start, length, old, new):
    at = bytes(data).index(old, start, start + length)
    data[at : at + len(old)] = new


def wave_label(data):
    changed = 0
    for kind, items, start, length in list(local_sets(data)):
        if kind == KIND_IAB_DESCRIPTOR:
            replace_in(data, start, length, bytes(items[TAG_CONTAINER]), WAVE_CLIP_LABEL)
            changed += 1
    return changed


def text_in_file_package(data):
    sets = list(local_sets(data))
    static = {bytes(items[TAG_INSTANCE_UID]) for kind, items, _, _ in sets if kind == KIND_STATIC_TRACK}
    material = [s for s in sets if s[0] == KIND_MATERIAL_PACKAGE]
    source = [s for s in sets if s[0] == KIND_SOURCE_PACKAGE]
    changed = 0
    for (_, m_items, m_start, m_length), (_, s_items, s_start, s_length) in zip(material, source):
        texts = [bytes(ref) for ref in batch_refs(m_items[TAG_TRACKS]) if bytes(ref) in static]
        for text, other in zip(texts, batch_refs(s_items[TAG_TRACKS])):  # the first ones are Timecode Tracks
            replace_in(data, m_start, m_length, text, bytes(other))
            replace_in(data, s_start, s_length, bytes(other), text)
            changed += 1
    return changed


def broken_sequence(data):
    changed = 0
    for kind, items, start, length in list(local_sets(data)):
        if kind == KIND_STATIC_TRACK:
            replace_in(data, start, length, bytes(items[TAG_SEQUENCE]), b"\xff" * 16)
            changed += 1
    return changed


def first_index_offset(data):
    changed = 0
    for _, key, start, length in list(iter_klv(bytes(data), 0, len(data))):
        if key[: len(INDEX_KEY_PREFIX)] != INDEX_KEY_PREFIX:
            continue
        entries = dict(parse_set_items(key, bytes(data[start : start + length]))).get(TAG_INDEX_ENTRIES)
        if entries and len(entries) > 8:  # count, entry size, then temporal offset, key frame offset, flags, stream offset
            at = bytes(data).index(bytes(entries), start, start + length) + 8 + 3
            data[at : at + 8] = (24).to_bytes(8, "big")
            changed += 1
    return changed


def main():
    mode, source, target = sys.argv[2:]
    modes = {"wave-label": wave_label, "text-in-file-package": text_in_file_package,
             "broken-sequence": broken_sequence, "first-index-offset": first_index_offset}
    if mode not in modes:
        sys.exit(__doc__)
    with open(source, "rb") as f:
        data = bytearray(f.read())
    if not modes[mode](data):
        sys.exit("nothing to change in %s" % source)
    with open(target, "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
