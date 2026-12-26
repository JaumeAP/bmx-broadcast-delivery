# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 2131:2026 (RIFF Chunks and ADM metadata in MXF) checks of mxf_smpte_check.py.

The ST 2131 sets are registered under 0d010101.010181xx; check_header_metadata gives them the set kind 81xxh.
Their Items use dynamic Local Tags, so every Item is found through the Primer Pack.
"""

import hashlib
import re
import struct

from mxf_bs2088 import XML_CHUNKS, XmlChunk, rule_faults
from mxf_klv import *  # noqa: F401,F403
from mxf_mca import (KIND_GROUP_OF_SOUNDFIELD_GROUPS, _Items, _owners, _ul, _ul_key, _utf16, UL_DICTIONARY_ID,
                     UL_GROUP_OF_SOUNDFIELD_GROUPS_LINK, UL_LINK_ID, UL_TAG_SYMBOL)
from mxf_st377_41 import vocabulary_faults
from mxf_st429_17 import xml_faults
from mxf_structure import batch_refs

KIND_RIFF_DEFINITION = 0x810D  # Table 2
KIND_ADM_CHNA = 0x810E  # Table 6
KIND_ADM_CHANNEL_MAPPING = 0x810F  # Table 8
KIND_RIFF_REFERENCES = 0x8110  # Table 4
KIND_ADM_AUDIO_METADATA = 0x8111  # Table 10
KIND_ADM_SOUNDFIELD_GROUP = 0x8112  # Table 15
ADM_KINDS = (KIND_RIFF_DEFINITION, KIND_ADM_CHNA, KIND_ADM_CHANNEL_MAPPING, KIND_RIFF_REFERENCES,
             KIND_ADM_AUDIO_METADATA, KIND_ADM_SOUNDFIELD_GROUP)
KIND_MULTIPLE_DESCRIPTOR = 0x44
SOUND_DESCRIPTOR_KINDS = (0x42, 0x47, 0x48)  # Generic Sound, AES3, Wave Audio Essence Descriptors

UL_RIFF_STREAM_ID = _ul("060e2b34.0101010e.04020308.01000000")
UL_RIFF_CHUNK_ID = _ul("060e2b34.0101010e.04020308.02000000")
UL_RIFF_CHUNK_UUID = _ul("060e2b34.0101010e.04020308.03000000")
UL_RIFF_CHUNK_SHA1 = _ul("060e2b34.0101010e.04020308.04000000")
UL_RIFF_STREAM_IDS = _ul("060e2b34.0101010e.04020308.06000000")
UL_NUM_LOCAL_CHANNELS = _ul("060e2b34.0101010e.04020309.01000000")
UL_NUM_TRACK_UIDS = _ul("060e2b34.0101010e.04020309.02000000")
UL_CHANNEL_MAPPINGS = _ul("060e2b34.0101010e.04020309.03000000")
UL_LOCAL_CHANNEL_ID = _ul("060e2b34.0101010e.04020309.04000000")
UL_TRACK_UID = _ul("060e2b34.0101010e.04020309.05000000")
UL_TRACK_CHANNEL_FORMAT_ID = _ul("060e2b34.0101010e.04020309.06000000")
UL_PACK_FORMAT_ID = _ul("060e2b34.0101010e.04020309.07000000")
UL_STREAM_ID_LINK1 = _ul("060e2b34.0101010e.0402030a.01000000")
UL_PROFILE_LEVELS = _ul("060e2b34.0101010e.0402030a.02000000")
UL_STREAM_ID_LINK2 = _ul("060e2b34.0101010e.0402030b.01000000")
UL_TAG_NAME = _ul("060e2b34.0101010e.01030701.03000000")
UL_CHANNEL_ASSIGNMENT = _ul("060e2b34.0101010e.04020101.05000000")

GENERIC_STREAM_DATA_KEY = _ul("060e2b34.0101010c.0d010509.01000000")  # 6.2
ADM_SOUNDFIELD_LABEL = _ul("060e2b34.0401010d.03020223.00000000")  # Table 19
ADM_FRAMEWORK_LABEL = _ul("060e2b34.0401010d.04020210.05010000")  # Table 21
PROFILE_LEVEL_NODE = _ul("060e2b34.0401010d.04020211.00000000")  # Table 12
FORBIDDEN_CHUNKS = (b"BW64", b"ds64", b"JUNK", b"chna")  # 7.2
GROUP_OF_GROUPS_LABEL = bytes.fromhex("030203")  # bytes 9 to 11 of the Group of Soundfield Groups labels

# chna formats of ITU-R BS.2088: UID, trackRef (audioTrackFormatID or audioChannelFormatID with suffix _00), packRef
RE_TRACK_UID = re.compile(r"^ATU_[0-9a-fA-F]{8}$")
RE_TRACK_REF = re.compile(r"^(AT_[0-9a-fA-F]{8}_[0-9a-fA-F]{2}|AC_[0-9a-fA-F]{8}_00)$")
RE_PACK_REF = re.compile(r"^AP_[0-9a-fA-F]{8}$")


def _uint(value, size):
    if value is None or len(value) != size:
        return None
    return int.from_bytes(bytes(value), "big")


def _array(value, size):
    """Array or Batch (8-byte header) of size-byte entries. None when malformed."""
    if value is None or len(value) < 8:
        return None
    count, item = struct.unpack(">II", value[:8])
    if item != size or len(value) != 8 + size * count:
        return None
    return [bytes(value[8 + size * i : 8 + size * (i + 1)]) for i in range(count)]


def _generic_streams(rep, partitions, klvs, data):
    """6.2: Generic Stream Partitions (ST 410) by BodySID -> list of (partition, payload or None)."""
    streams = {}
    for n, p in enumerate(partitions):
        if p["kind"] != 3 or p["status"] != GENERIC_STREAM_STATUS:
            continue
        tag = "Generic Stream Partition at %d" % p["offset"]
        stop = partitions[n + 1]["klv_index"] if n + 1 < len(partitions) else len(klvs)
        part_klvs = [k for k in klvs[p["klv_index"] + 1 : stop] if k[1] != RIP_KEY]
        payload = None
        if not part_klvs:
            rep.error("2131:6.2", "%s: no Generic Stream Data Element" % tag)
        elif _ul_key(part_klvs[0][1]) == _ul_key(GENERIC_STREAM_DATA_KEY):
            payload = data[part_klvs[0][2] : part_klvs[0][2] + part_klvs[0][3]]
            extra = [k for k in part_klvs[1:] if not is_fill(k[1])]
            if extra:
                rep.error("2131:6.2", "%s: %d KLVs after the Generic Stream Data Element, the payload shall be one Data Element" % (tag, len(extra)))
        elif is_fill(part_klvs[0][1]) and any(_ul_key(k[1]) == _ul_key(GENERIC_STREAM_DATA_KEY) for k in part_klvs):
            rep.error("2131:6.2", "%s: KLV Fill between the Partition Pack and the Generic Stream Data Element" % tag)
        else:
            payload = False  # another kind of Generic Stream
        streams.setdefault(p["body_sid"], []).append((p, payload))
    return streams


def check_adm(rep, sets, ul_tags, partitions, klvs, data, index_segments):
    """ST 2131 6 to 11 on the RIFF Chunk and ADM sets of the Header Metadata and their Generic Streams."""
    streams = _generic_streams(rep, partitions, klvs, data)
    adm = [(kind, items) for kind, items in sets if kind in ADM_KINDS]
    riff_streams = {sid: s for sid, s in streams.items() if any(payload is not None and payload is not False for _, payload in s)}
    # A Generic Stream is a RIFF chunk only where ST 2131 sets say so: the IAB mapping of ST 2067-201 keeps its own
    # Generic Streams in a file without any RIFF Chunk or ADM set.
    if not adm:
        return
    at = [n for n, p in enumerate(partitions) if p["status"] == GENERIC_STREAM_STATUS]
    if at and at[-1] - at[0] >= len(at):
        rep.warn("2131:6.2", "the %d Generic Stream Partitions are not next to each other, should be" % len(at))
    rep.info("2131:6.1", "%d ST 2131 sets, %d RIFF Chunk Generic Streams: ST 2131 applies" % (len(adm), len(riff_streams)))

    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    owners = _owners(sets, by_uid, ul_tags)
    top_descriptors = {}  # Source Package UID -> Essence Descriptor UID it references directly
    package_of = {}  # Essence Descriptor UID (incl. those in a Multiple Descriptor) -> Source Package UID
    for kind, items in sets:
        if kind == KIND_SOURCE_PACKAGE and 0x4701 in items and 0x4401 in items:
            top_descriptors[items[0x4401]] = items[0x4701]
            package_of[items[0x4701]] = items[0x4401]
            top = by_uid.get(items[0x4701])
            if top is not None and 0x3F01 in top[1]:
                for ref in batch_refs(top[1][0x3F01]) or []:
                    package_of[ref] = items[0x4401]

    def kind_of(uid):
        return by_uid.get(uid, (None, None))[0]

    def place(raw):
        """[(descriptor UID, Package UID)] owning this sub descriptor."""
        return owners.get(raw.get(0x3C0A), [])

    documents = {}  # Stream ID -> XmlChunk
    defs = _check_definitions(rep, adm, ul_tags, place, top_descriptors, streams, index_segments, documents)
    refs = _check_references(rep, adm, ul_tags, place, kind_of, defs, streams, documents)
    _check_chna(rep, adm, ul_tags, place, kind_of, by_uid)
    metas = _check_audio_metadata(rep, adm, ul_tags, place, defs)
    _check_soundfield_groups(rep, adm, ul_tags, place, kind_of, defs, metas, refs, sets, package_of)

    for sid in riff_streams:
        if not any(sid in pkg_defs for pkg_defs in defs.values()):
            rep.error("2131:6.1", "RIFF Chunk Generic Stream (BodySID %d) is described by no RIFFChunkDefinitionSubDescriptor" % sid)


def _check_definitions(rep, adm, ul_tags, place, top_descriptors, streams, index_segments, documents):
    """6.2, 6.3, 7.2: RIFFChunkDefinitionSubDescriptor. Adds its XML Chunk to documents. Returns {Package UID: {Stream ID: (chunk ID, descriptor UID)}}."""
    defs = {}
    uuids = {}
    indexed = {seg["body_sid"] for _, seg in index_segments if seg.get("body_sid") is not None}
    for kind, raw in adm:
        if kind != KIND_RIFF_DEFINITION:
            continue
        items = _Items(raw, ul_tags)
        sid = _uint(items.get(UL_RIFF_STREAM_ID), 4)
        chunk = items.get(UL_RIFF_CHUNK_ID)
        where = "RIFFChunkDefinitionSubDescriptor %s" % (sid if sid is not None else "?")
        if sid is None:
            rep.error("2131:6.3", "%s: RIFFChunkStreamID missing or not UInt32" % where)
        if chunk is None or len(chunk) != 4 or any(b > 0x7F for b in bytes(chunk)):
            rep.error("2131:6.3", "%s: RIFFChunkID missing or not 4 ISO 7-bit characters" % where)
            chunk = None
        else:
            chunk = bytes(chunk)
            where = "%s (%s)" % (where, chunk.decode("ascii", "replace"))
            if chunk in FORBIDDEN_CHUNKS:
                rep.error("2131:7.2", "%s: BW64 Chunk <%s> shall not be mapped" % (where, chunk.decode("ascii", "replace")))
        uuid = items.get(UL_RIFF_CHUNK_UUID)
        if uuid is not None and len(uuid) != 16:
            rep.error("2131:6.3", "%s: RIFFChunkUUID is %d bytes, shall be 16" % (where, len(uuid)))
        sha1 = items.get(UL_RIFF_CHUNK_SHA1)
        if sha1 is not None and len(sha1) != 20:
            rep.error("2131:6.3", "%s: RIFFChunkHashSHA1 is %d bytes, shall be 20" % (where, len(sha1)))
            sha1 = None
        owner = place(raw)
        if not owner:
            rep.error("2131:6.3", "%s is not referenced by a File Descriptor's SubDescriptors" % where)
        for desc, pkg in owner:
            if pkg is None or top_descriptors.get(pkg) != desc:
                rep.error("2131:6.3", "%s: the referencing File Descriptor is not the one the File Package references directly" % where)
            if pkg is None or sid is None:
                continue
            pkg_defs = defs.setdefault(pkg, {})
            if sid in pkg_defs:
                rep.error("2131:6.3", "%s: a second RIFFChunkDefinitionSubDescriptor for Stream ID %d (one per RIFF Chunk)" % (where, sid))
            pkg_defs[sid] = (chunk, desc)
            if uuid is not None and len(uuid) == 16:
                if bytes(uuid) in uuids.setdefault(pkg, set()):
                    rep.error("2131:6.3", "%s: RIFFChunkUUID %s used twice in one File Package" % (where, bytes(uuid).hex()))
                uuids[pkg].add(bytes(uuid))
        if sid is None:
            continue
        stream = streams.get(sid, [])
        if not stream:
            rep.error("2131:6.2", "%s: no Generic Stream Partition with BodySID %d" % (where, sid))
            continue
        if len(stream) > 1:
            rep.error("2131:6.2", "%s: %d Generic Stream Partitions with BodySID %d, shall be one" % (where, len(stream), sid))
        p, payload = stream[0]
        if payload is False:
            rep.error("2131:6.2", "%s: Generic Stream %d does not carry a Generic Stream Data Element %s" % (where, sid, GENERIC_STREAM_DATA_KEY.hex()))
            continue
        if sid in indexed or p["index_sid"] != 0:
            rep.error("2131:6.2", "%s: the Generic Stream shall not be indexed" % where)
        if payload is None:
            continue
        if sha1 is not None and hashlib.sha1(payload).digest() != bytes(sha1):
            rep.error("2131:6.3", "%s: RIFFChunkHashSHA1 does not match the Generic Stream Payload" % where)
        if chunk in XML_CHUNKS:
            document = documents[sid] = XmlChunk(chunk, bytes(payload))
            for fault in document.faults:
                rep.error("2131:7.2", "%s: %s (ITU-R BS.2088 5 to 7)" % (where, fault))
            if document.unread:
                rep.warn("2131:7.2", "%s: %s" % (where, document.unread))
            if any(b"loudnessMetadata" in text for text in document.texts):
                rep.not_read("EBU R 128", "the loudness that the ADM metadata states")
            if any(b"audioMXFLookUp" in text for text in document.texts):
                rep.error("2131:7.2", "%s: ADM metadata includes the audioMXFLookUp element" % where)
    return defs


def _check_references(rep, adm, ul_tags, place, kind_of, defs, streams, documents):
    """6.1, 6.4, 7.2: RIFFChunkReferencesSubDescriptor. Returns {descriptor UID: set of Stream IDs}."""
    refs = {}
    referenced = set()
    for kind, raw in adm:
        if kind != KIND_RIFF_REFERENCES:
            continue
        items = _Items(raw, ul_tags)
        where = "RIFFChunkReferencesSubDescriptor"
        ids = _array(items.get(UL_RIFF_STREAM_IDS), 4)
        if ids is None:
            rep.error("2131:6.4", "%s: RIFFChunkStreamIDsArray missing or not a UInt32 array" % where)
            ids = []
        ids = [int.from_bytes(i, "big") for i in ids]
        if len(set(ids)) != len(ids):
            rep.error("2131:6.4", "%s: RIFFChunkStreamIDsArray has duplicate values" % where)
        owner = place(raw)
        if not owner:
            rep.error("2131:6.4", "%s is not referenced by a File Descriptor's SubDescriptors" % where)
        for desc, pkg in owner:
            if kind_of(desc) not in SOUND_DESCRIPTOR_KINDS:
                rep.error("2131:6.4", "%s is referenced by a File Descriptor (kind %02xh) that is not a Sound Track's" % (where, kind_of(desc) or 0))
            if desc in refs:
                rep.error("2131:6.4", "%s: a File Descriptor references more than one RIFFChunkReferencesSubDescriptor" % where)
            refs.setdefault(desc, set()).update(ids)
            pkg_defs = defs.get(pkg, {})
            chunks = []
            for sid in ids:
                referenced.add((pkg, sid))
                if sid not in pkg_defs:
                    rep.error("2131:6.4", "%s: Stream ID %d matches no RIFFChunkDefinitionSubDescriptor of the same File Package" % (where, sid))
                else:
                    chunks.append(pkg_defs[sid][0])
            if any(c in XML_CHUNKS for c in chunks):
                rep.info("2131:7.2", "%s references an <axml>, <bxml> or <sxml> Chunk: the ITU-R BS.2088 Rules for XML Chunks apply" % where)
                for shall, fault in rule_faults([documents[sid] for sid in dict.fromkeys(ids) if sid in pkg_defs and sid in documents]):
                    (rep.error if shall else rep.warn)("2131:7.2", "%s: %s of ITU-R BS.2088 9" % (where, fault))
            faults = standard_constraint_faults([(c, streams.get(sid)) for c, sid in zip(chunks, ids)], sum(1 for k, r in adm if k == KIND_ADM_CHNA and desc in [d for d, _ in place(r)]))
            rep.info("2131:11.2", "Sound Track with the Standard ADM Constraints: %s" % (faults[0] if faults else "yes"))
    for pkg, pkg_defs in defs.items():
        for sid, (chunk, _) in pkg_defs.items():
            if (pkg, sid) not in referenced:
                rep.error("2131:6.1", "RIFF Chunk with Stream ID %d is referenced by no RIFFChunkReferencesSubDescriptor" % sid)
    return refs


def standard_constraint_faults(chunks, chna_count):
    """11.2, an optional configuration: what a Sound Track lacks for it. chunks: [(chunk ID, Generic Stream partitions)] of its
    references; chna_count: its ADM_CHNASubDescriptors."""
    faults = []
    if chna_count != 1:
        faults.append("the Sound Track references %d ADM_CHNASubDescriptors, shall be one" % chna_count)
    names = [name for name, _ in chunks]
    if names.count(b"axml") != 1 or b"bxml" in names or b"sxml" in names:
        faults.append("the Sound Track references %d <axml> Chunks and %s <bxml> or <sxml>, shall be one <axml> and none" % (
            names.count(b"axml"), "some" if b"bxml" in names or b"sxml" in names else "no"))
    for name, stream in chunks:
        if name == b"axml" and stream and stream[0][1]:
            root, shall, _ = xml_faults(bytes(stream[0][1]).rstrip(b"\0"))
            faults += ["the <axml> XML document %s" % f for f in shall]
            formats = adm_formats(root)
            if root is not None and len(formats) != 1:
                faults.append("the <axml> XML document has %d audioFormatExtended elements, shall have one" % len(formats))
    return faults


def adm_formats(root):
    """The audioFormatExtended elements of an XML document."""
    return [e for e in root.iter() if e.tag.rsplit("}", 1)[-1] == "audioFormatExtended"] if root is not None else []


def _check_chna(rep, adm, ul_tags, place, kind_of, by_uid):
    """8.2, 8.3, 8.4: ADM_CHNASubDescriptor and its ADMChannelMapping sets."""
    per_descriptor = {}
    for kind, raw in adm:
        if kind != KIND_ADM_CHNA:
            continue
        items = _Items(raw, ul_tags)
        where = "ADM_CHNASubDescriptor"
        n_local = _uint(items.get(UL_NUM_LOCAL_CHANNELS), 2)
        n_uids = _uint(items.get(UL_NUM_TRACK_UIDS), 2)
        if n_local is None:
            rep.error("2131:8.2", "%s: NumLocalChannels missing or not UInt16" % where)
        if n_uids is None:
            rep.error("2131:8.2", "%s: NumADMAudioTrackUIDs missing or not UInt16" % where)
        value = items.get(UL_CHANNEL_MAPPINGS)
        mappings = batch_refs(value) if value is not None else None
        if mappings is None:
            rep.error("2131:8.2", "%s: ADMChannelMappingsArray missing or not a strong reference array" % where)
            mappings = []
        elif not mappings:
            rep.error("2131:8.2", "%s: ADMChannelMappingsArray shall contain at least one entry" % where)
        channel_count = None
        for desc, _ in place(raw):
            if kind_of(desc) not in SOUND_DESCRIPTOR_KINDS:
                rep.error("2131:8.2", "%s is referenced by a File Descriptor (kind %02xh) that is not a Sound Track's" % (where, kind_of(desc) or 0))
            per_descriptor[desc] = per_descriptor.get(desc, 0) + 1
            if per_descriptor[desc] == 2:
                rep.error("2131:8.2", "%s: a File Descriptor references more than one ADM_CHNASubDescriptor" % where)
            count = by_uid.get(desc, (None, {}))[1].get(0x3D07)
            if count is not None and len(count) == 4:
                channel_count = struct.unpack(">I", count)[0]
        if not place(raw):
            rep.error("2131:8.2", "%s is not referenced by a File Descriptor's SubDescriptors" % where)

        channels, uids = set(), set()
        for ref in mappings:
            entry = by_uid.get(ref)
            if entry is None or entry[0] != KIND_ADM_CHANNEL_MAPPING:
                rep.error("2131:8.2", "%s: ADMChannelMappingsArray entry %s is not an ADMChannelMapping" % (where, ref.hex()))
                continue
            m = _Items(entry[1], ul_tags)
            channel = _uint(m.get(UL_LOCAL_CHANNEL_ID), 4)
            uid = m.get(UL_TRACK_UID)
            track_ref = m.get(UL_TRACK_CHANNEL_FORMAT_ID)
            pack_ref = m.get(UL_PACK_FORMAT_ID)
            uid = _utf16(uid) if uid is not None else None
            mwhere = "ADMChannelMapping %s" % (uid or "?")
            if channel is None:
                rep.error("2131:8.3", "%s: LocalChannelID missing or not UInt32" % mwhere)
            elif channel == 0 or (channel_count is not None and channel > channel_count):
                rep.error("2131:8.3", "%s: LocalChannelID %d is not a channel of the Sound Track (1..%s, ST 377-1 B.23)" % (mwhere, channel, channel_count or "?"))
            else:
                channels.add(channel)
            if not uid:
                rep.error("2131:8.3", "%s: ADMAudioTrackUID missing or null" % mwhere)
            else:
                if uid in uids:
                    rep.error("2131:8.3", "%s: ADMAudioTrackUID is not unique within the ADMChannelMappingsArray" % mwhere)
                uids.add(uid)
                if not RE_TRACK_UID.match(uid):
                    rep.error("2131:8.3", "%s: ADMAudioTrackUID is not formatted as the chna UID (ATU_xxxxxxxx)" % mwhere)
            track_ref = _utf16(track_ref) if track_ref is not None else None
            if not track_ref:
                rep.error("2131:8.3", "%s: ADMAudioTrackChannelFormatID missing or null" % mwhere)
            elif not RE_TRACK_REF.match(track_ref):
                rep.error("2131:8.3", "%s: ADMAudioTrackChannelFormatID %r is not formatted as the chna trackRef" % (mwhere, track_ref))
            if pack_ref is not None:
                pack_ref = _utf16(pack_ref)
                if not pack_ref or not RE_PACK_REF.match(pack_ref):
                    rep.error("2131:8.3", "%s: ADMAudioPackFormatID %r is not formatted as the chna packRef (absent when not required)" % (mwhere, pack_ref))
        # 8.4 (informative): consequences of 8.2 and 8.3
        if n_uids is not None and n_uids != len(mappings):
            rep.error("2131:8.4", "%s: NumADMAudioTrackUIDs %d, ADMChannelMappingsArray has %d entries" % (where, n_uids, len(mappings)))
        if n_local is not None:
            if n_local == 0:
                rep.error("2131:8.4", "%s: NumLocalChannels is 0" % where)
            elif mappings and n_local != len(channels):
                rep.error("2131:8.4", "%s: NumLocalChannels %d, the mappings reference %d channels" % (where, n_local, len(channels)))
            if channel_count is not None and n_local > channel_count:
                rep.error("2131:8.4", "%s: NumLocalChannels %d exceeds the Sound Track's %d channels" % (where, n_local, channel_count))
            if n_uids is not None and n_uids < n_local:
                rep.error("2131:8.4", "%s: NumADMAudioTrackUIDs %d is less than NumLocalChannels %d" % (where, n_uids, n_local))


def _check_audio_metadata(rep, adm, ul_tags, place, defs):
    """9.1, 9.2, 9.3: ADMAudioMetadataSubDescriptor. Returns {Package UID: set of Stream IDs}."""
    metas = {}
    for kind, raw in adm:
        if kind != KIND_ADM_AUDIO_METADATA:
            continue
        items = _Items(raw, ul_tags)
        sid = _uint(items.get(UL_STREAM_ID_LINK1), 4)
        where = "ADMAudioMetadataSubDescriptor %s" % (sid if sid is not None else "?")
        if sid is None:
            rep.error("2131:9.2", "%s: RIFFChunkStreamID_link1 missing or not UInt32" % where)
        batch = items.get(UL_PROFILE_LEVELS)
        if batch is not None:
            labels = _array(batch, 16)
            if labels is None:
                rep.error("2131:9.2", "%s: ADMProfileLevelULBatch is not a batch of 16-byte ULs" % where)
            for label in labels or []:
                if label[:4] != b"\x06\x0e\x2b\x34":
                    rep.error("2131:9.2", "%s: ADMProfileLevelULBatch entry %s is not a UL" % (where, label.hex()))
                elif _ul_key(label)[:11] != _ul_key(PROFILE_LEVEL_NODE)[:11]:
                    rep.warn("2131:9.3", "%s: Profile and Level label %s is not under the ADMAudioMetadataProfilesLevels node" % (where, label.hex()))
        owner = place(raw)
        if not owner:
            rep.error("2131:9.2", "%s is not referenced by a File Descriptor's SubDescriptors" % where)
        for desc, pkg in owner:
            if sid is None:
                continue
            target = defs.get(pkg, {}).get(sid)
            if target is None:
                rep.error("2131:9.2", "%s: Stream ID %d matches no RIFFChunkDefinitionSubDescriptor of the same File Package" % (where, sid))
            elif target[1] != desc:
                rep.error("2131:9.2", "%s is not referenced by the File Descriptor that references its RIFFChunkDefinitionSubDescriptor" % where)
            if sid in metas.setdefault(pkg, set()):
                rep.error("2131:9.1", "%s: a second ADMAudioMetadataSubDescriptor for one RIFF Chunk" % where)
            metas[pkg].add(sid)
    return metas


def _check_soundfield_groups(rep, adm, ul_tags, place, kind_of, defs, metas, refs, sets, package_of):
    """10.2 to 10.4, 10.6: ADMSoundfieldGroupLabelSubDescriptor and the framework label."""
    groups = {}  # Package UID -> set of Stream IDs
    linked = set()  # MCA Link IDs of the Groups of Soundfield Groups that ADM Soundfield Groups refer to
    for kind, raw in adm:
        if kind != KIND_ADM_SOUNDFIELD_GROUP:
            continue
        items = _Items(raw, ul_tags)
        sid = _uint(items.get(UL_STREAM_ID_LINK2), 4)
        where = "ADMSoundfieldGroupLabelSubDescriptor %s" % (sid if sid is not None else "?")
        if sid is None:
            rep.error("2131:10.3", "%s: RIFFChunkStreamID_link2 missing or not UInt32" % where)
        for fault in vocabulary_faults(items):
            rep.warn("2131:10.2", "%s: %s, should be adopted" % (where, fault))
        linked.update(_array(items.get(UL_GROUP_OF_SOUNDFIELD_GROUPS_LINK), 16) or [])
        dictionary_id = items.get(UL_DICTIONARY_ID)
        if dictionary_id is not None and len(dictionary_id) == 16 and _ul_key(dictionary_id) == _ul_key(ADM_SOUNDFIELD_LABEL):
            symbol = items.get(UL_TAG_SYMBOL)
            name = items.get(UL_TAG_NAME)
            if (_utf16(symbol) if symbol is not None else None) != "ADM" or (_utf16(name) if name is not None else None) != "ADM":
                rep.error("2131:10.4", "%s: with the ADMSoundfield label, MCA Tag Symbol and MCA Tag Name shall be 'ADM'" % where)
        owner = place(raw)
        for desc, pkg in owner:
            if sid is None:
                continue
            groups.setdefault(pkg, set()).add(sid)
            if sid not in defs.get(pkg, {}):
                rep.error("2131:10.3", "%s: Stream ID %d matches no RIFFChunkDefinitionSubDescriptor of the same File Package" % (where, sid))
            if sid not in metas.get(pkg, set()):
                rep.error("2131:10.2", "%s: the RIFF Chunk (Stream ID %d) is referenced by no ADMAudioMetadataSubDescriptor" % (where, sid))
            desc_kind = kind_of(desc)
            if desc_kind != KIND_MULTIPLE_DESCRIPTOR and not (desc_kind in SOUND_DESCRIPTOR_KINDS and sid in refs.get(desc, set())):
                rep.error("2131:10.3", "%s: referenced neither by the Multiple Descriptor nor by a Sound Track File Descriptor whose RIFFChunkReferencesSubDescriptor lists Stream ID %d" % (where, sid))
    for kind, raw in sets:
        items = _Items(raw, ul_tags)
        if kind != KIND_GROUP_OF_SOUNDFIELD_GROUPS or items.get(UL_LINK_ID) not in linked:
            continue
        label, symbol = items.get(UL_DICTIONARY_ID) or b"", _utf16(items.get(UL_TAG_SYMBOL) or b"") or ""
        if label[8:11] != GROUP_OF_GROUPS_LABEL or not symbol.startswith("gg") or not items.has(UL_TAG_NAME):
            rep.warn("2131:10.5", "GroupOfSoundfieldGroupsLabelSubDescriptor %s: should have a Group of Soundfield Groups label, a symbol that starts with gg and a name" % (symbol or "?"))
    for pkg, sids in groups.items():
        for sid in metas.get(pkg, set()):
            if sid not in sids:
                rep.error("2131:10.2", "RIFF Chunk with ADM metadata (Stream ID %d) is referenced by no ADMSoundfieldGroupLabelSubDescriptor" % sid)

    # 10.6: the framework label claims use of the framework, which needs one or more ADM Soundfield Groups (10.2)
    ca_tag = ul_tags.get(_ul_key(UL_CHANNEL_ASSIGNMENT))
    for kind, items in sets:
        ca = items.get(ca_tag) if ca_tag is not None else items.get(0x3D32)
        if kind in SOUND_DESCRIPTOR_KINDS and ca is not None and len(ca) == 16 and _ul_key(ca) == _ul_key(ADM_FRAMEWORK_LABEL):
            if not groups.get(package_of.get(items.get(0x3C0A))):
                rep.error("2131:10.2", "Channel Assignment is the AudioLabelingFrameworkADMContent label but the File Package has no ADMSoundfieldGroupLabelSubDescriptor")
