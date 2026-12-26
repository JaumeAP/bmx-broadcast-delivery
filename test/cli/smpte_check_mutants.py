#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative tests for tools/smpte_check/mxf_smpte_check.py.

Usage: smpte_check_mutants.py CHECKER VALID.mxf WORKDIR [VBE.mxf [ATOM.mxf [MCA.mxf [AVC.mxf [RDD9.mxf [VC3.mxf [ADM.mxf [XAVC.mxf [IMFADM.mxf [PCM24.mxf]]]]]]]]]

Writes byte-patched copies of VALID.mxf (a conforming OP1a file) into WORKDIR and
checks that the checker reports an ERROR for the expected clause. Mutants that need variable-size
Index Table Segments (VBE_MUTANTS) use VBE.mxf, a conforming file with variable-size frames (e.g. MPEG-2).
ATOM_MUTANTS use ATOM.mxf, a conforming OP-Atom file. MCA_MUTANTS use MCA.mxf, a conforming file with ST 377-4 labels
(a Soundfield Group with MCA Partition Kind and Number, Tag Symbol sgST). AVC_MUTANTS use AVC.mxf, AVC video
with an AVC Sub Descriptor and an Index Entry Array. PROFILE_MUTANTS use RDD9.mxf with the hd profile (profile_kag: uhd) of meta/dolby_e_delivery/profiles.tsv; profile_pcm_bits uses PCM24.mxf, an OP1a file whose PCM tracks are all 24-bit, with op1a-hd. RDD9_MUTANTS use RDD9.mxf, an RDD 9 file,
and run the checker with the RDD 9 constraints. VC3_MUTANTS use VC3.mxf, HD VC-3 in a CDCI descriptor.
ADM_MUTANTS use ADM.mxf, Wave+ADM with ST 2131 sets, a Generic Stream and ADM Soundfield Groups.
RDD32_MUTANTS use XAVC.mxf, XAVC Intra CBG with a System Item and AES3 audio, checked with the RDD 32 constraints.
IMFADM_MUTANTS use IMFADM.mxf, an ST 2067-204 ADM Audio Track File, checked with the ST 2067-204 constraints. Each mutant
changes exactly one thing and names the clause and message it must raise.
primer_item_length changes only the item length, so it exercises the Primer size check (9.2).
"""

import importlib.util
import os
import struct
import sys


CHECKER = None


def load_checker(path):
    spec = importlib.util.spec_from_file_location("mxf_smpte_check", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_klv(data, key_prefix):
    """Offset and length of the value of the first KLV whose key starts with key_prefix."""
    pos = data.find(key_prefix)
    if pos < 0:
        raise SystemExit("no KLV starting with %s in the valid file" % key_prefix.hex())
    length, vpos = CHECKER.read_ber(data, pos + 16)
    return vpos, length


def find_local_tag(data, start, length, tag):
    """Offset of a 2-byte Local Tag inside a 2-byte-length Local Set value."""
    pos = start
    end = start + length
    while pos + 4 <= end:
        t, ln = struct.unpack(">HH", data[pos : pos + 4])
        if t == tag:
            return pos
        pos += 4 + ln
    raise SystemExit("Local Tag %04Xh not found" % tag)


def mutate_primer_duplicate(data):
    vpos, _ = find_klv(data, CHECKER.PRIMER_KEY)
    first = vpos + 8
    second = first + 18
    data[second : second + 2] = data[first : first + 2]
    return "9.2", "listed twice"


def mutate_primer_missing(data):
    vpos, _ = find_klv(data, CHECKER.PRIMER_KEY)
    first = vpos + 8
    data[first : first + 2] = b"\xff\xfe"
    return "9.2.1", "not in the Primer"


def mutate_primer_item_length(data):
    vpos, _ = find_klv(data, CHECKER.PRIMER_KEY)
    data[vpos + 4 : vpos + 8] = struct.pack(">I", 17)
    return "9.2", "Primer Pack is"


def mutate_primer_static_ul(data):
    """Instance UID (static 3C0A) mapped to a wrong UL in the Primer (Annex H)."""
    vpos, length = find_klv(data, CHECKER.PRIMER_KEY)
    count = struct.unpack(">I", data[vpos : vpos + 4])[0]
    for i in range(count):
        pos = vpos + 8 + i * 18
        if data[pos : pos + 2] == b"\x3c\x0a":
            data[pos + 17] ^= 0x01
            return "9.2.2", "Annex H says"
    raise SystemExit("static Local Tag 3C0Ah not in the Primer")


def mutate_content_storage_ref(data):
    """First Package reference of the Content Storage points to no Set (6.8)."""
    key = bytes.fromhex("060e2b34025301010d01010101011800")
    vpos, length = find_klv(data, key)
    pos = find_local_tag(data, vpos, length, 0x1901)
    refs = pos + 4 + 8
    data[refs + 15] ^= 0x01
    return "6.8", "no such Set"


IDENTIFICATION_KEY = bytes.fromhex("060e2b34025301010d01010101013000")
ESSENCE_CONTAINER_DATA_KEY = bytes.fromhex("060e2b34025301010d01010101012300")


def mutate_identification_product_name(data):
    vpos, length = find_klv(data, IDENTIFICATION_KEY)
    pos = find_local_tag(data, vpos, length, 0x3C02)
    data[pos : pos + 2] = b"\xff\xf0"
    return "A.3", "lacks required Product Name"


def mutate_essence_container_data_package(data):
    vpos, length = find_klv(data, ESSENCE_CONTAINER_DATA_KEY)
    pos = find_local_tag(data, vpos, length, 0x2701)
    data[pos : pos + 2] = b"\xff\xef"
    return "A.5", "lacks required Linked Package UID"


def mutate_instance_uid_duplicate(data):
    """Second Header Metadata Set gets the Instance UID of the first (9.3.3)."""
    pattern = b"\x3c\x0a\x00\x10"
    first = data.find(pattern)
    second = data.find(pattern, first + 1)
    if first < 0 or second < 0:
        raise SystemExit("fewer than two Instance UIDs in the valid file")
    data[second + 4 : second + 20] = data[first + 4 : first + 20]
    return "9.3.3", "used by more than one"


def mutate_operational_pattern_label(data):
    """Header Partition Pack Operational Pattern label outside the generic range (8.2)."""
    vpos, _ = find_klv(data, bytes.fromhex("060e2b34020501010d01020101") + b"\x02")
    data[vpos + 64] ^= 0x01
    return "8.2", "not in the generic OP label range"


def mutate_descriptor_essence_container(data):
    """First descriptor loses its Essence Container Item (F.2). The header precedes any essence."""
    pos = data.find(b"\x30\x04\x00\x10")
    if pos < 0:
        raise SystemExit("no Essence Container Item in the valid file")
    data[pos : pos + 2] = b"\xff\xee"
    return "F.2", "lacks required Essence Container"


def mutate_descriptor_sample_rate(data):
    """First descriptor loses its Sample Rate Item (F.2)."""
    pos = data.find(b"\x30\x01\x00\x08")
    if pos < 0:
        raise SystemExit("no Sample Rate Item in the valid file")
    data[pos : pos + 2] = b"\xff\xed"
    return "F.2", "lacks required Sample Rate"


def structure_key(kind):
    """Key of a Structural Metadata Set: 06.0E.2B.34.02.53.01.01.0D.01.01.01.01, byte 14 = 01h, byte 15 = kind."""
    return bytes.fromhex("060e2b34025301010d01010101") + bytes([0x01, kind, 0x00])


def mutate_track_sequence_ref(data):
    """First Timeline Track points to no Sequence Set (6.8)."""
    vpos, length = find_klv(data, structure_key(0x3B))
    pos = find_local_tag(data, vpos, length, 0x4803)
    data[pos + 4 + 15] ^= 0x01
    return "6.8", "Track Sequence reference"


def mutate_sequence_data_definition(data):
    """First Sequence loses its Data Definition (B.9)."""
    vpos, length = find_klv(data, structure_key(0x0F))
    pos = find_local_tag(data, vpos, length, 0x0201)
    data[pos : pos + 2] = b"\xff\xe0"
    return "B.9", "lacks required Data Definition"


def mutate_source_clip_track(data):
    """First Source Clip names a Track ID the referenced Package does not have (B.10)."""
    vpos, length = find_klv(data, structure_key(0x11))
    pos = find_local_tag(data, vpos, length, 0x1102)
    data[pos + 4] = 0x7F
    return "B.10", "not a Track of Package"


def mutate_frame_layout(data):
    """First picture descriptor gets Frame Layout 9 (G.2.1)."""
    pos = data.find(b"\x32\x0c\x00\x01")
    if pos < 0:
        raise SystemExit("no Frame Layout Item in the valid file")
    data[pos + 4] = 9
    return "G.2.1", "Frame Layout 9"


def mutate_aspect_ratio_denominator(data):
    """First picture descriptor gets an Aspect Ratio with zero denominator (G.2.4)."""
    pos = data.find(b"\x32\x0e\x00\x08")
    if pos < 0:
        raise SystemExit("no Aspect Ratio Item in the valid file")
    data[pos + 8 : pos + 12] = bytes(4)
    return "G.2.4", "zero denominator"


def mutate_index_duration(data):
    """Index Duration one longer than the Index Entry Array (11.1.4); needs a segment with Edit Unit Byte Count 0."""
    pos = 0
    while True:
        pos = data.find(CHECKER.INDEX_KEY_PREFIX, pos)
        if pos < 0:
            raise SystemExit("no variable-size Index Table Segment in the valid file")
        length, vpos = CHECKER.read_ber(data, pos + 16)
        eubc = find_local_tag(data, vpos, length, 0x3F05)
        if struct.unpack(">I", data[eubc + 4 : eubc + 8])[0] == 0:
            dpos = find_local_tag(data, vpos, length, 0x3F0D)
            data[dpos + 11] += 1
            return "11.1.4", "Index Entries for an Index Duration"
        pos += 16


def mutate_index_sid(data):
    vpos, length = find_klv(data, CHECKER.INDEX_KEY_PREFIX)
    pos = find_local_tag(data, vpos, length, 0x3F06)
    data[pos + 7] ^= 0x01
    return "11.2.1", "differs from the Partition Pack"


def mutate_index_missing_body_sid(data):
    vpos, length = find_klv(data, CHECKER.INDEX_KEY_PREFIX)
    pos = find_local_tag(data, vpos, length, 0x3F07)
    data[pos : pos + 2] = b"\xff\xf7"
    return "11.2.3", "lacks required Local Tag"


HEADER_PARTITION_KEY = bytes.fromhex("060e2b34020501010d01020101") + b"\x02"


def patch_op_byte(data, index, value):
    """Operational Pattern label byte (0-based index in the label) of the Header Partition Pack."""
    vpos, _ = find_klv(data, HEADER_PARTITION_KEY)
    data[vpos + 64 + index] = value


def mutate_op_alternate_packages(data):
    patch_op_byte(data, 13, 0x03)
    return "8.3.2", "Alternate Packages signalled with one Material Package"


def mutate_op_external_bit(data):
    vpos, _ = find_klv(data, HEADER_PARTITION_KEY)
    data[vpos + 64 + 14] ^= 0x02
    return "8.3.3", "qualifier bit 1"


def mutate_op_multi_track_bit(data):
    vpos, _ = find_klv(data, HEADER_PARTITION_KEY)
    data[vpos + 64 + 14] ^= 0x08
    return "8.3.3", "qualifier bit 3"


def mutate_op_stream_bit(data):
    vpos, _ = find_klv(data, HEADER_PARTITION_KEY)
    data[vpos + 64 + 14] ^= 0x04
    return "378:6.4.2", "qualifier bit 2"


def mutate_op_marker_bit(data):
    vpos, _ = find_klv(data, HEADER_PARTITION_KEY)
    data[vpos + 64 + 14] &= 0xFE
    return "8.3.3", "marker"


def mutate_op1a_reserved_byte(data):
    patch_op_byte(data, 15, 0x01)
    return "378:6.3", "byte 16"


def mutate_ecd_linked_material(data):
    """Essence Container Data linked to the Material Package (9.5.3 item 9)."""
    vpos, length = find_klv(data, structure_key(0x36))
    package_uid = bytes(data[find_local_tag(data, vpos, length, 0x4401) + 4 :][:32])
    vpos, length = find_klv(data, ESSENCE_CONTAINER_DATA_KEY)
    pos = find_local_tag(data, vpos, length, 0x2701)
    data[pos + 4 : pos + 36] = package_uid
    return "9.5.3", "linked to a Material Package"


def mutate_material_track_origin(data):
    """First Timeline Track (Material Package, written first) gets Origin 1 (9.5.3 item 7)."""
    vpos, length = find_klv(data, structure_key(0x3B))
    pos = find_local_tag(data, vpos, length, 0x4B02)
    data[pos + 4 + 7] = 1
    return "9.5.3", "shall be 0"


def mutate_sequence_duration(data):
    """First Sequence one Edit Unit longer than the others (ST 378 6.2 item 3)."""
    vpos, length = find_klv(data, structure_key(0x0F))
    pos = find_local_tag(data, vpos, length, 0x0202)
    data[pos + 4 + 7] += 1
    return "378:6.2", "different durations"


def mutate_interleave_key(data):
    """Fifth essence KLV of the Generic Container gets another element number (10.6)."""
    seen = 0
    for pos, key, vpos, length in CHECKER.iter_klv(data, 0, len(data)):
        if key[8:12] == CHECKER.ESSENCE_ITEM_DESIGNATOR and not CHECKER.is_fill(key):
            seen += 1
            if seen == 5:
                data[pos + 15] ^= 0x40
                return "10.6", "Essence Element grouping"
    raise SystemExit("fewer than five essence KLVs in the valid file")


def mutate_generation_uid(data):
    """A 16-byte Item (the first Sequence Data Definition, 0201h) becomes a Generation UID (0102h) that matches no Identification (7.5.2). bmx writes no Generation UID."""
    vpos, length = find_klv(data, structure_key(0x0F))
    pos = find_local_tag(data, vpos, length, 0x0201)
    data[pos : pos + 2] = b"\x01\x02"
    return "7.5.2", "references no Identification"

def mutate_essence_container_label_forbidden(data):
    """First Essence Container label of the Header Partition Pack gets byte 13 = 01h, forbidden for the Generic Container (ST 379-1 section 8)."""
    vpos, _ = find_klv(data, HEADER_PARTITION_KEY)
    data[vpos + 88 + 12] = 0x01
    return "379-1:8", "byte 13"


def mutate_essence_container_label_prefix(data):
    """Byte 6 of the first Essence Container label of the Header Partition Pack is not 01h (ST 379-1 Table 3)."""
    vpos, _ = find_klv(data, HEADER_PARTITION_KEY)
    data[vpos + 88 + 5] = 0x02
    return "379-1:8", "does not start with the Table 3"


def mutate_track_number(data):
    """A non-zero Track Number (a File Package Essence Track) no longer matches an essence element key (ST 379-1 7.3)."""
    for pos, key, vpos, length in CHECKER.iter_klv(data, 0, len(data)):
        if key == structure_key(0x3B):
            tag = find_local_tag(data, vpos, length, 0x4804)
            if struct.unpack(">I", data[tag + 4 : tag + 8])[0] != 0:
                data[tag + 7] ^= 0x01
                return "379-1:7.3", "matches no essence element key"
    raise SystemExit("no Track with a Track Number in the valid file")


def mutate_preface_essence_containers(data):
    """Preface EssenceContainers differs from the Partition Pack (ST 378 7.1)."""
    vpos, length = find_klv(data, bytes.fromhex("060e2b34025301010d01010101012f00"))
    pos = find_local_tag(data, vpos, length, 0x3B0A)
    data[pos + 4 + 8 + 15] ^= 0x01
    return "378:7.1", "EssenceContainers differs"


def mutate_container_constraints_not_referenced(data):
    """The first Timecode Component set becomes a Container Constraints SubDescriptor (set kind 67h, ST 379-2 section 7) that no
    File Descriptor references."""
    pos = data.find(structure_key(0x14))
    if pos < 0:
        raise SystemExit("no Timecode Component set in the valid file")
    data[pos + 14] = 0x67
    return "379-2:7", "is not in the SubDescriptors"


def mutate_atom_complexity(data):
    """OP-Atom label byte 14 claims two Material Package Essence Tracks that the file does not have (ST 390 Table 3)."""
    vpos, _ = find_klv(data, HEADER_PARTITION_KEY)
    data[vpos + 64 + 13] ^= 0x02
    return "390:7.3", "Material Package complexity"


def mutate_atom_primary_package(data):
    """Preface Primary Package no longer references the Top-Level File Package (ST 390 7.2)."""
    vpos, length = find_klv(data, bytes.fromhex("060e2b34025301010d01010101012f00"))
    pos = find_local_tag(data, vpos, length, 0x3B08)
    data[pos + 4 + 15] ^= 0x01
    return "390:7.2", "Primary Package"


def mutate_atom_run_in(data):
    """Eight bytes of run-in before the Header Partition (ST 390 section 5)."""
    data[0:0] = bytes(8)
    return "390:5", "run-in"


def mutate_wave_block_align(data):
    """First Wave Audio Essence Descriptor gets a Block Align that does not fit its channels and bits (ST 382 7.2)."""
    pos = data.find(b"\x3d\x0a\x00\x02")
    if pos < 0:
        raise SystemExit("no Block Align Item in the valid file")
    data[pos + 5] += 1
    return "382:7.2", "Block Align"


def mutate_wave_average_bytes(data):
    """First Wave Audio Essence Descriptor gets another Average Bytes Per Second (ST 382 7.2)."""
    pos = data.find(b"\x3d\x09\x00\x04")
    if pos < 0:
        raise SystemExit("no Average Bytes Per Second Item in the valid file")
    data[pos + 7] ^= 0x01
    return "382:7.2", "Average Bytes Per Second"


def mutate_wave_label_content_kind(data):
    """The AES-BWF Essence Container label of every Partition Pack gets Content Kind 02h instead of 01h (ST 382 section 10)."""
    changed = False
    for pos, key, vpos, length in CHECKER.iter_klv(data, 0, len(data)):
        if key[:13] != CHECKER.PARTITION_PREFIX or key[13] not in (2, 3, 4):
            continue
        count = struct.unpack(">I", data[vpos + 80 : vpos + 84])[0]
        for i in range(count):
            label = vpos + 88 + 16 * i
            if data[label + 12 : label + 14] == b"\x02\x06" and data[label + 14] == 0x01:
                data[label + 14] = 0x02
                changed = True
    if not changed:
        raise SystemExit("no frame-wrapped AES-BWF label in the valid file")
    return "382:10", "Content Kind"

def mutate_mpeg_random_access(data):
    """The first Index Entry with Random Access (bit 7) loses its Sequence Header bit 6 (ST 381-1 A.2)."""
    pos = data.find(CHECKER.INDEX_KEY_PREFIX)
    length, vpos = CHECKER.read_ber(data, pos + 16)
    array = find_local_tag(data, vpos, length, 0x3F0A) + 4
    count, size = struct.unpack(">II", data[array : array + 8])
    for n in range(count):
        flags = array + 8 + n * size + 2
        if data[flags] & 0xC0 == 0xC0:
            data[flags] &= 0xBF
            return "381-1:A.2", "Random Access set but not Sequence Header"
    raise SystemExit("no Random Access Index Entry in the valid file")


def mutate_mpeg_label_wrapping(data):
    """Every MPEG frame wrapping label (byte 16 01h) becomes clip wrapping (02h): the frame-wrapped
    elements (type 05h) then have no matching label (ST 381-1 6.1.2)."""
    changed = False
    for pos, key, vpos, length in CHECKER.iter_klv(data, 0, len(data)):
        if key[:13] != CHECKER.PARTITION_PREFIX or key[13] not in (2, 3, 4):
            continue
        count = struct.unpack(">I", data[vpos + 80 : vpos + 84])[0]
        for i in range(count):
            label = vpos + 88 + 16 * i
            if data[label + 12 : label + 14] == b"\x02\x04" and data[label + 15] == 0x01:
                data[label + 15] = 0x02
                changed = True
    if not changed:
        raise SystemExit("no frame-wrapped MPEG ES label in the valid file")
    return "381-1:6.1.2", "no MPEG or AVC Essence Container label"


def mutate_avc_picture_type(data):
    """The second Index Entry gets AVC picture type bits 1-0 = 01, which Table 11 does not use (ST 381-3 10)."""
    pos = data.find(CHECKER.INDEX_KEY_PREFIX)
    length, vpos = CHECKER.read_ber(data, pos + 16)
    array = find_local_tag(data, vpos, length, 0x3F0A) + 4
    count, size = struct.unpack(">II", data[array : array + 8])
    if count < 2:
        raise SystemExit("AVC file has fewer than 2 Index Entries")
    flags = array + 8 + size + 2
    data[flags] = (data[flags] & 0xFC) | 0x01
    return "381-3:10", "picture type bits 1-0 = 01"


def mutate_avc_coding_byte14(data):
    """The AVC Picture Essence Coding label byte 14 becomes 33h (ST 381-3 8.2 allows 31h and 32h)."""
    pos = data.find(bytes.fromhex("0401020201"))
    if pos < 0 or data[pos + 5] not in (0x31, 0x32):
        raise SystemExit("no AVC Picture Essence Coding label in the AVC file")
    data[pos + 5] = 0x33
    return "381-3:8.2", "shall be 31h or 32h"


def mutate_avc_decoding_delay(data):
    """The Primer entry of AVC Decoding Delay names another UL, so the required Item is missing (ST 381-3 9.1)."""
    pos, _ = mca_primer_entry(data, bytes.fromhex("060e2b340101010e04010606010e0000"))
    data[pos + 15] = 0x7F
    return "381-3:9.1", "AVC Decoding Delay"


def mutate_rdd9_kag(data):
    """The Header Partition KAG becomes 256 (RDD 9 B.1 needs 512)."""
    vpos, _ = find_klv(data, CHECKER.PARTITION_PREFIX)
    data[vpos + 4 : vpos + 8] = struct.pack(">I", 256)
    return "rdd9:B.1", "KAG 256, shall be 512"


def mutate_rdd9_audio_ref_level(data):
    """The AES3 descriptor loses Audio Ref Level: its Local Tag 3D04h becomes 3D7Fh (RDD 9 B.3, Table B.1)."""
    vpos, length = find_klv(data, structure_key(0x47))
    pos = find_local_tag(data, vpos, length, 0x3D04)
    data[pos : pos + 2] = b"\x3d\x7f"
    return "rdd9:B.3", "3D04h"


def mutate_vc3_label_kind(data):
    """Every VC-3 Essence Container label gets byte 15 = 03h, neither frame nor clip (ST 2019-4 7, Table 2)."""
    changed = False
    for pos, key, vpos, length in CHECKER.iter_klv(data, 0, len(data)):
        if key[:13] != CHECKER.PARTITION_PREFIX or key[13] not in (2, 3, 4):
            continue
        count = struct.unpack(">I", data[vpos + 80 : vpos + 84])[0]
        for i in range(count):
            label = vpos + 88 + 16 * i
            if data[label + 12 : label + 14] == b"\x02\x11":
                data[label + 14] = 0x03
                changed = True
    if not changed:
        raise SystemExit("no VC-3 label in the VC-3 file")
    return "2019-4:7", "shall be 0100 or 0200"


def mutate_vc3_frame_layout(data):
    """The CDCI descriptor of the VC-3 file swaps FULL_FRAME and SEPARATE_FIELDS (ST 2019-4 9, Table 5)."""
    vpos, length = find_klv(data, structure_key(0x28))
    pos = find_local_tag(data, vpos, length, 0x320C)
    data[pos + 4] = 1 - data[pos + 4]
    return "2019-4:9", "Frame Layout is"


def mutate_vc3_frame_header(data):
    """The first VC-3 frame says Compression ID 1237, the label says 1238 (ST 2019-4 8 and 9)."""
    at = data.index(bytes.fromhex("0000028001")) + 0x28
    data[at : at + 4] = struct.pack(">I", 1237)
    return "2019-4:8", "Compression ID 1237, the Picture Essence Coding label says 1238"


def mca_primer_entry(data, ul):
    """Offset of the 16-byte UL of the Primer entry for ul (registry version byte ignored), and its Local Tag."""
    vpos, _ = find_klv(data, CHECKER.PRIMER_KEY)
    count = struct.unpack(">I", data[vpos : vpos + 4])[0]
    for i in range(count):
        pos = vpos + 8 + i * 18
        entry = data[pos + 2 : pos + 18]
        if entry[:7] == ul[:7] and entry[8:] == ul[8:]:
            return pos + 2, struct.unpack(">H", data[pos : pos + 2])[0]
    raise SystemExit("no Primer entry for %s" % ul.hex())


def mca_set_item(data, kind, ul):
    """Offset of the value of the Item ul in the first MCA label set of the given kind."""
    _, tag = mca_primer_entry(data, ul)
    vpos, length = find_klv(data, structure_key(kind))
    return find_local_tag(data, vpos, length, tag) + 4


def mutate_mca_tag_symbol(data):
    pos = data.find("sgST".encode("utf-16-be"))
    data[pos + 1] = ord("_")  # "_gST" does not start with a letter
    return "377-4:6.3.3", "MCA Tag Symbol"


def mutate_mca_soundfield_link(data):
    pos = mca_set_item(data, 0x6C, MCA_UL_LINK_ID)
    data[pos] ^= 0xFF  # the Audio Channel labels now link to no Soundfield Group
    return "377-4:6.4.1", "matches no SoundfieldGroupLabelSubDescriptor"


def mutate_mca_partition_pair(data):
    pos, _ = mca_primer_entry(data, MCA_UL_PARTITION_NUMBER)
    data[pos + 15] = 0x7F  # the Partition Number Item becomes an unknown Item
    return "377-4:6.3.12", "MCA Partition Number"


def adm_key(kind):
    """Key of an ST 2131 set: 06.0E.2B.34.02.53.01.01.0D.01.01.01.01.01.81, byte 16 = kind (Tables 2 to 15)."""
    return bytes.fromhex("060e2b34025301010d0101010101") + bytes([0x81, kind])


def adm_set_item(data, kind, ul):
    """Offset of the value of the Item ul in the first ST 2131 set of the given kind."""
    _, tag = mca_primer_entry(data, ul)
    vpos, length = find_klv(data, adm_key(kind))
    return find_local_tag(data, vpos, length, tag) + 4


def mutate_adm_chunk_id(data):
    pos = adm_set_item(data, 0x0D, ADM_UL_RIFF_CHUNK_ID)
    data[pos : pos + 4] = b"chna"  # the RIFF Chunk becomes the BW64 <chna> Chunk
    return "2131:7.2", "shall not be mapped"


def mutate_adm_stream_reference(data):
    pos = adm_set_item(data, 0x10, ADM_UL_RIFF_STREAM_IDS)
    data[pos + 8 : pos + 12] = struct.pack(">I", 0x6363)  # Stream ID of no RIFFChunkDefinitionSubDescriptor
    return "2131:6.4", "matches no RIFFChunkDefinitionSubDescriptor"


def mutate_adm_track_uid(data):
    pos = adm_set_item(data, 0x0F, ADM_UL_TRACK_UID)
    data[pos + 1] = ord("X")  # "XTU_..." is not a chna UID
    return "2131:8.3", "formatted as the chna UID"


def mutate_adm_num_uids(data):
    pos = adm_set_item(data, 0x0E, ADM_UL_NUM_TRACK_UIDS)
    data[pos : pos + 2] = struct.pack(">H", struct.unpack(">H", data[pos : pos + 2])[0] + 1)
    return "2131:8.4", "NumADMAudioTrackUIDs"


def mutate_adm_stream_partition(data):
    """The Generic Stream Partition Pack (byte 15 = 11h) gets another BodySID (value offset 60)."""
    vpos, _ = find_klv(data, bytes.fromhex("060e2b34020501010d01020101031100"))
    data[vpos + 60 : vpos + 64] = struct.pack(">I", 0x6363)
    return "2131:6.2", "no Generic Stream Partition"


def mutate_adm_label_name(data):
    pos = adm_set_item(data, 0x12, ADM_UL_TAG_NAME)
    data[pos + 5] = ord("X")  # MCA Tag Name "ADX" with the ADMSoundfield label
    return "2131:10.4", "'ADM'"


RDD32_SYSTEM_PACK_KEY = bytes.fromhex("060e2b34020501010d01030104010100")


def mutate_rdd32_system_label(data):
    """The first System Metadata Pack names another Essence Container (RDD 32 5.3.3, value offset 7)."""
    vpos, _ = find_klv(data, RDD32_SYSTEM_PACK_KEY)
    data[vpos + 7 + 13] ^= 0x40
    return "rdd32:5.3.3", "differs from the Multiple Descriptor"


def mutate_rdd32_continuity(data):
    """The second System Metadata Pack repeats the Continuity Count of the first (value offset 5)."""
    vpos, _ = find_klv(data, RDD32_SYSTEM_PACK_KEY)
    second = data.find(RDD32_SYSTEM_PACK_KEY, vpos)
    length, vpos2 = CHECKER.read_ber(data, second + 16)
    data[vpos2 + 5 : vpos2 + 7] = data[vpos + 5 : vpos + 7]
    return "rdd32:5.3.3", "Continuity Count"


def mutate_rdd32_duplicate_key(data):
    """Two Sound Elements of the first Content Package of a file that signals ST 379-2 get the same key (ST 379-2 8.5.1)."""
    seen = [kpos for kpos, key, _, _ in CHECKER.iter_klv(data, 0, len(data)) if key[8:13] == CHECKER.ESSENCE_ITEM_DESIGNATOR + b"\x16"]
    if len(seen) < 2:
        raise SystemExit("fewer than two Sound Elements in the RDD 32 file")
    data[seen[1] : seen[1] + 16] = data[seen[0] : seen[0] + 16]
    return "379-2:8.5.1", "identical keys"


def mutate_rdd32_sound_number(data):
    """Every first AES3 Sound Element is renumbered 05h (RDD 32 5.5.2: numbers from 0)."""
    key = bytes.fromhex("060e2b34010201010d01030116020300")
    data[:] = data.replace(key, key[:15] + b"\x05")
    return "rdd32:5.5.2", "AES3 Sound Element numbers"


def mutate_rdd32_slice_count(data):
    """The CBE Index Table Segment gets Slice Count 1 (RDD 32 7.4.2)."""
    vpos, length = find_klv(data, bytes.fromhex("060e2b34025301010d01020101100100"))
    pos = find_local_tag(data, vpos, length, 0x3F08)
    data[pos + 4] = 1
    return "rdd32:7.4.2", "CBE Slice Count"


def mutate_rdd32_picture_coding(data):
    """The CDCI descriptor's Picture Essence Coding byte 15 leaves Tables 2 to 5."""
    vpos, length = find_klv(data, structure_key(0x28))
    pos = find_local_tag(data, vpos, length, 0x3201)
    data[pos + 4 + 14] ^= 0x0F
    return "rdd32:6.1", "not a label of Tables 2 to 5"


def mutate_imfadm_channel_assignment(data):
    """The Wave descriptor's Channel Assignment leaves the ST 2131 framework label (ST 2067-204 5.1)."""
    vpos, length = find_klv(data, structure_key(0x48))
    pos = find_local_tag(data, vpos, length, 0x3D32)
    data[pos + 4 + 13] ^= 0x01
    return "2067-204:5.1", "AudioLabelingFrameworkADMContent"


def mutate_imfadm_content_id(data):
    """The Primer turns ADMAudioProgrammeID_ST2131 into ADMAudioContentID_ST2131 (ST 2067-204 7.2.2)."""
    pos, _ = mca_primer_entry(data, ADM_UL_PROGRAMME_ID)
    data[pos + 12] = 0x03
    return "2067-204:7.2.2", "ADMAudioContentID_ST2131 shall not be present"


def mutate_imfadm_programme(data):
    """The ADM Soundfield Group names audioProgramme APR_1009, which the <axml> metadata lacks (ST 2067-204 7.2.2)."""
    pos = adm_set_item(data, 0x12, ADM_UL_PROGRAMME_ID)
    data[pos + 15] = ord("9")
    return "2067-204:7.2.2", "no audioProgramme with this ID"


def mutate_imfadm_audio_metadata(data):
    """The ADMAudioMetadataSubDescriptor points to another Stream ID (ST 2067-204 5.2)."""
    pos = adm_set_item(data, 0x11, ADM_UL_STREAM_ID_LINK1)
    data[pos : pos + 4] = struct.pack(">I", 0x6363)
    return "2067-204:5.2", "has no ADMAudioMetadataSubDescriptor"


def sound_descriptor_item(data, tag):
    """Offset of a Local Tag in the first sound descriptor (Wave Audio 48h, AES3 47h or Generic Sound 42h)."""
    for kind in (0x48, 0x47, 0x42):
        pos = data.find(structure_key(kind))
        if pos >= 0:
            vpos, length = find_klv(data, structure_key(kind))
            return find_local_tag(data, vpos, length, tag)
    raise SystemExit("no sound descriptor in the valid file")


def mutate_profile_edit_rate(data):
    """The MPEG Video Descriptor runs at 24/1; the profile hd takes 25/1 or 30000/1001."""
    vpos, length = find_klv(data, structure_key(0x51))
    pos = find_local_tag(data, vpos, length, 0x3001)
    data[pos + 4 : pos + 12] = struct.pack(">ii", 24, 1)
    return "profile:hd", "edit rate 24/1"


def mutate_profile_sampling_rate(data):
    """The sound descriptor runs at 44100 Hz; every profile takes 48 kHz."""
    pos = sound_descriptor_item(data, 0x3D03)
    data[pos + 4 : pos + 12] = struct.pack(">ii", 44100, 1)
    return "profile:hd", "Audio Sampling Rate 44100/1"


def mutate_profile_channel_count(data):
    """A sound descriptor holds two channels; the profile writes one channel per track."""
    pos = sound_descriptor_item(data, 0x3D07)
    data[pos + 4 : pos + 8] = struct.pack(">I", 2)
    return "profile:hd", "Channel Count 2"


def mutate_profile_track_count(data):
    """A sound descriptor loses its kind: three of the four tracks remain, hd takes 2, 4 or 8."""
    for kind in (0x48, 0x47, 0x42):
        pos = data.find(structure_key(kind))
        if pos >= 0:
            data[pos + 14] = 0x5F  # a kind the checker does not count as sound (byte 14 of the key is the set kind)
            return "profile:hd", "audio tracks, the profile takes 2 or 4 or 8"
    raise SystemExit("no sound descriptor in the valid file")


def mutate_profile_operational_pattern(data):
    """The Operational Pattern label is OP-Atom (byte 12 = 10h); hd writes OP1a."""
    patch_op_byte(data, 12, 0x10)
    patch_op_byte(data, 13, 0x00)
    return "profile:hd", "hd writes OP1a"


def mutate_profile_kag(data):
    """The Header Partition KAG becomes 256; the profile uhd states 512."""
    vpos, _ = find_klv(data, CHECKER.PARTITION_PREFIX)
    data[vpos + 4 : vpos + 8] = struct.pack(">I", 256)
    return "profile:uhd", "KAG size 256,512, the profile states 512"


def mutate_profile_pcm_bits(data):
    """The first Wave Audio descriptor reports 16 bits; the profile op1a-hd needs 24 in every PCM track."""
    vpos, length = find_klv(data, structure_key(0x48))
    pos = find_local_tag(data, vpos, length, 0x3D01)
    data[pos + 4 : pos + 8] = struct.pack(">I", 16)
    return "profile:op1a-hd", "Quantization Bits 16 in a PCM track, the profile needs 24"


def mutate_adm_sets_removed(data):
    """No ST 2131 set is left (their kinds are renamed) but the Generic Streams stay, as in an IAB file of ST 2067-201.
    ST 2131 does not apply: no 2131 ERROR may come out."""
    count = 0
    for pos, key, vpos, length in CHECKER.iter_klv(data, 0, len(data)):
        if key[:13] == bytes.fromhex("060e2b34025301010d01010101") and key[14] == 0x81:
            data[pos + 14] = 0x5E
            count += 1
    if not count:
        raise SystemExit("no ST 2131 set in the valid file")
    return "2131:6.1", None


ADM_UL_PROGRAMME_ID = bytes.fromhex("060e2b340101010e0402030b02000000")
ADM_UL_STREAM_ID_LINK1 = bytes.fromhex("060e2b340101010e0402030a01000000")
ADM_UL_RIFF_CHUNK_ID = bytes.fromhex("060e2b340101010e0402030802000000")
ADM_UL_RIFF_STREAM_IDS = bytes.fromhex("060e2b340101010e0402030806000000")
ADM_UL_TRACK_UID = bytes.fromhex("060e2b340101010e0402030905000000")
ADM_UL_NUM_TRACK_UIDS = bytes.fromhex("060e2b340101010e0402030902000000")
ADM_UL_TAG_NAME = bytes.fromhex("060e2b340101010e0103070103000000")
MCA_UL_LINK_ID = bytes.fromhex("060e2b340101010e0103070105000000")
MCA_UL_PARTITION_NUMBER = bytes.fromhex("060e2b340101010e0104010600000000")


def partition_packs(data):
    """(key position, value position) of every Partition Pack, in file order."""
    return [(pos, vpos) for pos, key, vpos, length in CHECKER.iter_klv(data, 0, len(data))
            if key[:13] == CHECKER.PARTITION_PREFIX and key[13] in (2, 3, 4)]


def pack_field(data, n, offset, fmt, value=None):
    """Reads (and, with a value, writes) one field of Partition Pack n; offsets are those of ST 377-1 Table 5 / parse_partition."""
    vpos = partition_packs(data)[n][1]
    old = struct.unpack_from(fmt, data, vpos + offset)[0]
    if value is not None:
        struct.pack_into(fmt, data, vpos + offset, value)
    return old


PACK_MAJOR, PACK_MINOR, PACK_KAG, PACK_THIS, PACK_PREV, PACK_FOOTER, PACK_HBC, PACK_IBC = 0, 2, 4, 8, 16, 24, 32, 40
PACK_INDEX_SID, PACK_BODY_OFFSET, PACK_BODY_SID, PACK_EC_ITEM_LEN = 48, 52, 60, 84


def pack_with(data, test):
    """Index of the first Partition Pack for which test(index) is true."""
    for n in range(len(partition_packs(data))):
        if test(n):
            return n
    raise SystemExit("no Partition Pack of the wanted kind in the valid file")


def mutate_pack_major(data):
    pack_field(data, 0, PACK_MAJOR, ">H", 2)
    return "7.1", "Major Version is 2"


def mutate_pack_minor(data):
    pack_field(data, 0, PACK_MINOR, ">H", 4)
    return "5.2.1", "Minor Version is 4"


def mutate_pack_version_differs(data):
    pack_field(data, -1, PACK_MINOR, ">H", 2)
    return "7.1", "differs from header"


def mutate_pack_status(data):
    data[partition_packs(data)[-1][0] + 14] = 9
    return "6.2.3", "is not 01h..04h"


def mutate_pack_this(data):
    pack_field(data, -1, PACK_THIS, ">Q", pack_field(data, -1, PACK_THIS, ">Q") + 1)
    return "7.1", "ThisPartition is"


def mutate_pack_prev(data):
    pack_field(data, -1, PACK_PREV, ">Q", pack_field(data, -1, PACK_PREV, ">Q") + 1)
    return "7.1", "PreviousPartition is"


def mutate_pack_prev_header(data):
    pack_field(data, 0, PACK_PREV, ">Q", 5)
    return "7.2.2", "header PreviousPartition is not 0"


def mutate_pack_footer_pointer(data):
    pack_field(data, 0, PACK_FOOTER, ">Q", pack_field(data, 0, PACK_FOOTER, ">Q") + 1)
    return "7.1", "FooterPartition is"


def mutate_pack_kag(data):
    pack_field(data, 0, PACK_KAG, ">I", 2000000)
    return "6.4.1", "exceeds 1048576"


def mutate_pack_ec_item_length(data):
    pack_field(data, 0, PACK_EC_ITEM_LEN, ">I", 15)
    return "7.1", "EssenceContainers item length 15"


def mutate_pack_index_sid(data):
    n = pack_with(data, lambda i: pack_field(data, i, PACK_IBC, ">Q") == 0)
    pack_field(data, n, PACK_INDEX_SID, ">I", 9)
    return "7.1", "IndexSID 9 with IndexByteCount 0"


def mutate_pack_body_offset(data):
    n = pack_with(data, lambda i: pack_field(data, i, PACK_BODY_SID, ">I") == 0)
    pack_field(data, n, PACK_BODY_OFFSET, ">Q", 5)
    return "7.1", "with BodySID 0"


def mutate_pack_essence_no_body_sid(data):
    n = pack_with(data, lambda i: pack_field(data, i, PACK_BODY_SID, ">I") != 0)
    pack_field(data, n, PACK_BODY_SID, ">I", 0)
    return "7.2.2", "essence present but BodySID is 0"


def mutate_pack_body_sid_no_essence(data):
    """The header partition holds no essence; naming a BodySID there is only a warning."""
    pack_field(data, 0, PACK_BODY_SID, ">I", 1)
    return "7.2.2", "warn:BodySID 1 but no essence in this partition"


def mutate_pack_header_byte_count_zero(data):
    pack_field(data, 0, PACK_HBC, ">Q", 0)
    return "7.2.2", "header HeaderByteCount is 0"


def mutate_pack_header_byte_count_boundary(data):
    pack_field(data, 0, PACK_HBC, ">Q", pack_field(data, 0, PACK_HBC, ">Q") - 1)
    return "7.1", "HeaderByteCount"


def mutate_pack_no_primer(data):
    pos = data.find(CHECKER.PRIMER_KEY)
    data[pos + 15] ^= 0x01
    return "9.1", "does not start with the Primer Pack"


def mutate_pack_no_header_count_with_primer(data):
    n = pack_with(data, lambda i: pack_field(data, i, PACK_HBC, ">Q") > 0)
    pack_field(data, n, PACK_HBC, ">Q", 0)
    return "7.1", "Header Metadata present but HeaderByteCount is 0"


def mutate_pack_index_without_segment(data):
    pos = data.find(CHECKER.INDEX_KEY_PREFIX)
    data[pos + 9] ^= 0x01
    return "7.1", "but no Index Table Segment follows"


def mutate_pack_index_byte_count_boundary(data):
    n = pack_with(data, lambda i: pack_field(data, i, PACK_IBC, ">Q") > 0)
    pack_field(data, n, PACK_IBC, ">Q", pack_field(data, n, PACK_IBC, ">Q") - 1)
    return "7.1", "IndexByteCount"


def mutate_pack_index_byte_count_zero(data):
    n = pack_with(data, lambda i: pack_field(data, i, PACK_IBC, ">Q") > 0)
    pack_field(data, n, PACK_IBC, ">Q", 0)
    return "7.1", "Index Table Segment present but IndexByteCount is 0"



def mutate_preface_bad_length(data):
    """The first Local Tag of the Preface claims more bytes than the set holds."""
    vpos, length = find_klv(data, PREFACE_KEY_BYTES)
    data[vpos + 2 : vpos + 4] = b"\xff\xff"
    return "A.2", "Preface in header partition"


PREFACE_KEY_BYTES = bytes.fromhex("060e2b34025301010d01010101012f00")


MUTANTS = {
    "preface_bad_length": mutate_preface_bad_length,
    "pack_major": mutate_pack_major,
    "pack_minor": mutate_pack_minor,
    "pack_version_differs": mutate_pack_version_differs,
    "pack_status": mutate_pack_status,
    "pack_this": mutate_pack_this,
    "pack_prev": mutate_pack_prev,
    "pack_prev_header": mutate_pack_prev_header,
    "pack_footer_pointer": mutate_pack_footer_pointer,
    "pack_kag": mutate_pack_kag,
    "pack_ec_item_length": mutate_pack_ec_item_length,
    "pack_index_sid": mutate_pack_index_sid,
    "pack_body_offset": mutate_pack_body_offset,
    "pack_essence_no_body_sid": mutate_pack_essence_no_body_sid,
    "pack_body_sid_no_essence": mutate_pack_body_sid_no_essence,
    "pack_header_byte_count_zero": mutate_pack_header_byte_count_zero,
    "pack_header_byte_count_boundary": mutate_pack_header_byte_count_boundary,
    "pack_no_primer": mutate_pack_no_primer,
    "pack_no_header_count_with_primer": mutate_pack_no_header_count_with_primer,
    "pack_index_without_segment": mutate_pack_index_without_segment,
    "pack_index_byte_count_boundary": mutate_pack_index_byte_count_boundary,
    "pack_index_byte_count_zero": mutate_pack_index_byte_count_zero,
    "primer_duplicate": mutate_primer_duplicate,
    "primer_missing": mutate_primer_missing,
    "primer_item_length": mutate_primer_item_length,
    "primer_static_ul": mutate_primer_static_ul,
    "content_storage_ref": mutate_content_storage_ref,
    "identification_product_name": mutate_identification_product_name,
    "essence_container_data_package": mutate_essence_container_data_package,
    "instance_uid_duplicate": mutate_instance_uid_duplicate,
    "operational_pattern_label": mutate_operational_pattern_label,
    "descriptor_essence_container": mutate_descriptor_essence_container,
    "descriptor_sample_rate": mutate_descriptor_sample_rate,
    "track_sequence_ref": mutate_track_sequence_ref,
    "sequence_data_definition": mutate_sequence_data_definition,
    "source_clip_track": mutate_source_clip_track,
    "frame_layout": mutate_frame_layout,
    "aspect_ratio_denominator": mutate_aspect_ratio_denominator,
    "index_duration": mutate_index_duration,
    "index_sid": mutate_index_sid,
    "index_missing_body_sid": mutate_index_missing_body_sid,
    "op_alternate_packages": mutate_op_alternate_packages,
    "op_external_bit": mutate_op_external_bit,
    "op_multi_track_bit": mutate_op_multi_track_bit,
    "op_stream_bit": mutate_op_stream_bit,
    "op_marker_bit": mutate_op_marker_bit,
    "op1a_reserved_byte": mutate_op1a_reserved_byte,
    "ecd_linked_material": mutate_ecd_linked_material,
    "material_track_origin": mutate_material_track_origin,
    "sequence_duration": mutate_sequence_duration,
    "interleave_key": mutate_interleave_key,
    "generation_uid": mutate_generation_uid,
    "essence_container_label_forbidden": mutate_essence_container_label_forbidden,
    "essence_container_label_prefix": mutate_essence_container_label_prefix,
    "track_number": mutate_track_number,
    "preface_essence_containers": mutate_preface_essence_containers,
    "container_constraints_not_referenced": mutate_container_constraints_not_referenced,
    "atom_complexity": mutate_atom_complexity,
    "atom_primary_package": mutate_atom_primary_package,
    "atom_run_in": mutate_atom_run_in,
    "wave_block_align": mutate_wave_block_align,
    "wave_average_bytes": mutate_wave_average_bytes,
    "wave_label_content_kind": mutate_wave_label_content_kind,
    "mpeg_random_access": mutate_mpeg_random_access,
    "mpeg_label_wrapping": mutate_mpeg_label_wrapping,
    "avc_picture_type": mutate_avc_picture_type,
    "avc_coding_byte14": mutate_avc_coding_byte14,
    "avc_decoding_delay": mutate_avc_decoding_delay,
    "rdd9_kag": mutate_rdd9_kag,
    "rdd9_audio_ref_level": mutate_rdd9_audio_ref_level,
    "vc3_label_kind": mutate_vc3_label_kind,
    "vc3_frame_layout": mutate_vc3_frame_layout,
    "vc3_frame_header": mutate_vc3_frame_header,
    "mca_tag_symbol": mutate_mca_tag_symbol,
    "mca_soundfield_link": mutate_mca_soundfield_link,
    "mca_partition_pair": mutate_mca_partition_pair,
    "adm_chunk_id": mutate_adm_chunk_id,
    "adm_stream_reference": mutate_adm_stream_reference,
    "adm_track_uid": mutate_adm_track_uid,
    "adm_num_uids": mutate_adm_num_uids,
    "adm_stream_partition": mutate_adm_stream_partition,
    "adm_label_name": mutate_adm_label_name,
    "adm_sets_removed": mutate_adm_sets_removed,
    "rdd32_system_label": mutate_rdd32_system_label,
    "rdd32_continuity": mutate_rdd32_continuity,
    "rdd32_duplicate_key": mutate_rdd32_duplicate_key,
    "rdd32_sound_number": mutate_rdd32_sound_number,
    "rdd32_slice_count": mutate_rdd32_slice_count,
    "rdd32_picture_coding": mutate_rdd32_picture_coding,
    "imfadm_channel_assignment": mutate_imfadm_channel_assignment,
    "imfadm_content_id": mutate_imfadm_content_id,
    "imfadm_programme": mutate_imfadm_programme,
    "imfadm_audio_metadata": mutate_imfadm_audio_metadata,
    "profile_edit_rate": mutate_profile_edit_rate,
    "profile_sampling_rate": mutate_profile_sampling_rate,
    "profile_channel_count": mutate_profile_channel_count,
    "profile_track_count": mutate_profile_track_count,
    "profile_operational_pattern": mutate_profile_operational_pattern,
    "profile_kag": mutate_profile_kag,
    "profile_pcm_bits": mutate_profile_pcm_bits,
}
PROFILE_OF = {"profile_kag": "uhd", "profile_pcm_bits": "op1a-hd"}  # every other profile_ mutant uses hd


VBE_MUTANTS = ("index_duration", "mpeg_random_access", "mpeg_label_wrapping")  # VBE.mxf is MPEG-2 long GOP
ATOM_MUTANTS = ("atom_complexity", "atom_primary_package", "atom_run_in")  # run on ATOM.mxf, an OP-Atom file
AVC_MUTANTS = ("avc_picture_type", "avc_coding_byte14", "avc_decoding_delay")  # run on AVC.mxf, AVC with an AVC Sub Descriptor
RDD9_MUTANTS = ("rdd9_kag", "rdd9_audio_ref_level")  # run on RDD9.mxf with --rdd9
VC3_MUTANTS = ("vc3_label_kind", "vc3_frame_layout", "vc3_frame_header")  # run on VC3.mxf, HD VC-3 in a CDCI descriptor
MCA_MUTANTS = ("mca_tag_symbol", "mca_soundfield_link", "mca_partition_pair")  # run on MCA.mxf, ST 377-4 labels
ADM_MUTANTS = tuple(name for name in MUTANTS if name.startswith("adm_"))  # run on ADM.mxf, ST 2131 Wave+ADM
RDD32_MUTANTS = tuple(name for name in MUTANTS if name.startswith("rdd32_"))  # run on XAVC.mxf with --rdd32
IMFADM_MUTANTS = tuple(name for name in MUTANTS if name.startswith("imfadm_"))  # run on IMFADM.mxf with --imf-adm
PROFILE_MUTANTS = tuple(name for name in MUTANTS if name.startswith("profile_"))  # RDD9.mxf; profile_pcm_bits uses PCM24.mxf
PCM24_MUTANTS = ("profile_pcm_bits",)


def main(argv):
    if len(argv) not in range(4, 15):
        print("usage: smpte_check_mutants.py CHECKER VALID.mxf WORKDIR [VBE.mxf [ATOM.mxf [MCA.mxf [AVC.mxf [RDD9.mxf [VC3.mxf [ADM.mxf [XAVC.mxf [IMFADM.mxf [PCM24.mxf]]]]]]]]]", file=sys.stderr)
        return 2
    checker_path, workdir = argv[1], argv[3]
    global CHECKER
    checker = load_checker(checker_path)
    CHECKER = checker
    load_profile = checker.load_profile
    originals = {}
    for key, index in (("valid", 2), ("vbe", 4), ("atom", 5), ("mca", 6), ("avc", 7), ("rdd9", 8), ("vc3", 9), ("adm", 10), ("rdd32", 11), ("imfadm", 12), ("pcm24", 13)):
        if index < len(argv):
            with open(argv[index], "rb") as f:
                originals[key] = bytearray(f.read())

    failures = []
    for name, mutate in MUTANTS.items():
        source = "vbe" if name in VBE_MUTANTS else "atom" if name in ATOM_MUTANTS else "mca" if name in MCA_MUTANTS else "avc" if name in AVC_MUTANTS else "rdd9" if name in RDD9_MUTANTS else "vc3" if name in VC3_MUTANTS else "adm" if name in ADM_MUTANTS else "rdd32" if name in RDD32_MUTANTS else "imfadm" if name in IMFADM_MUTANTS else "pcm24" if name in PCM24_MUTANTS else "rdd9" if name in PROFILE_MUTANTS else "valid"
        if source not in originals:
            continue
        data = bytearray(originals[source])
        clause, fragment = mutate(data)
        out = os.path.join(workdir, "mutant_%s.mxf" % name)
        with open(out, "wb") as f:
            f.write(data)
        rep, _ = checker.check(out, rdd9=source == "rdd9", rdd32=source == "rdd32", imf_adm=source == "imfadm", profile=load_profile(PROFILE_OF.get(name, "hd")) if name in PROFILE_MUTANTS else None)
        level_name = "WARN" if fragment is not None and fragment.startswith("warn:") else "ERROR"
        fragment = fragment[5:] if level_name == "WARN" else fragment
        errors = [(c, text) for level, c, text in rep.items if level == level_name]
        if fragment is None:  # negative mutant: the clause shall not be raised
            if any(clause in c.split("/") for c, _ in errors):
                failures.append("%s: unexpected ERROR for clause %s: %s" % (name, clause, [e for e in errors if clause in e[0].split("/")]))
            else:
                print("ok   %s -> no ERROR %s" % (name, clause))
        elif not any(clause in c.split("/") and fragment in text for c, text in errors):
            failures.append("%s: no %s for clause %s containing %r, got %s" % (name, level_name, clause, fragment, errors))
        else:
            print("ok   %s -> %s %s %r" % (name, level_name, clause, fragment))

    for failure in failures:
        print("FAIL " + failure)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
