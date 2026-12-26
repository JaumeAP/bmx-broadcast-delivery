# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The bitstream limits of SMPTE RDD 57:2021 (IAB Profile 1 for a D-Cinema Package), for mxf_smpte_check.py --rdd57 and dcp_iab_check.py.

The clauses are the item numbers of the document (B1, O4, IM2). Each kind of finding is reported once, with its first frame."""

import re

from mxf_iab_bitstream import ALWAYS_USE, FRAME_RATES, ID_BED, ID_BED_REMAP, ID_OBJECT, ID_TOOL, ID_USER, ID_ZONE19, KNOWN, SAMPLE_RATES, walk

LAST_RATE = 5  # FrameRate codes 0 to 5: 24, 25, 30, 48, 50 and 60
MAX_CHANNELS, MAX_OBJECTS, MAX_RENDERED, MAX_ID = 10, 118, 128, 0xFFFF
CHANNELS = {0x0, 0x2, 0x4, 0x5, 0x7, 0x8, 0x9, 0xB, 0xC, 0xD}
SPREAD_1D = 2
# Table 4: the first seven zones of the sets 1 to 5, each one with the two overhead zones (a) and without them (b)
_ZONES = ((1, 1, 1, 1, 1, 0, 0), (1, 1, 1, 0, 0, 1, 1), (0, 1, 0, 0, 0, 1, 1), (1, 1, 1, 0, 0, 0, 0), (0, 0, 0, 1, 1, 1, 1))
ZONE_SETS = {zones + (top, top) for zones in _ZONES for top in (0, 1)} | {(1,) * 7 + (0, 0)}  # and the set 6


def _conditional(element):
    return element["conditional"] and element["use_case"] != ALWAYS_USE


def _bed_faults(bed):
    if bed["children"]:
        yield "B1", "the SubElementCount of a BedDefinition is %d, shall be 0" % len(bed["children"])
    others = sorted(set(bed["channel_ids"]) - CHANNELS)
    if others:
        yield "B2", "ChannelID %#x in a Bed, not one of 7.1 DS or 9.1 OH" % others[0]
    if bed["channels"] > MAX_CHANNELS:
        yield "8.1.3", "a Bed of %d channels, the most is %d" % (bed["channels"], MAX_CHANNELS)
    if any(bed["gains"]):
        yield "B3", "ChannelGainPrefix is %d, shall be 0" % next(g for g in bed["gains"] if g)
    if _conditional(bed):
        yield "B4", "a conditional Bed with BedUseCase %#x, shall be 0xff" % bed["use_case"]
    if bed["decorrelation"]:
        yield "B6", "ChannelDecorInfoExists is 1, shall be 0"


def _object_faults(element):
    if element["meta_id"] > MAX_OBJECTS:
        yield "O1", "the MetaID of an ObjectDefinition is %d, the most is %d" % (element["meta_id"], MAX_OBJECTS)
    if element["children"]:
        yield "O1", "the SubElementCount of an ObjectDefinition is %d, shall be 0" % len(element["children"])
    if _conditional(element):
        yield "O9", "a conditional object with ObjectUseCase %#x, shall be 0xff" % element["use_case"]
    for panning in element["panning"]:
        if panning["snap_tolerance"]:
            yield "O2", "ObjectSnapTolerance present"
        if panning["zones"] is not None and panning["zones"] not in ZONE_SETS:
            yield "O4", "ZoneGainPrefix %s, not one of the sets of Table 4" % "".join(str(z) for z in panning["zones"])
        if panning["gain"]:
            yield "O5", "ObjectGainPrefix is %d, shall be 0" % panning["gain"]
        if panning["spread"] != SPREAD_1D:
            yield "O6", "ObjectSpreadMode is %d, shall be 2" % panning["spread"]
        if panning["decorrelation"] > 1:
            yield "O8", "ObjectDecorCoefPrefix is %d, shall be 0 or 1" % panning["decorrelation"]


def _frame_faults(frame):
    if SAMPLE_RATES.get(frame["sample_rate"]) != 48000:
        yield "8.1.1", "SampleRate code %d, shall be 0 (48 kHz)" % frame["sample_rate"]
    if frame["frame_rate"] > LAST_RATE:
        yield "8.1.2", "FrameRate code %d (%s), shall be 0 to 5" % (frame["frame_rate"], "%d/%d" % FRAME_RATES[frame["frame_rate"]] if frame["frame_rate"] in FRAME_RATES else "reserved")
    if frame["max_rendered"] > MAX_RENDERED:
        yield "8.1.5", "MaxRendered is %d, the most is %d" % (frame["max_rendered"], MAX_RENDERED)
    elements = list(walk(frame["elements"]))
    kinds = [e["id"] for e in elements]
    if kinds.count(ID_BED) > 1:
        yield "8.1.6", "%d Beds, the most is 1 (B7)" % kinds.count(ID_BED)
    if kinds.count(ID_OBJECT) > MAX_OBJECTS:
        yield "8.1.4", "%d objects, the most is %d (O7)" % (kinds.count(ID_OBJECT), MAX_OBJECTS)
    for kind, item, name in ((ID_BED_REMAP, "B5", "BedRemap"), (ID_ZONE19, "O3", "ObjectZoneDefinition19"), (ID_TOOL, "IM2", "AuthoringToolInfo"),
                             (ID_USER, "IM3", "UserData")):
        if kind in kinds:
            yield item, "a %s element is present" % name
    for e in elements:
        if e["id"] not in KNOWN:
            yield "IM1", "element %#x is not defined in ST 2098-2" % e["id"]
        if max([e.get("audio_id", 0), *e.get("audio_ids", ())]) > MAX_ID:
            yield "IM4", "an AudioDataID is above 0xffff"
        if e.get("meta_id", 0) > MAX_ID:
            yield "IM5", "a MetaID is above 0xffff"
        if e["id"] == ID_BED:
            yield from _bed_faults(e)
        elif e["id"] == ID_OBJECT:
            yield from _object_faults(e)


def check_rdd57(rep, frames):
    """frames: those of parse_bitstream()."""
    if not frames:
        rep.not_read("RDD 57", "the bitstream, no IAB frame could be read")
        return
    reported = set()
    for number, frame in enumerate(frames, 1):
        for item, text in _frame_faults(frame):
            kind = item, re.sub(r"0x[0-9a-f]+|\d+", "", text)
            if kind not in reported:
                reported.add(kind)
                rep.error("rdd57:" + item, "IAFrame %d: %s" % (number, text))
    if not any(e["id"] == ID_BED for frame in frames for e in frame["elements"]):
        rep.error("rdd57:6.2", "no Bed in the bitstream, shall be 7.1 DS or 9.1 OH")
    rep.info("rdd57:8", "%d IAFrames read" % len(frames))
