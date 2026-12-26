# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE RDD 32:2017 (XAVC MXF Mapping and Operating Points) checks of mxf_smpte_check.py.

RDD 32 is a Registered Disclosure Document, not a Standard, and a file does not declare that it follows it,
so these checks run only on request (mxf_smpte_check.py --rdd32)."""

import struct

from mxf_avc import coded_frame_size
from mxf_klv import *  # noqa: F401,F403
from mxf_rdd9 import _check_timecode_tracks, _check_index_segmentation

AVC_FRAME_LABEL = bytes.fromhex("0d01030102106001")  # Tables 2 to 5, bytes 9 to 16
AES3_LABEL = bytes.fromhex("0d01030102060300")  # Table 6
OTHER_GC_LABELS = (bytes.fromhex("0d010301027f0100"), bytes.fromhex("0d010301020e0000"))  # multiple wrappings, ANC frame
OP1A_LABEL = bytes.fromhex("060e2b34040101010d01020101010900")  # 7.1
SYSTEM_PACK_KEY = bytes.fromhex("060e2b34020501010d01030104010100")  # 5.3.3
PACKAGE_METADATA_PREFIX = bytes.fromhex("060e2b34024301010d010301040102")  # 5.3.4, byte 16 = block count
ITEM_RANK = {0x04: 0, 0x14: 0, 0x05: 1, 0x15: 1, 0x06: 2, 0x16: 2, 0x07: 3, 0x17: 3}  # B.1 System, Picture, Sound, Data
# Picture Essence Coding labels of Tables 2 to 5, bytes 9 to 16 (byte 8, the registry version, is not compared)
PICTURE_CODINGS = {bytes.fromhex("0401020201322" + x) for x in ("101", "102", "103", "104")}  # Class 50
PICTURE_CODINGS |= {bytes.fromhex("04010202013231" + x) for x in ("01", "02", "03", "04", "08", "09")}  # Class 100
PICTURE_CODINGS |= {bytes.fromhex("04010202013232" + x) for x in ("01", "02", "03", "04")}  # Class 200
HD_INTRA_CODINGS = set(PICTURE_CODINGS)
PICTURE_CODINGS |= {bytes.fromhex(x) for x in ("0401020201323001", "0401020201316001", "0401020201314001")}
SOUND_CODING = bytes.fromhex("0402020101000000")  # Table 6, bytes 9 to 16
INDEX_SEGMENTATION = {  # Table B.2: Edit Rate -> (Index Duration, allowed Index Byte Counts)
    (24000, 1001): (240, 0x1000), (24, 1): (240, 0x1000), (25, 1): (240, 0x1000), (30000, 1001): (300, 0x1400),
    (50, 1): (480, 0x1E00), (60000, 1001): (600, 0x2400, 0x2600),
}
KIND_CDCI, KIND_MPEG_VIDEO, KIND_AES3, KIND_WAVE, KIND_ANC = 0x28, 0x51, 0x47, 0x48, 0x5C
KIND_CONTAINER_CONSTRAINTS_SUB, KIND_AVC_SUB, KIND_IDENTIFICATION = 0x67, 0x6E, 0x30
# Table B.1 properties with static Local Tags (the AVC Sub Descriptor ones use dynamic tags and are not listed)
PICTURE_TAGS = (0x3204, 0x3205, 0x3206, 0x3207, 0x3208, 0x3209, 0x320A, 0x320B, 0x3210, 0x3211, 0x3213, 0x3214, 0x3201)
CDCI_TAGS = (0x3303, 0x3304, 0x3305, 0x3306, 0x3307, 0x3308, 0x330B)
SOUND_TAGS = (0x3D02, 0x3D04, 0x3D06)
AES3_TAGS = (0x3D10, 0x3D11)
MAX_DATA_ITEM = 11776  # B.8.4
# Intra CBG coded frame sizes of Tables C.2 (HD) and C.3 (4K)
CBG_FRAME_SIZES = (230912, 279040, 223232, 271360, 462848, 559104, 943104, 1134592, 1250304, 1999872)


def check_rdd32(rep, partitions, sets, state, stats, all_ecs, has_rip, index_segments, klvs, data, base):
    rep.info("rdd32:B", "RDD 32 constraints requested (--rdd32)")
    _check_structure(rep, partitions, all_ecs, has_rip, base)
    for body_sid, st in sorted(state.items()):
        _check_content_package(rep, body_sid, st["template"])
    _check_lengths(rep, stats)
    _check_system_items(rep, sets, klvs, data, state)
    _check_descriptors(rep, sets)
    _check_timecode_tracks(rep, sets, prefix="rdd32")
    _check_index(rep, partitions, index_segments, klvs)
    _check_cbg_size(rep, index_segments, klvs, data)
    _check_index_segmentation(rep, partitions, [(n, s) for n, s in index_segments if s["eubc"] == 0],
                              prefix="rdd32", table=INDEX_SEGMENTATION)


def _check_structure(rep, partitions, all_ecs, has_rip, base):
    """B.1 and 7.1: version 1.3, KAG 512, OP1a, no Run-In, frame-wrapped Generic Container labels; B.7 RIP;
    7.1 (should) IndexSID 1 and BodySID 2."""
    if base > 0:
        rep.error("rdd32:7.1", "Run-In of %d bytes, the use of Run-In is prohibited" % base)
    op = partitions[0]["op"]
    if op[:7] + op[8:] != OP1A_LABEL[:7] + OP1A_LABEL[8:]:
        rep.error("rdd32:7.1", "Operational Pattern %s is not %s (OP1a, internal, multi-track stream)" % (op.hex(), OP1A_LABEL.hex()))
    for p in partitions:
        tag = "%s partition at %d" % (KIND_NAMES[p["kind"]], p["offset"])
        if p["kag"] != 512:
            rep.error("rdd32:B.1", "%s: KAG %d, shall be 512" % (tag, p["kag"]))
        if (p["major"], p["minor"]) != (1, 3):
            rep.error("rdd32:7.1", "%s: MXF Version %d.%d, Table 7 gives 1.3" % (tag, p["major"], p["minor"]))
        if p["index_sid"] not in (0, 1) or p["body_sid"] not in (0, 2):
            rep.warn("rdd32:7.1", "%s: IndexSID %d and BodySID %d, should be 1 and 2 (0 when absent)" % (tag, p["index_sid"], p["body_sid"]))
    for ec in sorted(e for e in all_ecs if len(e) == 16):
        if ec[8:] in (AVC_FRAME_LABEL, AES3_LABEL) or ec[8:] in OTHER_GC_LABELS:
            continue
        rep.error("rdd32:B.1", "Essence Container label %s is not a frame-wrapped label of Tables 2 to 6" % ec.hex())
    if not has_rip:
        rep.error("rdd32:B.7", "the Random Index Pack shall be present")


def _check_content_package(rep, body_sid, template):
    """B.1, 5.4.2, 5.5.2, 5.6.1: item order; one CP System Item; one Picture Element 15.01.05.00;
    two or more AES3 Sound Elements numbered from 0; zero or one ANC Element 17.01.02.01."""
    where = "BodySID %d Content Package" % body_sid
    ranks = [ITEM_RANK.get(k[12]) for k in template]
    known = [r for r in ranks if r is not None]
    if known != sorted(known):
        rep.error("rdd32:B.1", "%s: items are not in the order System, Picture, Sound, Data" % where)
    if not any(k[12] == 0x04 for k in template):
        rep.error("rdd32:B.1", "%s: shall include one CP System Item (04h)" % where)
    elif sum(1 for k in template if bytes(k) == SYSTEM_PACK_KEY) > 1:
        rep.error("rdd32:B.1", "%s: more than one System Metadata Pack, shall include one CP System Item" % where)
    if any(k[12] == 0x14 for k in template):
        rep.error("rdd32:B.1", "%s: GC System Item (14h) present, RDD 32 uses the CP System Item" % where)
    pictures = [k for k in template if k[12] == 0x15]
    if len(pictures) != 1:
        rep.error("rdd32:B.1", "%s: %d Picture Elements, shall be one" % (where, len(pictures)))
    elif bytes(pictures[0][12:16]) != b"\x15\x01\x05\x00":
        rep.error("rdd32:5.4.2", "%s: Picture Element key ends %s, shall end 15.01.05.00" % (where, bytes(pictures[0][12:16]).hex()))
    sounds = [k for k in template if k[12] == 0x16]
    if len(sounds) < 2 or any(k[14] != 0x03 for k in sounds):
        rep.error("rdd32:B.1", "%s: %d Sound Elements, shall be two or more AES3 frame-wrapped (03h)" % (where, len(sounds)))
    elif sorted(k[15] for k in sounds) != list(range(len(sounds))) or any(k[13] != len(sounds) for k in sounds):
        rep.error("rdd32:5.5.2", "%s: AES3 Sound Element numbers %s, shall be 0 to %d with count %d" % (
            where, [k[15] for k in sounds], len(sounds) - 1, len(sounds)))
    data = [k for k in template if k[12] == 0x17]
    if len(data) > 1:
        rep.error("rdd32:B.1", "%s: %d Data Elements, shall be zero or one" % (where, len(data)))
    elif data and bytes(data[0][12:16]) != b"\x17\x01\x02\x01":
        rep.error("rdd32:5.6.1", "%s: ANC Element key ends %s, shall end 17.01.02.01" % (where, bytes(data[0][12:16]).hex()))


def _check_lengths(rep, stats):
    """5.4.3, 5.5.3: 4-byte BER length fields; B.8.4: Data Item size and constancy."""
    for (body_sid, key), (_, low, high, sizes) in sorted(stats.items()):
        if key[12] in (0x15, 0x16) and sizes != {4}:
            rep.warn("rdd32:5.4.3/5.5.3", "BodySID %d element %s: length field of %s bytes, the mapping uses 4 (83h)" % (
                body_sid, key.hex(), "/".join(str(s) for s in sorted(sizes))))
        if key[12] == 0x17:
            if low != high:
                rep.error("rdd32:B.8.4", "BodySID %d Data Element: %d to %d bytes, the Data Item size shall be constant" % (body_sid, low, high))
            if 16 + max(sizes) + high > MAX_DATA_ITEM:
                rep.error("rdd32:B.8.4", "BodySID %d Data Element: %d bytes, more than %d" % (body_sid, 16 + max(sizes) + high, MAX_DATA_ITEM))


def _check_system_items(rep, sets, klvs, data, state):
    """5.3: System Metadata Pack key, 57-byte length, Continuity Count, Essence Container label, bitmap;
    Package Metadata Set present."""
    templates = [st["template"] for st in state.values()]
    for template in templates:
        if not any(k[12] == 0x04 for k in template):
            continue
        if not any(bytes(k) == SYSTEM_PACK_KEY for k in template):
            rep.error("rdd32:5.3.3", "the CP System Item has no System Metadata Pack %s" % SYSTEM_PACK_KEY.hex())
        if not any(bytes(k[:15]) == PACKAGE_METADATA_PREFIX for k in template):
            rep.error("rdd32:5.3.1", "the CP System Item has no Package Metadata Set")
    multiple_ec = None
    for kind, items in sets:
        if kind == 0x44 and 0x3004 in items:
            multiple_ec = bytes(items[0x3004])
    has_data = any(k[12] == 0x17 for template in templates for k in template)
    previous = None
    reported = set()
    for _, key, vpos, length in klvs:
        if bytes(key) != SYSTEM_PACK_KEY:
            continue
        if length != 57:
            if "length" not in reported:
                rep.error("rdd32:5.3.3", "System Metadata Pack of %d bytes, the length shall be fixed at 57" % length)
                reported.add("length")
            continue
        value = data[vpos : vpos + length]
        if len(value) != 57:
            rep.error("rdd32:5.3.3", "System Metadata Pack truncated: %d of 57 bytes present" % len(value))
            continue
        bitmap, count, label = value[0], struct.unpack(">H", value[5:7])[0], bytes(value[7:23])
        if previous is not None and not 1 <= (count - previous) % 65536 < 32768 and "count" not in reported:
            rep.error("rdd32:5.3.3", "Continuity Count goes from %d to %d, shall increase monotonically" % (previous, count))
            reported.add("count")
        previous = count
        if multiple_ec is not None and label != multiple_ec and "label" not in reported:
            rep.error("rdd32:5.3.3", "System Metadata Pack label %s differs from the Multiple Descriptor Essence Container %s" % (label.hex(), multiple_ec.hex()))
            reported.add("label")
        expected_bitmap = 0x5E if has_data else 0x5C
        if bitmap != expected_bitmap and "bitmap" not in reported:
            rep.warn("rdd32:5.3.3", "System Metadata Bitmap %02xh, should be %02xh" % (bitmap, expected_bitmap))
            reported.add("bitmap")


def _check_descriptors(rep, sets):
    """B.3, Table B.1, 6.1 to 6.3; B.4 no Generation UID in the Identification Set."""
    kinds = {kind for kind, _ in sets}
    pictures = [(kind, items) for kind, items in sets if kind in (KIND_CDCI, KIND_MPEG_VIDEO)]
    if not pictures:
        rep.error("rdd32:B.3", "no CDCI Picture Essence Descriptor or MPEG Video Descriptor")
    for name, kind in (("Container Constraints Sub Descriptor (01.67h)", KIND_CONTAINER_CONSTRAINTS_SUB),
                       ("MPEG-4 AVC Video Sub Descriptor (01.6Eh)", KIND_AVC_SUB)):
        if kind not in kinds:
            rep.error("rdd32:B.3", "no %s" % name)
    if KIND_WAVE in kinds:
        rep.error("rdd32:B.3", "Wave Audio Essence Descriptor present, each Sound Track is described by an AES3 Audio Descriptor")
    for kind, items in sets:
        if kind == KIND_IDENTIFICATION and 0x0102 in items:
            rep.error("rdd32:B.4", "Identification Set carries a Generation UID (0102h)")
        if kind == 0x18 and 0x1902 not in items:
            rep.warn("rdd32:B.3", "Content Storage lacks Essence Container Data (1902h), Table B.1")
        if kind == 0x23 and 0x3F06 not in items:
            rep.warn("rdd32:B.3", "Essence Container Data lacks Index SID (3F06h), Table B.1")
        if kind not in (KIND_CDCI, KIND_MPEG_VIDEO, KIND_AES3, KIND_ANC):
            continue
        need = [0x3006]
        if kind in (KIND_CDCI, KIND_MPEG_VIDEO):
            need += list(PICTURE_TAGS) + list(CDCI_TAGS)
        if kind == KIND_AES3:
            need += list(SOUND_TAGS) + list(AES3_TAGS)
        missing = [t for t in need if t not in items]
        if missing:
            rep.warn("rdd32:B.3", "Essence Descriptor set kind %02xh lacks Table B.1 properties %s" % (kind, ", ".join("%04Xh" % t for t in missing)))
        if kind in (KIND_CDCI, KIND_MPEG_VIDEO) and 0x3201 in items and len(items[0x3201]) == 16:
            coding = bytes(items[0x3201])
            if coding[8:] not in PICTURE_CODINGS:
                rep.error("rdd32:6.1/6.2", "Picture Essence Coding %s is not a label of Tables 2 to 5" % coding.hex())
            elif coding[8:] in HD_INTRA_CODINGS and kind != KIND_MPEG_VIDEO:
                rep.warn("rdd32:B.3", "XAVC HD Intra Picture Essence Coding with a CDCI descriptor, B.3 uses the MPEG Video Descriptor")
        if kind == KIND_AES3 and 0x3D06 in items and len(items[0x3D06]) == 16 and bytes(items[0x3D06])[8:] != SOUND_CODING:
            rep.error("rdd32:6.3", "Sound Essence Coding %s is not the ST 382 Default Uncompressed Sound Coding of Table 6" % bytes(items[0x3D06]).hex())


def _check_cbg_size(rep, index_segments, klvs, data):
    """C.1.1, Tables C.2 and C.3: a CBE (Intra CBG) picture has a coded frame size of an operating point, the same in the whole
    file. The size counts the slice data and the padding, not the other NAL units of the element."""
    if not any(s["eubc"] for _, s in index_segments):
        return
    sizes = {coded_frame_size(data, vpos, min(vpos + length, len(data))) for _, key, vpos, length in klvs
             if key[:6] == b"\x06\x0e\x2b\x34\x01\x02" and key[12] == 0x15}
    if None in sizes:
        rep.error("rdd32:C.1", "CBE Picture Element without AVC slice data")
        sizes.discard(None)
    if len(sizes) > 1 or sizes - set(CBG_FRAME_SIZES):
        rep.error("rdd32:C.1", "CBE pictures with a coded frame size of %s bytes (slice data and padding), not one Intra CBG size of Tables C.2 and C.3" % (
            " to ".join(str(n) for n in sorted({min(sizes), max(sizes)}))))


def _check_index(rep, partitions, index_segments, klvs):
    """7.4.1 Index Table Segment byte 6 53h; 7.4.2 and 7.3.1.1 CBE and VBE index layouts."""
    for _, key, _, _ in klvs:
        if key[:5] == INDEX_KEY_PREFIX[:5] and key[6:14] == INDEX_KEY_PREFIX[6:14] and key[5] != 0x53:
            rep.error("rdd32:7.4.1", "Index Table Segment key byte 6 is %02xh, shall be 53h" % key[5])
            break
    cbe = [(n, s) for n, s in index_segments if s["eubc"]]
    vbe = [(n, s) for n, s in index_segments if not s["eubc"]]
    if cbe:
        header_cbe = [s for n, s in cbe if n == 0]
        if len(header_cbe) != 1:
            rep.error("rdd32:7.4.2", "%d CBE Index Table Segments in the Header Partition, shall be one" % len(header_cbe))
        if any(p["kind"] == 3 for p in partitions):
            rep.error("rdd32:7.3.1.1", "CBE Picture file with Body Partitions: the essence is placed in the Header Partition")
        for n, seg in cbe:
            if seg["start"] != 0 or seg["duration"] != 0:
                rep.error("rdd32:7.4.2", "%s: CBE Index Start Position %s and Index Duration %s, shall be 0" % (seg["tag"], seg["start"], seg["duration"]))
            if seg["slice_count"] != 0:
                rep.error("rdd32:7.4.2", "%s: CBE Slice Count %d, shall be 0" % (seg["tag"], seg["slice_count"]))
            if seg["entries"]:
                rep.error("rdd32:7.4.2", "%s: CBE Index Entry Array shall be empty" % seg["tag"])
        if partitions[0]["ibc"] != 512:
            rep.error("rdd32:7.4.2", "CBE: Header Partition Index Byte Count %d, shall be 512" % partitions[0]["ibc"])
    for n, seg in vbe:
        if seg["slice_count"] != 1:
            rep.error("rdd32:7.4.2", "%s: VBE Slice Count %d, shall be 1" % (seg["tag"], seg["slice_count"]))
        delta = seg["delta"]
        if delta is not None and len(delta) >= 8:
            count = struct.unpack(">I", delta[:4])[0]
            slices = [delta[8 + i * 6 + 1] for i in range(count) if 8 + i * 6 + 6 <= len(delta)]
            # Element order is System, Picture, Sound..., Data: slice 0 for the first two, 1 after
            if slices[:2] != [0] * min(2, len(slices)) or any(s != 1 for s in slices[2:]):
                rep.error("rdd32:7.4.2", "%s: Delta Entry slices %s, shall be 0 for System and Picture and 1 for Sound and Data" % (seg["tag"], slices))
    if not cbe and not vbe:
        rep.error("rdd32:7.3", "no Index Table Segment")
