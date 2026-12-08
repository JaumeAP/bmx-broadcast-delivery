#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Unit test of tools/smpte_check/mxf_st429_6.py (ST 429-6 Encrypted Triplets), on synthetic data.

bmx writes no encrypted file, so the Triplets and sets are built here. Usage: smpte_st429_6_unit.py CHECKER_DIR
"""

import os
import sys

checker_dir = sys.argv[1]
sys.path.insert(0, checker_dir)
import mxf_smpte_check as c  # noqa: E402
import mxf_st429_6 as t  # noqa: E402
from mxf_mca import _ul_key  # noqa: E402

KIND_CONTEXT = c.KIND_CRYPTO_CONTEXT


def ber(n):
    return bytes([n]) if n < 0x80 else bytes([0x80 | 1, n]) if n < 0x100 else bytes([0x80 | 2]) + n.to_bytes(2, "big")


def triplet(link=bytes(range(16)), offset=0, source_length=100, key=bytes.fromhex("060e2b34010201050e09060100000001"), value=b"x" * 32):
    items = [link, offset.to_bytes(8, "big"), key, source_length.to_bytes(8, "big"), value, b"", b"", b""]
    return b"".join(ber(len(i)) + i for i in items)


def run(triplets, malformed=(), context_id=bytes(range(16)), contexts=1, labels=True, mutate=None, descriptor_label=False):
    rep = c.Report()
    ul_tags = {_ul_key(ul): 0x8000 + n for n, ul in enumerate(t.CONTEXT_ITEM_ULS.values())}
    sets = []
    for n in range(contexts):
        items = {0x3C0A: bytes([0xA0 + n]) * 16}
        for (name, ul), tag in zip(t.CONTEXT_ITEM_ULS.items(), range(0x8000, 0x8010)):
            items[tag] = (context_id if name == "context_id" else bytes.fromhex("060e2b34040101070d010301020b0300") if name == "source_label" else
                          t.CIPHER_AES_CBC if name == "cipher" else bytes(16) if name == "mic" else bytes([5]) * 16)
        if mutate is not None:
            mutate(items, {name: tag for (name, ul), tag in zip(t.CONTEXT_ITEM_ULS.items(), range(0x8000, 0x8010))})
        sets.append((KIND_CONTEXT, items))
    enc = bytes.fromhex("060e2b34040101070d010301020b0300")
    sets.append((0x2F, {0x3B0A: (b"\x00\x00\x00\x01\x00\x00\x00\x10" + enc) if labels else b"\x00\x00\x00\x00\x00\x00\x00\x10"}))
    if descriptor_label:
        sets.append((0x28, {0x3004: enc}))
    partitions = [{"body_sid": 1, "ecs": [enc] if labels else []}]
    parsed = []
    for raw in triplets:
        items, reason = t.read_triplet(raw)
        if items is None:
            malformed = list(malformed) + [(1, reason)]
        else:
            parsed.append((1, items))
    t.check_st429_6(rep, parsed, list(malformed), sets, ul_tags, partitions)
    return [(cl, text) for level, cl, text in rep.items if level == "ERROR"]


def expect(name, errors, clause=None):
    got = [cl for cl, _ in errors]
    ok = (not got) if clause is None else (clause in got)
    print("%s %s -> %s" % ("ok  " if ok else "FAIL", name, got))
    return ok


assert t.is_encrypted_triplet(bytes.fromhex("060e2b34020401010d010301027e0100"))
assert t.is_encrypted_triplet(bytes.fromhex("060e2b34020401020d010301027e0100"))  # any registry version
assert not t.is_encrypted_triplet(bytes.fromhex("060e2b34010201010d01030115010100"))
assert t.is_encrypted_label(bytes.fromhex("060e2b34040101070d010301020b0100"))
assert not t.is_encrypted_label(bytes.fromhex("060e2b34040101030d010301027f0100"))

results = [
    expect("valid triplet", run([triplet()])),
    expect("plaintext offset above source length", run([triplet(offset=101)]), "429-6:9.5"),
    expect("context link resolves to nothing", run([triplet(link=bytes([9]) * 16)]), "429-6:9.4"),
    expect("two contexts in one track", run([triplet(), triplet(link=bytes([0xA0]) * 16)]), "429-6:10.1"),
    expect("triplet cut short", run([triplet()[:-10]]), "429-6:9.1"),
    expect("source key of 15 bytes", run([triplet(key=bytes(15))]), "429-6:9.1"),
    expect("no encrypted label in Preface and partition", run([triplet()], labels=False), "429-6:6"),
    expect("context lacks the cipher", run([triplet()], mutate=lambda items, tags: items.pop(tags["cipher"])), "429-6:8.1"),
    expect("context item of 15 bytes", run([triplet()], mutate=lambda items, tags: items.__setitem__(tags["mic"], bytes(15))), "429-6:8.1"),
    expect("context cipher not AES-CBC", run([triplet()], mutate=lambda items, tags: items.__setitem__(tags["cipher"], bytes([7]) * 16)), "429-6:8.6"),
    expect("context MIC not HMAC-SHA1", run([triplet()], mutate=lambda items, tags: items.__setitem__(tags["mic"], bytes([7]) * 16)), "429-6:8.7"),
    expect("File Descriptor with the encrypted label", run([triplet()], descriptor_label=True), "429-6:6"),
]
sys.exit(0 if all(results) else 1)
