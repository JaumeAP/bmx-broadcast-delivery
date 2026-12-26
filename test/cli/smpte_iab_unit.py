#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_iab.py (ST 2067-201, ST 429-18 and RDD 60, structure and labels).

The Header Metadata sets, partitions and KLV list are built by hand in memory, checked once as valid and then broken one
rule at a time. Files written by raw2bmx --iab (RDD 60 and ST 2067-201) are checked in test_raw2bmx_iab.cmake; bmx writes
no ST 429-18 file. The valid variant of each case must not raise the clause.
Usage: smpte_iab_unit.py CHECKER_DIR
"""

import copy
import os
import struct
import sys

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from create_test_iab import bitstream_frame, element, plex8  # noqa: E402
import mxf_iab as m  # noqa: E402
import mxf_klv as k  # noqa: E402

failures = []
count = 0


def expect(rep, name, clause, text, present):
    global count
    count += 1
    hit = any(i[1] == clause and text in i[2] for i in rep.items)
    if hit != present:
        failures.append("%s: %s %r %s\n    got: %s" % (name, clause, text, "not raised" if present else "raised on valid input",
                                                    [i[1:] for i in rep.items if i[0] != "INFO"][:6]))


def case(name, run, mutate, clause, text):
    rep = k.Report()
    run(lambda d: d)(rep)
    expect(rep, name + " (valid)", clause, text, False)
    rep = k.Report()
    run(mutate)(rep)
    expect(rep, name, clause, text, True)


def ul(text):
    return bytes.fromhex(text.replace(".", ""))


def utf16(text):
    return text.encode("utf-16-be")


def local_set(key, items):
    body = b"".join(struct.pack(">HH", tag, len(v)) + v for tag, v in items.items())
    return key + b"\x83" + len(body).to_bytes(3, "big") + body


def batch(uls):
    return struct.pack(">II", len(uls), 16) + b"".join(uls)


TAG_DICT, TAG_SYMBOL, TAG_NAME, TAG_CHANNEL, TAG_CONFORMS, TAG_SUBS = 0x8001, 0x8002, 0x8003, 0x8004, 0x8005, 0x8006
UL_TAGS = {m._ul_key(m.UL_DICTIONARY_ID): TAG_DICT, m._ul_key(m.UL_TAG_SYMBOL): TAG_SYMBOL, m._ul_key(m.UL_TAG_NAME): TAG_NAME,
           m._ul_key(m.UL_CHANNEL_ID): TAG_CHANNEL, m._ul_key(m.UL_CONFORMS_TO): TAG_CONFORMS,
           m._ul_key(m.UL_SUB_DESCRIPTORS): TAG_SUBS}
IMF_KEY = ul("060e2b34.01020101.0d010301.16010d01")
PCM_ELEMENT = ul("060e2b34.01020101.0d010301.16010100")


def imf_sets():
    return [
        (m.KIND_PREFACE, {TAG_CONFORMS: batch([m.IMF_IAB_FILE_LABEL])}),
        (m.KIND_IAB_DESCRIPTOR, {0x3004: m.IMF_IAB_CONTAINER, 0x3D06: m.IMF_IAB_CODING, 0x3D01: struct.pack(">I", 24)}),
        (m.KIND_IAB_SOUNDFIELD, {TAG_DICT: m.IAB_SOUNDFIELD, TAG_SYMBOL: utf16("IAB"), TAG_NAME: utf16("IAB")}),
    ]


def imf(mutate):
    def run(rep):
        sets, klvs = imf_sets(), [(0, IMF_KEY, 0, 0)]
        sets, klvs = mutate((sets, klvs))
        m._check_imf(rep, sets, UL_TAGS, klvs, [], b"", [])
    return run


def item(kind, tag, value):
    def mut(state):
        sets, klvs = copy.deepcopy(state[0]), state[1]
        for s_kind, items in sets:
            if s_kind == kind:
                if value is None:
                    items.pop(tag, None)
                else:
                    items[tag] = value
        return sets, klvs
    return mut


def add_set(kind, items):
    return lambda state: (state[0] + [(kind, items)], state[1])


def drop_kind(kind):
    return lambda state: ([s for s in state[0] if s[0] != kind], state[1])


def keys(*new):
    return lambda state: (state[0], [(0, key, 0, 0) for key in new])


D, S, N = m.KIND_IAB_DESCRIPTOR, m.KIND_IAB_SOUNDFIELD, None
case("no IAB descriptor", imf, drop_kind(D), "2067-201:5.9", "0 IAB Essence Descriptors")
case("two IAB descriptors", imf, add_set(D, {}), "2067-201:5.9", "2 IAB Essence Descriptors")
case("container label", imf, item(D, 0x3004, m.DCI_CONTAINER), "2067-201:5.9", "Table 5 sets")
case("container label absent", imf, item(D, 0x3004, N), "2067-201:5.9", "label absent")
case("Codec item", imf, item(D, 0x3005, b"\x00" * 16), "2067-201:5.9", "Codec item")
case("sound coding", imf, item(D, 0x3D06, b"\x00" * 16), "2067-201:5.9", "Table 6 sets")
case("sound coding absent", imf, item(D, 0x3D06, N), "2067-201:5.9", "Sound Essence Coding absent")
case("quantization bits", imf, item(D, 0x3D01, struct.pack(">I", 16)), "2067-201:5.6.2", "Quantization Bits 16")
case("quantization bits absent", imf, item(D, 0x3D01, N), "2067-201:5.6.2", "Quantization Bits absent")
case("electro-spatial", imf, item(D, 0x3D05, b"\x01"), "2067-201:5.9", "Electro-Spatial Formulation 1")
case("no soundfield label", imf, drop_kind(S), "2067-201:5.10.2", "0 IAB Soundfield Label")
case("two soundfield labels", imf, add_set(S, {}), "2067-201:5.10.2", "2 IAB Soundfield Label")
for kind, name in ((m.KIND_AUDIO_CHANNEL, "AudioChannelLabelSubDescriptor"), (m.KIND_SOUNDFIELD_GROUP, "SoundfieldGroupLabelSubDescriptor"),
                   (m.KIND_GROUP_OF_SOUNDFIELD_GROUPS, "GroupOfSoundfieldGroupsLabelSubDescriptor")):
    case("forbidden " + name, imf, add_set(kind, {}), "2067-201:5.10.2", "holds a " + name)
case("dictionary id", imf, item(S, TAG_DICT, b"\x00" * 16), "2067-201:5.10.4", "Table 9 label")
case("tag symbol", imf, item(S, TAG_SYMBOL, utf16("ABC")), "2067-201:5.10.4", "Tag Symbol 'ABC'")
case("tag symbol absent", imf, item(S, TAG_SYMBOL, N), "2067-201:5.10.4", "Tag Symbol missing")
case("tag name", imf, item(S, TAG_NAME, utf16("ABC")), "2067-201:5.10.4", "Tag Name 'ABC'")
case("tag name absent", imf, item(S, TAG_NAME, N), "2067-201:5.10.3", "Tag Name missing")
case("channel id", imf, item(S, TAG_CHANNEL, struct.pack(">I", 1)), "2067-201:C.2", "MCA Channel ID")
case("conforms to", imf, item(m.KIND_PREFACE, TAG_CONFORMS, batch([b"\x00" * 16])), "2067-201:5.2", "does not list")
case("conforms to malformed", imf, item(m.KIND_PREFACE, TAG_CONFORMS, b"\x00" * 5), "2067-201:5.2", "does not list")
case("conforms to absent", imf, item(m.KIND_PREFACE, TAG_CONFORMS, N), "2067-201:5.2", "does not list")
case("no preface", imf, drop_kind(m.KIND_PREFACE), "2067-201:5.2", "does not list")
case("no element", imf, keys(), "2067-201:5.5", "IAB Sound Element is missing")
case("element key", imf, keys(ul("060e2b34.01020101.0d010301.15010d01")), "2067-201:5.5", "not the IMF IAB element key")
case("element key nn", imf, keys(ul("060e2b34.01020101.0d010301.16010e01")), "2067-201:5.5", "not the IMF IAB element key")
case("two elements", imf, keys(IMF_KEY, IMF_KEY), "2067-201:5.5", "2 Generic Container elements")
case("two elements, other number", imf, keys(IMF_KEY, IMF_KEY[:15] + b"\x02"), "2067-201:5.5", "2 Generic Container elements")
case("element of another kind", imf, keys(IMF_KEY, ul("060e2b34.01020101.0d010301.16010100")), "2067-201:5.5",
     "2 Generic Container elements")

# ST 429-18
DESC_UID, SUB_UID = bytes([1]) * 16, bytes([2]) * 16
EC_ENCRYPTED = ul("060e2b34.0401010b.0d010301.020b0100")


def dci_state():
    desc = {0x3C0A: DESC_UID, 0x3004: m.DCI_CONTAINER, 0x3E01: m.DCI_CODING, TAG_SUBS: batch([SUB_UID])}
    return {"sets": [(m.DCI_DESCRIPTOR_KEY, desc), (m.DCI_SUBDESCRIPTOR_KEY, {0x3C0A: SUB_UID})],
            "partitions": [{"ecs": [m.DCI_CONTAINER]}], "klvs": [(0, m.DCI_ELEMENT_KEY, 0, 0)]}


def dci(mutate):
    def run(rep):
        st = mutate(dci_state())
        data = b"".join(local_set(key, items) for key, items in st["sets"])
        hm, pos = [], 0
        for key, items in st["sets"]:
            blob = local_set(key, items)
            hm.append((pos, key, pos + 20, len(blob) - 20))
            pos += len(blob)
        raw = m._raw_sets(hm, data)
        klvs = list(st["klvs"])
        if "element" in st:
            klvs = [e for e in klvs if e[1] != m.DCI_ELEMENT_KEY]
            klvs.append((len(data), m.DCI_ELEMENT_KEY, len(data), len(st["element"])))
            data += st["element"]
        m._check_dci(rep, raw, UL_TAGS, klvs, st["partitions"], data)
        # detection and the full entry point
        m.check_iab(rep, hm, data, [], UL_TAGS, st["partitions"], klvs, [])
    return run


def dci_item(tag, value, which=0):
    def mut(st):
        st = copy.deepcopy(st)
        items = st["sets"][which][1]
        if value is None:
            items.pop(tag, None)
        else:
            items[tag] = value
        return st
    return mut


def dci_set(**changes):
    def mut(st):
        st = copy.deepcopy(st)
        st.update(changes)
        return st
    return mut


case("DCI container label", dci, dci_item(0x3004, m.IMF_IAB_CONTAINER), "429-18:8", "Table 2 sets")
case("DCI container label absent", dci, dci_item(0x3004, None), "429-18:8", "label absent")
case("DCI coding", dci, dci_item(0x3E01, b"\x00" * 16), "429-18:11", "Table 4 sets")
case("DCI coding absent", dci, dci_item(0x3E01, None), "429-18:11", "Data Essence Coding absent")
case("DCI no subdescriptor link", dci, dci_item(TAG_SUBS, None), "429-18:12.1", "references 0")
case("DCI dangling subdescriptor", dci, dci_item(TAG_SUBS, batch([bytes([9]) * 16])), "429-18:12.1", "references 0")
case("DCI two subdescriptors", dci, lambda st: dci_item(TAG_SUBS, batch([SUB_UID, SUB_UID]))(st), "429-18:12.1", "references 2")
case("DCI no descriptor", dci, dci_set(sets=[(m.DCI_SUBDESCRIPTOR_KEY, {0x3C0A: SUB_UID})]), "429-18:9", "0 Immersive Audio Data Essence Descriptors")
case("DCI partition label", dci, dci_set(partitions=[{"ecs": [m.IMF_IAB_CONTAINER]}]), "429-18:8", "partition 0 does not list")
case("DCI no element", dci, dci_set(klvs=[]), "429-18:6.1", "no Immersive Audio Data Element")
case("DCI element key", dci, dci_set(klvs=[(0, ul("060e2b34.01020105.0e090601.00000002"), 0, 0)]), "429-18:6.1", "shall be")

# IAB bitstream (ST 2098-2): IABitstream frames built by hand
def bitstring(bits):
    bits += "0" * (-len(bits) % 8)
    return bytes(int(bits[i : i + 8], 2) for i in range(0, len(bits), 8))


def children(elements):
    return plex8(len(elements)) + b"".join(element(i, p) for i, p in elements)


def description(text=None):
    return bytes([0x80]) + text + b"\x00" if text is not None else b"\x01"


def bed(meta, conditional=False, use_case=0xFF, kids=(), text=None, channels="", reserved="0110000000", count=0):
    """BedDefinition (Table 6). channels: bit string of the ChannelCount channel entries."""
    bits = ("1" + format(use_case, "08b") if conditional else "0") + format(count, "04b") + channels + reserved
    return (m.ID_BED, plex8(meta) + bitstring(bits) + description(text) + children(list(kids)))


def pan_block(first, gain=False, snap=None, zones=False, spread="01", spread_bits="", decor=False, reserved="001"):
    """One ObjectDefinition sub block with PanInfoExists. snap: None, "no tolerance" or "tolerance"."""
    bits = "" if first else "1"
    bits += ("10" + "0000000001") if gain else "00"
    bits += reserved + "0111111111111111" * 2 + "0" * 16
    bits += {None: "0", "no tolerance": "1" + "0" + "0", "tolerance": "1" + "1" + "0" * 12 + "0"}[snap]
    bits += ("1" + "".join("10" + "0000000001" if n % 2 else "00" for n in range(9))) if zones else "0"
    bits += spread + spread_bits + "0000"
    bits += ("10" + "00000001") if decor else "00"
    return bits


def obj(meta, conditional=False, use_case=0xFF, kids=(), text=None, blocks=None, reserved_bit="0", lead="1", frame_blocks=8):
    """ObjectDefinition (Table 8) for a frame rate with frame_blocks sub blocks."""
    head = ("1" + lead + format(use_case, "08b") if conditional else "0") + reserved_bit
    blocks = blocks if blocks is not None else [pan_block(True)] + ["0"] * (frame_blocks - 1)
    payload = plex8(meta) + plex8(1) + bitstring(head + "".join(blocks))
    return (m.ID_OBJECT, payload + description(text) + children(list(kids)))


def remap(meta, source=0, use_case=0x01):
    """BedRemap (Table 7) to no channel, for 8 sub blocks."""
    return (m.ID_BED_REMAP, plex8(meta) + bytes([use_case]) + bitstring(format(source, "04b") + "0000" + "0" * 7) + b"\x00")


ZONE19 = (m.ID_ZONE19, bitstring("00" * 19 + "0" * 7))
DLC = (m.ID_DLC, plex8(1) + struct.pack(">H", 9) + bytes(9))  # silence at 24 frames per second: 10 sub blocks of 0 bits


def pcm(samples=2000, width=3):
    return (m.ID_PCM, plex8(1) + b"\x00" * (samples * width))


def iaframe(version=1, rate=0, depth=1, frame_rate=0, elements=None, extra=b"", count=None, size_delta=0, element_delta=0, rendered=0):
    elements = [bed(1), pcm()] if elements is None else elements
    body = bytes([version, (rate << 6) | (depth << 4) | frame_rate]) + plex8(rendered) + plex8(len(elements) if count is None else count)
    body += b"".join(element(i, p, len(p) + element_delta) for i, p in elements) + extra
    return element(m.ID_FRAME, body, len(body) + size_delta)


def stream(frame=None, preamble=b"\x11\x22", ptag=1, ftag=2, plen_delta=0, flen_delta=0):
    frame = iaframe() if frame is None else frame
    return bitstream_frame(preamble, frame, ptag, ftag, len(preamble) + plen_delta, len(frame) + flen_delta)


def parsed(value):
    def run(mutate):
        def go(rep):
            data = mutate(value)
            m._read_frames(rep, [(0, IMF_KEY, 0, len(data))], data)
        return go
    return run


GOOD = stream()
good_frames = m.parse_bitstream(GOOD)
assert len(good_frames) == 1 and good_frames[0]["bit_depth"] == 1 and len(good_frames[0]["elements"]) == 2
assert len(m.parse_bitstream(GOOD + GOOD)) == 2
bs = parsed(GOOD)
for name, fn, text in (
        ("Preamble tag", lambda v: stream(ptag=3), "PreambleTag is 0x3"),
        ("IAFrame tag", lambda v: stream(ftag=1), "IAFrameTag is 0x1"),
        ("Preamble header truncated", lambda v: v[:3], "inside the Preamble header"),
        ("IAFrame header truncated", lambda v: v[: 5 + 2 + 3], "inside the IAFrame header"),
        ("Preamble length", lambda v: stream(plen_delta=100000), "PreambleLength"),
        ("IAFrame length", lambda v: stream(flen_delta=100000), "IAFrameLength"),
        ("first element", lambda v: stream(iaframe().replace(b"\x08", b"\x10", 1)), "first element is not the IAFrame"),
        ("frame size", lambda v: stream(iaframe(size_delta=3)), "IAFrame ElementSize"),
        ("element size", lambda v: stream(iaframe(elements=[pcm()], element_delta=100000)), "runs past its parent"),
        ("trailing bytes", lambda v: stream(iaframe(extra=b"\x00\x00")), "bytes after the last"),
        ("missing element", lambda v: stream(iaframe(count=3)), "ends inside"),
        ("Plex escape", lambda v: stream(plex8(m.ID_FRAME) + plex8(11) + bytes([1, 0x10]) + plex8(1) + plex8(1) + b"\xff" * 7), "Plex(8) value above"),
        ("short bed", lambda v: stream(iaframe(elements=[(m.ID_BED, b"")])), "element 0x10"),
        ("short object", lambda v: stream(iaframe(elements=[(m.ID_OBJECT, b"\x01")])), "element 0x40"),
        ("bed reserved", lambda v: stream(iaframe(elements=[bed(1, reserved="0110000001")])), "reserved field is not 0x180"),
        ("bed decor reserved", lambda v: stream(iaframe(elements=[bed(1, count=1, channels="0001" + "00000001" + "00" + "1" + "0001" + "00")])), "reserved ChannelDecor bits"),
        ("bed trailing", lambda v: stream(iaframe(elements=[(m.ID_BED, bed(1)[1] + b"\x00\x00")])), "bytes after the last sub-element"),
        ("object reserved 1", lambda v: stream(iaframe(elements=[obj(1, True, lead="0")])), "reserved bit after ConditionalObject"),
        ("object reserved 0", lambda v: stream(iaframe(elements=[obj(1, reserved_bit="1")])), "reserved bit is not 0"),
        ("object reserved 001", lambda v: stream(iaframe(elements=[obj(1, blocks=[pan_block(True).replace("001", "010", 1)] + ["0"] * 7)])), "reserved field is not 0b001"),
        ("object trailing", lambda v: stream(iaframe(elements=[(m.ID_OBJECT, obj(1)[1] + b"\x00\x00")])), "bytes after the last sub-element"),
        ("BedRemap at frame level", lambda v: stream(iaframe(elements=[(m.ID_BED_REMAP, plex8(1))])), "BedRemap outside a BedDefinition"),
        ("zone at frame level", lambda v: stream(iaframe(elements=[(m.ID_ZONE19, b"")])), "ObjectZoneDefinition19 outside an ObjectDefinition"),
        ("child past parent", lambda v: stream(iaframe(elements=[bed(1, kids=[(m.ID_BED, b"")], text=None)[0:1] + (bed(1)[1][:-1] + b"\x01\x10\x7f",)])), "runs past its parent"),
        ("short pcm", lambda v: stream(iaframe(elements=[(m.ID_PCM, b"")])), "element 0x400")):
    rep = k.Report()
    bs(lambda v, fn=fn: fn(v))(rep)
    expect(rep, "bitstream " + name, "2098-2:8.1", text, True)
rep = k.Report()
bs(lambda v: v)(rep)
expect(rep, "bitstream valid", "2098-2:8.1", "", False)

# Beds and Objects with every optional field present are read to the end
RICH = iaframe(elements=[
    bed(1, True, 0xFF, kids=[bed(2, text=b"Nested"), remap(3, 2)], text=b"Dialog",
        count=2, channels="0001" + "00000001" + "10" + "0000000001" + "1" + "0000" + "10" + "00000001"
        + "0010" + "00000010" + "00" + "0"),
    obj(5, True, 0xFF, text=b"Obj", kids=[obj(6), ZONE19], blocks=[
        pan_block(True, gain=True, snap="tolerance", zones=True, spread="00", spread_bits="00000001", decor=True),
        pan_block(False, snap="no tolerance", spread="10", spread_bits="0" * 12),
        pan_block(False, spread="11", spread_bits="0" * 36)] + ["0"] * 5),
    pcm()])
rich_frame = m.parse_bitstream(stream(RICH))[0]
flat = list(m.walk(rich_frame["elements"]))
assert [hex(e["id"]) for e in flat] == ["0x10", "0x10", "0x20", "0x40", "0x40", "0x80", "0x400"], [hex(e["id"]) for e in flat]
assert flat[0]["description"] == (0x80, b"Dialog") and flat[3]["description"] == (0x80, b"Obj") and flat[2]["meta_id"] == 3


# rules on parsed frames
def frames_of(**kw):
    return [m.parse_iaframe(stream(iaframe(**kw))[5 + 2 + 5:])]


def rules(prefix, frames, descriptors=()):
    def run(rep):
        m._check_frames(rep, prefix, [(0, frames)], list(descriptors))
        if prefix == "2067-201":
            m._imf_frame_rules(rep, frames)
    return run


def two(**kw):
    return frames_of() + frames_of(**kw)


def rate(num, den):
    return struct.pack(">ii", num, den)


for prefix, c_const, c_depth in (("2067-201", "5.6.1", "5.6.2"), ("429-18", "7.2.1", "7.2.3")):
    base = rules(prefix, frames_of())
    for name, kw, clause, text in (
            ("bit depth changes", {"depth": 0}, prefix + ":" + c_const, "BitDepth changes"),
            ("frame rate changes", {"frame_rate": 1}, prefix + ":" + c_const, "FrameRate changes"),
            ("sample rate changes", {"rate": 1}, prefix + ":" + c_const, "SampleRate changes"),
            ("version changes", {"version": 3}, prefix + ":" + ("5.6.1" if prefix == "2067-201" else "12.2"), "Version changes")):
        rep = k.Report()
        base(rep)
        expect(rep, "%s %s (valid)" % (prefix, name), clause, text, False)
        rep = k.Report()
        rules(prefix, two(**kw))(rep)
        expect(rep, "%s %s" % (prefix, name), clause, text, True)
    for name, kw, clause, text in (
            ("version", {"version": 2}, "2098-2:10.2.1", "Version is 2"),
            ("sample rate reserved", {"rate": 2}, "2098-2:10.2.2", "SampleRate code 2"),
            ("16 bit", {"depth": 0, "elements": [bed(1), pcm(width=2)]}, prefix + ":" + c_depth, "shall be 24 bits"),
            ("frame rate reserved", {"frame_rate": 12}, "2098-2:10.2.4", "FrameRate code 12"),
            ("PCM size", {"elements": [bed(1), pcm(samples=1999)]}, "2098-2:9.7", "AudioDataPCM holds")):
        rep = k.Report()
        rules(prefix, frames_of(**kw))(rep)
        expect(rep, "%s %s" % (prefix, name), clause, text, True)
    # 96 kHz and 24000/1001 sample counts
    rep = k.Report()
    rules(prefix, frames_of(rate=1, frame_rate=9, elements=[bed(1), pcm(samples=4004)]))(rep)
    expect(rep, prefix + " 96 kHz 24000/1001 PCM", "2098-2:9.7", "AudioDataPCM holds", False)
    # descriptor rates against the first IAFrame
    fr = "5.9" if prefix == "2067-201" else "13.2"
    good = {0x3001: rate(24, 1), 0x3D03: rate(48000, 1)}
    for name, desc, text in (("edit rate", {**good, 0x3001: rate(25, 1)}, "descriptor Sample Rate 25/1"),
                             ("edit rate zero denominator", {**good, 0x3001: rate(24, 0)}, "descriptor Sample Rate 24/0"),
                             ("audio rate", {**good, 0x3D03: rate(96000, 1)}, "descriptor Audio Sampling Rate 96000/1"),
                             ("audio rate fraction", {**good, 0x3D03: rate(48000, 2)}, "descriptor Audio Sampling Rate 48000/2")):
        rep = k.Report()
        rules(prefix, frames_of(), [good])(rep)
        expect(rep, "%s %s (valid)" % (prefix, name), prefix + ":" + fr, text, False)
        rep = k.Report()
        rules(prefix, frames_of(), [desc])(rep)
        expect(rep, "%s %s" % (prefix, name), prefix + ":" + fr, text, True)
    rep = k.Report()
    rules(prefix, frames_of(frame_rate=9), [{0x3001: rate(24000, 1001)}])(rep)
    expect(rep, prefix + " 24000/1001 descriptor", prefix + ":" + fr, "descriptor Sample Rate", False)

# ST 2067-201 5.6.2 and 5.6.3
for name, kw, clause, text in (
        ("DLC", {"elements": [bed(1), DLC, pcm()]}, "2067-201:5.6.2", "AudioDataDLC"),
        ("BedRemap", {"elements": [bed(1, kids=[remap(2)]), pcm()]}, "2067-201:5.6.3.3", "BedRemap"),
        ("conditional bed", {"elements": [bed(1, True, 0x10), pcm()]}, "2067-201:5.6.3.4", "BedDefinition with UseCase 0x10"),
        ("conditional object", {"elements": [bed(1), obj(2, True, 0x20), pcm()]}, "2067-201:5.6.3.4", "ObjectDefinition with UseCase 0x20")):
    rep = k.Report()
    rules("2067-201", frames_of(elements=[bed(1, True, 0xFF), obj(2, True, 0xFF), pcm()]))(rep)
    expect(rep, "IMF " + name + " (valid)", clause, text, False)
    rep = k.Report()
    rules("2067-201", frames_of(**kw))(rep)
    expect(rep, "IMF " + name, clause, text, True)
rep = k.Report()
rules("2067-201", frames_of() + frames_of(elements=[bed(1), bed(2), pcm()]))(rep)
expect(rep, "IMF bed count", "2067-201:5.6.3.2", "differ between IAFrames", True)
rep = k.Report()
rules("2067-201", frames_of() + frames_of())(rep)
expect(rep, "IMF bed count (valid)", "2067-201:5.6.3.2", "differ between IAFrames", False)
rep = k.Report()
m._check_frames(rep, "2067-201", [], [])
expect(rep, "no frames", "2067-201:bitstream", "IAFrames read", False)

# Nested elements, MetaIDs, Object attributes and Max Object Count
def imf_rules(frames, descriptors=()):
    def run(rep):
        m._imf_frame_rules(rep, frames, list(descriptors), UL_TAGS)
    return run


def check(name, frames, clause, text, valid_frames, descriptors=(), valid_descriptors=None):
    rep = k.Report()
    imf_rules(valid_frames, valid_descriptors if valid_descriptors is not None else descriptors)(rep)
    expect(rep, name + " (valid)", clause, text, False)
    rep = k.Report()
    imf_rules(frames, descriptors)(rep)
    expect(rep, name, clause, text, True)


def check_bits(name, frames, clause, text, valid_frames):
    case(name, lambda mutate: rules("rdd60", mutate(valid_frames)), lambda _: frames, clause, text)


# 5.9 and 5.10.3: Items that shall or should be present, and the vocabulary of ST 377-41 (5.10.3)
RECOMMENDED = {}
for number, recommended in enumerate((m.UL_REFERENCE_IMAGE_EDIT_RATE, m.UL_REFERENCE_AUDIO_LEVEL, m.UL_TITLE, m.UL_TITLE_VERSION, m.UL_CONTENT, m.UL_USE_CLASS)):
    UL_TAGS[m._ul_key(recommended)] = RECOMMENDED[recommended] = 0x8100 + number
FULL_LABEL = {m.UL_TITLE: "Title", m.UL_TITLE_VERSION: "Version", m.UL_CONTENT: "PRM", m.UL_USE_CLASS: "FCMP"}


def full(mutate):
    """run() of case(): an IAB Track File that has them."""
    def run(rep):
        sets = imf_sets()
        sets[1][1].update({0x3D03: struct.pack(">ii", 48000, 1), RECOMMENDED[m.UL_REFERENCE_IMAGE_EDIT_RATE]: struct.pack(">ii", 24, 1),
                           RECOMMENDED[m.UL_REFERENCE_AUDIO_LEVEL]: b"\xec"})
        sets[2][1].update({RECOMMENDED[item_ul]: utf16(value) for item_ul, value in FULL_LABEL.items()})
        sets, _ = mutate((sets, None))
        m._check_imf(rep, sets, UL_TAGS, [(0, IMF_KEY, 0, 0)], [], b"", [])
    return run


case("Audio Sampling Rate", full, item(D, 0x3D03, N), "2067-201:5.9", "without the Audio Sampling Rate")
case("Reference Image Edit Rate", full, item(D, RECOMMENDED[m.UL_REFERENCE_IMAGE_EDIT_RATE], N), "2067-201:5.9", "without Reference Image Edit Rate, should")
case("Reference Audio Alignment Level", full, item(D, RECOMMENDED[m.UL_REFERENCE_AUDIO_LEVEL], N), "2067-201:5.9", "without Reference Audio Alignment Level")
for item_ul, name in ((m.UL_TITLE, "MCA Title"), (m.UL_TITLE_VERSION, "MCA Title Version"), (m.UL_CONTENT, "MCA Content"), (m.UL_USE_CLASS, "MCA Use Class")):
    case(name, full, item(S, RECOMMENDED[item_ul], N), "2067-201:5.10.3", "IAB Soundfield Label without %s, should" % name)
case("MCA Use Class value", full, item(S, RECOMMENDED[m.UL_USE_CLASS], utf16("SING")), "2067-201:5.10.3", "SING does not go with MCA Content PRM")

TAG_MAXOBJ = 0x8007
UL_TAGS[m._ul_key(m.UL_MAX_OBJECT_COUNT)] = TAG_MAXOBJ
one = frames_of(elements=[bed(1), obj(2), pcm()])
check("nested BedRemap", frames_of(elements=[bed(1, kids=[remap(9)]), pcm()]), "2067-201:5.6.3.3", "BedRemap", one)
check_bits("duplicate MetaID", frames_of(elements=[bed(1), bed(1), pcm()]), "2098-2:10.3.1", "two elements 0x10 with MetaID 1", one)
check_bits("duplicate nested MetaID", frames_of(elements=[bed(1, kids=[bed(1)]), pcm()]), "2098-2:10.3.1", "two elements 0x10 with MetaID 1", one)
rep = k.Report()
rules("rdd60", frames_of(elements=[bed(1), obj(1), pcm()]))(rep)
expect(rep, "same MetaID, different element", "2098-2:10.3.1", "two elements", False)
check("nested Bed differs", frames_of(elements=[bed(1, kids=[bed(2)]), pcm()]) + frames_of(elements=[bed(1), pcm()]),
      "2067-201:5.6.3.2", "differ between IAFrames", frames_of(elements=[bed(1, kids=[bed(2)]), pcm()]) * 2)
check("nested conditional", frames_of(elements=[bed(1, kids=[bed(2, True, 0x01)]), pcm()]), "2067-201:5.6.3.4", "BedDefinition with UseCase 0x1", one)
for name, other in (("conditional", obj(2, True, 0xFF)), ("use case", obj(2, True, 0xFF)), ("text", obj(2, text=b"X"))):
    base = obj(2, True, 0xFF) if name == "use case" else obj(2)
    if name == "use case":
        other = (m.ID_OBJECT, obj(2, True, 0xFE)[1])
    check("Object " + name, frames_of(elements=[base, pcm()]) + frames_of(elements=[other, pcm()]),
          "2067-201:5.6.3.5", "MetaID 2 changes", frames_of(elements=[base, pcm()]) * 2)
check("nested Object MetaID", frames_of(elements=[obj(2, kids=[obj(3)]), pcm()]) + frames_of(elements=[obj(2, kids=[obj(3, text=b"X")]), pcm()]),
      "2067-201:5.6.3.5", "MetaID 3 changes", frames_of(elements=[obj(2, kids=[obj(3)]), pcm()]) * 2)
objects = frames_of(elements=[obj(1), obj(2, kids=[obj(3)]), pcm()]) + frames_of(elements=[obj(1), pcm()])
check("Max Object Count", objects, "2067-201:5.8.2", "Max Object Count 2", objects, [{TAG_MAXOBJ: struct.pack(">H", 2)}], [{TAG_MAXOBJ: struct.pack(">H", 3)}])
rep = k.Report()
imf_rules(objects, [{}])(rep)
expect(rep, "Max Object Count absent", "2067-201:5.8.2", "Max Object Count", False)
imf_rules([], [{TAG_MAXOBJ: struct.pack(">H", 0)}])(k.Report())

# 5.10.2 and Annex E: IAB Channel SubDescriptors
CHANNEL_ITEMS = (m.UL_BED_META_ID, m.UL_IAB_CHANNEL_ID, m.UL_IAB_DESCRIPTION, m.UL_IAB_DESCRIPTION_TEXT)
for number, channel_ul in enumerate(CHANNEL_ITEMS):
    UL_TAGS[m._ul_key(channel_ul)] = 0x8200 + number


def iab_channels(mutate):
    """A Bed of MetaID 1 with a description and the channels 1 and 2, and a SubDescriptor of each. mutate: {n: values}."""
    channels = "".join("%04d" % int(format(n, "b")) + "00000001" + "00" + "0" for n in (1, 2))
    frames = frames_of(elements=[bed(1, text=b"Dialog", count=2, channels=channels), pcm()])

    def run(rep):
        subs = mutate([[struct.pack(">I", 1), struct.pack(">I", n), b"\x80", utf16("Dialog")] for n in (1, 2)])
        views = [m._Items({0x8200 + n: v for n, v in enumerate(values) if v is not None}, UL_TAGS) for values in subs]
        m._imf_channel_rules(rep, views, [(0, frames)])
    return run


def sub_item(n, value):
    return lambda subs: [[value if i == n else v for i, v in enumerate(subs[0])], subs[1]]


case("IAB Channel SubDescriptor items", iab_channels, sub_item(0, b"\0"), "2067-201:E.2", "without a valid Bed MetaID")
case("IAB Channel SubDescriptor without Audio Description", iab_channels, sub_item(2, None), "2067-201:E.2", "without a valid Bed MetaID")
case("IAB Channel SubDescriptor channel", iab_channels, sub_item(1, struct.pack(">I", 9)), "2067-201:E.2", "no BedDefinition has this channel")
case("IAB Channel SubDescriptor description", iab_channels, sub_item(2, b"\1"), "2067-201:E.2.4", "Audio Description 0x1, the bitstream has 0x80")
case("IAB Channel SubDescriptor text", iab_channels, sub_item(3, utf16("Music")), "2067-201:E.2.5", "is not the one of the bitstream")
case("IAB Channel SubDescriptor without text", iab_channels, sub_item(3, None), "2067-201:E.2.5", "is not the one of the bitstream")
case("one IAB Channel SubDescriptor", iab_channels, lambda subs: subs[:1], "2067-201:5.10.2", "1 of the 2 channels of the Beds")
rep = k.Report()
m._imf_channel_rules(rep, [], [(0, [])])
expect(rep, "no frames, no channels", "2067-201:5.10.2", "", False)

# 5.6.3.2: the configuration of a Bed is constant, and Beds and Objects have no child elements
def one_channel(channel_id):
    return {"count": 1, "channels": format(channel_id, "04b") + "00000001" + "00" + "0"}


for name, base, other in (("ConditionalBed", bed(1), bed(1, True)), ("BedUseCase", bed(1, True), bed(1, True, 0xFE)),
                          ("ChannelCount", bed(1), bed(1, **one_channel(0))),
                          ("ChannelID", bed(1, **one_channel(0)), bed(1, **one_channel(2))),
                          ("AudioDescription", bed(1), bed(1, text=b"X"))):
    check("Bed " + name, frames_of(elements=[base, pcm()]) + frames_of(elements=[other, pcm()]),
          "2067-201:5.6.3.2", "BedDefinition MetaID 1 changes", frames_of(elements=[base, pcm()]) * 2)
check("child of a Bed", frames_of(elements=[bed(1, kids=[bed(2)]), pcm()]), "2067-201:5.6.3.2", "BedDefinition MetaID 1 has a child", one)
check("child of an Object", frames_of(elements=[obj(2, kids=[ZONE19]), pcm()]),
      "2067-201:5.6.3.2", "ObjectDefinition MetaID 2 has a child", one)


# 5.7.2: the Stream Offset of an index entry includes the KL of the element (here 16 + 8 bytes)
def index(*offsets, start=0, entry_len=11):
    entries = b"".join(b"\x00\x00\x80" + struct.pack(">Q", offset) + bytes(entry_len - 11) for offset in offsets)
    return (0, {"start": start, "entry_len": entry_len, "entries": entries})


def imf_indexed(*segments):
    def run(mutate):
        def go(rep):
            data = bytes(24) + GOOD + GOOD
            m._check_imf(rep, imf_sets(), UL_TAGS, [(0, IMF_KEY, 24, len(data) - 24)], [], data, mutate(list(segments)))
        return go
    return run


SECOND = 24 + len(GOOD)
for name, valid, bad, text in (
        ("without the KL", [index(24, SECOND)], [index(0, len(GOOD))], "Edit Unit 0 is 0, shall be 24"),
        ("second frame", [index(24, SECOND)], [index(24, SECOND + 1)], "Edit Unit 1 is %d, shall be %d" % (SECOND + 1, SECOND)),
        ("second segment", [index(24), index(SECOND, start=1)], [index(24), index(24, start=1)], "Edit Unit 1 is 24"),
        ("entries with slices", [index(24, SECOND, entry_len=15)], [index(24, 0, entry_len=15)], "Edit Unit 1 is 0"),
        ("negative start", [index(24, SECOND)], [index(24, SECOND, start=-2)], "Index Start Position is -2"),
        ("Edit Unit Byte Count", [index(24, SECOND)],
         [(0, {"start": 0, "entry_len": 0, "entries": b"", "eubc": len(GOOD)})], "and no Index Entries"),
        ("too many entries", [index(24, SECOND)], [index(24, SECOND, SECOND * 2)], "index entry of Edit Unit 2")):
    case("IMF index " + name, imf_indexed(*valid), lambda _, bad=bad: bad, "2067-201:5.7.2", text)
# ST 2067-5 5.1.1 item 9: the index tables are complete
for name, bad, text in (
        ("too few entries", [index(24)], "mark 1 of the 2 IAFrames"),
        ("without entries", [(0, {"start": None, "entry_len": 0, "entries": b""})], "mark 0 of the 2"),
        ("absent", [], "no readable index table")):
    case("IMF index " + name, imf_indexed(index(24, SECOND)), lambda _, bad=bad: bad, "2067-5:5.1.1", text)


# only the segments with the BodySID of the essence count
def imf_body_sid(mutate):
    def run(rep):
        data = bytes(24) + GOOD + GOOD
        segments = [(n, dict(s, body_sid=sid)) for (n, s), sid in ((index(24, SECOND), mutate(1)), (index(0, 0), 2))]
        m._check_imf(rep, imf_sets(), UL_TAGS, [(0, IMF_KEY, 24, len(data) - 24)],
                     [{"offset": 0, "body_sid": 1, "ecs": []}], data, segments)
    return run


case("IMF index of another BodySID", imf_body_sid, lambda _: 3, "2067-5:5.1.1", "no readable index table")
rep = k.Report()
imf_body_sid(lambda sid: sid)(rep)
expect(rep, "IMF index segment of another BodySID is not read", "2067-201:5.7.2", "", False)
for clause, standard in (("rdd60:4.7", "RDD 60"), ("2067-5:5.1.1", "ST 2067-5")):
    count += 1
    if k.standard_of(clause) != standard:
        failures.append("standard_of(%s) is %s" % (clause, k.standard_of(clause)))


# the index table is required whatever the number of elements
def imf_two_elements(mutate):
    def run(rep):
        data = (bytes(24) + GOOD) * 2
        klvs = [(at, IMF_KEY, at + 24, len(GOOD)) for at in (0, 24 + len(GOOD))]
        m._check_imf(rep, imf_sets(), UL_TAGS, klvs, [], data, mutate([index(24)]))
    return run


case("IMF index absent, two elements", imf_two_elements, lambda _: [], "2067-5:5.1.1", "no readable index table")


# 5.4, 5.9 and 5.7.1: the Edit Rate of the essence Track, the descriptor Sample Rate and the Index Edit Rate are equal
RATE_24, RATE_23976 = struct.pack(">ii", 24, 1), struct.pack(">ii", 24000, 1001)


def imf_rates(mutate):
    def run(rep):
        rates = mutate({"track": RATE_24, "descriptor": RATE_24, "index": RATE_24, "timecode": RATE_24})
        uid = [bytes([n]) * 16 for n in range(1, 7)]
        sets = imf_sets()
        sets[1][1][0x3001] = rates["descriptor"]
        for track, sequence, component, kind, rate in ((0, 1, 2, k.KIND_SOURCE_CLIP, rates["track"]),
                                                       (3, 4, 5, k.KIND_TIMECODE, rates["timecode"])):
            sets += [(k.KIND_TIMELINE_TRACK, {0x3C0A: uid[track], 0x4803: uid[sequence], 0x4B01: rate}),
                     (k.KIND_SEQUENCE, {0x3C0A: uid[sequence], 0x1001: batch([uid[component]])}),
                     (kind, {0x3C0A: uid[component]})]
        number, segment = index(24)
        m._check_imf(rep, sets, UL_TAGS, [(0, IMF_KEY, 24, len(GOOD))], [], bytes(24) + GOOD,
                     [(number, dict(segment, edit_rate=rates["index"]))])
    return run


def rates_with(**changes):
    return lambda rates: dict(rates, **changes)


case("descriptor rate", imf_rates, rates_with(descriptor=RATE_23976), "2067-201:5.9", "Track Edit Rate 24, the descriptor")
case("track rate", imf_rates, rates_with(track=RATE_23976), "2067-201:5.9", "Track Edit Rate 24000/1001, the descriptor")
case("index rate", imf_rates, rates_with(index=RATE_23976), "2067-201:5.7.1", "Index Edit Rate 24000/1001, the Track")
for clause in ("2067-201:5.9", "2067-201:5.7.1"):
    rep = k.Report()
    imf_rates(rates_with(timecode=RATE_23976, index=struct.pack(">ii", 48, 2)))(rep)
    expect(rep, "timecode track rate, unreduced index rate", clause, "Edit Rate 24", False)

# a reserved FrameRate leaves Object content unread, the rules still run and the code is reported
reserved = frames_of(frame_rate=12, elements=[obj(1), pcm()])
assert reserved[0]["elements"][0]["meta_id"] == 1
rep = k.Report()
rules("2067-201", reserved)(rep)
expect(rep, "reserved FrameRate with an Object", "2098-2:10.2.4", "FrameRate code 12", True)

# ST 429-18: one frame per element, AudioDataDLC only
DLC_FRAME = stream(iaframe(elements=[bed(1), DLC]))
case("DCI two frames in one element", dci, dci_set(element=DLC_FRAME + DLC_FRAME), "429-18:6.3", "holds 2 IABitstream frames")
rep = k.Report()
dci(dci_set(element=DLC_FRAME))(rep)
expect(rep, "DCI one frame", "429-18:6.3", "IABitstream frames", False)
expect(rep, "DCI one DLC frame", "429-18:7.2.2", "AudioDataPCM", False)
case("DCI PCM", dci, dci_set(element=GOOD), "429-18:7.2.2", "AudioDataPCM element present")
case("DCI malformed frame", dci, dci_set(element=stream(ptag=9)), "2098-2:8.1", "PreambleTag is 0x9")


# 5.1, 5.4, 7.2.4 to 7.2.7, 10, 12 and 13.1
class DciFile:
    """Two frames, their Track and the items of the SubDescriptor."""

    def __init__(self):
        self.sub = {m.UL_IA_VERSION: b"\x01", m.UL_FIRST_FRAME: struct.pack(">I", 1), m.UL_IAB_SAMPLE_RATE: struct.pack(">ii", 48000, 1)}
        self.frames, self.rate, self.duration, self.extra = [DLC_FRAME] * 2, struct.pack(">ii", 24, 1), 2, []
        self.coding_item = ul("060e2b34.01010105.04030302.00000000")

    def run(self, rep):
        uid = [bytes([n]) * 16 for n in range(1, 4)]
        sets = [(k.KIND_TIMELINE_TRACK, {0x3C0A: uid[0], 0x4803: uid[1], 0x4B01: self.rate}),
                (k.KIND_SEQUENCE, {0x3C0A: uid[1], 0x1001: batch([uid[2]]), 0x0202: struct.pack(">q", self.duration)}),
                (k.KIND_SOURCE_CLIP, {0x3C0A: uid[2]})]
        tags = {**UL_TAGS, **{m._ul_key(item): 0x9000 + n for n, item in enumerate(self.sub)}}
        raw = [(key, dict(items)) for key, items in dci_state()["sets"]]
        raw[1][1].update({tags[m._ul_key(item)]: value for item, value in self.sub.items()})
        data, klvs = b"", []
        for key, value in [(k.PRIMER_KEY, struct.pack(">IIH", 1, 18, 0x3E01) + self.coding_item)] + [(m.DCI_ELEMENT_KEY, f) for f in self.frames] + self.extra:
            klvs.append((len(data), key, len(data), len(value)))
            data += value
        m._check_dci(rep, raw, tags, klvs, dci_state()["partitions"], data, sets)


def dci_file(change):
    def run(rep):
        f = DciFile()
        change(f)
        f.run(rep)
    return run


rep = k.Report()
dci_file(lambda f: None)(rep)
count += 1
if [i for i in rep.items if i[0] != "INFO"]:
    failures.append("the DCI file has findings: %s" % rep.items)


def dlc_frame(size=0, **kw):
    return stream(iaframe(elements=[bed(1, **kw), DLC]), preamble=bytes(size))


USER = stream(iaframe(elements=[bed(1), DLC, (m.ID_USER, b"\x06\x0e\x2b\x34" + bytes(12))]))
HEIGHT = {"count": 1, "channels": "1111" + "10000000" + "00000001" + "00" + "0"}
for name, change, clause, text in (
        ("Track duration", {"duration": 3}, "5.1", "2 Data Elements for a Track of 3 Edit Units"),
        ("sound element", {"extra": [(PCM_ELEMENT, b"")]}, "5.4", "only Immersive Audio Data Elements"),
        ("frame size", {"frames": [dlc_frame(781250)] * 2}, "7.2.4", "Table 1 allows 781250"),
        ("UserData", {"frames": [USER] * 2}, "7.2.5", "UserData element present"),
        ("UseCase", {"frames": [dlc_frame(conditional=True, use_case=0x30)] * 2}, "7.2.6", "UseCase 0x30"),
        ("ChannelID", {"frames": [dlc_frame(**HEIGHT)] * 2}, "7.2.7", "ChannelID 0x80"),
        ("Primer Pack", {"coding_item": ul("060e2b34.01010103.04030302.00000000")}, "10", "Local Tag 3E01h the UL 060e2b3401010103"),
        ("item length", {"sub": {m.UL_FIRST_FRAME: b"\0"}}, "12.1", "First Frame is 1 bytes, Table 5 sets 4"),
        ("Immersive Audio Version", {"sub": {m.UL_IA_VERSION: b"\x02"}}, "12.2", "Immersive Audio Version 2, the IAFrames have 1"),
        ("Immersive Audio ID", {"sub": {m.UL_IA_ID: bytes(16)}}, "12.5", "Immersive Audio ID is deprecated"),
        ("First Frame", {"sub": {m.UL_FIRST_FRAME: struct.pack(">I", 2)}}, "12.6", "First Frame 2 is not an Edit Unit"),
        ("IAB Sample Rate", {"sub": {m.UL_IAB_SAMPLE_RATE: struct.pack(">ii", 96000, 1)}}, "12.7", "IAB Sample Rate 96000"),
        ("Edit Rate", {"rate": struct.pack(">ii", 25, 1)}, "13.1", "Track Edit Rate 25, the IAFrame FrameRate is 24")):
    rep = k.Report()
    dci_file(lambda f, change=change: f.__dict__.update(change))(rep)
    expect(rep, "DCI " + name, "429-18:" + clause, text, True)

# An encrypted file lists the Encrypted Essence Container label and hides the element key in Encrypted Triplets (ST 429-6)
rep = k.Report()
dci(dci_set(partitions=[{"ecs": [EC_ENCRYPTED]}], klvs=[(0, ul("060e2b34.0204.0101.0d010301.027e0100"), 0, 0)]))(rep)
expect(rep, "DCI encrypted file", "429-18:8", "partition 0 does not list", False)
expect(rep, "DCI encrypted file", "429-18:6.1", "no Immersive Audio Data Element", False)
rep = k.Report()
imf(lambda state: (state[0], [(0, ul("060e2b34.0204.0101.0d010301.027e0100"), 0, 0)]))(rep)
expect(rep, "IMF encrypted file", "2067-201:5.5", "IAB Sound Element is missing", False)
# check_iab detection: neither label nor descriptor, nothing is checked
rep = k.Report()
m.check_iab(rep, [], b"", [], UL_TAGS, [{"ecs": []}], [], [])
count += 1
if rep.items:
    failures.append("check_iab raised on a file without IAB: %s" % rep.items)
# check_iab on the IMF container label alone
rep = k.Report()
m.check_iab(rep, [], b"", [], UL_TAGS, [{"ecs": [m.IMF_IAB_CONTAINER]}], [], [])
expect(rep, "IMF by label", "2067-201:5.9", "0 IAB Essence Descriptors", True)

# SMPTE RDD 60: frame-wrapped IAB in the Generic Container. Values from RDD 60 Tables 1 to 4.
RDD60_KEY = ul("060e2b34.01020101.0d010301.16011000")  # one IAB element in the content package
RDD60_LABEL = ul("060e2b34.0401010d.0d010301.021d0102")
RDD60_CODING = ul("060e2b34.04010105.0e090604.00000000")
PCM_KEY = ul("060e2b34.01020101.0d010301.16010100")
assert m.RDD60_CONTAINER == RDD60_LABEL and m.RDD60_CODING == RDD60_CODING


def rdd60_state():
    return {"sets": [(m.KIND_IAB_DESCRIPTOR, {0x3004: RDD60_LABEL, 0x3D06: RDD60_CODING, 0x3D01: struct.pack(">I", 16)})],
            "partitions": [{"ecs": [RDD60_LABEL]}], "elements": [(RDD60_KEY, GOOD), (RDD60_KEY, GOOD)]}


def rdd60(mutate):
    def run(rep):
        st = mutate(rdd60_state())
        data, klvs = b"", []
        for key, value in st["elements"]:
            klvs.append((len(data), key, len(data), len(value)))
            data += value
        facts = m.check_iab(rep, [], data, st["sets"], UL_TAGS, st["partitions"], klvs, [])
        assert facts["rdd60"] and not facts["imf"] and not facts["dci"], facts
    return run


def rdd60_item(tag, value):
    def mut(st):
        st = copy.deepcopy(st)
        if value is None:
            st["sets"][0][1].pop(tag, None)
        else:
            st["sets"][0][1][tag] = value
        return st
    return mut


def frame_bytes(**kw):
    return stream(iaframe(**kw))


def expect_clean(name, mutate):
    """The file raises nothing but INFO items. Returns the report."""
    global count
    count += 1
    rep = k.Report()
    rdd60(mutate)(rep)
    raised = [i[1:] for i in rep.items if i[0] != "INFO"]
    if raised:
        failures.append("%s raised: %s" % (name, raised))
    return rep


rep = expect_clean("valid RDD 60 file", lambda st: st)
expect(rep, "RDD 60 detected", "rdd60:4", "SMPTE RDD 60 applies", True)
expect(rep, "RDD 60 frames read", "rdd60:bitstream", "2 IAFrames read", True)
expect(rep, "RDD 60 is not IMF", "2067-201:5", "ST 2067-201 applies", False)
case("RDD 60 two descriptors", rdd60, dci_set(sets=rdd60_state()["sets"] * 2), "rdd60:4.8", "2 IAB Essence Descriptors")
# two IAB tracks (element keys ending 00 and 01): one descriptor each, and each track has its own constant header
# (both keys carry the element count 2)
RDD60_KEY_1OF2, RDD60_KEY_2OF2 = ul("060e2b34.01020101.0d010301.16021000"), ul("060e2b34.01020101.0d010301.16021001")
OTHER_RATE = frame_bytes(frame_rate=1, elements=[bed(1), pcm(samples=1920)])
expect_clean("RDD 60 file with two IAB tracks", dci_set(
    sets=rdd60_state()["sets"] * 2, elements=[(RDD60_KEY_1OF2, GOOD), (RDD60_KEY_2OF2, OTHER_RATE)] * 2))
case("RDD 60 two tracks, one descriptor", rdd60, dci_set(elements=[(RDD60_KEY_1OF2, GOOD), (RDD60_KEY_2OF2, GOOD)]),
     "rdd60:4.8", "1 IAB Essence Descriptors, shall be 2")
case("RDD 60 no descriptor", rdd60, dci_set(sets=[]), "rdd60:4.8", "0 IAB Essence Descriptors")
case("RDD 60 descriptor label", rdd60, rdd60_item(0x3004, m.DCI_CONTAINER), "rdd60:4.8", "Table 2 sets")
case("RDD 60 descriptor label absent", rdd60, rdd60_item(0x3004, None), "rdd60:4.8", "label absent")
case("RDD 60 sound coding", rdd60, rdd60_item(0x3D06, b"\x00" * 16), "rdd60:4.9", "Table 4 sets")
case("RDD 60 sound coding absent", rdd60, rdd60_item(0x3D06, None), "rdd60:4.9", "Sound Essence Coding absent")
case("RDD 60 partition label", rdd60, dci_set(partitions=[{"ecs": []}]), "rdd60:4.7", "no partition lists")
case("RDD 60 encrypted label in a plaintext file", rdd60, dci_set(partitions=[{"ecs": [EC_ENCRYPTED]}]), "rdd60:4.7", "no partition lists")
case("RDD 60 no element", rdd60, dci_set(elements=[]), "rdd60:4.5.1", "no Frame-Wrapped IAB Sound Element")
case("RDD 60 clip-wrapped key", rdd60, dci_set(elements=[(IMF_KEY, GOOD)]), "rdd60:4.5.1", "no Frame-Wrapped IAB Sound Element")
case("RDD 60 clip-wrapped element", rdd60, dci_set(elements=[(RDD60_KEY, GOOD), (IMF_KEY, GOOD)]), "rdd60:4.3", "Clip Wrapping shall not be used")


# 4.2: the IAFrame lasts one Edit Unit of its Track
def rdd60_track(rate, number=RDD60_KEY[12:16]):
    uid = [bytes([n]) * 16 for n in range(1, 4)]
    return dci_set(sets=rdd60_state()["sets"] + [
        (k.KIND_TIMELINE_TRACK, {0x3C0A: uid[0], 0x4803: uid[1], 0x4B01: rate, 0x4804: number}),
        (k.KIND_SEQUENCE, {0x3C0A: uid[1], 0x1001: batch([uid[2]])}), (k.KIND_SOURCE_CLIP, {0x3C0A: uid[2]})])


case("RDD 60 Track Edit Rate", rdd60, rdd60_track(RATE_23976), "rdd60:4.2", "Track Edit Rate 24000/1001, the IAFrame FrameRate is 24")
expect_clean("RDD 60 Track Edit Rate equal to the FrameRate", rdd60_track(struct.pack(">ii", 48, 2)))
expect_clean("RDD 60 Edit Rate of another Track", rdd60_track(RATE_23976, number=PCM_KEY[12:16]))
case("RDD 60 two frames in one element", rdd60, dci_set(elements=[(RDD60_KEY, GOOD + GOOD)]), "rdd60:4.5.3", "holds 2 IAFrames")
case("RDD 60 malformed frame", rdd60, dci_set(elements=[(RDD60_KEY, stream(ptag=9))]), "2098-2:8.1", "PreambleTag is 0x9")
for name, kw, text in (("frame rate", {"frame_rate": 1, "elements": [bed(1), pcm(samples=1920)]}, "FrameRate changes"),
                       ("bit depth", {"depth": 0, "elements": [bed(1), pcm(width=2)]}, "BitDepth changes"),
                       ("sample rate", {"rate": 1, "elements": [bed(1), pcm(samples=4000)]}, "SampleRate changes")):
    case("RDD 60 %s changes" % name, rdd60, dci_set(elements=[(RDD60_KEY, GOOD), (RDD60_KEY, frame_bytes(**kw))]), "rdd60:4.6", text)
case("RDD 60 reserved BitDepth", rdd60, dci_set(elements=[(RDD60_KEY, frame_bytes(depth=2))]), "2098-2:10.2.3", "BitDepth code 2 is reserved")
case("RDD 60 PCM size", rdd60, dci_set(elements=[(RDD60_KEY, frame_bytes(elements=[bed(1), pcm(samples=1999)]))]), "2098-2:9.7", "AudioDataPCM holds")
# RDD 60 4.6 names no Version and sets no bit depth: 16-bit frames and the rules of the other documents stay silent
expect_clean("16-bit RDD 60 file", dci_set(elements=[(RDD60_KEY, frame_bytes(depth=0, elements=[bed(1), pcm(width=2)]))] * 2))
rep = k.Report()
rdd60(dci_set(elements=[(RDD60_KEY, GOOD), (RDD60_KEY, frame_bytes(version=3))]))(rep)
expect(rep, "RDD 60 Version change", "rdd60:4.6", "Version changes", False)
case("RDD 60 Version of a later frame", rdd60, dci_set(elements=[(RDD60_KEY, GOOD), (RDD60_KEY, frame_bytes(version=3))]),
     "2098-2:10.2.1", "Version is 3")
# other essence beside the IAB track is not read as IAB; detection works from the descriptor label alone
rep = k.Report()
rdd60(dci_set(elements=[(PCM_KEY, b"\x00" * 16), (RDD60_KEY, GOOD)]))(rep)
expect(rep, "RDD 60 beside PCM", "2098-2:8.1", "", False)
rep = k.Report()
rdd60(dci_set(partitions=[{"ecs": []}]))(rep)
expect(rep, "RDD 60 by descriptor label", "rdd60:4", "SMPTE RDD 60 applies", True)
# Encrypted Triplets hide the element keys, and so the number of tracks; the partitions list the encrypted label
ENCRYPTED = {"partitions": [{"ecs": [EC_ENCRYPTED]}], "elements": [(ul("060e2b34.0204.0101.0d010301.027e0100"), b"")]}
# the RDD 60 label in a partition routes the file to the RDD 60 rules (rdd60() asserts that it does)
ENCRYPTED_RDD60 = dict(ENCRYPTED, partitions=[{"ecs": [EC_ENCRYPTED, RDD60_LABEL]}])
expect_clean("encrypted RDD 60 file", dci_set(**ENCRYPTED))
expect_clean("encrypted RDD 60 file with two descriptors", dci_set(sets=rdd60_state()["sets"] * 2, **ENCRYPTED))
rep = k.Report()
rdd60(dci_set(sets=[], **ENCRYPTED_RDD60))(rep)
expect(rep, "encrypted RDD 60 file without descriptor", "rdd60:4.8", "0 IAB Essence Descriptors", True)

if failures:
    print("\n".join(failures))
    print("%d of %d IAB cases failed" % (len(failures), count))
    sys.exit(1)
print("%d IAB cases passed" % count)
