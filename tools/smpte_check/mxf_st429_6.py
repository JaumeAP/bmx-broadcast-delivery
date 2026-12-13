#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 429-6 (D-Cinema track file encryption) checks of mxf_smpte_check.py.

Applies when a file holds Encrypted Triplets (key 060e2b34.0204.0101.0d010301.027e0100). The checker does not decrypt
and does not check the MIC: it reads the structure of the Triplets, the Cryptographic Context Set and the labels.
"""

from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items, _ul_key

ENCRYPTED_TRIPLET_PREFIX = bytes.fromhex("0d010301027e01")  # key bytes 9 to 15; byte 16 is reserved (00h)
CONTEXT_ITEM_ULS = {
    "context_id": bytes.fromhex("060e2b3401010109" "01011511" "00000000"),
    "source_label": bytes.fromhex("060e2b3401010109" "06010102" "02000000"),
    "cipher": bytes.fromhex("060e2b3401010109" "02090301" "01000000"),
    "mic": bytes.fromhex("060e2b3401010109" "02090302" "01000000"),
    "key_id": bytes.fromhex("060e2b3401010109" "02090301" "02000000"),
}
CIPHER_AES_CBC = bytes.fromhex("060e2b34" "04010107" "02090201" "01000000")
MIC_HMAC_SHA1 = bytes.fromhex("060e2b34" "04010107" "02090202" "01000000")
TRIPLET_ITEMS = (  # Table 9: name, length (None: variable), optional
    ("context_link", 16, False), ("plaintext_offset", 8, False), ("source_key", 16, False),
    ("source_length", 8, False), ("source_value", None, False),
    ("track_file_id", 16, True), ("sequence_number", 8, True), ("mic", 20, True),
)


def is_encrypted_triplet(key):
    return len(key) == 16 and key[8:15] == ENCRYPTED_TRIPLET_PREFIX


def is_encrypted_label(ul):
    """Table 1 and 12: 060e2b34.0401010x.0d010301.020b0y00, y = 1 clip or frame, 2 clip, 3 frame wrapped."""
    return len(ul) == 16 and ul[8:12] == bytes.fromhex("0d010301") and ul[12] == 0x02 and ul[13] == 0x0B \
        and ul[14] in (1, 2, 3) and ul[15] == 0


def parse_triplet(value):
    """Items of an Encrypted Triplet (9.1: BER length before each item). Raises ValueError on a malformed pack."""
    items = {}
    pos = 0
    for name, size, optional in TRIPLET_ITEMS:
        if pos >= len(value):
            raise ValueError("ends before item %s" % name)
        length, pos = read_ber(value, pos)
        if pos + length > len(value):
            raise ValueError("item %s runs past the end of the pack" % name)
        if size is not None and length != size and not (optional and length == 0):
            raise ValueError("item %s is %d bytes, shall be %d%s" % (name, length, size, " or 0" if optional else ""))
        if name == "source_length" or name == "plaintext_offset":
            items[name] = int.from_bytes(value[pos : pos + length], "big")
        else:
            items[name] = bytes(value[pos : pos + length])
        pos += length
    if pos != len(value):
        raise ValueError("%d bytes after the last item" % (len(value) - pos))
    return items


def read_triplet(value):
    """(items, None) or (None, reason)."""
    try:
        return parse_triplet(value), None
    except (ValueError, IndexError) as e:
        return None, str(e)


def check_st429_6(rep, triplets, malformed, sets, ul_tags, partitions):
    """triplets: [(BodySID, items)] of the parsed Encrypted Triplets; malformed: [(BodySID, reason)]."""
    if not triplets and not malformed:
        return
    rep.info("429-6:9", "%d Encrypted Triplets: ST 429-6 applies (no decryption, no MIC check)" % (len(triplets) + len(malformed)))
    for body_sid, reason in malformed[:20]:
        rep.error("429-6:9.1", "BodySID %d: Encrypted Triplet %s" % (body_sid, reason))
    # 9.4 says the link holds the InstanceID of the Cryptographic Context, 8.4 says Triplets refer to its Context ID;
    # writers use the Context ID, so either resolves.
    contexts = {}
    for kind, items in sets:
        if kind == KIND_CRYPTO_CONTEXT:
            for uid in (items.get(0x3C0A), _Items(items, ul_tags).get(CONTEXT_ITEM_ULS["context_id"])):
                if uid is not None:
                    contexts[uid] = items
    links = {}
    for body_sid, t in triplets:
        if t["plaintext_offset"] > t["source_length"]:
            rep.error("429-6:9.5", "BodySID %d: Plaintext Offset %d is larger than the Source Length %d" % (body_sid, t["plaintext_offset"], t["source_length"]))
            break
    for body_sid, t in triplets:
        links.setdefault(body_sid, set()).add(t["context_link"])
    for body_sid, linked in sorted(links.items()):
        if len(linked) > 1:
            rep.error("429-6:10.1", "BodySID %d: Encrypted Triplets refer to %d Cryptographic Contexts, shall refer to one" % (body_sid, len(linked)))
        for link in linked:
            if link not in contexts:
                rep.error("429-6:9.4", "BodySID %d: Cryptographic Context Link %s resolves to no Cryptographic Context Set" % (body_sid, link.hex()))
    for items in {id(v): v for v in contexts.values()}.values():
        view = _Items(items, ul_tags)
        for name, ul in CONTEXT_ITEM_ULS.items():
            value = view.get(ul)
            if value is None:
                rep.error("429-6:8.1", "Cryptographic Context lacks %s" % name.replace("_", " "))
            elif len(value) != 16:
                rep.error("429-6:8.1", "Cryptographic Context %s is %d bytes, shall be 16" % (name.replace("_", " "), len(value)))
        for name, allowed in (("cipher", CIPHER_AES_CBC), ("mic", MIC_HMAC_SHA1)):
            value = view.get(CONTEXT_ITEM_ULS[name])
            if value is not None and len(value) == 16 and value != bytes(16) and _ul_key(value) != _ul_key(allowed):
                rep.error("429-6:8.%d" % (6 if name == "cipher" else 7), "Cryptographic Context %s %s is neither zero nor the permitted value" % (name, value.hex()))
    # 6: the Essence Container Label of the encrypted track is the encrypted one in the Partition Packs and the
    # Preface; the File Descriptor keeps the label of the plaintext essence.
    for n, p in enumerate(partitions):
        if p["body_sid"] != 0 and not any(is_encrypted_label(ul) for ul in p["ecs"]) and any(b == p["body_sid"] for b, _ in triplets):
            rep.error("429-6:6", "partition %d holds Encrypted Triplets but lists no Encrypted Essence Container Label" % n)
    for kind, items in sets:
        if kind == 0x2F and 0x1902 not in items and 0x3B0A in items:
            batch = items[0x3B0A]
            labels = [batch[8 + 16 * i : 24 + 16 * i] for i in range(max(0, (len(batch) - 8) // 16))]
            if not any(is_encrypted_label(ul) for ul in labels):
                rep.error("429-6:6", "Preface lists no Encrypted Essence Container Label")
        if items.get(0x3004) is not None and is_encrypted_label(items[0x3004]):
            rep.error("429-6:6", "a File Descriptor carries the Encrypted Essence Container Label, it shall keep the plaintext one")
