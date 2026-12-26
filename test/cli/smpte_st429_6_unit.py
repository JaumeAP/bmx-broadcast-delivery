#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Unit test of tools/smpte_check/mxf_st429_6.py and mxf_aes.py (SMPTE ST 429-6): one rule broken in each case.

bmx writes no encrypted file, so the Triplets and sets are built here. The encrypted values were made with
"openssl enc -aes-128-cbc -nopad". Usage: smpte_st429_6_unit.py CHECKER_DIR
"""

import hashlib
import hmac
import os
import struct
import sys
import tempfile

checker_dir = sys.argv[1]
sys.path.insert(0, checker_dir)
import mxf_aes  # noqa: E402
import mxf_smpte_check as c  # noqa: E402
import mxf_st429_6 as t  # noqa: E402
from mxf_mca import _ul_key  # noqa: E402

failures = []
count = 0


def check(name, ok, detail=""):
    global count
    count += 1
    if not ok:
        failures.append("%s: %s" % (name, detail))


def uid(n):
    return bytes([n]) * 16


def batch(values, size=16):
    return struct.pack(">II", len(values), size) + b"".join(values)


KEY = bytes.fromhex("0123456789abcdef" * 2)
MIC_KEY = bytes.fromhex("cb8dd02e4ee9af86e3d12588ffa00e57")  # Annex B, from KEY
KEY_ID, CONTEXT_ID, FILE_ID = uid(0x51), uid(0x52), uid(0x53)
KEYS = {KEY_ID: (KEY, None)}
# Bytes 0 to 19, encrypted from byte 4 on, with three Initialization Vectors
VALUES = [bytes.fromhex(v) for v in (
    "f0e1d2c3b4a5968778695a4b3c2d1e0f223b2e99bfa7d437c29d21f164ff5a3a00010203661d7551c0b3cdde6454419078b846728aab4bf4e287c9706fc50b79a925b7a7",
    "5b1c77a90e33d26418cf92ab40e5d7f6c1a3ddbec6bf01ff8b8f2292dc7f05d200010203cd59e698b35fda0a3b1fee6e53c260713e3104407fcaac497e40d57a4fa14347",
    "9d02e8514fc6a37b86100f3dcb2974eecf47e241506f5ef5cdc0386a2a625eb8000102030c30999ecae5a31e52f71c478018a8daece536ffdced94362c7815f5b9350878")]
# The same as the first, with a Padding of 00h to 0Fh
BAD_PADDING = VALUES[0][:52] + bytes.fromhex("793d08024c6380a14a5185da6cd49834")
TRIPLET_KEY = bytes.fromhex("060e2b34020401010d010301027e0100")
SOURCE_KEY = bytes.fromhex("060e2b34010201010d01030115010801")
LABEL = bytes.fromhex("060e2b34040101070d010301020c0100")
ENCRYPTED, CLIP, FRAME = (bytes.fromhex("060e2b34040101%02x0d010301020b0%d00" % v) for v in ((7, 1), (13, 2), (13, 3)))
SR = t.UL_CONTEXT_SR
ULS = [*t.CONTEXT_ITEM_ULS.values(), SR]
TAGS = {name: 0x8000 + n for n, name in enumerate([*t.CONTEXT_ITEM_ULS, "context_sr"])}


def ber(n):
    return bytes([n]) if n < 0x80 else b"\x81" + bytes([n]) if n < 0x100 else b"\x82" + n.to_bytes(2, "big")


def pack(number, **changes):
    """One Encrypted Triplet; number counts from 1. A change gives an item another value, b"" leaves an optional one out."""
    items = {"context_link": CONTEXT_ID, "plaintext_offset": 4, "source_key": SOURCE_KEY, "source_length": 20, "source_value": VALUES[(number - 1) % 3],
             "track_file_id": FILE_ID, "sequence_number": number, "mic": None}
    items.update(changes)
    items = {n: v.to_bytes(8, "big") if isinstance(v, int) else v for n, v in items.items()}
    head = b"".join(ber(len(items[n])) + items[n] for n in ("context_link", "plaintext_offset", "source_key", "source_length"))
    tail = b"".join(ber(len(items[n])) + items[n] for n in ("source_value", "track_file_id", "sequence_number"))
    if items["mic"] is None:
        items["mic"] = hmac.new(changes.get("mic_key", MIC_KEY), tail[len(ber(len(items["source_value"]))) :] + b"\x14", hashlib.sha1).digest()
    return head + tail + ber(len(items["mic"])) + items["mic"]


def state(changes=({}, {}, {})):
    packs = [pack(n + 1, **ch) for n, ch in enumerate(changes)]
    context = {0x3C0A: uid(1), TAGS["context_id"]: CONTEXT_ID, TAGS["source_label"]: LABEL, TAGS["cipher"]: t.CIPHER_AES_CBC,
               TAGS["mic"]: t.MIC_HMAC_SHA1, TAGS["key_id"]: KEY_ID}
    return {
        "packs": packs, "keys": [TRIPLET_KEY] * len(packs), "sids": [1] * len(packs), "plain": set(), "tags": {_ul_key(ul): 0x8000 + n for n, ul in enumerate(ULS)},
        "partitions": [{"body_sid": 0, "ecs": [ENCRYPTED]}, {"body_sid": 1, "ecs": [ENCRYPTED]}],
        "context": context,
        "sets": [(c.KIND_CRYPTO_CONTEXT, context), (0x2F, {0x3B0A: batch([ENCRYPTED]), 0x3B0B: batch([t.FRAMEWORK_LABEL])}),
                 (0x29, {0x3C0A: uid(2), 0x3004: LABEL}), (c.KIND_CRYPTO_FRAMEWORK, {0x3C0A: uid(3), TAGS["context_sr"]: uid(1)}),
                 (0x41, {0x3C0A: uid(4), 0x6101: uid(3)}), (c.KIND_SEQUENCE, {0x3C0A: uid(5), 0x1001: batch([uid(4)])}),
                 (c.KIND_STATIC_TRACK, {0x3C0A: uid(6), 0x4803: uid(5)}), (c.KIND_SOURCE_PACKAGE, {0x3C0A: uid(7), 0x4401: bytes(32), 0x4403: batch([uid(6)])})]}


def run(st, keys=None):
    rep = c.Report()
    data, triplets, malformed = b"", [], []
    for raw, key, sid in zip(st["packs"], st["keys"], st["sids"]):
        items, reason = t.read_triplet(key, data + raw, len(data), len(raw))
        data += raw
        if items is None:
            malformed.append((sid, reason))
        else:
            triplets.append((sid, items))
    t.check_st429_6(rep, triplets, malformed, st["sets"], st["tags"], st["partitions"], st["plain"], data, keys)
    return rep


def case(name, clause, text, changes=({}, {}, {}), mutate=None, keys=None, level="ERROR", only=True):
    st = state(changes)
    if mutate is not None:
        mutate(st)
    found = [i for i in run(st, keys).items if i[0] != "INFO"]
    check(name, any(i[0] == level and i[1] == "429-6:" + clause and text in i[2] for i in found) and (not only or len(found) == 1), found)


def valid(name, changes=({}, {}, {}), mutate=None, keys=None, unread=None):
    st = state(changes)
    if mutate is not None:
        mutate(st)
    rep = run(st, keys)
    left = rep.unread.get("ST 429-6", "")
    check(name, not [i for i in rep.items if i[0] != "INFO"] and (unread in left if unread else not left), [rep.items, rep.unread])


# FIPS 197 C.1, and the blocks of NIST SP 800-38A F.2.2
check("AES-128 block", mxf_aes.decrypt_block(mxf_aes.expand_key(bytes(range(16))), bytes.fromhex("69c4e0d86a7b0430d8cdb78070b4c55a"))
      == bytes.fromhex("00112233445566778899aabbccddeeff"))
check("AES-128 CBC block", mxf_aes.decrypt_cbc_block(mxf_aes.expand_key(bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")), bytes(range(16)),
                                                    bytes.fromhex("7649abac8119b246cee98e9b12e9197d")) == bytes.fromhex("6bc1bee22e409f96e93d7e117393172a"))
check("Annex B key", t.derived_mic_key(KEY) == MIC_KEY)
check("triplet key", t.is_encrypted_triplet(TRIPLET_KEY) and not t.is_encrypted_triplet(SOURCE_KEY))
check("labels", all(map(t.is_encrypted_label, (ENCRYPTED, CLIP, FRAME))) and not t.is_encrypted_label(LABEL))

NO_KEY = "which need the key"
NO_MIC = {"track_file_id": b"", "sequence_number": b"", "mic": b""}
valid("without the key", unread=NO_KEY)
valid("another key ID", keys={uid(9): (KEY, None)}, unread=NO_KEY)
valid("with the key", keys=KEYS)
valid("with both keys", keys={KEY_ID: (KEY, MIC_KEY)})
valid("another MIC key, not given", changes=({"mic_key": uid(8)},) * 3, keys=KEYS, unread="the MIC, whose key")
valid("another MIC key", changes=({"mic_key": uid(8)},) * 3, keys={KEY_ID: (KEY, uid(8))})
valid("no MIC", changes=(NO_MIC,) * 3, keys=KEYS)
CLEAR = VALUES[0][:32] + bytes(range(20))
valid("no encrypted portion", changes=({"plaintext_offset": 20, "source_value": CLEAR},), keys=KEYS)
valid("no encrypted portion, with a block of Padding", changes=({"plaintext_offset": 20, "source_value": CLEAR + bytes(16)},), keys=KEYS)
valid("only Padding in the last block", changes=({"source_length": 4, "source_value": VALUES[0][:52]},), unread=NO_KEY)
valid("InstanceID in the link", changes=({"context_link": uid(1)},) * 3, keys=KEYS)
check("no encrypted file", not run(dict(state(), packs=[], sets=[])).items)

case("cut short", "9.1", "ends before item", mutate=lambda st: st["packs"].__setitem__(1, st["packs"][1][:-21]), only=False)
case("item past the end", "9.1", "runs past the end", mutate=lambda st: st["packs"].__setitem__(1, st["packs"][1][:-1]), only=False)
case("bytes after the pack", "9.1", "1 bytes after the last item", mutate=lambda st: st["packs"].__setitem__(1, st["packs"][1] + b"\0"), only=False)
case("Source Key of 15 bytes", "9.1", "source_key is 15 bytes, shall be 16", changes=({}, {"source_key": bytes(15)}, {}), only=False)
case("MIC of 16 bytes", "9.1", "mic is 16 bytes, shall be 20 or 0", changes=({}, {"mic": bytes(16)}, {}), only=False)
case("triplet key byte 6", "9.2", "Encrypted Triplet 2: the key 060e2b34020501", mutate=lambda st: st["keys"].__setitem__(1, TRIPLET_KEY[:5] + b"\x05" + TRIPLET_KEY[6:]))
case("triplet key byte 16", "9.2", "Encrypted Triplet 1: the key", mutate=lambda st: st["keys"].__setitem__(0, TRIPLET_KEY[:15] + b"\1"))
case("context link", "9.4", "resolves to no Cryptographic Context", changes=({"context_link": uid(9)},) * 3)
case("Plaintext Offset", "9.5", "larger than the Source Length", changes=({}, {"plaintext_offset": 21}, {}))
case("Source Key", "9.6", "is not the key of a KLV Triplet", changes=({"source_key": uid(9)},))
case("Triplet in a Triplet", "9.6", "is not the key of a KLV Triplet", changes=({"source_key": TRIPLET_KEY},))
case("value size", "9.8", "Encrypted Triplet 3: the size of the Encrypted Source Value", changes=({}, {}, {"source_value": VALUES[2] + bytes(16)}))
case("Source Length", "9.8", "Encrypted Triplet 1: the size", changes=({"source_length": 37}, {}, {}))
case("same Initialization Vector", "9.8", "is used more than once", changes=({}, {}, {"source_value": VALUES[0]}), level="WARN")
counted = [{"source_value": struct.pack(">QQ", 7, n) + VALUES[0][16:]} for n in range(3)]
case("counted Initialization Vectors", "9.8", "predictable sequence", changes=counted)
case("fixed Initialization Vector", "9.8", "predictable sequence", changes=({}, {"source_value": VALUES[0]}))
case("Check Value", "9.8", "Encrypted Triplet 1 and 2 more: the Check Value", keys={KEY_ID: (uid(9), MIC_KEY)})
case("Padding", "9.8", "Encrypted Triplet 1: the Padding", changes=({"source_value": BAD_PADDING}, {}, {}), keys=KEYS)
case("no TrackFile ID", "9.9", "the TrackFile ID is absent and the MIC is present", changes=({}, {"track_file_id": b""}, {}))
case("TrackFile ID without MIC", "9.9", "the TrackFile ID is present and the MIC is absent", changes=({**NO_MIC, "track_file_id": FILE_ID},))
case("another TrackFile ID", "9.9", "is not the one of the first Triplet", changes=({}, {"track_file_id": uid(9)}, {}))
case("no Sequence Number", "9.10", "the Sequence Number is absent and the MIC is present", changes=({}, {}, {"sequence_number": b""}))
case("Sequence Number without MIC", "9.10", "the Sequence Number is present and the MIC is absent", changes=({**NO_MIC, "sequence_number": 1},))
case("Sequence Number step", "9.10", "Encrypted Triplet 3: the Sequence Number does not increment", changes=({}, {}, {"sequence_number": 4}))
case("first Sequence Number", "9.10", "should be 1, it is 0", changes=[{"sequence_number": n} for n in range(3)], level="WARN")
case("MIC", "9.11", "Encrypted Triplet 2: the MIC", changes=({}, {"mic": bytes(20)}, {}), keys=KEYS)
case("MIC with its key given", "9.11", "Encrypted Triplet 1 and 2 more: the MIC", keys={KEY_ID: (KEY, uid(9))})


def second_context(st, links=True):
    st["sets"] += [(c.KIND_CRYPTO_CONTEXT, {**st["context"], 0x3C0A: uid(21), TAGS["context_id"]: uid(22)}),
                   (c.KIND_CRYPTO_FRAMEWORK, {0x3C0A: uid(23), TAGS["context_sr"]: uid(21)}), (0x41, {0x3C0A: uid(24), 0x6101: uid(23)}),
                   (c.KIND_SEQUENCE, {0x3C0A: uid(25), 0x1001: batch([uid(24)])}), (c.KIND_STATIC_TRACK, {0x3C0A: uid(26), 0x4803: uid(25)})]
    st["sets"][7][1][0x4403] = batch([uid(6), uid(26)])
    if links:
        st["sets"][4][1][0x6102] = st["sets"][10][1][0x6102] = batch([bytes(4)], 4)


OTHER_TRACK = {"context_link": uid(22), "source_key": SOURCE_KEY[:15] + b"\2", "sequence_number": 1}
valid("two tracks with their contexts", changes=({}, OTHER_TRACK), mutate=second_context, unread=NO_KEY)
case("two contexts without Track IDs", "10.2", "2 Cryptographic Contexts and a DM Segment without Track IDs", changes=({}, OTHER_TRACK), mutate=lambda st: second_context(st, False))
case("two contexts in one track", "10.1", "refer to 2 Cryptographic Contexts", changes=({}, {"context_link": uid(22)}), mutate=second_context)
case("a track encrypted in part", "10.3", "some Edit Units are encrypted", mutate=lambda st: st["plain"].add((1, SOURCE_KEY)))


def item(name, value):
    """A change of an item of the Cryptographic Context; None removes it."""
    return lambda st: st["context"].pop(TAGS[name]) if value is None else st["context"].__setitem__(TAGS[name], value)


def set_item(at, tag, value):
    return lambda st: st["sets"][at][1].pop(tag) if value is None else st["sets"][at][1].__setitem__(tag, value)


def replace(at, *sets):
    return lambda st: st["sets"].__setitem__(slice(at, at + 1), sets)


for name in t.CONTEXT_ITEM_ULS:
    case("context without " + name, "8.1", "lacks %s" % name.replace("_", " "), mutate=item(name, None), changes=({"context_link": uid(1)},))
case("context item of 15 bytes", "8.1", "Context mic is 15 bytes", mutate=item("mic", bytes(15)))
case("static Local Tag of the Context", "8.1", "Local Tag 7001h is static", mutate=lambda st: (
    st["tags"].__setitem__(_ul_key(ULS[4]), 0x7001), st["context"].__setitem__(0x7001, st["context"].pop(0x8004))))
case("source label", "8.5", "is not the one of a File Descriptor", mutate=item("source_label", FRAME[:13] + b"\x06\1\0"))
case("cipher", "8.6", "neither zero nor the permitted value", mutate=item("cipher", uid(7)))
case("no cipher", "8.6", "says that no cipher is used", mutate=item("cipher", bytes(16)))
case("MIC algorithm", "8.7", "neither zero nor the permitted value", mutate=item("mic", uid(7)))
case("no MIC algorithm", "8.7", "says that no MIC algorithm is used", mutate=item("mic", bytes(16)))
valid("no cipher and no MIC", changes=({**NO_MIC, "plaintext_offset": 20, "source_value": CLEAR},), unread=NO_KEY,
      mutate=lambda st: (item("cipher", bytes(16))(st), item("mic", bytes(16))(st)))

case("no Framework label", "7.1", "DM Schemes lacks", mutate=set_item(1, 0x3B0B, None))
case("static Local Tag of the Framework", "7.1", "Cryptographic Framework: Local Tag 7001h", mutate=lambda st: (
    st["tags"].__setitem__(_ul_key(SR), 0x7001), st["sets"][3][1].__setitem__(0x7001, st["sets"][3][1].pop(TAGS["context_sr"]))))
case("Framework without Context SR", "7.1", "lacks the Context SR", mutate=set_item(3, TAGS["context_sr"], None), only=False)
case("Context SR to another set", "7.4", "is not a Cryptographic Context", mutate=set_item(3, TAGS["context_sr"], uid(2)), only=False)
case("Context without Framework", "7.1", "is referenced by no Cryptographic Framework", mutate=replace(3))
case("Framework in no track", "10.2", "is in no DM Track", mutate=set_item(4, 0x6101, uid(9)))
case("Framework in a Timeline Track", "10.2", "is not a Static Track", mutate=replace(6, (c.KIND_TIMELINE_TRACK, {0x3C0A: uid(6), 0x4803: uid(5)})))
case("two DM Segments", "10.2", "2 components, shall have one", mutate=lambda st: (st["sets"].append((0x41, {0x3C0A: uid(30)})),
                                                                                 set_item(5, 0x1001, batch([uid(4), uid(30)]))(st)))
case("Framework in the Material Package", "10.2", "is in the Material Package", mutate=lambda st: replace(7, (c.KIND_MATERIAL_PACKAGE, st["sets"][7][1]))(st))


def labels(preface, partition):
    return lambda st: (st["sets"][1][1].__setitem__(0x3B0A, batch(preface)), st["partitions"][1].__setitem__("ecs", partition))


valid("frame label", mutate=labels([FRAME], [FRAME]), unread=NO_KEY)
valid("clip label", changes=({},), mutate=labels([CLIP], [CLIP]), unread=NO_KEY)
valid("the label of another track that is not encrypted", mutate=lambda st: (labels([ENCRYPTED, LABEL], [ENCRYPTED, LABEL])(st), st["plain"].add((2, SOURCE_KEY))), unread=NO_KEY)
case("no encrypted label in the Preface", "6", "the Preface lists no Encrypted", mutate=labels([], [ENCRYPTED]))
case("no encrypted label in the partition", "6", "partition 1 lists no Encrypted", mutate=labels([ENCRYPTED], []))
case("source label in the partition", "6", "partition 1 lists the Essence Container Label of the source", mutate=labels([ENCRYPTED], [ENCRYPTED, LABEL]))
case("clip label with frames", "6", "is for Clip wrapping, the file has a track with 3", mutate=labels([CLIP], [ENCRYPTED]))
case("frame label with a clip", "6", "is for Frame wrapping, the file has a track with 1", changes=({},), mutate=labels([FRAME], [ENCRYPTED]))
case("encrypted label in the Descriptor", "6", "a File Descriptor carries", mutate=lambda st: st["sets"].append((0x28, {0x3004: ENCRYPTED})))

# --keys
for name, text, expected in (("dashes, comment and MIC key", "# ID KEY\n\n%s %s\n%s %s %s\n" % ("51515151-5151-5151-5151-515151515151", KEY.hex(), uid(9).hex(), KEY.hex(), MIC_KEY.hex()),
                              {KEY_ID: (KEY, None), uid(9): (KEY, MIC_KEY)}),
                             ("one value", KEY.hex(), "line 1"), ("short key", "%s 0123" % KEY.hex(), "line 1"), ("no hexadecimal", "\nx y", "line 2")):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "keys.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        try:
            got = t.read_keys(path)
        except ValueError as e:
            got = str(e)
        check("keys: " + name, got == expected if isinstance(expected, dict) else isinstance(got, str) and expected in got, got)

if failures:
    print("\n".join(failures))
    print("%d of %d ST 429-6 cases failed" % (len(failures), count))
    sys.exit(1)
print("%d ST 429-6 cases passed" % count)
