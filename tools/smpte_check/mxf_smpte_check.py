#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Check the file structure of an MXF file against SMPTE ST 377-1:2019.

Every finding cites the clause of SMPTE ST 377-1:2019 it comes from.
"ERROR" means a "shall" in the standard is not met.
"WARN" means a "should" is not met, or the file uses the older
SMPTE 377M-2004 in-file version (minor version 2).

The report closes with one line for each document that applies to the file (see mxf_verdict.py).

Exit status: 0 when there is no ERROR, 1 when there is one or more,
2 when the file cannot be read or is not MXF, or bmxloudness gives no values, 3 on an internal checker error.

--rdd9 adds the SMPTE RDD 9:2013 constraints (Sony MPEG Long GOP interoperability).
--rdd32 adds the SMPTE RDD 32:2017 constraints (XAVC MXF mapping).
--imf adds the IMF Track File constraints of SMPTE ST 2067-5:2020 and ST 2067-2:2020 clause 5; the files that ST 2067-201
labels have them always.
--imf-adm adds the SMPTE ST 2067-204:2026 ADM Audio Track File constraints (IMF Audio with ADM Metadata).
--rdd57 adds the bitstream limits of SMPTE RDD 57:2021 (IAB Profile 1) to an ST 429-18 file. dcp_iab_check.py checks the composition.
--cinema-profile NAME --cinema-table FILE checks an ST 429-18 file against a row of a cinema profile table (see mxf_cinema_profile.py).
--profile NAME compares the file with a row of the delivery profile table (see mxf_profile.py). The rows of sound files take a
WAVE file (see wave_profile.py).
--dcinema adds the SMPTE ST 429-3 D-Cinema Track File constraints (also run for ST 429-18 files).
--loudness CHANNELS measures the EBU R 128 loudness and true peak of a PCM mix, such as 1-2, with bmxloudness (see
mxf_loudness.py). The program is looked for on PATH, or given with --bmxloudness FILE. A profile may name the mixes itself; without
the program, its report says that the loudness is not checked.
--keys FILE reads the ST 429-6 keys of encrypted files, one line for each: Cryptographic Key ID, key and, when Annex B does not
derive it, MIC key, in hexadecimal.
"""

import mmap
import os
import shutil
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mxf_klv import *  # noqa: E402,F401,F403
from mxf_structure import *  # noqa: E402,F401,F403
from mxf_essence import *  # noqa: E402,F401,F403
from mxf_mca import check_mca, check_mca_keys, primer_map  # noqa: E402
from mxf_container import check_containers, constrained_containers, essence_containers  # noqa: E402
from mxf_adm import check_adm  # noqa: E402
from mxf_descriptors import check_descriptors  # noqa: E402
from mxf_index import check_index  # noqa: E402
from mxf_mpeg import check_mpeg  # noqa: E402
from mxf_mpeg2 import check_mpeg2  # noqa: E402
from mxf_packages import check_index_offsets, content_packages  # noqa: E402
from mxf_partitions import check_partitions, check_repetitions, is_generalized  # noqa: E402
from mxf_rdd9 import check_rdd9  # noqa: E402
from mxf_rdd32 import check_rdd32  # noqa: E402
from mxf_sets import check_sets  # noqa: E402
from mxf_st12 import check_st12  # noqa: E402
from mxf_wave import check_wave  # noqa: E402
from mxf_tech3250 import check_tech3250  # noqa: E402
from mxf_bursts import check_bursts  # noqa: E402
from mxf_dolby_e_bursts import check_dolby_e_bursts  # noqa: E402
from mxf_avc_mapping import check_avc  # noqa: E402
from mxf_imf import INTEGRITY_KEY, INTEGRITY_KEY_ID, check_imf  # noqa: E402
from mxf_imf_adm import check_imf_adm  # noqa: E402
from mxf_vc3 import check_vc3  # noqa: E402
from mxf_iab import check_iab  # noqa: E402
from mxf_st429_3 import check_st429_3  # noqa: E402
from mxf_st410 import check_st410  # noqa: E402
from mxf_st429_20 import check_st429_20  # noqa: E402
from mxf_st429_6 import check_st429_6, is_encrypted_triplet, read_keys, read_triplet  # noqa: E402
from mxf_rdd57 import check_rdd57  # noqa: E402
from mxf_cinema_profile import check_cinema_profile, load_cinema_profile  # noqa: E402
from mxf_profile import check_file_name, check_profile, is_wave, load_profile, wants_rdd9  # noqa: E402
from mxf_profile_essence import check_dolby_e, check_profile_essence  # noqa: E402
from mxf_verdict import verdicts  # noqa: E402
from mxf_loudness import ToolFailed, check_mixes, check_profile_mixes  # noqa: E402
from mxf_mixes import parse_mixes  # noqa: E402
from wave_profile import NotWave, check_wave_profile  # noqa: E402



def check_partition_packs(rep, partitions, klvs, data, interleave):
    """Per-partition checks (ST 377-1 5, 6, 7, 9.1, 12): versions, byte counts, Primer, Index Table, BodySID. Puts the Header Metadata KLVs of each partition in its 'hm'. Returns the Index Table Segments."""
    header = partitions[0]
    footer = partitions[-1] if partitions[-1]["kind"] == 4 else None
    file_major, file_minor = header["major"], header["minor"]
    index_segments = []
    # 5.2.1 / 7.1 versions
    if file_major != 1:
        rep.error("7.1", "Major Version is %d, shall be 1" % file_major)
    if file_minor == 2:
        rep.warn("5.2.1", "Minor Version 2: SMPTE 377M-2004 in-file version, current is 3")
    elif file_minor != 3:
        rep.error("5.2.1", "Minor Version is %d, shall be 3 (or 2 for 377M-2004)" % file_minor)

    offsets = [p["offset"] for p in partitions]
    for n, p in enumerate(partitions):
        p["hm"] = []
        tag = "%s partition at %d" % (KIND_NAMES[p["kind"]], p["offset"])
        if (p["major"], p["minor"]) != (file_major, file_minor):
            rep.error("7.1", "%s: version %d.%d differs from header %d.%d" % (tag, p["major"], p["minor"], file_major, file_minor))
        if p["kind"] == 3 and p["status"] == GENERIC_STREAM_STATUS:
            pass  # ST 410 Generic Stream Partition
        elif p["status"] not in STATUS_NAMES:
            rep.error("6.2.3", "%s: status byte %02xh is not 01h..04h" % (tag, p["status"]))
        if p["this"] != p["offset"]:
            rep.error("7.1", "%s: ThisPartition is %d, actual offset is %d" % (tag, p["this"], p["offset"]))
        expected_prev = offsets[n - 1] if n > 0 else 0
        if p["prev"] != expected_prev:
            rep.error("7.1/7.2.2/7.3.2/7.4.2", "%s: PreviousPartition is %d, expected %d" % (tag, p["prev"], expected_prev))
        if footer is not None and p["footer"] not in (0, footer["offset"]):
            rep.error("7.1", "%s: FooterPartition is %d, footer is at %d" % (tag, p["footer"], footer["offset"]))
        if footer is None and p["footer"] != 0:
            rep.error("7.2.2/7.3.2", "%s: FooterPartition is %d but there is no Footer Partition" % (tag, p["footer"]))
        if p["kag"] > 1048576:
            rep.error("6.4.1", "%s: KAG %d exceeds 1048576" % (tag, p["kag"]))
        if p["ec_item_len"] != 16 and p["ec_count"] > 0:
            rep.error("7.1", "%s: EssenceContainers item length %d, shall be 16" % (tag, p["ec_item_len"]))
        if p["op"] != header["op"]:
            rep.error("7.1", "%s: Operational Pattern differs from the header" % tag)
        if p["ibc"] == 0 and p["index_sid"] != 0:
            rep.error("7.1", "%s: IndexSID %d with IndexByteCount 0" % (tag, p["index_sid"]))
        if p["body_sid"] == 0 and p["body_offset"] != 0:
            rep.error("7.1", "%s: BodyOffset %d with BodySID 0" % (tag, p["body_offset"]))

        # Byte counts: walk the KLVs that belong to this partition.
        start_i = p["klv_index"] + 1
        stop_i = partitions[n + 1]["klv_index"] if n + 1 < len(partitions) else len(klvs)
        part_klvs = klvs[start_i:stop_i]
        def run_end(i, count):
            """Index of the first KLV after the run of KLVs that starts at part_klvs[i] and is count bytes long,
            and whether that run ends on a KLV boundary."""
            end_byte = part_klvs[i][0] + count
            while i < len(part_klvs) and part_klvs[i][0] < end_byte:
                i += 1
            if i < len(part_klvs):
                return i, part_klvs[i][0] == end_byte
            next_offset = klvs[stop_i][0] if stop_i < len(klvs) else len(data)
            return i, next_offset == end_byte

        i = 0
        # KLV Fill may precede the Header Metadata or the Index Table Segments (ST 377-1 6.3.9)
        if i < len(part_klvs) and is_fill(part_klvs[i][1]):
            i += 1
        if p["hbc"] > 0:
            hm_start = i
            if i >= len(part_klvs) or part_klvs[i][1] != PRIMER_KEY:
                rep.error("9.1", "%s: Header Metadata does not start with the Primer Pack" % tag)
            else:
                i, on_boundary = run_end(i, p["hbc"])
                if not on_boundary:
                    rep.error("7.1", "%s: HeaderByteCount %d does not end on a KLV boundary" % (tag, p["hbc"]))
                else:
                    p["hm"] = part_klvs[hm_start:i]
        elif i < len(part_klvs) and part_klvs[i][1] == PRIMER_KEY:
            rep.error("7.1", "%s: Header Metadata present but HeaderByteCount is 0" % tag)
        if p["ibc"] > 0:
            if i < len(part_klvs) and is_fill(part_klvs[i][1]):
                i += 1
            if i >= len(part_klvs) or not is_index(part_klvs[i][1]):
                rep.error("7.1", "%s: IndexByteCount %d but no Index Table Segment follows" % (tag, p["ibc"]))
            else:
                i, on_boundary = run_end(i, p["ibc"])
                if not on_boundary:
                    rep.error("7.1", "%s: IndexByteCount %d does not end on a KLV boundary" % (tag, p["ibc"]))
        else:
            for k in part_klvs:
                if is_index(k[1]):
                    rep.error("7.1", "%s: Index Table Segment present but IndexByteCount is 0" % tag)
                    break
        for k in part_klvs:
            if is_index(k[1]):
                seg = check_index_segment(rep, tag, p["index_sid"], k[1], data[k[2] : k[2] + k[3]])
                if seg is not None:
                    index_segments.append((n, seg))
        has_essence = any(
            k[1][8:12] == ESSENCE_ITEM_DESIGNATOR or (k[1][4] == 0x01 and not is_fill(k[1]))
            for k in part_klvs[i:]
            if k[1] != RIP_KEY
        )
        for k in part_klvs[i:]:
            if k[1][8:12] == ESSENCE_ITEM_DESIGNATOR and not is_fill(k[1]) and p["body_sid"] != 0:
                key = bytes(k[1])
                if is_encrypted_triplet(key):
                    # ST 429-6: the Triplet wraps one Element; its Source Key is the Element key the checks below use.
                    triplet, reason = read_triplet(key, data, k[2], k[3])
                    if triplet is None:
                        interleave.encrypted_bad.append((p["body_sid"], reason))
                    else:
                        interleave.encrypted.append((p["body_sid"], triplet))
                        key = triplet["source_key"]
                else:
                    interleave.plain.add((p["body_sid"], key))
                if key[8:12] == ESSENCE_ITEM_DESIGNATOR and not is_encrypted_triplet(key):
                    # a Triplet whose Source Key is not a Generic Container element (ST 429-18 data) is not fed
                    interleave.feed(p["body_sid"], key, k[3], k[2] - k[0] - 16)
        p["has_essence"] = has_essence
        if has_essence and p["body_sid"] == 0:
            rep.error("7.2.2/7.3.2", "%s: essence present but BodySID is 0" % tag)
        if not has_essence and p["body_sid"] != 0 and p["kind"] != 4:
            rep.warn("7.2.2/7.3.2", "%s: BodySID %d but no essence in this partition" % (tag, p["body_sid"]))

    return index_segments


def check_partition_roles(rep, partitions, header, footer):
    """Header and Footer Partition rules, closed Header Metadata and the EssenceContainers batch (ST 377-1 6.2.4, 7.1, 7.2.2, 7.4, 8.2)."""
    # 8.2 Generic UL for all Operational Patterns: bytes 1 to 7 and 9 to 12 are fixed, byte 8 is the version
    op = header["op"]
    if op[:7] != OP_GENERIC_PREFIX or op[8:12] != OP_GENERIC_SUFFIX:
        rep.error("8.2", "Operational Pattern label %s is not in the generic OP label range (Table 9)" % op.hex())

    # 7.2.2 header
    if header["prev"] != 0:
        rep.error("7.2.2", "header PreviousPartition is not 0")
    if header["hbc"] == 0:
        rep.error("7.2.2", "header HeaderByteCount is 0")
    if header["status"] in (1, 3):
        rep.info("6.2.3", "header partition is %s" % STATUS_NAMES[header["status"]])
    if header["status"] in (1, 2):
        rep.info("6.2.3", "header partition is incomplete; a later closed partition carries the final metadata")

    # 7.4 footer
    if footer is None:
        rep.warn("5.3/7.4", "no Footer Partition")
        if header["status"] in (1, 3):
            rep.error("6.2.4", "header is open and there is no Footer Partition")
    else:
        if footer["status"] not in (2, 4):
            rep.error("7.4.1", "footer status %02xh: open Footer Partitions are not permitted" % footer["status"])
        if footer["footer"] != footer["offset"]:
            rep.error("7.4.2", "footer FooterPartition %d differs from ThisPartition %d" % (footer["footer"], footer["offset"]))
        if footer["body_offset"] != 0:
            rep.error("7.4.2", "footer BodyOffset is not 0")
        if footer["body_sid"] != 0:
            rep.error("7.4.2", "footer BodySID is not 0")
        if header["status"] in (1, 3) and footer["hbc"] == 0:
            rep.error("6.2.4/7.5", "header is open and the footer has no Header Metadata")
    closed_with_hm = [p for p in partitions if p["status"] in (2, 4) and p["hbc"] > 0]
    if not closed_with_hm:
        rep.error("6.2.4", "no closed partition with Header Metadata")

    # 7.1 EssenceContainers batch the same in closed partitions with metadata
    batches = {tuple(sorted(p["ecs"])) for p in partitions if p["status"] in (2, 4)}
    if len(batches) > 1:
        rep.error("7.1", "EssenceContainers batch differs between closed partitions")



def check_prefaces(rep, preface_seen, partitions, header, is_op1a):
    """Preface set checks (ST 377-1 A.2, 5.2.1, ST 378 7.1)."""
    file_major, file_minor = header["major"], header["minor"]
    # A.2 Preface
    if not preface_seen:
        rep.error("A.2", "no Preface set")
    for part_index, tags in preface_seen:
        where = "Preface in %s partition" % KIND_NAMES[partitions[part_index]["kind"]]
        ver = tags.get(0x3B05)
        if ver is None or len(ver) != 2:
            rep.error("A.2", "%s: Version (3B05) missing" % where)
        else:
            v = struct.unpack(">H", ver)[0]
            if v != (file_major << 8 | file_minor):
                rep.error("5.2.1/A.2", "%s: Version %d.%d does not match partition version %d.%d" % (where, v >> 8, v & 0xFF, file_major, file_minor))
        omv = tags.get(0x3B07)
        if omv is not None and len(omv) != 4:
            rep.error("A.2", "%s: ObjectModelVersion is %d bytes, shall be 4" % (where, len(omv)))
        elif omv is not None and struct.unpack(">I", omv)[0] != 1:
            rep.error("5.2.1/A.2", "%s: ObjectModelVersion is %d, shall be 1" % (where, struct.unpack(">I", omv)[0]))
        op = tags.get(0x3B09)
        if op is None:
            rep.error("A.2", "%s: OperationalPattern (3B09) missing" % where)
        elif op != header["op"]:
            rep.error("A.2/7.1", "%s: OperationalPattern differs from the Partition Pack" % where)
        if 0x3B0A not in tags:
            rep.error("A.2", "%s: EssenceContainers (3B0A) missing" % where)
        else:
            batch = batch_refs(tags[0x3B0A])
            if is_op1a and batch is not None and set(batch) != set(header["ecs"]):
                rep.error("378:7.1", "%s: EssenceContainers differs from the Partition Pack" % where)
        if 0x3B0B not in tags:
            rep.error("A.2", "%s: DMSchemes (3B0B) missing" % where)



def check_rip(rep, rip, partitions, base, size):
    """Random Index Pack (ST 377-1 12)."""
    # 12 Random Index Pack
    if rip is None:
        rep.warn("12", "no Random Index Pack (optional, recommended)")
    else:
        rip_off, rip_val, rip_total = rip
        if rip_off + rip_total + base != size:
            rep.error("12", "Random Index Pack is not the last KLV of the file")
        if len(rip_val) < 4:
            rep.error("12", "Random Index Pack ends after %d bytes, the file is cut off" % len(rip_val))
            return
        pairs = (len(rip_val) - 4) // 12
        last_len = struct.unpack(">I", rip_val[-4:])[0]
        if last_len != rip_total:
            rep.error("12.2", "RIP Length %d differs from the pack length %d" % (last_len, rip_total))
        entries = [struct.unpack(">IQ", rip_val[i * 12 : i * 12 + 12]) for i in range(pairs)]
        if len(entries) != len(partitions):
            rep.error("12.2", "RIP has %d entries, file has %d partitions" % (len(entries), len(partitions)))
        for (sid, off), p in zip(entries, partitions):
            if off != p["offset"] or sid != p["body_sid"]:
                rep.error("12.2", "RIP entry (%d, %d) does not match partition (%d, %d)" % (sid, off, p["body_sid"], p["offset"]))



def check(path, rdd9=False, rdd32=False, imf=False, imf_adm=False, profile=None, dcinema=False, cinema_profile=None, loudness=None, keys=None, rdd57=False, inspect=None, meter=None):
    """Returns (report, summary). Raises NotMXF when the file cannot be parsed as MXF. meter: the bmxloudness command for the mixes
    that the profile names; loudness, with mixes of its own, goes first. inspect: function that gets the parts that
    were read, while the file is open."""
    rep = Report()
    with open(path, "rb") as f:
        if f.seek(0, 2) == 0:
            raise NotMXF("empty file")
        f.seek(0)
        # Memory-mapped: the file is not read into memory, only the parts that are looked at.
        data = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)

    # Run-In: up to 65535 bytes before the Header Partition key (ST 377-1 5.4).
    base = -1
    for i in range(0, min(len(data), 65536)):
        if data[i : i + 13] == PARTITION_PREFIX and i + 13 < len(data) and data[i + 13] == 0x02:
            base = i
            break
    if base < 0:
        raise NotMXF("no Header Partition Pack in the first 65536 bytes")
    if base > 0:
        rep.info("5.4", "Run-In of %d bytes" % base)

    interleave = InterleaveCheck(rep)
    partitions = []
    preface_seen = []
    rip = None
    try:
        klvs = list(iter_klv(data, base, len(data)))
    except (ValueError, IndexError, struct.error) as e:
        raise NotMXF("KLV parse failure: %s" % e)
    end_of_data = klvs[-1][2] + klvs[-1][3] if klvs else base
    if end_of_data != len(data):
        rep.error("6.3", "file does not end on a KLV boundary (%d trailing bytes)" % (len(data) - end_of_data))

    for idx, (pos, key, vpos, length) in enumerate(klvs):
        if key[:13] == PARTITION_PREFIX and key[13] in (2, 3, 4):
            try:
                p = parse_partition(key, data[vpos : vpos + length])
            except struct.error as e:
                raise NotMXF("Partition Pack: %s" % e)
            p["offset"] = pos - base
            p["base"] = base
            p["klv_index"] = idx
            partitions.append(p)
        elif key == RIP_KEY:
            if length < 4:
                raise NotMXF("Random Index Pack of %d bytes" % length)
            rip = (pos - base, data[vpos : vpos + length], vpos + length - pos)
        elif key == PREFACE_KEY:
            try:
                preface_seen.append((len(partitions) - 1, dict(parse_set_items(key, data[vpos : vpos + length]))))
            except ValueError as e:
                rep.error("A.2", "Preface in %s partition: %s" % (KIND_NAMES[partitions[-1]["kind"]], e))

    if not partitions:
        raise NotMXF("no Partition Packs")

    header = partitions[0]
    footer = partitions[-1] if partitions[-1]["kind"] == 4 else None
    file_major, file_minor = header["major"], header["minor"]

    index_segments = check_partition_packs(rep, partitions, klvs, data, interleave)
    check_partitions(rep, partitions, klvs, data, base, index_segments)
    check_repetitions(rep, partitions, data)

    # 9.2 to A.5 and 6.8: the Header Metadata of the first closed partition that has it; an open one is not final (6.2.3)
    final = next((p for p in partitions if p["hm"] and p["status"] in (2, 4)), header)
    header_hm = final["hm"]
    sets = check_header_metadata(rep, header_hm, data, "%s partition at %d" % (KIND_NAMES[final["kind"]], final["offset"]))
    ul_tags = primer_map(header_hm, data)
    check_sets(rep, sets, header_hm, data, ul_tags, partitions, rip is not None)
    check_st410(rep, partitions, sets, ul_tags, klvs, data)
    check_descriptors(rep, sets)
    check_mca_keys(rep, header_hm)
    check_mca(rep, sets, ul_tags)
    check_adm(rep, sets, ul_tags, partitions, klvs, data, index_segments)
    iab = check_iab(rep, header_hm, data, sets, ul_tags, partitions, klvs, index_segments)
    if dcinema or iab["dci"]:
        check_st429_3(rep, partitions, sets, klvs, rip is not None, interleave.encrypted, data)
        check_st429_20(rep, partitions, sets, klvs, ul_tags, header_hm, data)
    check_st429_6(rep, interleave.encrypted, interleave.encrypted_bad, sets, ul_tags, partitions, interleave.plain, data,
                  {INTEGRITY_KEY_ID: (INTEGRITY_KEY, None), **(keys or {})})
    if imf_adm:
        check_imf_adm(rep, sets, ul_tags, partitions, klvs, data)
    first_preface = preface_seen[0][1] if preface_seen else None
    check_package_hierarchy(rep, sets, header["op"], (partitions, index_segments, first_preface, base, rip is not None))

    check_index_streams(rep, index_segments)
    headers = essence_containers(sets, ul_tags)
    constrained = constrained_containers(rep, sets, headers)
    interleave.finish(constrained)
    check_track_numbers(rep, sets, interleave.state)

    check_partition_roles(rep, partitions, header, footer)

    # 379-1 section 8 and ST 378 7.1: Essence Container labels
    all_ecs = set()
    for p in partitions:
        all_ecs.update(p["ecs"])
    for ec in sorted(e for e in all_ecs if len(e) == 16):
        if ec[8:12] == ESSENCE_ITEM_DESIGNATOR and ec[:7] != OP_GENERIC_PREFIX:
            rep.error("379-1:8", "Essence Container label %s does not start with the Table 3 bytes 1 to 7" % ec.hex())
        if ec[8:12] == ESSENCE_ITEM_DESIGNATOR and (ec[12] != 0x02 or not 1 <= ec[13] <= 0x7F):
            rep.error("379-1:8", "Essence Container label %s: byte 13 is %02xh (shall be 02h), byte 14 is %02xh" % (ec.hex(), ec[12], ec[13]))
    containers = content_packages(klvs, partitions)
    check_index_offsets(rep, containers, index_segments)
    check_st12(rep, sets, containers, data)
    check_index(rep, sets, ul_tags, partitions, headers, containers, index_segments, data)
    if imf or imf_adm or iab["imf"]:
        check_imf(rep, partitions, sets, ul_tags, klvs, containers, headers, index_segments, interleave.encrypted, base, rip is not None, imf_adm)
    check_containers(rep, headers, constrained, containers, index_segments, data)
    check_wave(rep, sets, ul_tags, all_ecs, containers, headers, track_descriptors(sets), header_hm, data)
    d10_statuses = check_tech3250(rep, sets, containers, headers, track_descriptors(sets), data)
    check_dolby_e_bursts(rep, sets, check_bursts(rep, containers, headers, track_descriptors(sets), d10_statuses, data))
    check_mpeg(rep, sets, all_ecs, interleave.stats, index_segments, ul_tags)
    check_avc(rep, sets, ul_tags, all_ecs, containers, index_segments, data)
    mpeg_streams = check_mpeg2(rep, sets, containers, index_segments, ul_tags, data)
    check_vc3(rep, sets, all_ecs, interleave.stats, index_segments, (klvs, partitions, data))
    if profile is not None:
        rdd9 = rdd9 or wants_rdd9(profile)
    if rdd9:
        check_rdd9(rep, partitions, sets, ul_tags, interleave.state, interleave.stats, all_ecs,
                   rip is not None, index_segments, klvs, data, containers, mpeg_streams)
    if rdd32:
        check_rdd32(rep, partitions, sets, interleave.state, interleave.stats, all_ecs, rip is not None,
                    index_segments, klvs, data, base, ul_tags, containers)
    is_op1a = header["op"][12:14] == b"\x01\x01"
    if is_op1a:
        check_op1a_qualifiers(rep, header["op"], sets, interleave.state)
    elif is_generalized(header["op"]) and not header["op"][14] & 0x04:
        check_stream_file(rep, "8.3", sets, interleave.state)
    for kind, items in sets:
        ec = items.get(0x3004)
        if is_op1a and ec is not None and len(ec) == 16 and ec not in all_ecs:
            rep.error("378:7.1", "Descriptor Essence Container label %s is not in the Partition Pack EssenceContainers" % ec.hex())

    if profile is not None:
        check_profile(rep, profile, sets, header["op"], sorted({p["kag"] for p in partitions}))
        check_profile_essence(rep, profile, sets, klvs, data)
        check_file_name(rep, profile, path)
    check_dolby_e(rep, profile, sets, klvs, data)
    if rdd57:
        if iab["dci"]:
            check_rdd57(rep, iab["frames"])
        else:
            rep.error("rdd57:6.1", "not an ST 429-18 Immersive Audio Track File")
        rep.not_read("RDD 57", "the Composition Playlist (dcp_iab_check.py reads it)")
    if cinema_profile is not None:
        check_cinema_profile(rep, cinema_profile, iab, sorted({p["kag"] for p in partitions}))

    if loudness is not None:
        check_mixes(rep, *loudness, sets, klvs, data)
    elif profile is not None and profile["loudness"] is not None:
        check_profile_mixes(rep, meter, profile["loudness"], sets, klvs, data)

    if inspect is not None:
        inspect(sets=sets, ul_tags=ul_tags, containers=containers, headers=headers, iab=iab, encrypted=interleave.encrypted, data=data)
    check_prefaces(rep, preface_seen, partitions, header, is_op1a)
    check_rip(rep, rip, partitions, base, len(data))

    summary = {
        "version": "%d.%d" % (file_major, file_minor),
        "partitions": ["%s/%s@%d" % (KIND_NAMES[p["kind"]], STATUS_NAMES.get(p["status"], "generic stream" if p["status"] == GENERIC_STREAM_STATUS else "?"), p["offset"]) for p in partitions],
        "op": header["op"].hex("."),
        "kag": sorted({p["kag"] for p in partitions}),
        "verdicts": verdicts(rep.items, header["op"], [ec for ec in all_ecs if len(ec) == 16], rep.unread, rep.departures),
    }
    return rep, summary


def main(argv):
    args = argv[1:]
    profile = None
    if args.count("--profile") > 1:
        print("--profile is given once", file=sys.stderr)
        return 2
    if "--profile" in args:
        at = args.index("--profile")
        if at + 1 >= len(args):
            print("--profile takes a profile name", file=sys.stderr)
            return 2
        try:
            profile = load_profile(args[at + 1])
        except (OSError, ValueError) as e:
            print("--profile: %s" % e, file=sys.stderr)
            return 2
        del args[at : at + 2]
    cinema_profile = None
    table = None
    for flag in ("--cinema-profile", "--cinema-table"):
        if args.count(flag) > 1:
            print("%s is given once" % flag, file=sys.stderr)
            return 2
        if flag in args:
            at = args.index(flag)
            if at + 1 >= len(args):
                print("%s takes a value" % flag, file=sys.stderr)
                return 2
            if flag == "--cinema-table":
                table = args[at + 1]
            else:
                cinema_profile = args[at + 1]
            del args[at : at + 2]
    if cinema_profile is not None:
        try:
            cinema_profile = load_cinema_profile(cinema_profile, table)
        except (OSError, ValueError) as e:
            print("--cinema-profile: %s" % e, file=sys.stderr)
            return 2
    elif table is not None:
        print("--cinema-table needs --cinema-profile", file=sys.stderr)
        return 2
    values = {}
    for flag in ("--loudness", "--bmxloudness", "--keys"):
        if flag in args:
            at = args.index(flag)
            if args.count(flag) > 1 or at + 1 >= len(args):
                print("%s is given once, with a value" % flag, file=sys.stderr)
                return 2
            values[flag] = args[at + 1]
            del args[at : at + 2]
    loudness = None
    profile_mixes = profile is not None and profile["loudness"] is not None
    program = shutil.which(values.get("--bmxloudness", "bmxloudness")) if "--loudness" in values or profile_mixes else None
    if "--loudness" in values:
        if program is None:
            print("--loudness: no bmxloudness program; build it with -DBMX_BUILD_EBU_R128=ON and give it with --bmxloudness", file=sys.stderr)
            return 2
        if profile is not None and is_wave(profile):
            print("--loudness takes MXF files, the profile is for WAVE files", file=sys.stderr)
            return 2
        try:
            loudness = [program], parse_mixes(values["--loudness"])
        except ValueError as e:
            print("--loudness: %s" % e, file=sys.stderr)
            return 2
    elif "--bmxloudness" in values and program is None:
        print("--bmxloudness: no such program" if profile_mixes else "--bmxloudness needs --loudness, or a profile that names the mixes",
              file=sys.stderr)
        return 2
    keys = None
    if "--keys" in values:
        try:
            keys = read_keys(values["--keys"])
        except (OSError, ValueError) as e:
            print("--keys: %s" % e, file=sys.stderr)
            return 2
    rdd9 = "--rdd9" in args
    rdd32 = "--rdd32" in args
    imf = "--imf" in args
    imf_adm = "--imf-adm" in args
    dcinema = "--dcinema" in args
    rdd57 = "--rdd57" in args
    paths = [a for a in args if a not in ("--rdd9", "--rdd32", "--rdd57", "--imf", "--imf-adm", "--dcinema")]
    if not paths:
        print("usage: mxf_smpte_check.py [--rdd9] [--rdd32] [--rdd57] [--imf] [--imf-adm] [--dcinema] [--profile NAME] [--cinema-profile NAME --cinema-table FILE] [--loudness CHANNELS [--bmxloudness FILE]] [--keys FILE] FILE.mxf [...]", file=sys.stderr)
        return 2
    worst = 0
    for path in paths:
        try:
            if profile is not None and is_wave(profile):
                rep, summary = check_wave_profile(Report(), profile, path), None
            else:
                rep, summary = check(path, rdd9=rdd9, rdd32=rdd32, imf=imf, imf_adm=imf_adm, profile=profile, dcinema=dcinema, cinema_profile=cinema_profile, loudness=loudness, keys=keys, rdd57=rdd57, meter=[program] if program else None)
        except OSError as e:
            print("%s: %s" % (path, e))
            worst = max(worst, 2)
            continue
        except (NotMXF, NotWave) as e:
            print("== %s\n   not %s: %s" % (path, "MXF" if isinstance(e, NotMXF) else "WAVE", e))
            worst = max(worst, 2)
            continue
        except ToolFailed as e:
            print("== %s\n   loudness: %s" % (path, e))
            worst = max(worst, 2)
            continue
        except Exception as e:  # checker bug: never report PASS or FAIL for the file
            print("== %s\n   internal error: %s: %s" % (path, type(e).__name__, e))
            worst = max(worst, 3)
            continue
        print("== %s" % path)
        if summary:
            print("   version %s, OP %s, KAG %s" % (summary["version"], summary["op"], summary["kag"]))
            print("   partitions: %s" % ", ".join(summary["partitions"]))
        for level, clause, text in rep.items:
            print("   %-5s %s %s: %s" % (level, standard_of(clause), clause, text))
        if summary:
            for document, text in summary["verdicts"]:
                print("   %s: %s" % (document, text))
        if profile is not None:
            mismatches = sum(1 for level, clause, _ in rep.items if level == "ERROR" and clause == "profile:%s" % profile["profile"])
            print("   profile %s: %s" % (profile["profile"], "%d mismatches against the table" % mismatches if mismatches
                                        else "no mismatch found against the table (not a certificate)"))
        if cinema_profile is not None:
            clause = "profile:%s" % cinema_profile["profile"]
            mismatches = sum(1 for level, c, _ in rep.items if level == "ERROR" and c == clause)
            print("   cinema profile %s: %s" % (cinema_profile["profile"], "%d mismatches against the table" % mismatches if mismatches
                                                else "no mismatch found against the table (not a certificate)"))
        print("   result: %s" % ("PASS" if rep.errors() == 0 else "FAIL (%d errors)" % rep.errors()))
        if rep.errors():
            worst = max(worst, 1)
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv))
