# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The rules of SMPTE ST 2098-2:2022 between the fields of an IAFrame (clause 10, Annex C) and its audio elements."""

from mxf_iab_bitstream import (
    ALWAYS_USE, FRAME_RATES, ID_BED, ID_BED_REMAP, ID_DLC, ID_OBJECT, ID_PCM, SAMPLE_COUNT, SAMPLE_RATES, walk,
)
from mxf_iab_dlc import DlcError, decode

DEFINITIONS = (ID_BED, ID_BED_REMAP, ID_OBJECT)
MAX_DECODED = 4000  # AudioDataDLC elements decoded in a file: some 20 seconds

_L, _LC, _C, _RC, _R, _LSS, _LS, _LRS, _RRS, _RSS, _RS, _LTS, _RTS, _LFE, _LH, _RH, _CH, _LSH, _RSH = range(0x13)
_TS, _TOPS = 0x17, {0x80, 0x81, 0x82, 0x83}
SCREEN = {_L, _C, _R, _LFE}
# UseCase code -> ChannelIDs of its Soundfield Group or sound system: Tables 1 and 19, ST 428-12 Table 3, ST 2098-5 Table 2, BS.2051-2
CONFIGURATIONS = {
    0x01: SCREEN | {_LS, _RS},
    0x02: SCREEN | {_LSS, _RSS, _LRS, _RRS},
    0x03: SCREEN | {_LC, _RC, _LS, _RS},
    0x04: SCREEN | {_LS, _RS, _LH, _CH, _RH, _LSH, _RSH, _TS},
    0x05: SCREEN | {_LSS, _RSS, _LRS, _RRS, _LH, _CH, _RH, _LSH, _RSH, _TS},
    0x06: SCREEN | {_LSS, _RSS, _LRS, _RRS, _LTS, _RTS},
    0x30: {_L, _R},
    0x31: SCREEN | {_LS, _RS} | _TOPS,
    0x32: SCREEN | {_LSS, _RSS, _LRS, _RRS} | _TOPS,
}
CHANNELS = set(range(0x18)) | set(range(0x80, 0x8A))  # Table 19
MAX_RENDERED = {0: 128, 1: 64}  # C.1 item 1, by SampleRate


def _activated(element, use_case):
    return not element["conditional"] or element["use_case"] in (use_case, ALWAYS_USE)


def _active_children(element, use_case):
    """The children that replace or remix their parent: Table 4 has no other kinds with a UseCase."""
    kinds = {ID_BED: (ID_BED, ID_BED_REMAP), ID_OBJECT: (ID_OBJECT,)}.get(element["id"], ())
    return [e for e in element["children"] if e["id"] in kinds and _activated(e, use_case)]


def _rendered(element, use_case):
    """10.2.5, 10.3.2 and 10.5.1: how many channels or objects an element renders in a Target Environment."""
    if not _activated(element, use_case):
        return 0
    active = _active_children(element, use_case)
    if active and active[0]["id"] == element["id"]:
        return _rendered(active[0], use_case)
    if element["id"] == ID_OBJECT:
        return 1
    if active:
        return max(active[0]["source"], active[0]["destination"])
    return element["channels"]


def _check_channels(note, name, channels):
    if len(set(channels)) != len(channels):
        note("10.4.4" if name == "DestinationChannelID" else "10.3.5", name + " %s twice in one element", _first_repeated(channels))
    unknown = sorted(set(channels) - CHANNELS)
    if unknown:
        note("10.3.5", name + " %#x is reserved", unknown[0])
    elif channels and not any(set(channels) <= c for c in CONFIGURATIONS.values()):
        # Table 19 has channels of sound system H, and Table 1 does not have that system
        level = "WARN" if set(channels) & set(range(0x84, 0x8A)) else "ERROR"
        note("10.4.4" if name == "DestinationChannelID" else "10.3.5", "the " + name + " codes %s are not of one configuration of Table 1",
             ", ".join("%#x" % c for c in sorted(set(channels))), level=level)


def _first_repeated(values):
    return next(v for v in values if values.count(v) > 1)


