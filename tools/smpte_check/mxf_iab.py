#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Immersive Audio Bitstream (IAB) checks of mxf_smpte_check.py: ST 2067-201 (IMF, MXF part) and ST 429-18 (D-Cinema).

Structure and labels only. The IAB bitstream itself (ST 2098-2) is not parsed, so bitstream constraints are not checked.
ST 2067-201 applies when the Header Metadata holds an IAB Essence Descriptor (set kind 7Bh) or the file lists the IMF
IAB Essence Container label. ST 429-18 applies when it holds an Immersive Audio Data Essence Descriptor (key
060e2b34.0253.0105.0e090603) or lists the Immersive Audio Data Essence Container label.
"""

from mxf_klv import *  # noqa: F401,F403
from mxf_mca import (  # noqa: F401
    KIND_AUDIO_CHANNEL, KIND_GROUP_OF_SOUNDFIELD_GROUPS, KIND_SOUNDFIELD_GROUP, UL_CHANNEL_ID, UL_DICTIONARY_ID,
    UL_SUB_DESCRIPTORS, UL_TAG_SYMBOL, _Items, _ul, _ul_key, _utf16,
)
from mxf_st429_6 import is_encrypted_label, is_encrypted_triplet
from mxf_structure import batch_refs

KIND_IAB_DESCRIPTOR, KIND_IAB_SOUNDFIELD = 0x7B, 0x7C
KIND_PREFACE = 0x2F
UL_TAG_NAME = _ul("060e2b34.0101010e.01030701.03000000")
UL_CONFORMS_TO = _ul("060e2b34.0101010e.01020210.02040000")
IMF_IAB_FILE_LABEL = _ul("060e2b34.0401010d.01010201.02000000")  # ST 2067-201 Table 1
IMF_IAB_CONTAINER = _ul("060e2b34.0401010d.0d010301.021d0101")  # Table 5
IMF_IAB_CODING = _ul("060e2b34.04010105.0e090604.00000000")  # Table 6
IAB_SOUNDFIELD = _ul("060e2b34.0401010d.03020221.00000000")  # Table 9
DCI_CONTAINER = _ul("060e2b34.04010105.0e090605.00000000")  # ST 429-18 Table 2
DCI_CODING = _ul("060e2b34.04010105.0e090604.00000000")  # Table 4
DCI_ELEMENT_KEY = _ul("060e2b34.01020105.0e090601.00000001")  # 6.1
DCI_DESCRIPTOR_KEY = _ul("060e2b34.02530105.0e090603.00000000")  # Table 3
DCI_SUBDESCRIPTOR_KEY = _ul("060e2b34.02530105.0e090606.00000000")  # Table 5


def _same(a, b):
    """ULs equal, ignoring byte 8 (registry version)."""
    return a is not None and len(a) == 16 and _ul_key(a) == _ul_key(b)


def _raw_sets(header_hm, data):
    """(key, items) of every Local Set of the Header Metadata, whatever its kind."""
    out = []
    for _, key, vpos, length in header_hm:
        if key[:5] != LOCAL_SET_PREFIX or key[5] not in (0x13, 0x53) or is_fill(key):
            continue
        try:
            out.append((bytes(key), dict(parse_set_items(key, data[vpos : vpos + length]))))
        except ValueError:
            continue
    return out


def _check_imf(rep, sets, ul_tags, klvs, partitions):
    descriptors = [items for kind, items in sets if kind == KIND_IAB_DESCRIPTOR]
    labels = [items for kind, items in sets if kind == KIND_IAB_SOUNDFIELD]
    rep.info("2067-201:5", "IAB Track File: ST 2067-201 applies (no bitstream check)")
    if len(descriptors) != 1:
        rep.error("2067-201:5.9", "%d IAB Essence Descriptors, shall be 1" % len(descriptors))
    for raw in descriptors:
        container = raw.get(0x3004)
        if not _same(container, IMF_IAB_CONTAINER):
            rep.error("2067-201:5.9", "IAB Essence Descriptor Essence Container label %s, Table 5 sets %s" % (
                bytes(container).hex() if container is not None else "absent", IMF_IAB_CONTAINER.hex()))
        if 0x3005 in raw:
            rep.error("2067-201:5.9", "IAB Essence Descriptor carries a Codec item, shall not")
        if not _same(raw.get(0x3D06), IMF_IAB_CODING):
            rep.error("2067-201:5.9", "IAB Essence Descriptor Sound Essence Coding %s, Table 6 sets %s" % (
                bytes(raw[0x3D06]).hex() if 0x3D06 in raw else "absent", IMF_IAB_CODING.hex()))
        bits = raw.get(0x3D01)
        if bits is None or int.from_bytes(bits, "big") != 24:
            rep.error("2067-201:5.6.2", "IAB Essence Descriptor Quantization Bits %s, shall be 24" % (
                int.from_bytes(bits, "big") if bits is not None else "absent"))
        if 0x3D05 in raw and int.from_bytes(raw[0x3D05], "big") != 15:
            rep.error("2067-201:5.9", "IAB Essence Descriptor Electro-Spatial Formulation %d, shall be 15" % int.from_bytes(raw[0x3D05], "big"))
    if len(labels) != 1:
        rep.error("2067-201:5.10.2", "%d IAB Soundfield Label SubDescriptors, shall be 1" % len(labels))
    for kind, name in ((KIND_AUDIO_CHANNEL, "AudioChannelLabelSubDescriptor"),
                       (KIND_SOUNDFIELD_GROUP, "SoundfieldGroupLabelSubDescriptor"),
                       (KIND_GROUP_OF_SOUNDFIELD_GROUPS, "GroupOfSoundfieldGroupsLabelSubDescriptor")):
        if any(k == kind for k, _ in sets):
            rep.error("2067-201:5.10.2", "IAB Track File holds a %s, shall not" % name)
    for raw in labels:
        items = _Items(raw, ul_tags)
        if not _same(items.get(UL_DICTIONARY_ID), IAB_SOUNDFIELD):
            rep.error("2067-201:5.10.4", "IAB Soundfield Label MCA Label Dictionary ID is not the Table 9 label")
        for what, ul in (("Tag Symbol", UL_TAG_SYMBOL), ("Tag Name", UL_TAG_NAME)):
            value = items.get(ul)
            if value is None:
                rep.error("2067-201:5.10.3" if what == "Tag Name" else "2067-201:5.10.4", "IAB Soundfield Label MCA %s missing" % what)
            elif _utf16(value) != "IAB":
                rep.error("2067-201:5.10.4", "IAB Soundfield Label MCA %s %r, Table 8 sets 'IAB'" % (what, _utf16(value)))
        if items.has(UL_CHANNEL_ID):
            rep.error("2067-201:C.2", "IAB Soundfield Label carries an MCA Channel ID, shall not")
    prefaces = [items for kind, items in sets if kind == KIND_PREFACE]
    conforms = _Items(prefaces[0], ul_tags).get(UL_CONFORMS_TO) if prefaces else None
    batch = batch_refs(conforms) if conforms is not None else []
    if not any(_same(b, IMF_IAB_FILE_LABEL) for b in batch):
        rep.error("2067-201:5.2", "Preface ConformsToSpecifications does not list the IMF IAB Track File Level 0 label")
    elements = [k for _, k, _, _ in klvs if k[:4] == bytes.fromhex("060e2b34") and k[4] == 1 and k[8:12] == bytes.fromhex("0d010301")
                and k[12] != 0x7E and not is_fill(k)]
    if not elements and not any(is_encrypted_triplet(k) for _, k, _, _ in klvs):
        rep.error("2067-201:5.5", "no Generic Container element: the IAB Sound Element is missing")
    for key in {bytes(k) for k in elements}:
        if key[12] != 0x16 or key[14] != 0x0D:
            rep.error("2067-201:5.5", "Essence Element Key %s is not the IMF IAB element key of Table 2 (0d010301.16cc0Dnn)" % key.hex())


def _check_dci(rep, raw_sets, ul_tags, klvs, partitions):
    rep.info("429-18:5", "Immersive Audio Track File: ST 429-18 applies (no bitstream check)")
    descriptors = [(k, i) for k, i in raw_sets if _same(k, DCI_DESCRIPTOR_KEY)]
    subdescriptors = {i.get(0x3C0A): i for k, i in raw_sets if _same(k, DCI_SUBDESCRIPTOR_KEY)}
    if len(descriptors) != 1:
        rep.error("429-18:9", "%d Immersive Audio Data Essence Descriptors, shall be 1" % len(descriptors))
    sub_tag = ul_tags.get(_ul_key(UL_SUB_DESCRIPTORS))
    for _, raw in descriptors:
        if not _same(raw.get(0x3004), DCI_CONTAINER):
            rep.error("429-18:8", "Descriptor Essence Container label %s, Table 2 sets %s" % (
                bytes(raw[0x3004]).hex() if 0x3004 in raw else "absent", DCI_CONTAINER.hex()))
        if not _same(raw.get(0x3E01), DCI_CODING):
            rep.error("429-18:11", "Descriptor Data Essence Coding %s, Table 4 sets %s" % (
                bytes(raw[0x3E01]).hex() if 0x3E01 in raw else "absent", DCI_CODING.hex()))
        links = batch_refs(raw[sub_tag]) if sub_tag in raw else []
        found = [bytes(link) for link in links if bytes(link) in subdescriptors]
        if len(found) != 1:
            rep.error("429-18:12.1", "Descriptor references %d Immersive Audio Data Essence SubDescriptors (key ...0e090606), shall be 1" % len(found))
    for number, part in enumerate(partitions):
        # ST 429-6 6: an encrypted file lists the Encrypted Essence Container label instead (the descriptor keeps ours)
        if not any(_same(e, DCI_CONTAINER) or is_encrypted_label(e) for e in part["ecs"]):
            rep.error("429-18:8", "partition %d does not list the Immersive Audio Data Essence Container label" % number)
    prefix = bytes(DCI_ELEMENT_KEY[:4]) + bytes(DCI_ELEMENT_KEY[4:6]) + b"\x01\x05" + bytes(DCI_ELEMENT_KEY[8:12])
    keys = {bytes(k) for _, k, _, _ in klvs if bytes(k[:4]) == prefix[:4] and bytes(k[8:12]) == prefix[8:12] and k[4] == 1}
    if not keys and not any(is_encrypted_triplet(k) for _, k, _, _ in klvs):
        rep.error("429-18:6.1", "no Immersive Audio Data Element (key %s)" % DCI_ELEMENT_KEY.hex())
    for key in keys:
        if key != bytes(DCI_ELEMENT_KEY):
            rep.error("429-18:6.1", "Data Element key %s, shall be %s" % (key.hex(), DCI_ELEMENT_KEY.hex()))


def check_iab(rep, header_hm, data, sets, ul_tags, partitions, klvs):
    raw_sets = _raw_sets(header_hm, data)
    imf = any(kind == KIND_IAB_DESCRIPTOR for kind, _ in sets) or any(
        _same(e, IMF_IAB_CONTAINER) for p in partitions for e in p["ecs"])
    dci = any(_same(k, DCI_DESCRIPTOR_KEY) for k, _ in raw_sets) or any(
        _same(e, DCI_CONTAINER) for p in partitions for e in p["ecs"])
    if imf:
        _check_imf(rep, sets, ul_tags, klvs, partitions)
    if dci:
        _check_dci(rep, raw_sets, ul_tags, klvs, partitions)
