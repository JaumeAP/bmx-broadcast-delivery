#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Writes malformed MXF files from files written by raw2bmx, for test_malformed_mxf.cmake.

Usage: malform_mxf.py CHECKER_DIR MODE INPUT OUTPUT [LOCATOR_URL]
  package-self       the File Package refers to itself, one edit unit later each time
  package-pair       the File Package and the Material Package refer to each other
  tagged-value-self  an Avid tagged value lists itself as its attribute
  two-locators       a descriptor with one Network Locator gets a second one (valid)
  locator-url        the Network Locators get LOCATOR_URL
  zero-edit-rate     the Timeline Tracks of the Material Package get the Edit Rate 0/1
  channel-count      the sound descriptors get the Channel Count 80000001h
  data-track         the picture tracks are labelled as data tracks
  previous-partition no Random Index Pack, and a Footer Partition that names itself as the previous partition
"""

import struct
import sys

sys.path.insert(0, sys.argv[1])
from edit_mxf_header import local_sets, replace_in  # noqa: E402
from mxf_klv import (  # noqa: E402
    KIND_MATERIAL_PACKAGE, KIND_SOURCE_CLIP, KIND_SOURCE_PACKAGE, KIND_TIMELINE_TRACK, PARTITION_PREFIX, PRIMER_KEY,
    RIP_KEY, is_fill, iter_klv,
)
from mxf_structure import batch_refs  # noqa: E402

TAG_INSTANCE_UID, TAG_PACKAGE_UID, TAG_TRACKS, TAG_TRACK_ID, TAG_EDIT_RATE = 0x3C0A, 0x4401, 0x4403, 0x4801, 0x4B01
TAG_SOURCE_PACKAGE, TAG_SOURCE_TRACK, TAG_START, TAG_LOCATORS, TAG_URL = 0x1101, 0x1102, 0x1201, 0x2F01, 0x4001
TAG_CHANNEL_COUNT = 0x3D07
KIND_NETWORK_LOCATOR, KIND_TAGGED_VALUE = 0x32, 0x3F
PICTURE_DDEF = bytes.fromhex("060e2b34040101010103020201000000")
DATA_DDEF = bytes.fromhex("060e2b34040101010103020203000000")
TAGGED_VALUE_ATTRIBUTES = bytes.fromhex("a01c0004ac969f506095818547b111d4")
NEW_TAG = 0x9F9F


def put(data, start, length, tag, value):
    """Replaces the value of a Local Set item by one of the same length."""
    pos = start
    while pos < start + length:
        item, size = struct.unpack(">HH", data[pos : pos + 4])
        if item == tag:
            assert size == len(value), "item %04Xh has %d bytes" % (tag, size)
            data[pos + 4 : pos + 4 + size] = value
            return
        pos += 4 + size
    raise ValueError("no item %04Xh" % tag)


def grow(data, value_pos, at, added):
    """Inserts bytes in the KLV whose value starts at value_pos and takes them out of the next KLV Fill, which the Header
    Byte Count includes."""
    klvs = list(iter_klv(bytes(data), 0, len(data)))
    fill = next(k for k in klvs if k[0] > value_pos and is_fill(k[1]) and k[3] >= len(added))
    for (pos, _, value, length), size in ((fill, -len(added)), (next(k for k in klvs if k[2] == value_pos), len(added))):
        count = data[pos + 16] & 0x7F
        data[pos + 17 : pos + 17 + count] = (length + size).to_bytes(count, "big")
        if size < 0:
            del data[value : value - size]
    data[at:at] = added


def package_cycle(data, pair):
    sets = list(local_sets(data))
    material = next(s[1] for s in sets if s[0] == KIND_MATERIAL_PACKAGE)
    file_package = next(s[1] for s in sets if s[0] == KIND_SOURCE_PACKAGE)
    clips = [s for s in sets if s[0] == KIND_SOURCE_CLIP]
    track = next(bytes(s[1][TAG_SOURCE_TRACK]) for s in clips if s[1][TAG_SOURCE_PACKAGE] == file_package[TAG_PACKAGE_UID])
    if pair:
        # the Material Package track that refers to the File Package: the last one, after the Timecode Track
        refs = [bytes(r) for r in batch_refs(material[TAG_TRACKS])]
        track = next(bytes(s[1][TAG_TRACK_ID]) for s in sets if s[0] == KIND_TIMELINE_TRACK
                     and bytes(s[1][TAG_INSTANCE_UID]) == refs[-1])
    changed = 0
    for _, items, start, length in clips:
        if not any(items[TAG_SOURCE_PACKAGE]):
            put(data, start, length, TAG_SOURCE_PACKAGE, bytes((material if pair else file_package)[TAG_PACKAGE_UID]))
            put(data, start, length, TAG_SOURCE_TRACK, track)
            put(data, start, length, TAG_START, struct.pack(">q", 0 if pair else 1))
            changed += 1
    return changed


def tagged_value_self(data):
    _, items, start, length = next(s for s in local_sets(data) if s[0] == KIND_TAGGED_VALUE)
    uid = bytes(items[TAG_INSTANCE_UID])
    grow(data, start, start + length, struct.pack(">HHII", NEW_TAG, 24, 1, 16) + uid)
    _, _, value, _ = next(k for k in iter_klv(bytes(data), 0, len(data)) if k[1] == PRIMER_KEY)
    data[value : value + 4] = struct.pack(">I", struct.unpack(">I", data[value : value + 4])[0] + 1)
    grow(data, value, value + 8, struct.pack(">H", NEW_TAG) + TAGGED_VALUE_ATTRIBUTES)
    return 1


def two_locators(data):
    found = [s for s in local_sets(data) if TAG_LOCATORS in s[1]]
    locators = [bytes(batch_refs(s[1][TAG_LOCATORS])[0]) for s in found]
    for _, items, start, length in reversed(found):
        own = bytes(batch_refs(items[TAG_LOCATORS])[0])
        other = next(uid for uid in locators if uid != own)
        at = bytes(data).index(struct.pack(">HHII", TAG_LOCATORS, 24, 1, 16) + own, start, start + length)
        data[at : at + 12] = struct.pack(">HHII", TAG_LOCATORS, 40, 2, 16)
        grow(data, start, at + 28, other)
    return len(found)


def locator_url(data, url):
    changed = 0
    for kind, items, start, length in list(local_sets(data)):
        if kind == KIND_NETWORK_LOCATOR:
            put(data, start, length, TAG_URL, url.encode("utf-16-be").ljust(len(items[TAG_URL]), b"\0"))
            changed += 1
    return changed


def zero_edit_rate(data):
    sets = list(local_sets(data))
    refs = [bytes(r) for s in sets if s[0] == KIND_MATERIAL_PACKAGE for r in batch_refs(s[1][TAG_TRACKS])]
    changed = 0
    for kind, items, start, length in sets:
        if kind == KIND_TIMELINE_TRACK and bytes(items[TAG_INSTANCE_UID]) in refs:
            put(data, start, length, TAG_EDIT_RATE, struct.pack(">ii", 0, 1))
            changed += 1
    return changed


def channel_count(data):
    changed = 0
    for _, items, start, length in list(local_sets(data)):
        if TAG_CHANNEL_COUNT in items:
            put(data, start, length, TAG_CHANNEL_COUNT, struct.pack(">I", 0x80000001))
            changed += 1
    return changed


def data_track(data):
    changed = 0
    for _, items, start, length in list(local_sets(data)):
        if any(bytes(value) == PICTURE_DDEF for value in items.values()):
            replace_in(data, start, length, PICTURE_DDEF, DATA_DDEF)
            changed += 1
    return changed


def previous_partition(data):
    klvs = list(iter_klv(bytes(data), 0, len(data)))
    pos, _, value, _ = [k for k in klvs if k[1][:13] == PARTITION_PREFIX and k[1][13] == 4][-1]
    data[value + 8 : value + 24] = struct.pack(">QQ", pos + 1000, pos)  # This Partition, Previous Partition
    rip = next(k for k in klvs if k[1] == RIP_KEY)
    del data[rip[0] :]
    return 1


def main():
    mode, source, target = sys.argv[2:5]
    modes = {"package-self": lambda d: package_cycle(d, False), "package-pair": lambda d: package_cycle(d, True),
             "tagged-value-self": tagged_value_self, "two-locators": two_locators,
             "locator-url": lambda d: locator_url(d, sys.argv[5]), "zero-edit-rate": zero_edit_rate,
             "channel-count": channel_count, "data-track": data_track, "previous-partition": previous_partition}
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
