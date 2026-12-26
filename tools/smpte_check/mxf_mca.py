# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""SMPTE ST 377-4:2021 Multichannel Audio Labeling checks of mxf_smpte_check.py.

MCALabelSubDescriptor Items use dynamic Local Tags, so every Item is found through the Primer Pack.
"""

import re
import struct

from mxf_klv import *  # noqa: F401,F403
from mxf_structure import batch_refs

KIND_AUDIO_CHANNEL = 0x6B  # Table 2
KIND_SOUNDFIELD_GROUP = 0x6C
KIND_GROUP_OF_SOUNDFIELD_GROUPS = 0x6D
KIND_ADM_SOUNDFIELD_GROUP = 0x8112  # ST 2131 10.3: subclass of SoundfieldGroupLabelSubDescriptor
MCA_KINDS = {
    0x6A: "MCALabelSubDescriptor",
    KIND_AUDIO_CHANNEL: "AudioChannelLabelSubDescriptor",
    KIND_SOUNDFIELD_GROUP: "SoundfieldGroupLabelSubDescriptor",
    KIND_GROUP_OF_SOUNDFIELD_GROUPS: "GroupOfSoundfieldGroupsLabelSubDescriptor",
    KIND_ADM_SOUNDFIELD_GROUP: "ADMSoundfieldGroupLabelSubDescriptor",
}


def _ul(text):
    return bytes.fromhex(text.replace(".", ""))


# Item ULs, Tables 3 to 5. Byte 8 (the registry version) is not compared.
UL_DICTIONARY_ID = _ul("060e2b34.0101010e.01030701.01000000")
UL_LINK_ID = _ul("060e2b34.0101010e.01030701.05000000")
UL_TAG_SYMBOL = _ul("060e2b34.0101010e.01030701.02000000")
UL_CHANNEL_ID = _ul("060e2b34.0101010e.0103040a.00000000")
UL_SPOKEN_LANGUAGE = _ul("060e2b34.0101010d.03010102.03150000")
UL_PARTITION_KIND = _ul("060e2b34.0101010e.01040105.00000000")
UL_PARTITION_NUMBER = _ul("060e2b34.0101010e.01040106.00000000")
UL_CONTENT = _ul("060e2b34.0101010e.03020102.22000000")
UL_USE_CLASS = _ul("060e2b34.0101010e.03020102.23000000")
UL_SPOKEN_LANGUAGE_ATTRIBUTE = _ul("060e2b34.0101010e.03020102.26000000")
UL_ADDITIONAL_LANGUAGES = _ul("060e2b34.0101010e.03020102.27000000")
UL_ADDITIONAL_ATTRIBUTES = _ul("060e2b34.0101010e.03020102.28000000")
UL_SOUNDFIELD_GROUP_LINK = _ul("060e2b34.0101010e.01030701.06000000")
UL_GROUP_OF_SOUNDFIELD_GROUPS_LINK = _ul("060e2b34.0101010e.01030701.04000000")
UL_SUB_DESCRIPTORS = _ul("060e2b34.01010109.06010104.06100000")  # ST 377-1 GenericDescriptor SubDescriptors


# RFC 5646 2.1: langtag, privateuse, and the irregular grandfathered tags (the regular ones match langtag)
LANGUAGE_TAG = re.compile(
    r"(?:[a-z]{2,3}(?:-[a-z]{3}){0,3}|[a-z]{4,8})(?:-[a-z]{4})?(?:-(?:[a-z]{2}|[0-9]{3}))?(?:-(?:[a-z0-9]{5,8}|[0-9][a-z0-9]{3}))*"
    r"(?:-[0-9a-wy-z](?:-[a-z0-9]{2,8})+)*(?:-x(?:-[a-z0-9]{1,8})+)?|x(?:-[a-z0-9]{1,8})+"
    r"|en-gb-oed|i-(?:ami|bnn|default|enochian|hak|klingon|lux|mingo|navajo|pwn|tao|tay|tsu)|sgn-(?:be-fr|be-nl|ch-de)", re.IGNORECASE | re.ASCII)


def is_language_tag(text):
    """Well-formed per RFC 5646 2.2.9; the subtags are not looked up in the IANA registry."""
    return LANGUAGE_TAG.fullmatch(text) is not None


def _ul_key(ul):
    return bytes(ul[:7]) + bytes(ul[8:])


def primer_map(header_hm, data):
    """UL (version byte removed) to Local Tag, from the Primer Pack of the Header Metadata."""
    for _, key, vpos, length in header_hm:
        if key == PRIMER_KEY:
            try:
                _, entries = parse_primer(data[vpos : vpos + length])
            except ValueError:
                return {}
            return {_ul_key(ul): tag for tag, ul in entries}
    return {}


class _Items:
    """Items of one set looked up by UL through the Primer."""

    def __init__(self, items, ul_tags):
        self.items = items
        self.ul_tags = ul_tags

    def get(self, ul):
        tag = self.ul_tags.get(_ul_key(ul))
        return self.items.get(tag) if tag is not None else None

    def has(self, ul):
        return self.get(ul) is not None


def _utf16(value):
    try:
        return bytes(value).decode("utf-16-be").rstrip("\x00")
    except UnicodeDecodeError:
        return None


def _iso7(value):
    return bytes(value).rstrip(b"\x00").decode("ascii", "replace")


def _owners(sets, by_uid, ul_tags):
    """MCA label Instance UID -> [(owning Essence Descriptor UID, Source Package UID or None)]."""
    sub_tag = ul_tags.get(_ul_key(UL_SUB_DESCRIPTORS))
    package_of = {}  # descriptor UID -> Package UID
    for kind, items in sets:
        if kind != KIND_SOURCE_PACKAGE or 0x4701 not in items or 0x4401 not in items:
            continue
        desc = items[0x4701]
        package_of[desc] = items[0x4401]
        entry = by_uid.get(desc)
        if entry is not None and 0x3F01 in entry[1]:  # Multiple Descriptor: File Descriptors
            for ref in batch_refs(entry[1][0x3F01]) or []:
                package_of[ref] = items[0x4401]
    owners = {}
    if sub_tag is None:
        return owners
    for kind, items in sets:
        uid = items.get(0x3C0A)
        if uid is None or sub_tag not in items:
            continue
        for ref in batch_refs(items[sub_tag]) or []:
            owners.setdefault(ref, []).append((uid, package_of.get(uid)))
    return owners


def check_mca_keys(rep, header_hm):
    """6.2, Tables 1 and 2: the bytes of the Set Keys that do not select the class."""
    for _, key, _, _ in header_hm:
        if key[:5] != LOCAL_SET_PREFIX or key[8:12] != b"\x0d\x01\x01\x01" or key[13] != 0x01 or key[14] not in MCA_KINDS:
            continue
        if key[5] not in (0x13, 0x53) or key[6:8] != b"\x01\x01" or key[12] != 0x01 or key[15] != 0x00:
            rep.error("377-4:6.2", "%s Set Key %s is not the key of Tables 1 and 2" % (MCA_KINDS[key[14]], key.hex()))


def _check_link_ids(rep, parsed, owners):
    """6.3.2: an MCA Link ID identifies one Audio Channel, Soundfield Group or Group of Soundfield Groups. Several labels
    may describe the same group, so labels that share an ID shall describe the same thing."""
    seen = {}  # MCA Link ID -> (what it identifies, label)
    for kind, where, items, raw, _, _ in parsed:
        link = items.get(UL_LINK_ID)
        if link is None:
            continue
        if kind == KIND_AUDIO_CHANNEL:
            thing = (kind, items.get(UL_CHANNEL_ID), tuple(sorted(desc for desc, _ in owners.get(raw.get(0x3C0A), []))))
        else:
            thing = (kind, items.get(UL_DICTIONARY_ID))
        first, label = seen.setdefault(bytes(link), (thing, where))
        if first != thing:
            rep.error("377-4:6.3.2", "%s and %s have the same MCA Link ID %s and describe different things" % (label, where, link.hex()))


def check_mca(rep, sets, ul_tags):
    """ST 377-4 5.1, 6.1, 6.3 and 6.4 to 6.6 on every MCALabelSubDescriptor of the Header Metadata."""
    labels = [(kind, items) for kind, items in sets if kind in MCA_KINDS]
    if not labels:
        return
    by_uid = {items[0x3C0A]: (kind, items) for kind, items in sets if 0x3C0A in items}
    owners = _owners(sets, by_uid, ul_tags)
    rep.info("377-4:6.1", "%d MCALabelSubDescriptors: ST 377-4 applies" % len(labels))

    by_link = {}  # (kind, MCA Link ID) -> set of Package UIDs
    parsed = []
    for set_kind, raw in labels:
        name = MCA_KINDS[set_kind]
        # ST 2131 10.3: an ADM Soundfield Group follows the Soundfield Group provisions of ST 377-4
        kind = KIND_SOUNDFIELD_GROUP if set_kind == KIND_ADM_SOUNDFIELD_GROUP else set_kind
        items = _Items(raw, ul_tags)
        uid = raw.get(0x3C0A)
        owner = owners.get(uid, [])
        if kind == 0x6A:
            rep.error("377-4:6.1", "%s is abstract: use one of the three concrete subclasses" % name)
        if not owner:
            rep.error("377-4:6.1", "%s %s is not referenced by an Essence Descriptor's SubDescriptors" % (name, uid.hex() if uid else "?"))
        packages = {pkg for _, pkg in owner if pkg is not None}
        dictionary_id, link, symbol_raw = items.get(UL_DICTIONARY_ID), items.get(UL_LINK_ID), items.get(UL_TAG_SYMBOL)
        if dictionary_id is None or len(dictionary_id) != 16:
            rep.error("377-4:6.3", "%s: MCA Label Dictionary ID missing or not 16 bytes" % name)
        if link is None or len(link) != 16:
            rep.error("377-4:6.3", "%s: MCA Link ID missing or not 16 bytes" % name)
        symbol = _utf16(symbol_raw) if symbol_raw is not None else None
        if symbol_raw is None:
            rep.error("377-4:6.3", "%s: MCA Tag Symbol missing" % name)
        elif symbol is None or not 2 <= len(symbol) <= 8 or not symbol.isascii() or not symbol.isalnum() or not symbol[0].isalpha():
            rep.error("377-4:6.3.3", "%s: MCA Tag Symbol %r is not 2 to 8 alphanumeric characters starting with a letter" % (name, symbol))
        where = "%s %s" % (name, symbol or "?")
        _check_pairs(rep, where, items)
        if link is not None and len(link) == 16:
            by_link.setdefault((kind, bytes(link)), set()).update(packages)
        parsed.append((kind, where, items, raw, packages, set_kind))

    _check_links(rep, parsed, by_link)
    _check_channel_ids(rep, parsed, owners)
    _check_link_ids(rep, parsed, owners)


def _check_pairs(rep, where, items):
    """6.3.6, 6.3.20: language tags. 6.3.12, 6.3.15, 6.3.16, 6.3.19 to 6.3.21: Items that require or exclude another Item."""
    if items.has(UL_PARTITION_KIND) != items.has(UL_PARTITION_NUMBER):
        rep.error("377-4:6.3.12", "%s: MCA Partition Number shall be present if and only if MCA Partition Kind is present" % where)
    if items.has(UL_CONTENT) != items.has(UL_USE_CLASS):
        rep.error("377-4:6.3.15", "%s: MCA Content and MCA Use Class shall be present together" % where)
    language = items.get(UL_SPOKEN_LANGUAGE)
    has_language = language is not None and _iso7(language) != ""
    if has_language and not is_language_tag(_iso7(language)):
        rep.error("377-4:6.3.6", "%s: RFC 5646 Spoken Language %r is not a well-formed RFC 5646 tag" % (where, _iso7(language)))
    if items.has(UL_SPOKEN_LANGUAGE_ATTRIBUTE) and not has_language:
        rep.error("377-4:6.3.19", "%s: MCA Spoken Language Attribute without RFC 5646 Spoken Language" % where)
    additional = items.get(UL_ADDITIONAL_LANGUAGES)
    if additional is not None and not has_language:
        rep.error("377-4:6.3.20", "%s: RFC 5646 Additional Spoken Languages without RFC 5646 Spoken Language" % where)
    for tag in _iso7(additional or b"").split():
        if not is_language_tag(tag):
            rep.error("377-4:6.3.20", "%s: additional spoken language %r is not a well-formed RFC 5646 tag" % (where, tag))
    attributes = items.get(UL_ADDITIONAL_ATTRIBUTES)
    if attributes is not None and additional is None:
        rep.error("377-4:6.3.21", "%s: MCA Additional Language Attributes without RFC 5646 Additional Spoken Languages" % where)
    elif attributes is not None:
        n_lang, n_attr = len(_iso7(additional).split()), len(_iso7(attributes).split())
        if n_lang != n_attr:
            rep.error("377-4:6.3.21", "%s: %d Additional Language Attributes for %d Additional Spoken Languages" % (where, n_attr, n_lang))


def _uuid_array(value):
    """UUID Array (8-byte header then 16-byte entries). None when malformed."""
    if len(value) < 8:
        return None
    count, size = struct.unpack(">II", value[:8])
    if size != 16 or len(value) != 8 + 16 * count:
        return None
    return [bytes(value[8 + 16 * i : 24 + 16 * i]) for i in range(count)]


def _check_links(rep, parsed, by_link):
    """5.1.1.1, 5.1.2.1, 5.1.3.1, 6.1, 6.4.1, 6.5.1: links between labels resolve within the same File Package."""
    referenced = set()  # (kind, link) referenced by a label of the level below
    for kind, where, items, _, packages, _ in parsed:
        if kind == KIND_AUDIO_CHANNEL:
            value = items.get(UL_SOUNDFIELD_GROUP_LINK)
            targets = [bytes(value)] if value is not None else []
            target_kind, clause = KIND_SOUNDFIELD_GROUP, "6.4.1"
        elif kind == KIND_SOUNDFIELD_GROUP:
            value = items.get(UL_GROUP_OF_SOUNDFIELD_GROUPS_LINK)
            targets = _uuid_array(value) if value is not None else []
            if targets is None:
                rep.error("377-4:6.5.1", "%s: GroupOfSoundfieldGroupsLinkID is not a UUID array" % where)
                continue
            target_kind, clause = KIND_GROUP_OF_SOUNDFIELD_GROUPS, "6.5.1"
        else:
            continue
        for target in targets:
            referenced.add((target_kind, target))
            found = by_link.get((target_kind, target))
            if found is None:
                rep.error("377-4:" + clause, "%s: link %s matches no %s MCA Link ID" % (where, target.hex(), MCA_KINDS[target_kind]))
            elif packages and found and not packages & found:
                rep.error("377-4:6.1", "%s: linked %s is in another File Package" % (where, MCA_KINDS[target_kind]))
    for kind, where, items, _, _, set_kind in parsed:
        link = items.get(UL_LINK_ID)
        if set_kind == KIND_ADM_SOUNDFIELD_GROUP:
            continue  # ST 2131 10.3: referenced by zero or more Audio Channel labels
        if kind in (KIND_SOUNDFIELD_GROUP, KIND_GROUP_OF_SOUNDFIELD_GROUPS) and link is not None and (kind, bytes(link)) not in referenced:
            below = "AudioChannelLabelSubDescriptor" if kind == KIND_SOUNDFIELD_GROUP else "SoundfieldGroupLabelSubDescriptor"
            clause = "5.1.2.1" if kind == KIND_SOUNDFIELD_GROUP else "5.1.3.1"
            rep.error("377-4:" + clause, "%s is referenced by no %s" % (where, below))


def _check_channel_ids(rep, parsed, owners):
    """5.1.1.1 and 6.3.5: each Audio Channel label is associated with one channel, by MCA Channel ID."""
    per_descriptor = {}
    for kind, where, items, raw, _, _ in parsed:
        if kind != KIND_AUDIO_CHANNEL:
            continue
        value = items.get(UL_CHANNEL_ID)
        if value is None:
            continue
        if len(value) != 4:
            rep.error("377-4:6.3.5", "%s: MCA Channel ID is %d bytes, shall be 4 (UInt32)" % (where, len(value)))
            continue
        channel = struct.unpack(">I", value)[0]
        if channel == 0:
            rep.error("377-4:6.3.5", "%s: MCA Channel ID is 0, channels are numbered from 1 (ST 377-1 B.23)" % where)
        for desc, _ in owners.get(raw.get(0x3C0A), []):
            per_descriptor.setdefault(desc, []).append((channel, where, items.get(UL_SOUNDFIELD_GROUP_LINK)))
    for channels in per_descriptor.values():
        seen = {}
        for channel, where, group in channels:
            if channel in seen:
                other, other_group = seen[channel]
                # 5.1.1.1 binds each label to one channel; it does not forbid two labels on one channel.
                rep.warn("377-4:5.1.1.1", "%s and %s share MCA Channel ID %d in one Essence Descriptor" % (other, where, channel))
                if None not in (group, other_group) and group != other_group:
                    rep.error("377-4:5.1.1.1", "MCA Channel ID %d is in two Soundfield Groups, shall be in at most one" % channel)
            seen[channel] = where, group
