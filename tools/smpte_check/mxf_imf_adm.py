# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 2067-204:2026 (IMF Audio with ADM Metadata Plug-in) ADM Audio Track File checks of mxf_smpte_check.py.

A Track File does not say that it is an ADM Audio Track File (the Composition does), so these checks run only on
request (mxf_smpte_check.py --imf-adm). The ST 2131 checks of mxf_adm.py run in any case. Operational Mode A,
the only mode ST 2067-204 defines, is assumed for Clause 7.2.2.
"""

from mxf_klv import *  # noqa: F401,F403
from mxf_adm import (_generic_streams, adm_formats, standard_constraint_faults, _uint, _array, ADM_FRAMEWORK_LABEL, KIND_ADM_AUDIO_METADATA, KIND_ADM_CHANNEL_MAPPING, KIND_ADM_CHNA,
                     KIND_ADM_SOUNDFIELD_GROUP, KIND_RIFF_DEFINITION, KIND_RIFF_REFERENCES, SOUND_DESCRIPTOR_KINDS,
                     UL_PROFILE_LEVELS, UL_RIFF_CHUNK_ID, UL_RIFF_STREAM_ID, UL_RIFF_STREAM_IDS, UL_STREAM_ID_LINK1, UL_TRACK_UID)
from mxf_mca import _Items, _owners, _ul, _utf16, _iso7, UL_CHANNEL_ID, UL_CONTENT, UL_SPOKEN_LANGUAGE, UL_TAG_SYMBOL, UL_USE_CLASS
from mxf_st429_17 import xml_faults

UL_TITLE = _ul("060e2b34.0101010e.01051000.00000000")
UL_TITLE_VERSION = _ul("060e2b34.0101010e.01051100.00000000")
UL_PROGRAMME_ID = _ul("060e2b34.0101010e.0402030b.02000000")
UL_CONTENT_ID = _ul("060e2b34.0101010e.0402030b.03000000")
UL_OBJECT_ID = _ul("060e2b34.0101010e.0402030b.04000000")
KIND_MULTIPLE_DESCRIPTOR = 0x44
SILENT_TRACK = "ATU_00000000"  # ITU-R BS.2076: a track of silence, without samples
OTHER_MCA_KINDS = {0x6B: "AudioChannelLabelSubDescriptor", 0x6C: "SoundfieldGroupLabelSubDescriptor",
                   0x6D: "GroupOfSoundfieldGroupsLabelSubDescriptor"}


class _Quiet:
    """Report stand-in: mxf_adm.py already reports the Generic Stream errors."""

    def error(self, *_):
        pass


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _metadata(rep, payload):
    """The audioFormatExtended element of the <axml> XML document, None when it has none or more than one. Reports the faults
    that ST 429-17 calls "should"; standard_constraint_faults() has the others."""
    root, _, should = xml_faults(bytes(payload).rstrip(b"\x00"))
    for fault in should:
        rep.warn("2067-204:5.2", "the <axml> XML document %s (ST 429-17)" % fault)
    formats = adm_formats(root)
    return formats[0] if len(formats) == 1 else None


def _programmes(metadata):
    """{audioProgrammeID: (first audioProgrammeLabel, name, language)}"""
    programmes = {}
    for e in metadata.iter():
        if _local(e.tag) != "audioProgramme":
            continue
        labels = [c.text or "" for c in e if _local(c.tag) == "audioProgrammeLabel"]
        programmes[e.get("audioProgrammeID")] = (labels[0] if labels else None, e.get("audioProgrammeName"), e.get("audioProgrammeLanguage"))
    return programmes


def _check_samples(rep, metadata, mapped):
    """7.2.2: the file has the samples of every audioTrackUID that the audioObjects use. mapped: the UIDs of the ADM_CHNASubDescriptor."""
    used = {(e.text or "").strip() for e in metadata.iter() if _local(e.tag) == "audioTrackUIDRef"} - {SILENT_TRACK}
    lacking = sorted(used - mapped)
    if lacking:
        rep.error("2067-204:7.2.2", "the ADM metadata uses %s, the ADM_CHNASubDescriptor maps no channel to it%s" % (
            lacking[0], "; %d more like it" % (len(lacking) - 1) if len(lacking) > 1 else ""))


def check_imf_adm(rep, sets, ul_tags, partitions, klvs, data):
    rep.info("2067-204:5", "ST 2067-204 ADM Audio Track File constraints requested (--imf-adm)")
    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    owners = _owners(sets, by_uid, ul_tags)
    kinds = [kind for kind, _ in sets]

    # 5.1 (ST 2067-2 5.1, 5.3.4): one Sound Track, a Wave descriptor with the ADM framework Channel Assignment
    if KIND_MULTIPLE_DESCRIPTOR in kinds:
        rep.error("2067-204:5.1", "Multiple Descriptor present, an ADM Audio Track File has one Essence Track")
    sounds = [(kind, items) for kind, items in sets if kind in SOUND_DESCRIPTOR_KINDS]
    if len(sounds) != 1 or sounds[0][0] != 0x48:
        rep.error("2067-204:5.1", "%d Sound descriptors, an ADM Audio Track File has one Wave Audio Essence Descriptor" % len(sounds))
    for _, items in sounds:
        ca = items.get(0x3D32)
        if ca is None or len(ca) != 16 or bytes(ca)[:7] + bytes(ca)[8:] != ADM_FRAMEWORK_LABEL[:7] + ADM_FRAMEWORK_LABEL[8:]:
            rep.error("2067-204:5.1", "Channel Assignment %s is not the AudioLabelingFrameworkADMContent label of ST 2131" % (bytes(ca).hex() if ca else "absent"))
    sound_uid = sounds[0][1].get(0x3C0A) if len(sounds) == 1 else None

    def subs(kind):
        return [items for k, items in sets if k == kind and any(d == sound_uid for d, _ in owners.get(items.get(0x3C0A), []))]

    # 5.2: Standard ADM Constraints (ST 2131 11.2) and an ADMAudioMetadataSubDescriptor for the <axml> Chunk
    references = subs(KIND_RIFF_REFERENCES)
    if len(references) != 1:
        rep.error("2067-204:5.2", "the Sound Track references %d RIFFChunkReferencesSubDescriptors, the Standard ADM Constraints need one" % len(references))
    chunks = {}  # Stream ID -> chunk ID
    for kind, items in sets:
        if kind == KIND_RIFF_DEFINITION:
            view = _Items(items, ul_tags)
            sid, chunk = _uint(view.get(UL_RIFF_STREAM_ID), 4), view.get(UL_RIFF_CHUNK_ID)
            if sid is not None and chunk is not None:
                chunks[sid] = bytes(chunk)
    axml = []
    streams = _generic_streams(_Quiet(), partitions, klvs, data)
    if len(references) == 1:
        ids = [int.from_bytes(i, "big") for i in _array(_Items(references[0], ul_tags).get(UL_RIFF_STREAM_IDS), 4) or []]
        axml = [i for i in ids if chunks.get(i) == b"axml"]
        for fault in standard_constraint_faults([(chunks.get(i), streams.get(i)) for i in ids], len(subs(KIND_ADM_CHNA))):
            rep.error("2067-204:5.2", "Standard ADM Constraints (ST 2131 11.2): %s" % fault)
    metas = [items for k, items in sets if k == KIND_ADM_AUDIO_METADATA]
    meta_ids = {_uint(_Items(items, ul_tags).get(UL_STREAM_ID_LINK1), 4) for items in metas}
    for sid in axml:
        if sid not in meta_ids:
            rep.error("2067-204:5.2", "the <axml> RIFF Chunk (Stream ID %d) has no ADMAudioMetadataSubDescriptor" % sid)
    # 5.3: ADMProfileLevelULBatch (should)
    for items in metas:
        if _Items(items, ul_tags).get(UL_PROFILE_LEVELS) is None:
            rep.warn("2067-204:5.3", "ADMAudioMetadataSubDescriptor without ADMProfileLevelULBatch (should be present)")

    programmes = None
    if len(axml) == 1:
        stream = streams.get(axml[0], [])
        metadata = _metadata(rep, stream[0][1]) if stream and stream[0][1] else None
        if metadata is not None:
            programmes = _programmes(metadata)
            _check_samples(rep, metadata, {_utf16(_Items(items, ul_tags).get(UL_TRACK_UID) or b"") for k, items in sets if k == KIND_ADM_CHANNEL_MAPPING})

    # 5.4.1: ADM Soundfield Groups, and no other MCA labels
    for kind, name in OTHER_MCA_KINDS.items():
        if kind in kinds:
            rep.error("2067-204:5.4.1", "%s present, an ADM Audio Track File uses only ADMSoundfieldGroupLabelSubDescriptors" % name)
    groups = [items for k, items in sets if k == KIND_ADM_SOUNDFIELD_GROUP]
    if not groups:
        rep.error("2067-204:5.4.1", "no ADMSoundfieldGroupLabelSubDescriptor, the Audio Labeling Framework for ADM-described Content is required")

    # 5.4.2 Table 2 and 7.2.2 Table 7 (Operational Mode A)
    seen = {}
    for items in groups:
        view = _Items(items, ul_tags)
        programme = _utf16(view.get(UL_PROGRAMME_ID)) if view.get(UL_PROGRAMME_ID) is not None else None
        where = "ADMSoundfieldGroupLabelSubDescriptor %s" % (programme or "?")
        if view.get(UL_TAG_SYMBOL) is None:
            rep.error("2067-204:5.4.2", "%s: MCA Tag Symbol shall be present" % where)
        if view.get(UL_CHANNEL_ID) is not None:
            rep.error("2067-204:5.4.2", "%s: MCA Channel ID shall not be present" % where)
        missing = [name for name, ul in (("MCA Content", UL_CONTENT), ("MCA Use Class", UL_USE_CLASS), ("MCA Title", UL_TITLE),
                                          ("MCA Title Version", UL_TITLE_VERSION)) if view.get(ul) is None]
        if missing:
            rep.warn("2067-204:5.4.2", "%s: %s should be present" % (where, ", ".join(missing)))
        if programme is None:
            rep.error("2067-204:7.2.2", "%s: ADMAudioProgrammeID_ST2131 shall be present (Operational Mode A)" % where)
        for name, ul in (("ADMAudioContentID_ST2131", UL_CONTENT_ID), ("ADMAudioObjectID_ST2131", UL_OBJECT_ID)):
            if view.get(ul) is not None:
                rep.error("2067-204:7.2.2", "%s: %s shall not be present (Operational Mode A)" % (where, name))
        if programme is None or programmes is None:
            continue
        if programme in seen:
            rep.error("2067-204:7.2.2", "%s: a second ADMSoundfieldGroupLabelSubDescriptor for one audioProgramme" % where)
        seen[programme] = True
        if programme not in programmes:
            rep.error("2067-204:7.2.2", "%s: no audioProgramme with this ID in the <axml> ADM metadata" % where)
            continue
        label, name, language = programmes[programme]
        title = view.get(UL_TITLE)
        title = _utf16(title) if title is not None else None
        if label is not None and title != label:
            rep.error("2067-204:7.2.2", "%s: MCA Title %r, shall be the first audioProgrammeLabel %r" % (where, title, label))
        elif label is None and name is not None and title != name:
            rep.warn("2067-204:7.2.2", "%s: MCA Title %r, should be the audioProgrammeName %r" % (where, title, name))
        spoken = view.get(UL_SPOKEN_LANGUAGE)
        spoken = _iso7(spoken) if spoken is not None else None
        if bool(spoken) != bool(language):
            # 5.4.2: present if and only if the soundfield group has a primary spoken language; the audioProgrammeLanguage
            # attribute is taken as that language
            rep.warn("2067-204:5.4.2", "%s: RFC 5646 Spoken Language %r, the audioProgramme language is %r" % (where, spoken, language))
    if programmes is not None:
        if not programmes:
            rep.error("2067-204:7.2.2", "the <axml> ADM metadata defines no audioProgramme")
        for programme in programmes:
            if programme not in seen:
                rep.error("2067-204:7.2.2", "audioProgramme %s has no ADMSoundfieldGroupLabelSubDescriptor" % programme)
