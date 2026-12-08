#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_iab.py (ST 2067-201 and ST 429-18, structure and labels).

bmx writes no IAB file, so the Header Metadata sets, partitions and KLV list are built by hand in memory, checked once
as valid and then broken one rule at a time. The valid variant of each case must not raise the clause.
Usage: smpte_iab_unit.py CHECKER_DIR
"""

import copy
import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_iab as m  # noqa: E402
import mxf_klv as k  # noqa: E402

failures = []
count = 0


def expect(rep, name, clause, text, present):
    global count
    count += 1
    hit = any(i[1] == clause and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def case(name, run, mutate, clause, text):
    rep = k.Report()
    run(lambda d: d)(rep)
    expect(rep, name + " (valid)", clause, text, False)
    rep = k.Report()
    run(mutate)(rep)
    expect(rep, name, clause, text, True)


def ul(text):
    return bytes.fromhex(text.replace(".", ""))


def utf16(text):
    return text.encode("utf-16-be")


def local_set(key, items):
    body = b"".join(struct.pack(">HH", tag, len(v)) + v for tag, v in items.items())
    return key + b"\x83" + len(body).to_bytes(3, "big") + body


def batch(uls):
    return struct.pack(">II", len(uls), 16) + b"".join(uls)


TAG_DICT, TAG_SYMBOL, TAG_NAME, TAG_CHANNEL, TAG_CONFORMS, TAG_SUBS = 0x8001, 0x8002, 0x8003, 0x8004, 0x8005, 0x8006
UL_TAGS = {m._ul_key(m.UL_DICTIONARY_ID): TAG_DICT, m._ul_key(m.UL_TAG_SYMBOL): TAG_SYMBOL, m._ul_key(m.UL_TAG_NAME): TAG_NAME,
           m._ul_key(m.UL_CHANNEL_ID): TAG_CHANNEL, m._ul_key(m.UL_CONFORMS_TO): TAG_CONFORMS,
           m._ul_key(m.UL_SUB_DESCRIPTORS): TAG_SUBS}
IMF_KEY = ul("060e2b34.01020101.0d010301.16010d01")


def imf_sets():
    return [
        (m.KIND_PREFACE, {TAG_CONFORMS: batch([m.IMF_IAB_FILE_LABEL])}),
        (m.KIND_IAB_DESCRIPTOR, {0x3004: m.IMF_IAB_CONTAINER, 0x3D06: m.IMF_IAB_CODING, 0x3D01: struct.pack(">I", 24)}),
        (m.KIND_IAB_SOUNDFIELD, {TAG_DICT: m.IAB_SOUNDFIELD, TAG_SYMBOL: utf16("IAB"), TAG_NAME: utf16("IAB")}),
    ]


def imf(mutate):
    def run(rep):
        sets, klvs = imf_sets(), [(0, IMF_KEY, 0, 0)]
        sets, klvs = mutate((sets, klvs))
        m._check_imf(rep, sets, UL_TAGS, klvs, [])
    return run


def item(kind, tag, value):
    def mut(state):
        sets, klvs = copy.deepcopy(state[0]), state[1]
        for s_kind, items in sets:
            if s_kind == kind:
                if value is None:
                    items.pop(tag, None)
                else:
                    items[tag] = value
        return sets, klvs
    return mut


def add_set(kind, items):
    return lambda state: (state[0] + [(kind, items)], state[1])


def drop_kind(kind):
    return lambda state: ([s for s in state[0] if s[0] != kind], state[1])


def keys(*new):
    return lambda state: (state[0], [(0, key, 0, 0) for key in new])


D, S, N = m.KIND_IAB_DESCRIPTOR, m.KIND_IAB_SOUNDFIELD, None
case("no IAB descriptor", imf, drop_kind(D), "2067-201:5.9", "0 IAB Essence Descriptors")
case("two IAB descriptors", imf, add_set(D, {}), "2067-201:5.9", "2 IAB Essence Descriptors")
case("container label", imf, item(D, 0x3004, m.DCI_CONTAINER), "2067-201:5.9", "Table 5 sets")
case("container label absent", imf, item(D, 0x3004, N), "2067-201:5.9", "label absent")
case("Codec item", imf, item(D, 0x3005, b"\x00" * 16), "2067-201:5.9", "Codec item")
case("sound coding", imf, item(D, 0x3D06, b"\x00" * 16), "2067-201:5.9", "Table 6 sets")
case("sound coding absent", imf, item(D, 0x3D06, N), "2067-201:5.9", "Sound Essence Coding absent")
case("quantization bits", imf, item(D, 0x3D01, struct.pack(">I", 16)), "2067-201:5.6.2", "Quantization Bits 16")
case("quantization bits absent", imf, item(D, 0x3D01, N), "2067-201:5.6.2", "Quantization Bits absent")
case("electro-spatial", imf, item(D, 0x3D05, b"\x01"), "2067-201:5.9", "Electro-Spatial Formulation 1")
case("no soundfield label", imf, drop_kind(S), "2067-201:5.10.2", "0 IAB Soundfield Label")
case("two soundfield labels", imf, add_set(S, {}), "2067-201:5.10.2", "2 IAB Soundfield Label")
for kind, name in ((m.KIND_AUDIO_CHANNEL, "AudioChannelLabelSubDescriptor"), (m.KIND_SOUNDFIELD_GROUP, "SoundfieldGroupLabelSubDescriptor"),
                   (m.KIND_GROUP_OF_SOUNDFIELD_GROUPS, "GroupOfSoundfieldGroupsLabelSubDescriptor")):
    case("forbidden " + name, imf, add_set(kind, {}), "2067-201:5.10.2", "holds a " + name)
case("dictionary id", imf, item(S, TAG_DICT, b"\x00" * 16), "2067-201:5.10.4", "Table 9 label")
case("tag symbol", imf, item(S, TAG_SYMBOL, utf16("ABC")), "2067-201:5.10.4", "Tag Symbol 'ABC'")
case("tag symbol absent", imf, item(S, TAG_SYMBOL, N), "2067-201:5.10.4", "Tag Symbol missing")
case("tag name", imf, item(S, TAG_NAME, utf16("ABC")), "2067-201:5.10.4", "Tag Name 'ABC'")
case("tag name absent", imf, item(S, TAG_NAME, N), "2067-201:5.10.3", "Tag Name missing")
case("channel id", imf, item(S, TAG_CHANNEL, struct.pack(">I", 1)), "2067-201:C.2", "MCA Channel ID")
case("conforms to", imf, item(m.KIND_PREFACE, TAG_CONFORMS, batch([b"\x00" * 16])), "2067-201:5.2", "does not list")
case("conforms to absent", imf, item(m.KIND_PREFACE, TAG_CONFORMS, N), "2067-201:5.2", "does not list")
case("no preface", imf, drop_kind(m.KIND_PREFACE), "2067-201:5.2", "does not list")
case("no element", imf, keys(), "2067-201:5.5", "IAB Sound Element is missing")
case("element key", imf, keys(ul("060e2b34.01020101.0d010301.15010d01")), "2067-201:5.5", "not the IMF IAB element key")
case("element key nn", imf, keys(ul("060e2b34.01020101.0d010301.16010e01")), "2067-201:5.5", "not the IMF IAB element key")

# ST 429-18
DESC_UID, SUB_UID = bytes([1]) * 16, bytes([2]) * 16
EC_ENCRYPTED = ul("060e2b34.0401010b.0d010301.020b0100")


def dci_state():
    desc = {0x3C0A: DESC_UID, 0x3004: m.DCI_CONTAINER, 0x3E01: m.DCI_CODING, TAG_SUBS: batch([SUB_UID])}
    return {"sets": [(m.DCI_DESCRIPTOR_KEY, desc), (m.DCI_SUBDESCRIPTOR_KEY, {0x3C0A: SUB_UID})],
            "partitions": [{"ecs": [m.DCI_CONTAINER]}], "klvs": [(0, m.DCI_ELEMENT_KEY, 0, 0)]}


def dci(mutate):
    def run(rep):
        st = mutate(dci_state())
        data = b"".join(local_set(key, items) for key, items in st["sets"])
        hm, pos = [], 0
        for key, items in st["sets"]:
            blob = local_set(key, items)
            hm.append((pos, key, pos + 20, len(blob) - 20))
            pos += len(blob)
        raw = m._raw_sets(hm, data)
        m._check_dci(rep, raw, UL_TAGS, st["klvs"], st["partitions"])
        # detection and the full entry point
        m.check_iab(rep, hm, data, [], UL_TAGS, st["partitions"], st["klvs"])
    return run


def dci_item(tag, value, which=0):
    def mut(st):
        st = copy.deepcopy(st)
        items = st["sets"][which][1]
        if value is None:
            items.pop(tag, None)
        else:
            items[tag] = value
        return st
    return mut


def dci_set(**changes):
    def mut(st):
        st = copy.deepcopy(st)
        st.update(changes)
        return st
    return mut


case("DCI container label", dci, dci_item(0x3004, m.IMF_IAB_CONTAINER), "429-18:8", "Table 2 sets")
case("DCI container label absent", dci, dci_item(0x3004, None), "429-18:8", "label absent")
case("DCI coding", dci, dci_item(0x3E01, b"\x00" * 16), "429-18:11", "Table 4 sets")
case("DCI coding absent", dci, dci_item(0x3E01, None), "429-18:11", "Data Essence Coding absent")
case("DCI no subdescriptor link", dci, dci_item(TAG_SUBS, None), "429-18:12.1", "references 0")
case("DCI dangling subdescriptor", dci, dci_item(TAG_SUBS, batch([bytes([9]) * 16])), "429-18:12.1", "references 0")
case("DCI two subdescriptors", dci, lambda st: dci_item(TAG_SUBS, batch([SUB_UID, SUB_UID]))(st), "429-18:12.1", "references 2")
case("DCI no descriptor", dci, dci_set(sets=[(m.DCI_SUBDESCRIPTOR_KEY, {0x3C0A: SUB_UID})]), "429-18:9", "0 Immersive Audio Data Essence Descriptors")
case("DCI partition label", dci, dci_set(partitions=[{"ecs": [m.IMF_IAB_CONTAINER]}]), "429-18:8", "partition 0 does not list")
case("DCI no element", dci, dci_set(klvs=[]), "429-18:6.1", "no Immersive Audio Data Element")
case("DCI element key", dci, dci_set(klvs=[(0, ul("060e2b34.01020105.0e090601.00000002"), 0, 0)]), "429-18:6.1", "shall be")

# An encrypted file lists the Encrypted Essence Container label and hides the element key in Encrypted Triplets (ST 429-6)
rep = k.Report()
dci(dci_set(partitions=[{"ecs": [EC_ENCRYPTED]}], klvs=[(0, ul("060e2b34.0204.0101.0d010301.027e0100"), 0, 0)]))(rep)
expect(rep, "DCI encrypted file", "429-18:8", "partition 0 does not list", False)
expect(rep, "DCI encrypted file", "429-18:6.1", "no Immersive Audio Data Element", False)
rep = k.Report()
imf(lambda state: (state[0], [(0, ul("060e2b34.0204.0101.0d010301.027e0100"), 0, 0)]))(rep)
expect(rep, "IMF encrypted file", "2067-201:5.5", "IAB Sound Element is missing", False)
# check_iab detection: neither label nor descriptor, nothing is checked
rep = k.Report()
m.check_iab(rep, [], b"", [], UL_TAGS, [{"ecs": []}], [])
count += 1
if rep.items:
    failures.append("check_iab raised on a file without IAB: %s" % rep.items)
# check_iab on the IMF container label alone
rep = k.Report()
m.check_iab(rep, [], b"", [], UL_TAGS, [{"ecs": [m.IMF_IAB_CONTAINER]}], [])
expect(rep, "IMF by label", "2067-201:5.9", "0 IAB Essence Descriptors", True)

if failures:
    print("\n".join(failures))
    print("%d of %d IAB cases failed" % (len(failures), count))
    sys.exit(1)
print("%d IAB cases passed" % count)
