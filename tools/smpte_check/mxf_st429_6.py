#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 429-6 (MXF Track File Essence Encryption) structure checks of mxf_smpte_check.py.

Applies when a file holds Encrypted Triplets (key 060e2b34.0204.0101.0d010301.027e0100) or a Cryptographic Context. The keys
of a file are given with --keys: with them the Check Value, the Padding and the MIC of each Triplet are read too. Only the
blocks that these need are decrypted.
"""

import hashlib
import hmac
import struct

from mxf_aes import decrypt_cbc_block, expand_key
from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items, _ul_key
from mxf_sdticp import Faults
from mxf_structure import Model, batch_refs, is_encrypted_label

KIND_DM_SEGMENT = 0x41
ENCRYPTED_TRIPLET_PREFIX = bytes.fromhex("0d010301027e01")  # key bytes 9 to 15; byte 16 is reserved (00h)
CONTEXT_ITEM_ULS = {
    "context_id": bytes.fromhex("060e2b3401010109" "01011511" "00000000"),
    "source_label": bytes.fromhex("060e2b3401010109" "06010102" "02000000"),
    "cipher": bytes.fromhex("060e2b3401010109" "02090301" "01000000"),
    "mic": bytes.fromhex("060e2b3401010109" "02090302" "01000000"),
    "key_id": bytes.fromhex("060e2b3401010109" "02090301" "02000000"),
}
UL_CONTEXT_SR = bytes.fromhex("060e2b3401010109" "06010104" "020d0000")
FRAMEWORK_LABEL = bytes.fromhex("060e2b34" "04010107" "0d010401" "02010100")
CIPHER_AES_CBC = bytes.fromhex("060e2b34" "04010107" "02090201" "01000000")
MIC_HMAC_SHA1 = bytes.fromhex("060e2b34" "04010107" "02090202" "01000000")
CHECK_VALUE = b"CHUK" * 4  # Table 11
TRIPLET_ITEMS = (  # Table 9: name, length (None: variable), optional
    ("context_link", 16, False), ("plaintext_offset", 8, False), ("source_key", 16, False),
    ("source_length", 8, False), ("source_value", None, False),
    ("track_file_id", 16, True), ("sequence_number", 8, True), ("mic", 20, True),
)
NUMBERS = ("plaintext_offset", "source_length", "sequence_number")


def is_encrypted_triplet(key):
    return len(key) == 16 and key[8:15] == ENCRYPTED_TRIPLET_PREFIX


def parse_triplet(value):
    """Items of an Encrypted Triplet (9.1: BER length before each item); an absent optional item is None. source_value is
    its (start, end) in the pack, mic_start the place of the MIC value. Raises ValueError on a malformed pack."""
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
        if name == "source_value":
            items[name] = (pos, pos + length)
        elif length == 0:
            items[name] = None
        elif name in NUMBERS:
            items[name] = int.from_bytes(value[pos : pos + length], "big")
        else:
            items[name] = bytes(value[pos : pos + length])
        items["mic_start"] = pos
        pos += length
    if pos != len(value):
        raise ValueError("%d bytes after the last item" % (len(value) - pos))
    return items


def read_triplet(key, data, vpos, length):
    """(items, None) or (None, reason). items also has the key and the place of the pack in data."""
    try:
        items = parse_triplet(memoryview(data)[vpos : vpos + length])
    except (ValueError, IndexError) as e:
        return None, str(e)
    items.update(key=bytes(key), at=vpos)
    return items, None


def read_keys(path):
    """{Cryptographic Key ID: (cipher key, MIC key or None)} of a file with a line for each key: ID KEY [MIC-KEY], in hexadecimal."""
    keys = {}
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            if not line.strip() or line.startswith("#"):
                continue
            try:
                values = [bytes.fromhex(v.replace("-", "")) for v in line.split()]
            except ValueError:
                values = []
            if len(values) not in (2, 3) or any(len(v) != 16 for v in values):
                raise ValueError("line %d is not ID KEY [MIC-KEY], each of 32 hexadecimal digits" % number)
            keys[values[0]] = (values[1], values[2] if len(values) == 3 else None)
    return keys


def derived_mic_key(cipher_key):
    """Annex B: x1 of the FIPS 186-2 generator, seeded with the cipher key."""
    seed, value = int.from_bytes(cipher_key.ljust(20, b"\0"), "big"), b""
    for _ in range(2):
        value = _sha1_block(seed.to_bytes(20, "big").ljust(64, b"\0"))
        seed = (1 + seed + int.from_bytes(value, "big")) % 2**160
    return value[:16]


def _sha1_block(block):
    """The compression of SHA-1 on one block, without the padding of a message (Annex B, G(t,c))."""
    def rotate(value, n):
        return (value << n | value >> 32 - n) & 0xFFFFFFFF

    w = list(struct.unpack(">16I", block))
    for t in range(16, 80):
        w.append(rotate(w[t - 3] ^ w[t - 8] ^ w[t - 14] ^ w[t - 16], 1))
    start = (0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0)
    a, b, c, d, e = start
    for t in range(80):
        if t < 20:
            f, k = b & c | ~b & d, 0x5A827999
        elif 40 <= t < 60:
            f, k = b & c | b & d | c & d, 0x8F1BBCDC
        else:
            f, k = b ^ c ^ d, 0x6ED9EBA1 if t < 40 else 0xCA62C1D6
        a, b, c, d, e = (rotate(a, 5) + f + e + w[t] + k) & 0xFFFFFFFF, a, rotate(b, 30), c, d
    return struct.pack(">5I", *((x + y) & 0xFFFFFFFF for x, y in zip(start, (a, b, c, d, e))))


def value_length(triplet):
    """9.8: bytes of the Encrypted Source Value, with 1 to 16 bytes of Padding."""
    offset, length = triplet["plaintext_offset"], triplet["source_length"]
    return 32 + offset + ((length - offset) // 16 + 1) * 16


def check_st429_6(rep, triplets, malformed, sets, ul_tags, partitions, plain, data, keys=None):
    """triplets: [(BodySID, items)] of the parsed Encrypted Triplets; malformed: [(BodySID, reason)]; plain: {(BodySID, key)} of
    the elements that are not encrypted; keys: read_keys()."""
    contexts = [items for kind, items in sets if kind == KIND_CRYPTO_CONTEXT]
    if not triplets and not malformed and not contexts:
        return
    rep.info("429-6:9", "%d Encrypted Triplets: ST 429-6 applies" % (len(triplets) + len(malformed)))
    for body_sid, reason in malformed[:20]:
        rep.error("429-6:9.1", "BodySID %d: Encrypted Triplet %s" % (body_sid, reason))
    # 9.4 says the link holds the InstanceID of the Cryptographic Context, 8.4 says Triplets refer to its Context ID;
    # writers use the Context ID, so either resolves.
    linkable = {}
    for items in contexts:
        for uid in (items.get(0x3C0A), _Items(items, ul_tags).get(CONTEXT_ITEM_ULS["context_id"])):
            if uid is not None:
                linkable[bytes(uid)] = items
    tracks = {}
    for body_sid, t in triplets:
        tracks.setdefault((body_sid, t["source_key"]), []).append(t)
    for (body_sid, source_key), track in sorted(tracks.items()):
        where = "BodySID %d, track %s" % (body_sid, source_key[12:].hex())
        links = {t["context_link"] for t in track}
        if len(links) > 1:
            rep.error("429-6:10.1", "%s: Encrypted Triplets refer to %d Cryptographic Contexts, shall refer to one" % (where, len(links)))
        for link in sorted(links - set(linkable)):
            rep.error("429-6:9.4", "%s: Cryptographic Context Link %s resolves to no Cryptographic Context Set" % (where, link.hex()))
        if (body_sid, source_key) in plain:
            rep.error("429-6:10.3", "%s: some Edit Units are encrypted and others are not" % where)
        context = linkable.get(track[0]["context_link"])
        view = {name: _Items(context or {}, ul_tags).get(ul) for name, ul in CONTEXT_ITEM_ULS.items()}
        _check_triplets(rep, where, track, view, data)
        _check_decrypted(rep, where, track, view, data, keys or {})
    for items in contexts:
        _check_context(rep, items, ul_tags)
    _check_framework(rep, sets, ul_tags, contexts, {bytes(linkable[t["context_link"]][0x3C0A]) for _, t in triplets
                                                   if t["context_link"] in linkable and 0x3C0A in linkable[t["context_link"]]})
    _check_labels(rep, triplets, tracks, sets, ul_tags, partitions, plain)


def _check_triplets(rep, where, track, context, data):
    """9.2 to 9.11, what the Triplets of one track show without the key."""
    faults = Faults("%s, Encrypted Triplet" % where)
    first_id = next((t["track_file_id"] for t in track if t["track_file_id"] is not None), None)
    previous, vectors = None, []
    for n, t in enumerate(track):
        offset, length = t["plaintext_offset"], t["source_length"]
        if t["key"][4:6] != b"\x02\x04" or t["key"][15] != 0:
            faults.add("error", "429-6:9.2", n + 1, "the key %s, shall be 060e2b34.02040101.0d010301.027e0100" % t["key"].hex())
        if t["source_key"][:4] != b"\x06\x0e\x2b\x34" or is_encrypted_triplet(t["source_key"]):
            faults.add("error", "429-6:9.6", n + 1, "the Source Key %s is not the key of a KLV Triplet" % t["source_key"].hex())
        start, end = (t["at"] + p for p in t["source_value"])
        if offset > length:
            faults.add("error", "429-6:9.5", n + 1, "the Plaintext Offset is larger than the Source Length")
        elif end - start != value_length(t) and not (offset == length and end - start == 32 + length):
            # 11.3.4 reads a value without an encrypted portion as 32 bytes and the source, with no Padding
            faults.add("error", "429-6:9.8", n + 1, "the size of the Encrypted Source Value is not the one that the Source Length and the Plaintext Offset need")
        elif offset < length and context["cipher"] == bytes(16):
            faults.add("error", "429-6:8.6", n + 1, "the Source Value is encrypted, the Cryptographic Context says that no cipher is used")
        vectors.append(int.from_bytes(data[start : min(end, start + 16)], "big"))
        present = [name for name in ("track_file_id", "sequence_number", "mic") if t[name] is not None]
        if len(present) in (1, 2):
            for name, clause in (("track_file_id", "9.9"), ("sequence_number", "9.10")):
                if (t[name] is None) != (t["mic"] is None):
                    faults.add("error", "429-6:" + clause, n + 1, "the %s is %s and the MIC is %s" % (
                        name.replace("track_file_id", "TrackFile ID").replace("sequence_number", "Sequence Number"),
                        "absent" if t[name] is None else "present", "absent" if t["mic"] is None else "present"))
        if t["mic"] is not None and context["mic"] == bytes(16):
            faults.add("error", "429-6:8.7", n + 1, "there is a MIC, the Cryptographic Context says that no MIC algorithm is used")
        if t["track_file_id"] not in (None, first_id):
            faults.add("error", "429-6:9.9", n + 1, "the TrackFile ID %s is not the one of the first Triplet, %s" % (t["track_file_id"].hex(), first_id.hex()))
        number = t["sequence_number"]
        if number is not None:
            if n == 0 and number != 1:
                faults.add("warn", "429-6:9.10", n + 1, "the first Sequence Number should be 1, it is %d" % number)
            if previous is not None and number != previous + 1:
                faults.add("error", "429-6:9.10", n + 1, "the Sequence Number does not increment by one")
        previous = number
    steps = {(b - a) % 2**128 for a, b in zip(vectors, vectors[1:])}
    if len(steps) == 1 and (len(vectors) > 2 or steps == {0}):
        rep.error("429-6:9.8", "%s: the Initialization Vectors are a predictable sequence" % where)
    elif len(set(vectors)) != len(vectors):
        rep.warn("429-6:9.8", "%s: an Initialization Vector is used more than once, it should be random" % where)
    faults.finish(rep)


def _check_decrypted(rep, where, track, context, data, keys):
    """9.8 and 9.11: the Check Value, the Padding and the MIC, for which the key is needed."""
    cipher_key, mic_key = keys.get(bytes(context["key_id"] or b""), (None, None))
    if cipher_key is None:
        rep.not_read("ST 429-6", "the Check Value, the Padding and the MIC, which need the key of the file (--keys)")
        return
    round_keys = expand_key(cipher_key)
    faults = Faults("%s, Encrypted Triplet" % where)
    checked = [t for t in track if t["mic"] is not None]
    bad_mic = []
    given = mic_key is not None
    mic_key = mic_key if given else derived_mic_key(cipher_key)
    for n, t in enumerate(track):
        start, end = (t["at"] + p for p in t["source_value"])
        offset, length = t["plaintext_offset"], t["source_length"]
        if offset < length and end - start == value_length(t):
            if decrypt_cbc_block(round_keys, data[start : start + 16], data[start + 16 : start + 32]) != CHECK_VALUE:
                faults.add("error", "429-6:9.8", n + 1, "the Check Value is not the one of Table 11: the key is not the one of the file, or the data is damaged")
            else:
                previous = data[end - 32 : end - 16] if end - 16 > start + 32 + offset else data[start + 16 : start + 32]
                last = decrypt_cbc_block(round_keys, previous, data[end - 16 : end])
                size = 16 - (length - offset) % 16
                if last[16 - size :] != bytes([size]) * size:
                    faults.add("error", "429-6:9.8", n + 1, "the Padding is not N bytes of value N (RFC 2898)")
        if t["mic"] is not None:
            digest = hmac.new(mic_key, memoryview(data)[start : t["at"] + t["mic_start"]], hashlib.sha1).digest()
            if digest != t["mic"]:
                bad_mic.append(n)
    if bad_mic and not given and len(bad_mic) == len(checked):
        rep.not_read("ST 429-6", "the MIC, whose key is not the one that Annex B derives from the cipher key (give it in the --keys file)")
    else:
        for n in bad_mic:
            faults.add("error", "429-6:9.11", n + 1, "the MIC is not the one of the data")
    faults.finish(rep)


def _check_context(rep, items, ul_tags):
    """8: the items of a Cryptographic Context."""
    view = _Items(items, ul_tags)
    for name, ul in CONTEXT_ITEM_ULS.items():
        value = view.get(ul)
        if value is None:
            rep.error("429-6:8.1", "Cryptographic Context lacks %s" % name.replace("_", " "))
        elif len(value) != 16:
            rep.error("429-6:8.1", "Cryptographic Context %s is %d bytes, shall be 16" % (name.replace("_", " "), len(value)))
        elif name in ("cipher", "mic") and value != bytes(16) and _ul_key(value) != _ul_key(CIPHER_AES_CBC if name == "cipher" else MIC_HMAC_SHA1):
            rep.error("429-6:8.%d" % (6 if name == "cipher" else 7), "Cryptographic Context %s %s is neither zero nor the permitted value" % (name, value.hex()))
    _check_tags(rep, "8.1", "Cryptographic Context", CONTEXT_ITEM_ULS.values(), ul_tags)


def _check_tags(rep, clause, name, uls, ul_tags):
    static = sorted(ul_tags[_ul_key(ul)] for ul in uls if ul_tags.get(_ul_key(ul), 0x8000) < 0x8000)
    if static:
        rep.error("429-6:" + clause, "%s: Local Tag %04Xh is static, shall be dynamically allocated" % (name, static[0]))


def _check_framework(rep, sets, ul_tags, contexts, used):
    """7 and 10.2: the DM Track, DM Segment and Cryptographic Framework that lead to each Cryptographic Context. used: InstanceIDs
    of the Contexts that the Triplets refer to."""
    preface = next((items for kind, items in sets if kind == 0x2F), {})
    if not any(_ul_key(label) == _ul_key(FRAMEWORK_LABEL) for label in batch_refs(preface.get(0x3B0B, b"")) or [] if len(label) == 16):
        rep.error("429-6:7.1", "Preface DM Schemes lacks the Cryptographic Framework Label")
    model = Model(sets)
    kinds = {id(items): kind for kind, items in sets}
    frameworks = {bytes(items[0x3C0A]): items for kind, items in sets if kind == KIND_CRYPTO_FRAMEWORK and 0x3C0A in items}
    if frameworks:
        _check_tags(rep, "7.1", "Cryptographic Framework", [UL_CONTEXT_SR], ul_tags)
    reached, segments = set(), []
    for uid, items in frameworks.items():
        target = _Items(items, ul_tags).get(UL_CONTEXT_SR)
        if target is None:
            rep.error("429-6:7.1", "Cryptographic Framework lacks the Context SR")
        elif model.by_uid.get(bytes(target), (None,))[0] != KIND_CRYPTO_CONTEXT:
            rep.error("429-6:7.4", "Cryptographic Framework: Context SR %s is not a Cryptographic Context" % bytes(target).hex())
        else:
            reached.add(bytes(target))
        placed = 0
        for kind, package in model.packages.values():
            for number, view in enumerate(model.tracks_of(package)):
                mine = [s for k, s in view.comps if k == KIND_DM_SEGMENT and s.get(0x6101) == uid]
                if not mine:
                    continue
                placed += 1
                segments += mine
                if kind != KIND_SOURCE_PACKAGE:
                    rep.error("429-6:10.2", "the Cryptographic Framework DM Track is in the Material Package, shall be in the File Package")
                if kinds[id(view.items)] != KIND_STATIC_TRACK:
                    rep.error("429-6:10.2", "Track %d of the package has a Cryptographic Framework and is not a Static Track" % (number + 1))
                if len(view.comps) != 1:
                    rep.error("429-6:10.2", "Track %d of the package has a Cryptographic Framework and %d components, shall have one DM Segment" % (number + 1, len(view.comps)))
        if not placed:
            rep.error("429-6:10.2", "Cryptographic Framework %s is in no DM Track" % uid.hex())
    for items in contexts:
        if items.get(0x3C0A) not in reached:
            rep.error("429-6:7.1", "Cryptographic Context %s is referenced by no Cryptographic Framework" % items.get(0x3C0A, b"").hex())
    if len(used) > 1 and any(0x6102 not in s for s in segments):
        rep.error("429-6:10.2", "the file has %d Cryptographic Contexts and a DM Segment without Track IDs" % len(used))


def _check_labels(rep, triplets, tracks, sets, ul_tags, partitions, plain):
    """6: the Essence Container Label of the encrypted track is the encrypted one in the Partition Packs and the Preface; the
    File Descriptor keeps the label of the plaintext essence, which the Cryptographic Context has too (8.5)."""
    encrypted = {body_sid for body_sid, _ in triplets}
    sources = {bytes(v) for v in (_Items(items, ul_tags).get(CONTEXT_ITEM_ULS["source_label"]) for kind, items in sets
                                  if kind == KIND_CRYPTO_CONTEXT) if v is not None}
    preface = next((items for kind, items in sets if kind == 0x2F), {})
    lists = [("partition %d" % n, p["ecs"]) for n, p in enumerate(partitions) if p["body_sid"] in encrypted]
    if 0x3B0A in preface:
        lists.append(("the Preface", batch_refs(preface[0x3B0A]) or []))
    for name, labels in lists:
        if encrypted and not any(is_encrypted_label(ul) for ul in labels):
            rep.error("429-6:6", "%s lists no Encrypted Essence Container Label" % name)
        elif not plain and sources & {bytes(ul) for ul in labels}:
            rep.error("429-6:6", "%s lists the Essence Container Label of the source, which the encrypted one replaces" % name)
        for ul in labels:
            if is_encrypted_label(ul) and any((ul[14] == 2) != (len(track) == 1) for track in tracks.values() if ul[14] in (2, 3)):
                rep.error("429-6:6", "%s: the label %s is for %s wrapping, the file has a track with %d Encrypted Triplets" % (
                    name, ul.hex(), "Clip" if ul[14] == 2 else "Frame", max(map(len, tracks.values())) if ul[14] == 2 else 1))
    described = {bytes(items[0x3004]) for _, items in sets if 0x3004 in items}
    if any(is_encrypted_label(ul) for ul in described):
        rep.error("429-6:6", "a File Descriptor carries the Encrypted Essence Container Label, it shall keep the plaintext one")
    for label in sorted(sources - described):
        rep.error("429-6:8.5", "Source Essence Container Label %s is not the one of a File Descriptor" % label.hex())
