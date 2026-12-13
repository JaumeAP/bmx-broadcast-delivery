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

import xml.etree.ElementTree as ET

from mxf_klv import *  # noqa: F401,F403
from mxf_adm import (_generic_streams, _uint, _array, ADM_FRAMEWORK_LABEL, KIND_ADM_AUDIO_METADATA, KIND_ADM_CHNA,
                     KIND_ADM_SOUNDFIELD_GROUP, KIND_RIFF_DEFINITION, KIND_RIFF_REFERENCES, SOUND_DESCRIPTOR_KINDS,
                     UL_PROFILE_LEVELS, UL_RIFF_CHUNK_ID, UL_RIFF_STREAM_ID, UL_RIFF_STREAM_IDS, UL_STREAM_ID_LINK1)
from mxf_mca import _Items, _owners, _ul, _utf16, _iso7, UL_CHANNEL_ID, UL_CONTENT, UL_SPOKEN_LANGUAGE, UL_TAG_SYMBOL, UL_USE_CLASS

UL_TITLE = _ul("060e2b34.0101010e.01051000.00000000")
UL_TITLE_VERSION = _ul("060e2b34.0101010e.01051100.00000000")
UL_PROGRAMME_ID = _ul("060e2b34.0101010e.0402030b.02000000")
UL_CONTENT_ID = _ul("060e2b34.0101010e.0402030b.03000000")
UL_OBJECT_ID = _ul("060e2b34.0101010e.0402030b.04000000")
KIND_MULTIPLE_DESCRIPTOR = 0x44
OTHER_MCA_KINDS = {0x6B: "AudioChannelLabelSubDescriptor", 0x6C: "SoundfieldGroupLabelSubDescriptor",
                   0x6D: "GroupOfSoundfieldGroupsLabelSubDescriptor"}


class _Quiet:
    """Report stand-in: mxf_adm.py already reports the Generic Stream errors."""

    def error(self, *_):
        pass


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _programmes(rep, payload):
    """audioProgramme elements of the <axml> XML document: {ID: (first audioProgrammeLabel, name, language)}.
    None when the XML is not well-formed or has not exactly one audioFormatExtended (ST 2131 11.2)."""
    try:
        root = ET.fromstring(bytes(payload).rstrip(b"\x00"))
    except (ET.ParseError, LookupError, ValueError) as e:
        rep.error("2067-204:5.2", "<axml> XML document is not well-formed (ST 2131 11.2): %s" % e)
        return None
    formats = [e for e in root.iter() if _local(e.tag) == "audioFormatExtended"]
    if len(formats) != 1:
        rep.error("2067-204:5.2", "<axml> XML document has %d audioFormatExtended elements, shall have one (ST 2131 11.2)" % len(formats))
        return None
    programmes = {}
    for e in formats[0].iter():
        if _local(e.tag) != "audioProgramme":
            continue
        labels = [c.text or "" for c in e if _local(c.tag) == "audioProgrammeLabel"]
        programmes[e.get("audioProgrammeID")] = (labels[0] if labels else None, e.get("audioProgrammeName"), e.get("audioProgrammeLanguage"))
    return programmes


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
    if len(subs(KIND_ADM_CHNA)) != 1:
        rep.error("2067-204:5.2", "the Sound Track references %d ADM_CHNASubDescriptors, the Standard ADM Constraints need one" % len(subs(KIND_ADM_CHNA)))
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
    if len(references) == 1:
        ids = [int.from_bytes(i, "big") for i in _array(_Items(references[0], ul_tags).get(UL_RIFF_STREAM_IDS), 4) or []]
        referenced = [chunks.get(i) for i in ids]
        axml = [i for i in ids if chunks.get(i) == b"axml"]
        if len(axml) != 1 or b"bxml" in referenced or b"sxml" in referenced:
            rep.error("2067-204:5.2", "the Sound Track references %d <axml> Chunks and %s <bxml> or <sxml>, the Standard ADM Constraints need one <axml> and none" % (
                len(axml), "some" if b"bxml" in referenced or b"sxml" in referenced else "no"))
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
        stream = _generic_streams(_Quiet(), partitions, klvs, data).get(axml[0], [])
        if stream and stream[0][1]:
            programmes = _programmes(rep, stream[0][1])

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