def _check_tree(note, frame, elements, definitions):
    """MetaIDs, UseCases, hierarchy, channels and MaxRendered of an IAFrame."""
    seen = set()
    for e in definitions:
        if (e["id"], e["meta_id"]) in seen:
            note("10.3.1", "two elements %#x with MetaID %d", e["id"], e["meta_id"])
        seen.add((e["id"], e["meta_id"]))
        if e["conditional"] and e["use_case"] not in CONFIGURATIONS and e["use_case"] != ALWAYS_USE:
            note("5.3", "UseCase %#x is reserved", e["use_case"])
        if e["id"] == ID_BED:
            _check_channels(note, "ChannelID", e["channel_ids"])
        for outputs in e.get("outputs", ()):
            _check_channels(note, "DestinationChannelID", outputs)
        for child in e["children"]:
            if child["id"] == e["id"] and any(c["id"] == e["id"] for c in child["children"]):
                note("C.1", "a child of element %#x has a child of the same kind", e["id"])
    # an environment that no UseCase of the frame names is one more case
    environments = {e["use_case"] for e in definitions if e["conditional"] and e["use_case"] in CONFIGURATIONS} | {None}
    for e in definitions:
        for use_case in environments:
            if len(_active_children(e, use_case)) > 1:
                note("10.3.2" if e["id"] == ID_BED else "10.5.1", "more than one child of element %#x, MetaID %d, is activated at the same time", e["id"], e["meta_id"])
                break
    roots = [e for e in elements if e["id"] in (ID_BED, ID_OBJECT)]
    most = max(sum(_rendered(e, use_case) for e in roots) for use_case in environments)
    if frame["max_rendered"] != most:
        note("10.2.5", "MaxRendered is %d, the elements give %d", frame["max_rendered"], most)
    limit = MAX_RENDERED.get(frame["sample_rate"])
    if limit is not None and frame["max_rendered"] > limit:
        note("C.1", "MaxRendered is %d, shall not exceed %d at this SampleRate", frame["max_rendered"], limit)


def _check_audio(note, frame, audio, definitions, decoded):
    """The references to the audio elements, and their samples. Returns how many AudioDataDLC elements were decoded."""
    ids = [e["audio_id"] for e in audio]
    if 0 in ids:
        note("10.7.1", "the AudioDataID of an audio element is 0")
    if len(set(ids)) != len(ids):
        note("10.7.1", "two audio elements with AudioDataID %d", _first_repeated(ids))
    for e in definitions:
        lost = next((i for i in e.get("audio_ids", ()) if i and i not in ids), None)
        if lost is not None:
            note("10.3.6", "AudioDataID %d of element %#x is not in the IAFrame", lost, e["id"])
    if frame["frame_rate"] not in FRAME_RATES or frame["sample_rate"] not in SAMPLE_RATES:
        return 0
    size = SAMPLE_COUNT[frame["frame_rate"]] * (frame["sample_rate"] + 1) * (3 if frame["bit_depth"] == 1 else 2)
    count = 0
    for e in audio:
        if e["id"] == ID_PCM:
            if e["pcm_bytes"] != size:
                note("9.7", "AudioDataPCM holds %d bytes of samples, Table 18 gives %d", e["pcm_bytes"], size)
        elif decoded + count < MAX_DECODED:
            count += 1
            try:
                samples = decode(e["dlc"], frame["frame_rate"], frame["sample_rate"])
            except DlcError as error:
                note(error.clause, "AudioDataDLC with AudioDataID %d: %s", e["audio_id"], error)
                continue
            if max(samples) > 0x7FFFFFFF or min(samples) < -0x80000000:
                note("10.2.3", "AudioDataDLC with AudioDataID %d: a sample is outside the range of the bit depth", e["audio_id"])
    return count


def check_bitstream(rep, frames):
    """The rules of ST 2098-2 on the frames of parse_bitstream(). Each kind of finding is reported once, with its first frame."""
    reported, decoded, skipped = set(), 0, 0
    for number, frame in enumerate(frames, 1):
        def note(clause, text, *values, level="ERROR", number=number):
            if (clause, text) not in reported:
                reported.add((clause, text))
                message = "IAFrame %d: %s" % (number, text % values if values else text)
                if level == "WARN":
                    rep.warn("2098-2:" + clause, message)
                else:
                    rep.error("2098-2:" + clause, message)

        for level, clause, text, values in frame["faults"]:
            note(clause, text, *values, level=level)
        if frame["version"] != 1:
            note("10.2.1", "Version is %d, shall be 1", frame["version"])
        if frame["sample_rate"] not in SAMPLE_RATES:
            note("10.2.2", "SampleRate code %d is reserved", frame["sample_rate"])
        if frame["bit_depth"] > 1:
            note("10.2.3", "BitDepth code %d is reserved", frame["bit_depth"])
        if frame["frame_rate"] not in FRAME_RATES:
            note("10.2.4", "FrameRate code %d is reserved", frame["frame_rate"])
        elements = list(walk(frame["elements"]))
        definitions = [e for e in elements if e["id"] in DEFINITIONS]
        _check_tree(note, frame, frame["elements"], definitions)
        audio = [e for e in elements if e["id"] in (ID_PCM, ID_DLC)]
        done = _check_audio(note, frame, audio, definitions, decoded)
        decoded += done
        skipped += sum(1 for e in audio if e["id"] == ID_DLC) - done if decoded >= MAX_DECODED else 0
    if skipped:
        rep.not_read("ST 2098-2", "the audio of %d AudioDataDLC elements, after the first %d" % (skipped, MAX_DECODED))
