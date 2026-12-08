#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_iab.py (ST 2067-201 and ST 429-18, structure and labels).

bmx writes no IAB file, so the Header Metadata sets, partitions and KLV list are built by hand in memory, checked once
as valid and then broken one rule at a time. The valid variant of each case must not raise the clause.
Usage: smpte_iab_unit.py CHECKER_DIR
"""

import copy
import struct
import sys

sys.path.insert(0, sys.argv[1])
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
        m._check_imf(rep, sets, UL_TAGS, klvs, [])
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
case("conforms to absent", imf, item(m.KIND_PREFACE, TAG_CONFORMS, N), "2067-201:5.2", "does not list")
case("no preface", imf, drop_kind(m.KIND_PREFACE), "2067-201:5.2", "does not list")
case("no element", imf, keys(), "2067-201:5.5", "IAB Sound Element is missing")
case("element key", imf, keys(ul("060e2b34.01020101.0d010301.15010d01")), "2067-201:5.5", "not the IMF IAB element key")
case("element key nn", imf, keys(ul("060e2b34.01020101.0d010301.16010e01")), "2067-201:5.5", "not the IMF IAB element key")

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
        m.check_iab(rep, hm, data, [], UL_TAGS, st["partitions"], klvs)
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
def plex8(v):
    if v < 255:
        return bytes([v])
    return b"\xff" + (struct.pack(">H", v) if v < 0xFFFF else b"\xff\xff" + struct.pack(">I", v))


def bitstring(bits):
    bits += "0" * (-len(bits) % 8)
    return bytes(int(bits[i : i + 8], 2) for i in range(0, len(bits), 8))


def bed(meta, conditional=False, use_case=0xFF):
    tail = "1" + format(use_case, "08b") if conditional else "0"
    return (m.ID_BED, plex8(meta) + bitstring(tail))


def obj(meta, conditional=False, use_case=0xFF):
    tail = "1" + "1" + format(use_case, "08b") if conditional else "0"
    return (m.ID_OBJECT, plex8(meta) + plex8(1) + bitstring(tail + "0"))


def pcm(samples=2000, width=3):
    return (m.ID_PCM, plex8(1) + b"\x00" * (samples * width))


def iaframe(version=1, rate=0, depth=1, frame_rate=0, elements=None, extra=b"", count=None, size_delta=0, element_delta=0):
    elements = [bed(1), pcm()] if elements is None else elements
    body = bytes([version, (rate << 6) | (depth << 4) | frame_rate]) + plex8(1) + plex8(len(elements) if count is None else count)
    body += b"".join(plex8(i) + plex8(len(p) + element_delta) + p for i, p in elements) + extra
    return plex8(m.ID_FRAME) + plex8(len(body) + size_delta) + body


def stream(frame=None, preamble=b"\x11\x22", ptag=1, ftag=2, plen_delta=0, flen_delta=0):
    frame = iaframe() if frame is None else frame
    return bytes([ptag]) + struct.pack(">I", len(preamble) + plen_delta) + preamble + bytes([ftag]) + struct.pack(">I", len(frame) + flen_delta) + frame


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
        ("element size", lambda v: stream(iaframe(elements=[pcm()], element_delta=100000)), "runs past the IAFrame"),
        ("trailing bytes", lambda v: stream(iaframe(extra=b"\x00\x00")), "bytes after the last"),
        ("missing element", lambda v: stream(iaframe(count=3)), "ends inside"),
        ("Plex escape", lambda v: stream(plex8(m.ID_FRAME) + plex8(11) + bytes([1, 0x10]) + plex8(1) + plex8(1) + b"\xff" * 7), "Plex(8) value above"),
        ("short bed", lambda v: stream(iaframe(elements=[(m.ID_BED, b"")])), "element 0x10"),
        ("short object", lambda v: stream(iaframe(elements=[(m.ID_OBJECT, b"\x01")])), "element 0x40"),
        ("short pcm", lambda v: stream(iaframe(elements=[(m.ID_PCM, b"")])), "element 0x400")):
    rep = k.Report()
    bs(lambda v, fn=fn: fn(v))(rep)
    expect(rep, "bitstream " + name, "2098-2:8.1", text, True)
rep = k.Report()
bs(lambda v: v)(rep)
expect(rep, "bitstream valid", "2098-2:8.1", "", False)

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


for prefix, c_const, c_depth in (("2067-201", "5.6.1", "5.6.2"), ("429-18", "12.2", "7.2.3")):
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
        ("DLC", {"elements": [bed(1), (m.ID_DLC, b"\x01"), pcm()]}, "2067-201:5.6.2", "AudioDataDLC"),
        ("BedRemap", {"elements": [bed(1), (m.ID_BED_REMAP, b"\x01"), pcm()]}, "2067-201:5.6.3.3", "BedRemap"),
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

# ST 429-18: one frame per element, AudioDataDLC only
DLC_FRAME = stream(iaframe(elements=[bed(1), (m.ID_DLC, b"\x01")]))
case("DCI two frames in one element", dci, dci_set(element=DLC_FRAME + DLC_FRAME), "429-18:6.3", "holds 2 IABitstream frames")
rep = k.Report()
dci(dci_set(element=DLC_FRAME))(rep)
expect(rep, "DCI one frame", "429-18:6.3", "IABitstream frames", False)
expect(rep, "DCI one DLC frame", "429-18:7.2.2", "AudioDataPCM", False)
case("DCI PCM", dci, dci_set(element=GOOD), "429-18:7.2.2", "AudioDataPCM element present")
case("DCI malformed frame", dci, dci_set(element=stream(ptag=9)), "2098-2:8.1", "PreambleTag is 0x9")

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
m.check_iab(rep, [], b"", [], UL_TAGS, [{"ecs": []}], [])
count += 1
if rep.items:
    failures.append("check_iab raised on a file without IAB: %s" % rep.items)
# check_iab on the IMF container label alone
rep = k.Report()
m.check_iab(rep, [], b"", [], UL_TAGS, [{"ecs": [m.IMF_IAB_CONTAINER]}], [])
expect(rep, "IMF by label", "2067-201:5.9", "0 IAB Essence Descriptors", True)

if failures:
    print("\n".join(failures))
    print("%d of %d IAB cases failed" % (len(failures), count))
    sys.exit(1)
print("%d IAB cases passed" % count)
