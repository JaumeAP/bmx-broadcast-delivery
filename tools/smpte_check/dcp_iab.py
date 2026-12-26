# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The rules of SMPTE ST 429-19:2023 (Immersive Audio in a D-Cinema Package) and sections 6 and 7 of SMPTE RDD 57:2021 on a
Composition Playlist and the facts of its Track Files, for dcp_iab_check.py."""

import re
import xml.etree.ElementTree as ET
from collections import namedtuple
from fractions import Fraction

CPL = "{http://www.smpte-ra.org/schemas/429-7/2006/CPL}"
AUX = "{http://www.dolby.com/schemas/2012/AD}"  # ST 429-18 14.2
META = "{http://www.smpte-ra.org/schemas/429-16/2014/CPL-Metadata}"
IAB_CODING = "060e2b34.04010105.0e090604.00000000"  # ST 429-18 Table 4
CONFIGURATION_4 = bytes.fromhex("060e2b340401010b0402021003010400")  # ST 429-2 Tables A.1 and A.2
FSK_LABEL, FSK_SYMBOL, FSK_NAME = bytes.fromhex("060e2b340401010d0302011000000000"), "FSKSync", "FSK Sync"  # ST 430-12 Tables 6 and 7
FSK_CHANNEL = 14
SOUNDFIELD = {"L", "R", "C", "LFE", "Ls", "Rs", "Lss", "Rss", "Lrs", "Rrs", "Lc", "Rc", "Cs"}  # ST 428-12 Table 2
APPLICATION_SCOPE = "http://isdcf.com/ns/cplmd/app"
PROFILE_1 = ("IAB Profile", "SMPTE-ST-2098-2:2019-P1")

# A Track File: error lines of its own check, None when the kind does not have the value.
# labels: [(MCA Channel ID or None, dictionary UL, tag symbol, tag name)]. fsk: (whether channel 14 has the synchronization signal,
# findings as in Report.items), None when it was not read
Asset = namedtuple("Asset", "path kind channels assignment labels edit_rate duration errors fsk")


class NotCpl(Exception):
    pass


def read_cpl(raw):
    """The root element of a Composition Playlist."""
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise NotCpl("the document has a DTD")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        raise NotCpl("not XML: %s" % e)
    if root.tag != CPL + "CompositionPlaylist":
        raise NotCpl("not an ST 429-7 CompositionPlaylist: %s" % root.tag)
    return root


def _text(element, path):
    found = element.find(path) if element is not None else None
    return (found.text or "").strip() if found is not None else None


def asset_ids(root):
    """The Id of each Track File of the MainSound and AuxData elements."""
    return {(_text(a, CPL + "Id") or "").lower() for a in root.iter() if a.tag in (CPL + "MainSound", AUX + "AuxData")}


def _rate(text):
    parts = (text or "").split()
    if len(parts) == 2 and all(p.isdigit() and int(p) for p in parts):
        return Fraction(int(parts[0]), int(parts[1]))
    return None


def check_composition(rep, root, assets):
    """ST 429-19. assets: {Id: Asset} of the Track Files that were found."""
    reels = [r.find(CPL + "AssetList") for r in root.iterfind("%sReelList/%sReel" % (CPL, CPL))]
    reels = [list(r) if r is not None else [] for r in reels]
    sounds = [[a for a in r if a.tag == CPL + "MainSound"] for r in reels]
    immersive = [[a for a in r if a.tag == AUX + "AuxData"] for r in reels]
    if not any(immersive):
        rep.error("429-19:6.1", "no AuxData element, this is not an Immersive Audio Composition")
        return
    rep.info("429-19:6.1", "Immersive Audio Composition of %d reels" % len(reels))
    channels = set()
    for n, (sound, aux) in enumerate(zip(sounds, immersive), 1):
        where = "reel %d" % n
        if len(aux) > 1:
            rep.error("429-19:6.3", "%s: %d AuxData elements, shall be one" % (where, len(aux)))
        if not aux:
            rep.warn("429-19:6.3", "%s: no AuxData element, each reel should have one" % where)
        if not sound:
            rep.error("429-19:6.2" if aux else "429-19:6.3", "%s: no MainSound element" % where)
        for element in aux:
            _check_aux(rep, where, element, _find(rep, where, element, assets))
        for element in sound:
            asset = _find(rep, where, element, assets)
            if asset is not None:
                channels.add(asset.channels)
                _check_sound(rep, where, asset, bool(aux))
    if len(channels) > 1:
        rep.error("429-19:6.3", "the MainSound Track Files have %s channels, shall have the same number" % " and ".join(str(c) for c in sorted(channels)))
    _check_metadata(rep, root)


def _find(rep, where, element, assets):
    identity = (_text(element, CPL + "Id") or "").lower()
    if identity not in assets:
        rep.warn("429-19:5", "%s: the Track File %s is not in the folder" % (where, identity or "without Id"))
        rep.not_read("ST 429-19", "Track Files that are not in the folder")
    return assets.get(identity)


def _check_aux(rep, where, element, asset):
    """ST 429-18 14.3 and 14.4: the AuxData element, and 7.2: its Track File."""
    data_type = (_text(element, AUX + "DataType") or "").lower()
    if data_type != "urn:smpte:ul:" + IAB_CODING:
        rep.error("429-18:14.4", "%s: DataType %r, shall be urn:smpte:ul:%s" % (where, data_type, IAB_CODING))
    if asset is None:
        return
    if asset.kind != "iab":
        rep.error("429-19:7.2", "%s: %s is not an ST 429-18 Immersive Audio Track File" % (where, asset.path))
        return
    if asset.errors:
        rep.error("429-19:7.2", "%s: %s has %d errors of ST 429-18 and ST 2098-2, the first one: %s" % (where, asset.path, len(asset.errors), asset.errors[0]))
    rate, duration = _rate(_text(element, CPL + "EditRate")), _text(element, CPL + "IntrinsicDuration")
    if rate != asset.edit_rate:
        rep.error("429-18:14.3", "%s: AuxData EditRate %s, the Track File has %s" % (where, rate, asset.edit_rate))
    if duration != str(asset.duration):
        rep.error("429-18:14.3", "%s: AuxData IntrinsicDuration %s, the Track File has %s" % (where, duration, asset.duration))


def _check_sound(rep, where, asset, has_immersive):
    """7.1: a Sound Track File of the composition."""
    if asset.kind != "sound":
        rep.error("429-19:7.1", "%s: %s is not a Sound Track File" % (where, asset.path))
        return
    if asset.assignment != CONFIGURATION_4:
        rep.error("429-19:7.1.3", "%s: ChannelAssignment %s, shall be Configuration 4 (%s)" % (
            where, asset.assignment.hex() if asset.assignment else "absent", CONFIGURATION_4.hex()))
    for channel, label, symbol, name in asset.labels:
        if channel == FSK_CHANNEL and (label, symbol, name) != (FSK_LABEL, FSK_SYMBOL, FSK_NAME):
            rep.error("429-19:6.4", "%s: the label of channel 14 is %s %r %r, ST 430-12 gives %s %r %r" % (
                where, label.hex(), symbol, name, FSK_LABEL.hex(), FSK_SYMBOL, FSK_NAME))
    _check_soundfield(rep, where, [symbol for _, _, symbol, _ in asset.labels])
    if not has_immersive:
        return
    if asset.channels < FSK_CHANNEL:
        rep.error("429-19:7.1.1", "%s: %d channels, the synchronization signal shall be in channel 14" % (where, asset.channels))
    elif asset.fsk is None:
        rep.not_read("ST 429-19", "the synchronization signal of encrypted sound")
    else:
        found, items = asset.fsk
        rep.items += [(level, clause, "%s: %s" % (where, text)) for level, clause, text in items]
        if not found:
            rep.error("429-19:7.1.1", "%s: no synchronization signal of ST 430-12 in channel 14" % where)


def _check_soundfield(rep, where, symbols):
    """7.1.2: what the names say. Whether a channel is part of the Immersive Sound programme is not in its samples."""
    main = [s for s in symbols if s in SOUNDFIELD]
    if main:
        rep.warn("429-19:7.1.2", "%s: channels %s, should only be channels of no soundfield" % (where, ", ".join(main)))


def _check_metadata(rep, root):
    """6.4: the metadata of ST 429-16, and the sub descriptors of the channels when the CPL repeats them."""
    for text in {(e.text or "").strip() for e in root.iter(META + "MainSoundConfiguration")}:
        tokens = text.partition("/")[2].split(",")
        found = tokens[FSK_CHANNEL - 1] if len(tokens) >= FSK_CHANNEL else None
        if found != FSK_SYMBOL:
            rep.error("429-19:6.4", "MainSoundConfiguration %r: channel 14 is %s, shall be FSKSync" % (text, found or "absent"))
        _check_soundfield(rep, "MainSoundConfiguration", tokens)
    for element in root.iter():
        if element.tag.rpartition("}")[2] != "AudioChannelLabelSubDescriptor":
            continue
        values = {child.tag.rpartition("}")[2]: (child.text or "").strip() for child in element}
        if values.get("MCAChannelID") != str(FSK_CHANNEL) and values.get("MCATagSymbol") != FSK_SYMBOL:
            continue
        label = re.sub("[^0-9a-f]", "", values.get("MCALabelDictionaryID", "").lower().rpartition(":")[2])
        if (label, values.get("MCATagSymbol"), values.get("MCATagName")) != (FSK_LABEL.hex(), FSK_SYMBOL, FSK_NAME):
            rep.error("429-19:6.4", "AudioChannelLabelSubDescriptor of the synchronization signal: %s %r %r, ST 430-12 gives %s %r %r" % (
                label or "no label", values.get("MCATagSymbol"), values.get("MCATagName"), FSK_LABEL.hex(), FSK_SYMBOL, FSK_NAME))


def check_identification(rep, root):
    """RDD 57 section 7: IAB in the name of the content and the profile in the metadata. Without them it is legacy content."""
    title = _text(root, CPL + "ContentTitleText") or ""
    named = any("IAB" in field.split("-") for field in title.split("_")[1:])
    profile = False
    for extension in root.iter(META + "ExtensionMetadata"):
        if extension.get("scope") == APPLICATION_SCOPE and _text(extension, META + "Name") == "Application":
            for p in extension.iter(META + "Property"):
                profile = profile or (_text(p, META + "Name"), _text(p, META + "Value")) == PROFILE_1
    if named and profile:
        rep.info("rdd57:7", "identified as IAB Profile 1")
    elif not named and not profile:
        rep.info("rdd57:7.3", "no IAB in ContentTitleText and no IAB Profile in the metadata: legacy content of Profile 1")
    elif named:
        rep.warn("rdd57:7.2", "IAB in ContentTitleText, and no ExtensionMetadata with IAB Profile SMPTE-ST-2098-2:2019-P1")
    else:
        rep.warn("rdd57:7.1", "the ExtensionMetadata gives IAB Profile 1, and the Audio Type of ContentTitleText is not IAB")
