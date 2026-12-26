#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_adm.py (ST 2131 RIFF Chunk and ADM sets, Generic Streams).

The Header Metadata sets, Partition Packs and KLVs of a valid Wave+ADM sample are copied, broken in memory and checked
again; each case names the clause and the message start the checker must raise, and the unbroken input must not raise it.
The same is done to the ST 2067-204 checks (mxf_imf_adm.py) on an ADM Audio Track File sample.
Usage: smpte_adm_unit.py CHECKER_DIR ADM_SAMPLE IMFADM_SAMPLE
"""

import copy
import gzip
import struct
import sys

checker_dir, sample, imf_sample = sys.argv[1:4]
sys.path.insert(0, checker_dir)
import mxf_adm as a  # noqa: E402
import mxf_bs2088  # noqa: E402
import mxf_imf_adm as imf  # noqa: E402
import mxf_smpte_check as c  # noqa: E402
from mxf_mca import UL_CHANNEL_ID, UL_SPOKEN_LANGUAGE, UL_SUB_DESCRIPTORS, UL_TAG_SYMBOL, _ul_key, _utf16  # noqa: E402
from mxf_imf_adm import UL_PROGRAMME_ID, UL_TITLE  # noqa: E402
from mxf_mca import (KIND_GROUP_OF_SOUNDFIELD_GROUPS, UL_ADDITIONAL_ATTRIBUTES, UL_CONTENT, UL_DICTIONARY_ID, UL_GROUP_OF_SOUNDFIELD_GROUPS_LINK,  # noqa: E402
                     UL_LINK_ID, UL_PARTITION_KIND, UL_PARTITION_NUMBER, UL_SPOKEN_LANGUAGE_ATTRIBUTE, UL_USE_CLASS, _ul)
from mxf_st377_41 import UL_CONTENT_SUBTYPE  # noqa: E402
from mxf_st429_17 import xml_faults  # noqa: E402

failures = []
count = 0
seen = {}
original = c.check_adm


def spy(rep, *args):
    seen["args"] = args
    return original(rep, *args)


c.check_adm = spy
c.check(sample)
c.check_adm = original
BASE = seen["args"]
original_imf = c.check_imf_adm


def spy_imf(rep, *args):
    seen["imf"] = args
    return original_imf(rep, *args)


c.check_imf_adm = spy_imf
c.check(imf_sample, imf_adm=True)
c.check_imf_adm = original_imf


def expect(rep, name, clause, text, present):
    global count
    count += 1
    hit = any(i[1] == clause and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


class State:
    imf = False

    def __init__(self):
        if self.imf:
            sets, tags, partitions, klvs, data = seen["imf"]
            segments = []
        else:
            sets, tags, partitions, klvs, data, segments = BASE
        self.sets = copy.deepcopy(sets)
        self.tags = dict(tags)
        self.partitions = copy.deepcopy(partitions)
        self.klvs = list(klvs)
        self.data = bytearray(data)
        self.segments = copy.deepcopy(segments)
        self.counter = 0

    def tag(self, ul):
        key = _ul_key(ul)
        if key not in self.tags:
            self.tags[key] = 0x9000 + len(self.tags)
        return self.tags[key]

    def of(self, kind, n=0):
        return [items for k, items in self.sets if k == kind][n]

    def put(self, items, ul, value):
        items[self.tag(ul)] = value

    def pop(self, items, ul):
        items.pop(self.tag(ul), None)

    def add_copy(self, kind, items):
        new = dict(items)
        self.counter += 1
        new[0x3C0A] = bytes([0xD0, self.counter]) * 8
        self.sets.append((kind, new))
        return new

    def descriptor_of(self, sub):
        """The set whose SubDescriptors batch lists the sub descriptor."""
        tag = self.tag(UL_SUB_DESCRIPTORS)
        for kind, items in self.sets:
            if tag in items and sub[0x3C0A] in batch(items[tag]):
                return kind, items
        raise SystemExit("sub descriptor is not referenced")

    def add_reference(self, owner, sub):
        tag = self.tag(UL_SUB_DESCRIPTORS)
        refs = batch(owner[tag]) + [sub[0x3C0A]]
        owner[tag] = struct.pack(">II", len(refs), 16) + b"".join(refs)

    def remove_reference(self, owner, sub):
        tag = self.tag(UL_SUB_DESCRIPTORS)
        refs = [r for r in batch(owner[tag]) if r != sub[0x3C0A]]
        owner[tag] = struct.pack(">II", len(refs), 16) + b"".join(refs)

    def run(self):
        rep = c.Report()
        if self.imf:
            imf.check_imf_adm(rep, self.sets, self.tags, self.partitions, self.klvs, bytes(self.data))
            return rep
        a.check_adm(rep, self.sets, self.tags, self.partitions, self.klvs, bytes(self.data), self.segments)
        return rep


def batch(value):
    count_, size = struct.unpack(">II", value[:8])
    return [value[8 + size * i : 8 + size * (i + 1)] for i in range(count_)]


def utf16(text):
    return text.encode("utf-16-be") + b"\x00\x00"


class ImfState(State):
    imf = True


def case(name, mutate, clause, text, cls=State):
    expect(cls().run(), name + " (valid)", clause, text, False)
    st = cls()
    mutate(st)
    expect(st.run(), name, clause, text, True)


def on(kind, change, n=0):
    def f(st):
        change(st, st.of(kind, n))
    return f


def pop(kind, ul, n=0):
    return on(kind, lambda st, items: st.pop(items, ul), n)


def put(kind, ul, value, n=0):
    return on(kind, lambda st, items: st.put(items, ul, value), n)


DEF, REF, CHNA, MAP, META, GROUP = a.KIND_RIFF_DEFINITION, a.KIND_RIFF_REFERENCES, a.KIND_ADM_CHNA, a.KIND_ADM_CHANNEL_MAPPING, a.KIND_ADM_AUDIO_METADATA, a.KIND_ADM_SOUNDFIELD_GROUP

# --- RIFF Chunk definitions
case("RIFFChunkStreamID missing", pop(DEF, a.UL_RIFF_STREAM_ID), "2131:6.3", "RIFFChunkStreamID missing")
case("RIFFChunkID not 7-bit", put(DEF, a.UL_RIFF_CHUNK_ID, b"\xff\xff\xff\xff"), "2131:6.3", "RIFFChunkID missing or not 4 ISO 7-bit")
case("RIFFChunkUUID length", put(DEF, a.UL_RIFF_CHUNK_UUID, b"x"), "2131:6.3", "RIFFChunkUUID is 1 bytes")
case("RIFFChunkHashSHA1 length", put(DEF, a.UL_RIFF_CHUNK_SHA1, b"x" * 5), "2131:6.3", "RIFFChunkHashSHA1 is 5 bytes")
case("RIFFChunkHashSHA1 mismatch", put(DEF, a.UL_RIFF_CHUNK_SHA1, bytes(20)), "2131:6.3", "does not match the Generic Stream Payload")


def unreferenced(st):
    tag = st.tag(UL_SUB_DESCRIPTORS)
    for kind, items in st.sets:
        if tag in items:
            items[tag] = struct.pack(">II", 0, 16)


for name, clause in (("RIFFChunkDefinition", "2131:6.3"), ("RIFFChunkReferences", "2131:6.4"), ("ADM_CHNA", "2131:8.2"), ("ADMAudioMetadata", "2131:9.2")):
    case(name + " without an owner", unreferenced, clause, "is not referenced by a File Descriptor's SubDescriptors")


def detach_package(st):
    for kind, items in st.sets:
        if kind == 0x37 and 0x4701 in items:
            items[0x4701] = bytes([5]) * 16


case("owner not referenced by the File Package", detach_package, "2131:6.3", "not the one the File Package references directly")


def second_definition(st):
    items = st.of(DEF)
    owner = st.descriptor_of(items)[1]
    st.add_reference(owner, st.add_copy(DEF, items))


case("second RIFFChunkDefinition for one Stream ID", second_definition, "2131:6.3", "a second RIFFChunkDefinitionSubDescriptor")


def same_uuid(st):
    items = st.of(DEF)
    owner = st.descriptor_of(items)[1]
    st.put(items, a.UL_RIFF_CHUNK_UUID, bytes(16))
    other = st.add_copy(DEF, items)
    st.put(other, a.UL_RIFF_STREAM_ID, struct.pack(">I", 999))
    st.add_reference(owner, other)


case("RIFFChunkUUID used twice", same_uuid, "2131:6.3", "used twice in one File Package")


def definition_without_stream(st):
    st.put(st.of(DEF), a.UL_RIFF_STREAM_ID, struct.pack(">I", 4242))


case("no Generic Stream for a definition", definition_without_stream, "2131:6.2", "no Generic Stream Partition with BodySID")


# --- Generic Streams
def generic_partitions(st):
    return [p for p in st.partitions if p["kind"] == 3 and p["status"] == c.GENERIC_STREAM_STATUS]


def reindex(st, removed=None, inserted=None):
    for p in st.partitions:
        if removed is not None and p["klv_index"] > removed:
            p["klv_index"] -= 1
        if inserted is not None and p["klv_index"] > inserted:
            p["klv_index"] += 1


def element_index(st):
    gs = generic_partitions(st)[0]
    return gs["klv_index"] + 1 if a._ul_key(st.klvs[gs["klv_index"] + 1][1]) == a._ul_key(a.GENERIC_STREAM_DATA_KEY) else gs["klv_index"] + 2


def no_data_element(st):
    i = element_index(st)
    del st.klvs[i]
    reindex(st, removed=i)


def klv_after_element(st):
    i = element_index(st)
    pos, key, vpos, length = st.klvs[i]
    st.klvs.insert(i + 1, (pos, bytes.fromhex("060e2b34010201010d01030115010500"), vpos, length))
    reindex(st, inserted=i)


def other_generic_stream(st):
    i = element_index(st)
    pos, key, vpos, length = st.klvs[i]
    st.klvs[i] = (pos, bytes.fromhex("060e2b34010201010d01030115010500"), vpos, length)


def shared_body_sid(st):
    gs = generic_partitions(st)[0]
    st.partitions.insert(st.partitions.index(gs), copy.deepcopy(gs))


def indexed_stream(st):
    generic_partitions(st)[0]["index_sid"] = 1


def lookup_in_payload(st):
    i = element_index(st)
    pos, key, vpos, length = st.klvs[i]
    st.data[vpos : vpos + 14] = b"audioMXFLookUp"


case("Generic Stream Partition without a Data Element", no_data_element, "2131:6.2", "no Generic Stream Data Element")
case("KLVs after the Generic Stream Data Element", klv_after_element, "2131:6.2", "KLVs after the Generic Stream Data Element")
case("Generic Stream of another kind", other_generic_stream, "2131:6.2", "does not carry a Generic Stream Data Element")
case("two Generic Stream Partitions with one BodySID", shared_body_sid, "2131:6.2", "Generic Stream Partitions with BodySID")
case("indexed Generic Stream", indexed_stream, "2131:6.2", "shall not be indexed")
case("audioMXFLookUp in the ADM metadata", lookup_in_payload, "2131:7.2", "audioMXFLookUp")


def in_payload(old, new):
    """Another text of the same length in the XML."""
    def f(st):
        i = element_index(st)
        pos, key, vpos, length = st.klvs[i]
        assert st.data[vpos : vpos + length].count(old) and len(old) == len(new)
        st.data[vpos : vpos + length] = st.data[vpos : vpos + length].replace(old, new)
    return f


def chunk_too_large(st):
    st.put(st.of(DEF), a.UL_RIFF_CHUNK_ID, b"bxml")
    i = element_index(st)
    pos, key, vpos, length = st.klvs[i]
    text = b"\1\0" + gzip.compress(bytes(st.data[vpos : vpos + length]))
    st.klvs[i] = (pos, key, len(st.data), len(text))
    st.data += text
    mxf_bs2088.EXPANDED_LIMIT = length - 1


case("<axml> that is not XML", in_payload(b"</audioFormatExtended>", b"</audioFormatextended>"), "2131:7.2", "the text is not XML 1.0")
limit = mxf_bs2088.EXPANDED_LIMIT
case("<bxml> that expands too much", chunk_too_large, "2131:7.2", "not read")
mxf_bs2088.EXPANDED_LIMIT = limit
case("ADM metadata in <sxml>", put(DEF, a.UL_RIFF_CHUNK_ID, b"sxml"), "2131:7.2", "has fmtType 3f3ch")


def second_axml(st):
    """A second definition, stream and reference of the first <axml>."""
    items = st.of(DEF)
    owner = st.descriptor_of(items)[1]
    other = st.add_copy(DEF, items)
    st.pop(other, a.UL_RIFF_CHUNK_UUID)
    st.put(other, a.UL_RIFF_STREAM_ID, struct.pack(">I", 999))
    st.add_reference(owner, other)
    first = generic_partitions(st)[0]
    partition = copy.deepcopy(first)
    partition["body_sid"] = 999
    start = first["klv_index"]
    copied = st.klvs[start : element_index(st) + 1]
    at = st.partitions.index(first)
    for p in st.partitions[at:]:
        p["klv_index"] += len(copied)
    st.klvs[start:start] = copied
    st.partitions.insert(at, partition)
    refs = st.of(REF)
    ids = batch(refs[st.tag(a.UL_RIFF_STREAM_IDS)]) + [struct.pack(">I", 999)]
    st.put(refs, a.UL_RIFF_STREAM_IDS, struct.pack(">II", len(ids), 4) + b"".join(ids))


case("two <axml> Chunks", second_axml, "2131:7.2", "2 <axml> Chunks, there shall be no more than one (rule 1)")
LAST_ELEMENT = b'<audioTrackUID UID="ATU_00000004" sampleRate="48000" bitDepth="24" />\n      </audioFormatExtended>'
case("ADM elements outside the ADM metadata", in_payload(LAST_ELEMENT, b"</audioFormatExtended><audioObject/>".ljust(len(LAST_ELEMENT))), "2131:7.2",
     "audioObject outside the ADM metadata")

count += 1
loud = State()
in_payload(LAST_ELEMENT, b"<loudnessMetadata/></audioFormatExtended>".ljust(len(LAST_ELEMENT)))(loud)
if State().run().unread or "EBU R 128" not in loud.run().unread:
    failures.append("loudnessMetadata in the ADM metadata: not named as unread")

# --- RIFFChunkReferencesSubDescriptor
case("RIFFChunkStreamIDsArray malformed", put(REF, a.UL_RIFF_STREAM_IDS, b"x"), "2131:6.4", "missing or not a UInt32 array")
case("RIFFChunkStreamIDsArray duplicate", put(REF, a.UL_RIFF_STREAM_IDS, struct.pack(">II", 2, 4) + struct.pack(">II", 1, 1)), "2131:6.4", "duplicate values")
def empty_references(st):
    for kind, items in st.sets:
        if kind == REF:
            st.put(items, a.UL_RIFF_STREAM_IDS, struct.pack(">II", 0, 4))


case("RIFF Chunk referenced by nothing", empty_references, "2131:6.1", "is referenced by no RIFFChunkReferencesSubDescriptor")


def descriptor_kind(st):
    for n, (kind, items) in enumerate(st.sets):
        if kind in a.SOUND_DESCRIPTOR_KINDS:
            st.sets[n] = (0x5F, items)


case("RIFFChunkReferences on a non-sound descriptor", descriptor_kind, "2131:6.4", "that is not a Sound Track's")
case("ADM_CHNA on a non-sound descriptor", descriptor_kind, "2131:8.2", "that is not a Sound Track's")


def second_reference(st):
    items = st.of(REF)
    st.add_reference(st.descriptor_of(items)[1], st.add_copy(REF, items))


def second_chna(st):
    items = st.of(CHNA)
    st.add_reference(st.descriptor_of(items)[1], st.add_copy(CHNA, items))


case("two RIFFChunkReferencesSubDescriptors on one descriptor", second_reference, "2131:6.4", "references more than one RIFFChunkReferencesSubDescriptor")
case("two ADM_CHNASubDescriptors on one descriptor", second_chna, "2131:8.2", "references more than one ADM_CHNASubDescriptor")

# --- ADM_CHNASubDescriptor and ADMChannelMapping
case("NumLocalChannels missing", pop(CHNA, a.UL_NUM_LOCAL_CHANNELS), "2131:8.2", "NumLocalChannels missing")
case("NumADMAudioTrackUIDs missing", pop(CHNA, a.UL_NUM_TRACK_UIDS), "2131:8.2", "NumADMAudioTrackUIDs missing")
case("ADMChannelMappingsArray malformed", put(CHNA, a.UL_CHANNEL_MAPPINGS, b"x"), "2131:8.2", "missing or not a strong reference array")
case("ADMChannelMappingsArray empty", put(CHNA, a.UL_CHANNEL_MAPPINGS, struct.pack(">II", 0, 16)), "2131:8.2", "shall contain at least one entry")


def bad_mapping_entry(st):
    items = st.of(CHNA)
    tag = st.tag(a.UL_CHANNEL_MAPPINGS)
    refs = batch(items[tag])
    refs[0] = bytes([0xEE]) * 16
    items[tag] = struct.pack(">II", len(refs), 16) + b"".join(refs)


case("ADMChannelMappingsArray entry unresolved", bad_mapping_entry, "2131:8.2", "is not an ADMChannelMapping")
case("LocalChannelID missing", pop(MAP, a.UL_LOCAL_CHANNEL_ID), "2131:8.3", "LocalChannelID missing")
case("LocalChannelID out of range", put(MAP, a.UL_LOCAL_CHANNEL_ID, struct.pack(">I", 999)), "2131:8.3", "is not a channel of the Sound Track")
case("ADMAudioTrackUID missing", pop(MAP, a.UL_TRACK_UID), "2131:8.3", "ADMAudioTrackUID missing or null")
case("ADMAudioTrackUID format", put(MAP, a.UL_TRACK_UID, utf16("nope")), "2131:8.3", "is not formatted as the chna UID")


def same_track_uid(st):
    first, second = st.of(MAP, 0), st.of(MAP, 1)
    st.put(second, a.UL_TRACK_UID, first[st.tag(a.UL_TRACK_UID)])


case("ADMAudioTrackUID not unique", same_track_uid, "2131:8.3", "is not unique within")
case("ADMAudioTrackChannelFormatID missing", pop(MAP, a.UL_TRACK_CHANNEL_FORMAT_ID), "2131:8.3", "ADMAudioTrackChannelFormatID missing or null")
case("ADMAudioTrackChannelFormatID format", put(MAP, a.UL_TRACK_CHANNEL_FORMAT_ID, utf16("bad")), "2131:8.3", "is not formatted as the chna trackRef")
case("ADMAudioPackFormatID format", put(MAP, a.UL_PACK_FORMAT_ID, utf16("bad")), "2131:8.3", "is not formatted as the chna packRef")
case("NumLocalChannels 0", put(CHNA, a.UL_NUM_LOCAL_CHANNELS, struct.pack(">H", 0)), "2131:8.4", "NumLocalChannels is 0")
case("NumLocalChannels differs from the mappings", put(CHNA, a.UL_NUM_LOCAL_CHANNELS, struct.pack(">H", 1)), "2131:8.4", "the mappings reference")
case("NumLocalChannels above the channel count", put(CHNA, a.UL_NUM_LOCAL_CHANNELS, struct.pack(">H", 99)), "2131:8.4", "exceeds the Sound Track's")
case("NumADMAudioTrackUIDs below NumLocalChannels", put(CHNA, a.UL_NUM_TRACK_UIDS, struct.pack(">H", 0)), "2131:8.4", "is less than NumLocalChannels")

# --- ADMAudioMetadataSubDescriptor
case("RIFFChunkStreamID_link1 missing", pop(META, a.UL_STREAM_ID_LINK1), "2131:9.2", "RIFFChunkStreamID_link1 missing")
case("ADMProfileLevelULBatch malformed", put(META, a.UL_PROFILE_LEVELS, b"x"), "2131:9.2", "is not a batch of 16-byte ULs")
case("ADMProfileLevelULBatch entry not a UL", put(META, a.UL_PROFILE_LEVELS, struct.pack(">II", 1, 16) + bytes(16)), "2131:9.2", "is not a UL")
case("ADMProfileLevelULBatch entry elsewhere", put(META, a.UL_PROFILE_LEVELS, struct.pack(">II", 1, 16) + bytes.fromhex("060e2b34010101010101010101010101")),
     "2131:9.3", "is not under the ADMAudioMetadataProfilesLevels node")


def second_metadata(st):
    items = st.of(META)
    st.add_reference(st.descriptor_of(items)[1], st.add_copy(META, items))


case("second ADMAudioMetadataSubDescriptor for one chunk", second_metadata, "2131:9.1", "a second ADMAudioMetadataSubDescriptor")
def metadata_on_other_descriptor(st):
    meta = st.of(META)
    owner = st.descriptor_of(meta)[1]
    other = next(items for kind, items in st.sets if kind == 0x48 and items is not owner)
    st.remove_reference(owner, meta)
    st.add_reference(other, meta)


case("ADMAudioMetadata on another File Descriptor than its chunk definition", metadata_on_other_descriptor, "2131:9.2",
     "is not referenced by the File Descriptor that references its RIFFChunkDefinitionSubDescriptor")
case("ADMAudioMetadata without a definition", put(META, a.UL_STREAM_ID_LINK1, struct.pack(">I", 4242)), "2131:9.2", "matches no RIFFChunkDefinitionSubDescriptor")

# --- ADMSoundfieldGroupLabelSubDescriptor and framework label
case("RIFFChunkStreamID_link2 missing", pop(GROUP, a.UL_STREAM_ID_LINK2), "2131:10.3", "RIFFChunkStreamID_link2 missing")
case("Soundfield Group without a definition", put(GROUP, a.UL_STREAM_ID_LINK2, struct.pack(">I", 4242)), "2131:10.3", "matches no RIFFChunkDefinitionSubDescriptor")


def framework_without_groups(st):
    for n, (kind, items) in enumerate(st.sets):
        if kind in a.SOUND_DESCRIPTOR_KINDS:
            items[st.tags.get(_ul_key(a.UL_CHANNEL_ASSIGNMENT), 0x3D32)] = a.ADM_FRAMEWORK_LABEL
    st.sets[:] = [(k, i) for k, i in st.sets if k != GROUP]


case("framework label without Soundfield Groups", framework_without_groups, "2131:10.2", "Channel Assignment is the AudioLabelingFrameworkADMContent label")



# --- 10.2 and 10.5: the vocabulary of ST 377-41 and the Group of Soundfield Groups; 6.2: the place of the Generic Streams
def values(*items):
    def f(st):
        for ul, value in items:
            st.put(st.of(GROUP), ul, value)
    return f


VOCABULARY = values((UL_CONTENT, utf16("PRM")), (UL_USE_CLASS, utf16("FCMP")), (UL_PARTITION_KIND, utf16("FL")), (UL_PARTITION_NUMBER, utf16("1")),
                    (UL_CONTENT_SUBTYPE, utf16("DIR")), (UL_SPOKEN_LANGUAGE_ATTRIBUTE, b"DUBBED"), (UL_ADDITIONAL_ATTRIBUTES, b"ORIGINAL DUBBED"))
for name, change, text in (
        ("MCA Content", (UL_CONTENT, utf16("Main")), "MCA Content 'Main' is not a value"), ("MCA Use Class", (UL_USE_CLASS, utf16("x")), "MCA Use Class 'x' is not a value"),
        ("MCA Use Class of the Content", (UL_USE_CLASS, utf16("SING")), "MCA Use Class SING does not go with MCA Content PRM"),
        ("MCA Partition Kind", (UL_PARTITION_KIND, utf16("x")), "MCA Partition Kind 'x'"), ("MCA Partition Number", (UL_PARTITION_NUMBER, utf16("2")), "MCA Partition Number '2'"),
        ("MCA Content Subtype", (UL_CONTENT_SUBTYPE, utf16("x")), "MCA Content Subtype 'x'"),
        ("MCA Spoken Language Attribute", (UL_SPOKEN_LANGUAGE_ATTRIBUTE, b"x"), "MCA Spoken Language Attribute 'x'"),
        ("MCA Additional Language Attributes", (UL_ADDITIONAL_ATTRIBUTES, b"DUBBED x"), "MCA Additional Language Attributes 'DUBBED x'")):
    for changes, present in ((VOCABULARY, False), (values(change), True)):
        st = State()
        VOCABULARY(st)
        changes(st)
        expect(st.run(), name, "2131:10.2", text if present else "should be adopted", present)
st = State()
values((UL_CONTENT, utf16("x-abcd")), (UL_USE_CLASS, utf16("SING")))(st)
expect(st.run(), "custom MCA Content", "2131:10.2", "should be adopted", False)


def group_of_groups(symbol):
    def f(st):
        st.put(st.of(GROUP), UL_GROUP_OF_SOUNDFIELD_GROUPS_LINK, struct.pack(">II", 1, 16) + b"\xC1" * 16)
        items = {0x3C0A: b"\xC0" * 16}
        for ul, value in ((UL_LINK_ID, b"\xC1" * 16), (UL_DICTIONARY_ID, _ul("060e2b34.0401010d.03020320.01000000")), (UL_TAG_SYMBOL, utf16(symbol)),
                          (a.UL_TAG_NAME, utf16("Main Program"))):
            st.put(items, ul, value)
        st.sets.append((KIND_GROUP_OF_SOUNDFIELD_GROUPS, items))
    return f


case("Group of Soundfield Groups", group_of_groups("MPg"), "2131:10.5", "GroupOfSoundfieldGroupsLabelSubDescriptor MPg")
st = State()
group_of_groups("ggMPg")(st)
expect(st.run(), "Group of Soundfield Groups (valid)", "2131:10.5", "GroupOfSoundfieldGroups", False)


def scattered(st):
    n = next(n for n, p in enumerate(st.partitions) if p["status"] == c.GENERIC_STREAM_STATUS)
    st.partitions.insert(n + 2, dict(st.partitions[n]))


case("Generic Streams apart", scattered, "2131:6.2", "are not next to each other")

# --- ST 2067-204 ADM Audio Track File
real_programmes = imf._programmes


def imf_case(name, mutate, clause, text):
    imf._programmes = real_programmes
    case(name, mutate, clause, text, ImfState)
    imf._programmes = real_programmes


def with_programmes(programmes):
    def f(st):
        imf._programmes = lambda metadata: programmes
    return f


GROUP_ID = None
for _kind, _items in seen["imf"][0]:
    if _kind == GROUP:
        GROUP_ID = True


# --- ST 429-17 XML documents, and the ST 2131 11.2 constraints that use them
def xml_case(name, text, fault, should=False):
    """should: ST 429-17 recommends it, the other faults are of a "shall"."""
    global count
    good, bad = xml_faults(GOOD_XML), xml_faults(text)
    count += 1
    if any(good[1] + good[2]) or not any(fault in f for f in bad[2 if should else 1]):
        failures.append("XML %s: %r not reported: %s, valid input: %s" % (name, fault, bad[1:], good[1:]))


GOOD_XML = b"""<?xml version="1.0" encoding="UTF-8" standalone="no"?>\n<!-- <!DOCTYPE in a comment --><a><audioFormatExtended/></a>\n"""
xml_case("BOM", b"\xef\xbb\xbf" + GOOD_XML, "Byte Order Mark", True)
xml_case("first character", b" " + GOOD_XML, "does not start with <", True)
xml_case("last character", GOOD_XML.rstrip(), "does not end with one line feed", True)
xml_case("namespace prefix", GOOD_XML.replace(b"<a>", b'<x:a xmlns:x="y">').replace(b"</a>", b"</x:a>"), "namespace prefix", True)
xml_case("no prolog", b"<a/>\n", "no XML prolog")
xml_case("encoding", GOOD_XML.replace(b"UTF-8", b"ISO-8859-1"), "has the encoding ISO-8859-1")
xml_case("standalone", GOOD_XML.replace(b'"no"', b'"yes"'), "has standalone yes")
xml_case("characters", GOOD_XML.replace(b"<a>", b"<a>\xff"), "is not encoded in UTF-8")
xml_case("CDATA", GOOD_XML.replace(b"<a>", b"<a><![CDATA[x]]>"), "has ![CDATA[, shall not be present")
xml_case("DOCTYPE", GOOD_XML.replace(b"<!--", b"<!DOCTYPE a><!--"), "has !DOCTYPE, shall not be present")
xml_case("not well-formed", b"<<<", "is not well-formed")


def constraints(chunks, chna=1):
    return a.standard_constraint_faults(chunks, chna)


AXML = (b"axml", [(None, GOOD_XML)])
for name, got, wanted in (
        ("valid", constraints([AXML]), None), ("Stream without data", constraints([(b"axml", None)]), None),
        ("two ADM_CHNASubDescriptors", constraints([AXML], 2), "references 2 ADM_CHNASubDescriptors"),
        ("two <axml>", constraints([AXML, AXML]), "references 2 <axml> Chunks"),
        ("<sxml>", constraints([AXML, (b"sxml", None)]), "1 <axml> Chunks and some <bxml> or <sxml>"),
        ("XML fault", constraints([(b"axml", [(None, b"<a><audioFormatExtended/></a>")])]), "has no XML prolog"),
        ("no audioFormatExtended", constraints([(b"axml", [(None, GOOD_XML.replace(b"<audioFormatExtended/>", b""))])]), "has 0 audioFormatExtended"),
        ("two audioFormatExtended", constraints([(b"axml", [(None, GOOD_XML.replace(b"<a>", b"<a><audioFormatExtended/>"))])]), "has 2 audioFormatExtended")):
    count += 1
    if not (any(wanted in f for f in got) if wanted else not got):
        failures.append("Standard ADM Constraints, %s: %s" % (name, got))

imf.xml_faults = lambda text: (None, [], [])
expect(ImfState().run(), "XML recommendation (valid)", "2067-204:5.2", "the <axml> XML document has a Byte Order Mark", False)
imf.xml_faults = lambda text: (None, [], ["has a Byte Order Mark (4.3)"])
expect(ImfState().run(), "XML recommendation", "2067-204:5.2", "the <axml> XML document has a Byte Order Mark", True)
imf.xml_faults = xml_faults
imf_case("no samples of an audioTrackUID", put(MAP, a.UL_TRACK_UID, utf16("ATU_0000ffff")), "2067-204:7.2.2", "maps no channel to it")


def meta_chunk(chunk):
    def f(st):
        for kind, items in st.sets:
            if kind == DEF:
                st.put(items, a.UL_RIFF_CHUNK_ID, chunk)
    return f


imf_case("no <axml> Chunk", meta_chunk(b"bxml"), "2067-204:5.2", "references 0 <axml> Chunks")
imf_case("ADMAudioMetadata without profile levels", pop(META, a.UL_PROFILE_LEVELS), "2067-204:5.3", "without ADMProfileLevelULBatch")


def group_change(change):
    def f(st):
        change(st, st.of(GROUP))
    return f


imf_case("Soundfield Group without MCA Tag Symbol", lambda st: st.pop(st.of(GROUP), UL_TAG_SYMBOL), "2067-204:5.4.2", "MCA Tag Symbol shall be present")
imf_case("Soundfield Group with MCA Channel ID", lambda st: st.put(st.of(GROUP), UL_CHANNEL_ID, struct.pack(">I", 1)), "2067-204:5.4.2", "MCA Channel ID shall not be present")


def second_group(st):
    items = st.of(GROUP)
    st.add_reference(st.descriptor_of(items)[1], st.add_copy(GROUP, items))


imf_case("second Soundfield Group for one audioProgramme", second_group, "2067-204:7.2.2", "a second ADMSoundfieldGroupLabelSubDescriptor")
PROGRAMME = "APR_1001"


def programme_of_group(st):
    return _utf16(st.of(GROUP)[st.tag(UL_PROGRAMME_ID)])


def labelled(st):
    st.put(st.of(GROUP), UL_TITLE, utf16("other"))
    imf._programmes = lambda metadata: {programme_of_group(st): ("The label", "Test Example 1", "eng")}


imf_case("MCA Title differs from the audioProgrammeLabel", labelled, "2067-204:7.2.2", "shall be the first audioProgrammeLabel")


def named(st):
    st.put(st.of(GROUP), UL_TITLE, utf16("other"))
    imf._programmes = lambda metadata: {programme_of_group(st): (None, "Test Example 1", "eng")}


imf_case("MCA Title differs from the audioProgrammeName", named, "2067-204:7.2.2", "should be the audioProgrammeName")


def language(st):
    imf._programmes = lambda metadata: {programme_of_group(st): (None, None, "eng" if not st.of(GROUP).get(st.tag(UL_SPOKEN_LANGUAGE)) else None)}


imf_case("audioProgramme language differs from the Spoken Language", language, "2067-204:5.4.2", "the audioProgramme language is")


def no_programme(st):
    imf._programmes = lambda metadata: {}


imf_case("ADM metadata without audioProgramme", no_programme, "2067-204:7.2.2", "defines no audioProgramme")
imf._programmes = real_programmes

if failures:
    print("\n".join(failures))
    print("%d of %d ADM cases failed" % (len(failures), count))
    sys.exit(1)
print("%d ADM cases passed" % count)
