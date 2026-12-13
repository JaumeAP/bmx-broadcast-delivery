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
import struct
import sys

checker_dir, sample, imf_sample = sys.argv[1:4]
sys.path.insert(0, checker_dir)
import mxf_adm as a  # noqa: E402
import mxf_imf_adm as imf  # noqa: E402
import mxf_smpte_check as c  # noqa: E402
from mxf_mca import UL_CHANNEL_ID, UL_SPOKEN_LANGUAGE, UL_SUB_DESCRIPTORS, UL_TAG_SYMBOL, _ul_key, _utf16  # noqa: E402
from mxf_imf_adm import UL_PROGRAMME_ID, UL_TITLE  # noqa: E402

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

# --- ST 2067-204 ADM Audio Track File
real_programmes = imf._programmes


def imf_case(name, mutate, clause, text):
    imf._programmes = real_programmes
    case(name, mutate, clause, text, ImfState)
    imf._programmes = real_programmes


def with_programmes(programmes):
    def f(st):
        imf._programmes = lambda rep, payload: programmes
    return f


GROUP_ID = None
for _kind, _items in seen["imf"][0]:
    if _kind == GROUP:
        GROUP_ID = True


def xml_payload(text):
    return lambda rep: real_programmes(rep, text)


def run_xml(text):
    rep = c.Report()
    real_programmes(rep, text)
    return rep


imf._programmes = real_programmes
expect(run_xml(b"<a/>"), "XML with no audioFormatExtended", "2067-204:5.2", "0 audioFormatExtended", True)
expect(run_xml(b"<a><audioFormatExtended/></a>"), "XML with one audioFormatExtended (valid)", "2067-204:5.2", "audioFormatExtended elements", False)
expect(run_xml(b"<a><audioFormatExtended/><audioFormatExtended/></a>"), "XML with two audioFormatExtended", "2067-204:5.2", "2 audioFormatExtended", True)
expect(run_xml(b"<<<"), "XML not well-formed", "2067-204:5.2", "not well-formed", True)
expect(run_xml(b"<a><audioFormatExtended/></a>"), "well-formed XML (valid)", "2067-204:5.2", "not well-formed", False)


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
    imf._programmes = lambda rep, payload: {programme_of_group(st): ("The label", "Test Example 1", "eng")}


imf_case("MCA Title differs from the audioProgrammeLabel", labelled, "2067-204:7.2.2", "shall be the first audioProgrammeLabel")


def named(st):
    st.put(st.of(GROUP), UL_TITLE, utf16("other"))
    imf._programmes = lambda rep, payload: {programme_of_group(st): (None, "Test Example 1", "eng")}


imf_case("MCA Title differs from the audioProgrammeName", named, "2067-204:7.2.2", "should be the audioProgrammeName")


def language(st):
    imf._programmes = lambda rep, payload: {programme_of_group(st): (None, None, "eng" if not st.of(GROUP).get(st.tag(UL_SPOKEN_LANGUAGE)) else None)}


imf_case("audioProgramme language differs from the Spoken Language", language, "2067-204:5.4.2", "the audioProgramme language is")


def no_programme(st):
    imf._programmes = lambda rep, payload: {}


imf_case("ADM metadata without audioProgramme", no_programme, "2067-204:7.2.2", "defines no audioProgramme")
imf._programmes = real_programmes

if failures:
    print("\n".join(failures))
    print("%d of %d ADM cases failed" % (len(failures), count))
    sys.exit(1)
print("%d ADM cases passed" % count)
