# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE RDD 9:2013 (Sony MPEG Long GOP MXF interoperability) checks of mxf_smpte_check.py.

RDD 9 is a Registered Disclosure Document, not a Standard, and a file does not declare that it follows it,
so these checks run only on request (mxf_smpte_check.py --rdd9)."""

import struct
from bisect import bisect_right
from collections import Counter
from fractions import Fraction

from mxf_essence import track_descriptors
from mxf_klv import *  # noqa: F401,F403
from mxf_mca import _Items
from mxf_mpeg2 import ITEMS as MPEG_VIDEO_ITEMS  # ST 381-1 Table 7
from mxf_mpeg2 import B, I, expected_offsets, groups
from mxf_packages import delta_entries, index_entries
from mxf_sdticp import Faults, check_anc_elements, check_metadata_sets, check_system_packs
from mxf_structure import Model

MPEG_LABEL = bytes.fromhex("0d01030102046001")  # Table 4, bytes 9 to 16
AES3_LABEL = bytes.fromhex("0d01030102060300")  # Table 5, bytes 9 to 16
OTHER_GC_LABELS = (bytes.fromhex("0d010301027f0100"), bytes.fromhex("0d010301020e0000"))  # multiple wrappings, ANC frame
ITEM_RANK = {0x04: 0, 0x14: 0, 0x05: 1, 0x15: 1, 0x06: 2, 0x16: 2, 0x07: 3, 0x17: 3}  # B.1 System, Picture, Sound, Data

FILE_DESCRIPTOR_KINDS_RDD9 = (0x28, 0x51, 0x42, 0x47, 0x48, 0x5C)  # CDCI, MPEG Video, Sound, AES3, Wave, ANC
PICTURE_TAGS = (0x3215, 0x3204, 0x3205, 0x3206, 0x3207, 0x3208, 0x3209, 0x320A, 0x320B, 0x3216, 0x3217,
                0x3210, 0x3211, 0x3212, 0x3213, 0x3214, 0x3201)
CDCI_TAGS = (0x3303, 0x3304, 0x3305, 0x3306, 0x3307, 0x3308, 0x330B)
SOUND_TAGS = (0x3D02, 0x3D04)
AES3_TAGS = (0x3D10, 0x3D11)
INDEX_SEGMENTATION = {  # Table B.2: Edit Rate -> (Index Duration, Index Byte Count)
    (24000, 1001): (240, 0x1000), (25, 1): (240, 0x1000), (30000, 1001): (300, 0x1400),
    (50, 1): (480, 0x1E00), (60000, 1001): (600, 0x2400),
}
DATA_ELEMENT = b"\x17\x01\x02\x01"  # 5.5, key bytes 13 to 16
AUDIO_SEQUENCES = {Fraction(30000, 1001): (1602, 1601, 1602, 1601, 1602), Fraction(60000, 1001): (801, 801, 800, 801, 801)}  # B.8.3

# Annex C, Table C.1. (Stored Width, Frame Layout, Stored Height) -> Sampled and Display Height, Signal Standard, Video Line Map
RASTERS = {
    (1280, 0, 720): (720, 5, (26, 0)), (1440, 1, 544): (540, 4, (21, 584)), (1440, 0, 1088): (1080, 4, (42, 0)),
    (1440, 0, 544): (540, 4, (42, 0)), (1920, 1, 544): (540, 4, (21, 584)), (1920, 0, 1088): (1080, 4, (42, 0)),
    (1920, 0, 544): (540, 4, (42, 0)),
}
OVER_CRANK = ((1440, 0, 544), (1920, 0, 544))
# (Stored Width, Picture Essence Coding byte 14) -> ProfileAndLevel, BitRate values; half of them with over-crank
OPERATING_POINTS = {
    (1280, 0x03): (0x44, (25000000, 35000000)), (1280, 0x04): (0x82, (50000000,)),
    (1440, 0x03): (0x44, (17500000, 35000000)), (1440, 0x05): (0x46, (25000000,)), (1920, 0x04): (0x82, (50000000,)),
}
CODING_LABEL = bytes.fromhex("0401020201")  # Table 6, bytes 9 to 13
OVER_CRANK_LABEL = bytes.fromhex("0e06410201")  # Table C.1
BT709 = bytes.fromhex("0401010101020000")  # Transfer Characteristic, bytes 9 to 16
PICTURE_VALUES = {  # Table C.1: Local Tag -> (name, values)
    0x3206: ("Sampled X Offset", (0,)), 0x3207: ("Sampled Y Offset", (0,)), 0x320A: ("Display X Offset", (0,)),
    0x320B: ("Display Y Offset", (0,)), 0x3216: ("Stored F2 Offset", (0,)), 0x3217: ("Display F2 Offset", (0,)),
    0x3213: ("Image Start Offset", (0,)), 0x3214: ("Image End Offset", (0,)), 0x3301: ("Component Depth", (8,)),
    0x3302: ("Horizontal Subsampling", (2,)), 0x3307: ("Padding Bits", (0,)), 0x3304: ("Black Ref Level", (16,)),
    0x3305: ("White Ref Level", (235,)), 0x3306: ("Color Range", (225,)), 0x320E: ("Aspect Ratio", (16 << 32 | 9,)),
}
SOUND_VALUES = {  # Table C.2
    0x3D03: ("Audio Sampling Rate", (48000 << 32 | 1,)), 0x3D02: ("Locked/Unlocked", (1,)), 0x3D04: ("Audio Ref Level", (0,)),
    0x3D07: ("Channel Count", (1,)),
}
ANC_LABEL = bytes.fromhex("0d010301020e0000")  # Table C.3


def check_rdd9(rep, partitions, sets, ul_tags, state, stats, all_ecs, has_rip, index_segments, klvs, data, containers, streams):
    """klvs, data: the file. containers: BodySID -> [Package]. streams: (BodySID, element key) -> [Frame] (mxf_mpeg2.py)."""
    rep.info("rdd9:B", "RDD 9 constraints requested (--rdd9)")
    _check_structure(rep, partitions, all_ecs, has_rip)
    for body_sid, st in sorted(state.items()):
        _check_content_package(rep, body_sid, st["template"])
    descriptors = track_descriptors(sets)
    rate = next((rate for kind, _, rate in descriptors.values() if kind in (0x28, 0x51)), None)
    has_data = any(k[12] == 0x17 for st in state.values() for k in st["template"])
    check_system_packs(rep, "rdd9:5.2.2", sets, klvs, data, has_data, rate)
    check_metadata_sets(rep, {0x02: "rdd9:5.2.3", 0x03: "rdd9:5.2.4"}, klvs, data)
    grid = [(p["offset"] + p["base"], p["body_sid"]) for p in partitions if p["body_sid"]]
    for body_sid, packages in sorted(containers.items()):
        _check_alignment(rep, body_sid, packages, [at for at, sid in grid if sid == body_sid])
        _check_data_items(rep, packages, data, _is_fast_progressive(descriptors))
        _check_audio_sequence(rep, body_sid, packages, descriptors, rate)
    for (body_sid, key), frames in sorted(streams.items()):
        found = descriptors[(body_sid, int.from_bytes(key[12:16], "big"))]
        where = "BodySID %d element %s" % (body_sid, key.hex())
        _check_gops(rep, where, found[1], frames)
        _check_single_sequence(rep, where, _Items(found[1], ul_tags), frames)
    _check_index_layout(rep, containers, streams, index_segments)
    _check_descriptors(rep, sets, ul_tags)
    _check_picture_values(rep, sets, ul_tags)
    _check_sound_values(rep, sets)
    _check_timecode_tracks(rep, sets)
    _check_index_segmentation(rep, partitions, index_segments)


def _check_structure(rep, partitions, all_ecs, has_rip):
    """B.1 KAG 512, OP1a, Generic Container, frame wrapping (labels of Tables 4 and 5); B.7 RIP."""
    for p in partitions:
        if p["kag"] != 512:
            rep.error("rdd9:B.1", "%s partition at %d: KAG %d, shall be 512" % (KIND_NAMES[p["kind"]], p["offset"], p["kag"]))
        if p["body_sid"] and p["offset"] % 512:
            rep.warn("rdd9:8.1", "%s partition at %d: should start at a multiple of 512 bytes" % (KIND_NAMES[p["kind"]], p["offset"]))
    if partitions[0]["op"][12:14] != b"\x01\x01":
        rep.error("rdd9:B.1", "Operational Pattern is not OP1a")
    for ec in sorted(e for e in all_ecs if len(e) == 16):
        if ec[8:] in (MPEG_LABEL, AES3_LABEL) or ec[8:] in OTHER_GC_LABELS:
            continue
        rep.error("rdd9:B.1", "Essence Container label %s is not a frame-wrapped Generic Container label of Tables 4 and 5" % ec.hex())
    if not has_rip:
        rep.error("rdd9:B.7", "the Random Index Pack shall be present")


def _check_content_package(rep, body_sid, template):
    """B.1: item order System, Picture, Sound, Data; one CP System Item; 1 or 2 MPEG frame-wrapped Picture
    Elements; 1 or more AES3 frame-wrapped Sound Elements; 0 or 1 Data (ANC) Element."""
    where = "BodySID %d Content Package" % body_sid
    ranks = [ITEM_RANK.get(k[12]) for k in template]
    known = [r for r in ranks if r is not None]
    if known != sorted(known):
        rep.error("rdd9:B.1", "%s: items are not in the order System, Picture, Sound, Data" % where)
    if not any(k[12] == 0x04 for k in template):
        rep.error("rdd9:B.1", "%s: no CP System Item (04h)" % where)
    if any(k[12] == 0x14 for k in template):
        rep.error("rdd9:B.1", "%s: GC System Item (14h) present, RDD 9 uses the CP System Item" % where)
    pictures = [k for k in template if k[12] == 0x15]
    if not 1 <= len(pictures) <= 2 or any(k[14] != 0x05 for k in pictures):
        rep.error("rdd9:B.1", "%s: %d Picture Elements, shall be 1 or 2 MPEG frame-wrapped (05h)" % (where, len(pictures)))
    sounds = [k for k in template if k[12] == 0x16]
    if not sounds or any(k[14] != 0x03 for k in sounds):
        rep.error("rdd9:B.1", "%s: %d Sound Elements, shall be 1 or more AES3 frame-wrapped (03h)" % (where, len(sounds)))
    else:
        if len(sounds) not in (2, 4, 8):
            rep.warn("rdd9:5.4.1", "%s: %d Sound Elements, Table 3 gives 2, 4 or 8" % (where, len(sounds)))
        if [k[15] for k in sounds] != list(range(len(sounds))):
            rep.error("rdd9:5.4.1", "%s: AES3 Sound Element numbers %s, shall go from 0 upwards" % (where, [k[15] for k in sounds]))
    data = [k for k in template if k[12] == 0x17]
    if len(data) > 1:
        rep.error("rdd9:B.1", "%s: %d Data Elements, shall be 0 or 1" % (where, len(data)))
    elif data and data[0][12:16] != DATA_ELEMENT:
        rep.error("rdd9:5.5", "%s: Data Element key ends %s, shall end 17.01.02.01" % (where, bytes(data[0][12:16]).hex()))


def _is_fast_progressive(descriptors):
    """50 or 59.94 frames per second, progressive: the systems with the smaller Data Item of B.8.4."""
    return any(kind in (0x28, 0x51) and rate and rate > 49 and items.get(0x320C) == b"\x00" for kind, items, rate in descriptors.values())


def _check_alignment(rep, body_sid, packages, partitions):
    """8.1: the first Element of each Item on the 512 byte grid of its Partition, with the least Fill (should) and 4 byte
    lengths. partitions: file offsets of the Partition Packs of the Essence Container."""
    faults = Faults("BodySID %d Content Package" % body_sid)
    for n, package in enumerate(packages):
        for i, element in enumerate(package.elements):
            first = i == 0 or element.key[12] != package.elements[i - 1].key[12]
            if first and (element.pos - partitions[max(bisect_right(partitions, element.pos) - 1, 0)]) % 512:
                faults.add("error", "rdd9:8.1", n, "the first Element of Item %02xh is not on the KLV Alignment Grid" % element.key[12])
            if any(vpos - pos != 20 for pos, vpos, _ in element.fill):
                faults.add("error", "rdd9:8.1", n, "KLV Fill Item with a length field that is not 4 bytes")
            if element.key[12] != 0x17 and element.fill and element.end - (element.fill[0][0] - element.pos + element.at) >= 512 + 20:
                faults.add("warn", "rdd9:8.1", n, "more KLV Fill after element %s than the alignment needs" % element.key[12:16].hex())
    faults.finish(rep)


def _check_data_items(rep, packages, data, fast_progressive):
    """B.8.4: the Data Item, with the Fill that follows it, at most 5632 bytes (2560 for 50 and 59.94 progressive), and the
    ANC Packets of ST 436-1 (5.5)."""
    limit = 2560 if fast_progressive else 5632
    faults = Faults("Content Package")
    values = []
    for n, package in enumerate(packages):
        for element in package.elements:
            if element.key[12:16] != DATA_ELEMENT:
                continue
            if element.end - element.at > limit:
                faults.add("error", "rdd9:B.8.4", n, "Data Item of more than %d bytes with its Fill" % limit)
            values.append(bytes(data[element.vpos : element.vpos + element.length]))
    faults.finish(rep)
    check_anc_elements(rep, "rdd9:B.8.4", values, wrappings=(1, 4), codings=(4,))


def _check_audio_sequence(rep, body_sid, packages, descriptors, rate, prefix="rdd9"):
    """B.8.3 (should): the number of samples of five Content Packages. The sequence may start at any of its five places, as
    after a cut; the last Content Package is left out."""
    sequence = AUDIO_SEQUENCES.get(rate)
    if sequence is None:
        return
    for key in sorted({e.key for e in packages[0].elements if e.key[12] == 0x16}):
        found = descriptors.get((body_sid, int.from_bytes(key[12:16], "big")))
        block = int.from_bytes(found[1].get(0x3D0A, b""), "big") if found else 0
        if not block:
            continue
        samples = [e.length // block for package in packages[:-1] for e in package.elements if e.key == key]
        if not any(all(count == sequence[(n + phase) % 5] for n, count in enumerate(samples)) for phase in range(5)):
            rep.warn(prefix + ":B.8.3", "BodySID %d element %s: the samples of its Content Packages do not follow the sequence %s" % (
                body_sid, key.hex(), "-".join(str(n) for n in sequence)))


def _check_gops(rep, where, items, frames):
    """Table 1, 5.3.3: GOP length and distance between P or I pictures; B.8.2: headers of each GOP, no sequence end code."""
    faults = Faults(where + ": frame")
    limit = 12 if items.get(0x3204) == (720).to_bytes(4, "big") else 15
    for a, b in groups(frames):
        if b - a > limit:
            faults.add("error", "rdd9:5.3.3", a, "GOP of more than %d frames" % limit)
    run = 0
    for n, frame in enumerate(frames):
        run = run + 1 if frame.type == B else 0
        if run == 3:
            faults.add("error", "rdd9:5.3.3", n, "more than two B pictures between P or I pictures")
        if frame.type == I and (frame.sequence is None or frame.closed is None):
            faults.add("error", "rdd9:B.8.2", n, "I picture without a Sequence Header and a GOP Header")
        if frame.ended:
            faults.add("error", "rdd9:B.8.2", n, "Sequence End Code after the picture, shall not be present")
    faults.finish(rep)


def _check_single_sequence(rep, where, view, frames):
    """Annex C, Table C.1: SingleSequence is TRUE, "All sequence headers in the Essence stream are identical". ST 381-1 lets a
    writer give FALSE, so this is a warning; TRUE with headers that differ is an error of ST 381-1 8.1."""
    headers = {frame.sequence.raw for frame in frames if frame.sequence}
    if view.get(MPEG_VIDEO_ITEMS["SingleSequence"]) == b"\x00" and len(headers) == 1:
        rep.warn("rdd9:C", "%s: SingleSequence is FALSE, all the sequence headers are identical" % where)


def _check_index_layout(rep, containers, streams, index_segments):
    """8.3.3 (Slices and Delta Entries) and 8.3.4 (strict prediction bits of a B picture that starts a closed GOP)."""
    offsets = {}
    for _, seg in index_segments:
        packages = containers.get(seg["body_sid"])
        if not packages or seg["eubc"]:
            continue
        if seg["slice_count"] != 1:
            rep.error("rdd9:8.3.3", "%s: Slice Count %d, shall be 1" % (seg["tag"], seg["slice_count"]))
        deltas = delta_entries(seg)
        # The System Item is one entry, whatever the number of its sets
        items = [0x04] + [e.key[12] for e in packages[0].elements if e.key[12] in (0x15, 0x16, 0x17)]
        if len(deltas) != len(items):
            rep.error("rdd9:8.3.3", "%s: %d Delta Entries, the Content Package has %d Elements to index" % (seg["tag"], len(deltas), len(items)))
        elif [(d[0], d[1]) for d in deltas] != [(-1 if i == 0x15 else 0, 0 if i in (0x04, 0x15) else 1) for i in items]:
            rep.error("rdd9:8.3.3", "%s: Pos Table Index and Slice of the Delta Entries are %s, shall be -1 and 0 for Picture, 0 and 0 for System, 0 and 1 for the others" % (
                seg["tag"], [(d[0], d[1]) for d in deltas]))
        keys = sorted(k for k in streams if k[0] == seg["body_sid"])
        if not keys:
            continue
        if keys[0] not in offsets:
            offsets[keys[0]] = expected_offsets(streams[keys[0]])
        wanted = offsets[keys[0]]
        naive = [n for n, _, _, flags, _, _ in index_entries(seg) if n < len(wanted) and wanted[n][2] and wanted[n][3] and flags & 0x20]
        if naive:
            rep.error("rdd9:8.3.4", "%s: %d Index Entries (first Edit Unit %d) of B pictures that start a closed GOP have forward prediction, shall be backward only (01)" % (
                seg["tag"], len(naive), naive[0]))


def _check_descriptors(rep, sets, ul_tags):
    """B.3, Table B.1: properties every RDD 9 Essence Descriptor carries; 7: no Sound Essence Coding; B.4."""
    kinds = {kind for kind, _ in sets}
    for kind, items in sets:
        if kind == 0x30 and 0x0102 in items:
            rep.warn("rdd9:B.4", "Identification Set carries a Generation UID (0102h)")
        if kind == 0x18 and 0x1902 not in items:
            rep.error("rdd9:B.3", "Content Storage lacks Essence Container Data (1902h)")
        if kind == 0x23 and 0x3F06 not in items:
            rep.error("rdd9:B.3", "Essence Container Data lacks Index SID (3F06h)")
        if kind not in FILE_DESCRIPTOR_KINDS_RDD9:
            continue
        need = [0x3006]
        if kind in (0x28, 0x51):
            need += list(PICTURE_TAGS) + list(CDCI_TAGS)
        if kind in (0x42, 0x47, 0x48):
            need += list(SOUND_TAGS)
        if kind == 0x47:
            need += list(AES3_TAGS)
        missing = [t for t in need if t not in items]
        if missing:
            rep.error("rdd9:B.3", "Essence Descriptor set kind %02xh lacks %s" % (kind, ", ".join("%04Xh" % t for t in missing)))
        if kind in (0x42, 0x47, 0x48) and 0x3D06 in items:
            rep.warn("rdd9:7", "Sound Essence Descriptor has a Sound Essence Coding, RDD 9 files do not include it")
        if kind == 0x51:
            view = _Items(items, ul_tags)
            absent = [name for name, ul in MPEG_VIDEO_ITEMS.items() if view.get(ul) is None]
            if absent:
                rep.error("rdd9:B.3", "MPEG Video Descriptor lacks %s" % ", ".join(absent))
    if 0x51 not in kinds:
        rep.error("rdd9:B.3", "no MPEG Video Descriptor (01.51h)")


def _values(items, tags):
    """Texts for the Items whose value is not one of the values of Annex C."""
    out = []
    for tag, (name, legal) in tags.items():
        if tag in items and int.from_bytes(items[tag], "big") not in legal:
            out.append("%s is %s, the annex gives %s" % (name, bytes(items[tag]).hex(), " or ".join(str(v) if v < 1 << 32 else "%d/%d" % (v >> 32, v & 0xFFFFFFFF) for v in legal)))
    return out


def _check_picture_values(rep, sets, ul_tags):
    """7, Table 6 and Annex C, Table C.1: the property values of the MPEG Video Descriptor."""
    for kind, items in sets:
        if kind != 0x51:
            continue
        faults = _values(items, PICTURE_VALUES)
        stored_height, width = (int.from_bytes(items.get(tag, b""), "big") for tag in (0x3202, 0x3203))
        layout = int.from_bytes(items.get(0x320C, b""), "big")
        size = (width, layout, stored_height)
        view = _Items(items, ul_tags)
        mpeg = {name: int.from_bytes(view.get(ul) or b"", "big") for name, ul in MPEG_VIDEO_ITEMS.items()}
        if size not in RASTERS:
            faults.append("Stored Width %d, Frame Layout %d and Stored Height %d are not a raster of Annex C" % size)
        else:
            height, signal, lines = RASTERS[size]
            line_map = struct.pack(">IIii", 2, 4, *lines)
            faults += _values(items, {0x3205: ("Sampled Width", (width,)), 0x3204: ("Sampled Height", (height,)), 0x3209: ("Display Width", (width,)),
                                      0x3208: ("Display Height", (height,)), 0x3215: ("Signal Standard", (signal,))})
            if 0x320D in items and items[0x320D] != line_map:
                faults.append("Video Line Map is %s, Annex C gives %s" % (bytes(items[0x320D]).hex(), line_map.hex()))
            if layout == 1:
                faults += _values(items, {0x3212: ("Field Dominance", (1,))})
        if items.get(0x3210, BT709.rjust(16))[8:] != BT709:
            faults.append("Transfer Characteristic is %s, Annex C gives ITU-R BT.709" % bytes(items[0x3210]).hex())
        coding = bytes(items.get(0x3201, b"")).ljust(16, b"\0")
        crank = size in OVER_CRANK
        if coding[13] not in (0x03, 0x04, 0x05) or coding[14] != 0x03 or coding[8:13] != (OVER_CRANK_LABEL if crank else CODING_LABEL) or coding[15] != int(crank):
            rep.error("rdd9:7", "Picture Essence Coding %s is not a label of Table 6 or Annex C for this raster" % coding.hex())
        elif (width, coding[13]) not in OPERATING_POINTS:
            faults.append("Stored Width %d with Picture Essence Coding %s is not an operating point of Annex C" % (width, coding.hex()))
        else:
            profile_level, rates = OPERATING_POINTS[(width, coding[13])]
            rates = tuple(r // 2 for r in rates) if crank else rates
            if mpeg["ProfileAndLevel"] != profile_level:
                faults.append("ProfileAndLevel is %02xh, Annex C gives %02xh" % (mpeg["ProfileAndLevel"], profile_level))
            if mpeg["BitRate"] not in rates:
                faults.append("BitRate is %d, Annex C gives %s" % (mpeg["BitRate"], " or ".join(str(r) for r in rates)))
            chroma = (1, (0,)) if coding[13] == 0x04 else (2, (0x06, 0xFF))
            faults += _values(items, {0x3308: ("Vertical Subsampling", (chroma[0],)), 0x3303: ("Color Siting", chroma[1])})
        if mpeg["LowDelay"]:
            faults.append("LowDelay is TRUE, Annex C gives FALSE")
        if mpeg["CodedContentType"] != (2 if layout == 1 else 1):
            faults.append("CodedContentType is %d, Annex C gives %d for Frame Layout %d" % (mpeg["CodedContentType"], 2 if layout == 1 else 1, layout))
        for text in faults:
            rep.error("rdd9:C", "MPEG Video Descriptor: %s" % text)


def _check_sound_values(rep, sets, clause="rdd9:C", bits=None):
    """Annex C, Tables C.2 and C.3: the property values of the AES3 Audio and ANC Data Descriptors; one line for all the tracks
    with the same value. HD422 has 24 bits and HD420 16. RDD 32 Tables D.8 and D.9 have the same values (bits: 24)."""
    hd422 = {items[0x3201][13] == 0x04 for kind, items in sets if kind == 0x51 and len(items.get(0x3201, b"")) == 16}
    faults, status_faults = Counter(), Counter()
    for kind, items in sets:
        if kind == 0x47:
            texts = _values(items, SOUND_VALUES)
            depth = bits or (24 if True in hd422 else 16)
            if bits or len(hd422) == 1:
                texts += _values(items, {0x3D01: ("Quantization bits", (depth,)), 0x3D0A: ("Block Align", (depth // 8,)),
                                         0x3D09: ("Average Bytes Per Second", (48000 * depth // 8,))})
            mode, status = (bytes(items.get(tag, b"")) for tag in (0x3D10, 0x3D11))
            if mode and mode != struct.pack(">IIB", 1, 1, 1):
                status_faults["Channel Status Mode is %s, the annex gives MINIMUM" % mode.hex()] += 1
            if status and (status[:8] != struct.pack(">II", 1, 24) or status[8:9] not in (b"\x85", b"\x87")):
                status_faults["Fixed Channel Status Data is %s, the annex gives 85h or 87h in its first byte" % status[8:].hex()] += 1
            faults.update("AES3 Audio Essence Descriptor: %s" % text for text in texts)
        if kind == 0x5C and items.get(0x3004, b"")[8:] != ANC_LABEL:
            faults["ANC Data Descriptor: Essence Container %s is not the ANC frame wrapped label" % bytes(items.get(0x3004, b"")).hex()] += 1
    for text, count in faults.items():
        rep.error(clause, "%s%s" % (text, " (%d tracks)" % count if count > 1 else ""))
    for text, count in status_faults.items():  # the channel status describes the signal: other valid values are only noted
        rep.warn(clause, "AES3 Audio Essence Descriptor: %s%s" % (text, " (%d tracks)" % count if count > 1 else ""))


def _check_timecode_tracks(rep, sets, prefix="rdd9"):
    """B.5: one continuous Timecode Track in the Material Package and in the File Package (RDD 9 and RDD 32 B.5)."""
    model = Model(sets)
    for kind, items in sets:
        if kind not in (KIND_MATERIAL_PACKAGE, KIND_SOURCE_PACKAGE):
            continue
        if kind == KIND_SOURCE_PACKAGE and 0x4701 not in items:
            continue
        name = "Material Package" if kind == KIND_MATERIAL_PACKAGE else "File Package"
        timecode = [v for v in model.tracks_of(items) if v.role == "timecode"]
        if len(timecode) != 1:
            rep.error(prefix + ":B.5", "%s has %d Timecode Tracks, shall have one" % (name, len(timecode)))
        elif sum(1 for k, _ in timecode[0].comps if k == KIND_TIMECODE) != 1:
            rep.error(prefix + ":B.5", "%s Timecode Track is not one continuous Timecode Component" % name)


def _check_index_segmentation(rep, partitions, index_segments, prefix="rdd9", table=INDEX_SEGMENTATION):
    """B.6 (should): Index Duration and Index Byte Count of every index partition but the last, Table B.2
    (RDD 9 and RDD 32 B.6). A table entry gives the Index Duration and one or more allowed Index Byte Counts."""
    index_parts = [(n, seg) for n, seg in index_segments if seg["eubc"] == 0]
    for n, seg in index_parts[:-1]:
        rate = seg["edit_rate"]
        if rate is None or len(rate) != 8:
            continue
        num, den = int.from_bytes(rate[:4], "big"), int.from_bytes(rate[4:], "big")
        expected = table.get((num, den))
        if expected is None:
            continue
        duration, byte_counts = expected[0], expected[1:]
        if seg["duration"] != duration or partitions[n]["ibc"] not in byte_counts:
            rep.warn(prefix + ":B.6", "%s: Index Duration %s and Index Byte Count %d, Table B.2 gives %d and %s" % (
                seg["tag"], seg["duration"], partitions[n]["ibc"], duration, " or ".join(str(b) for b in byte_counts)))
