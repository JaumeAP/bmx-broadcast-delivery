#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.


"""Unit test of tools/smpte_check/dcp_iab.py, dcp_iab_check.py and mxf_st430_12.py: a composition that follows SMPTE ST 429-19:2023,
RDD 57 section 7 and ST 430-12:2023 gives no finding, and each broken rule gives its own.

The synchronization signal is built here from the tables of ST 430-12 and the Composition Playlist from ST 429-7, 429-16 and 429-18.
Usage: smpte_dcp_iab_unit.py CHECKER_DIR [RAW2BMX]. With raw2bmx, a real Sound Track File is also read.
"""

import contextlib
import gc
import io
import math
import os
import struct
import subprocess
import sys
import tempfile
from fractions import Fraction

sys.path.insert(0, sys.argv[1])
import dcp_iab as d  # noqa: E402
import dcp_iab_check as tool  # noqa: E402
import mxf_st430_12 as f  # noqa: E402
from mxf_klv import Report  # noqa: E402

failures = []
count = 0
UUID = bytes.fromhex("0f1e2d3c4b5a49788796a5b4c3d2e1f0")
IAB_UUID = bytes.fromhex("aa1e2d3c4b5a49788796a5b4c3d2e1f0")


def urn(raw):
    text = raw.hex()
    return "urn:uuid:%s-%s-%s-%s-%s" % (text[:8], text[8:12], text[12:16], text[16:20], text[20:])


def expect(name, items, *wanted):
    """wanted: one 'LEVEL clause: part of the text' for each finding that is not INFO."""
    global count
    count += 1
    found = ["%s %s: %s" % i for i in items if i[0] != "INFO"]
    if len(found) != len(wanted) or any(not any(x.startswith(w.split(": ")[0] + ":") and w.split(": ", 1)[1] in x for x in found) for w in wanted):
        failures.append("%s: %s, wanted %s" % (name, found, list(wanted)))


def expect_text(name, text, *wanted):
    global count
    count += 1
    if any(w not in text for w in wanted):
        failures.append("%s: %r, wanted %s" % (name, text, wanted))


# --- ST 430-12
CODES = {24: 0, 25: 1, 30: 2, 48: 3, 50: 4, 60: 5, 96: 6, 100: 7, 120: 8}  # Table 2
PACKETS = {24: 4, 25: 4, 30: 4, 48: 2, 50: 2, 60: 2, 96: 1, 100: 1, 120: 1}  # Table 3
REMAINING = {24: 25, 25: 20, 30: 0, 48: 25, 50: 20, 60: 0, 96: 25, 100: 20, 120: 0}  # Table 5
# Figure 2, the first half of the values of the symbols that start with a positive sample
FIGURE_2 = {(48000, "0"): (0.038, 0.092, 0.092, 0.038), (48000, "1"): (0.071, 0.071, -0.071, -0.071),
            (96000, "0"): (0.020, 0.056, 0.083, 0.098, 0.098, 0.083, 0.056, 0.020), (96000, "1"): (0.038, 0.092, 0.092, 0.038, -0.038, -0.092, -0.092, -0.038)}


def remainder(bits):
    """The CRC as the remainder of a division of polynomials."""
    value = [int(c) for c in bits + "0" * 16]
    for n in range(len(bits)):
        if value[n]:
            for k in (0, 4, 11, 16):
                value[n + k] ^= 1
    return "".join(str(b) for b in value[-16:])


def packet(rate, number, unit, uuid=UUID, sync=0x4D56, code=None, reserved=0, sub=None, crc=None, last=0, rest=None):
    index = number % 4 if sub is None else sub
    head = format(sync, "016b") + format(CODES[rate] if code is None else code, "04b") + format(reserved, "02b") + format(index, "02b")
    head += format(int.from_bytes(uuid[4 * index : 4 * index + 4], "big"), "032b") + format(unit, "024b")
    return head + (crc or remainder(head)) + format(last, "04b") + (rest or "0" * REMAINING[rate])


def modulate(bits, sound_rate=48000, width=3, table=FIGURE_2, sign=1):
    out = bytearray()
    for bit in bits:
        for value in table[(sound_rate, bit)]:
            out += round(sign * value * (1 << 8 * width - 1)).to_bytes(width, "little", signed=True)
        sign = -sign if bit == "0" else sign
    return bytes(out)


def signal(rate, units=6, change=None, **options):
    """change: {(Edit Unit, packet): options of packet()}."""
    bits = "".join(packet(rate, u * PACKETS[rate] + p, u, **(change or {}).get((u, p), {})) for u in range(units) for p in range(PACKETS[rate]))
    return modulate(bits, **options)


def fsk(samples, rate=24, sound_rate=48000, width=3, uuid=UUID, part=5000):
    rep = Report()
    pieces = [samples[n : n + part * width] for n in range(0, len(samples), part * width)]
    return f.check_fsk(rep, "channel 14", pieces, width, sound_rate, rate if isinstance(rate, Fraction) else Fraction(rate), uuid), rep.items


for rate in CODES:
    for sound_rate in (48000, 96000):
        for width in (2, 3):
            found, items = fsk(signal(rate, units=9, sound_rate=sound_rate, width=width), rate, sound_rate, width)
            expect("signal %d, %d Hz, %d bytes" % (rate, sound_rate, width), items)
            if not found:
                failures.append("signal %d, %d Hz: not found" % (rate, sound_rate))
exact = {(48000, "0"): [0.1 * math.sin(math.pi * (k + 0.5) / 4) for k in range(4)], (48000, "1"): [0.1 * math.sin(math.pi * (k + 0.5) / 2) for k in range(4)]}
expect("values that are not rounded", fsk(signal(24, table=exact))[1])
expect("negative start", fsk(signal(24, sign=-1))[1])
expect("last Edit Unit cut", fsk(signal(24)[:-30])[1])
for name, options, wanted in (
        ("SyncWord", {"sync": 0x4D57}, "7.2.1: no SyncWord"), ("CRC", {"crc": "0" * 16}, "6.2.6: the CRC"), ("EditRate", {"code": 1}, "6.2.2: EditRate code 1, shall be 0"),
        ("reserved", {"reserved": 1}, "6.2.7: reserved bits"), ("last reserved", {"last": 8}, "6.2.7: reserved bits"), ("UUIDSubIndex", {"sub": 3}, "6.2.3: UUIDSubIndex 3, shall be 1"),
        ("UUIDSub", {"uuid": bytes(16)}, "8: the UUID"), ("RemBits", {"rest": "0" * 24 + "1"}, "6.2.8: RemBits")):
    expect("packet, " + name, fsk(signal(24, change={(2, 1): options}))[1], "ERROR 430-12:%s: channel 14, Edit Unit 2: %s" % tuple(wanted.split(": ")))
expect("other UUID", fsk(signal(24), uuid=IAB_UUID)[1], "ERROR 430-12:8: Edit Unit 0 and 5 more")
later = "".join(packet(24, u * 4 + p, u + 1) for u in range(3) for p in range(4))
expect("first EditUnitIndex", fsk(modulate(later))[1], "ERROR 430-12:7.2.2: Edit Unit 0 and 3 more: the EditUnitIndex", "ERROR 430-12:6.2.5: Edit Unit 1")
found, items = fsk(bytes(3 * 6000))
expect("silence", items, "ERROR 430-12:5: Edit Unit 0 and 2 more: silence")
if found:
    failures.append("silence: a signal was found")
good = signal(24)
expect("one sample", fsk(good[:9003] + b"\0\0\x10" + good[9006:])[1], "ERROR 430-12:5: Edit Unit 1: samples that are not those of Figure 2")
expect("half the level", fsk(signal(24, table={k: [x / 2 for x in v] for k, v in FIGURE_2.items()}))[1], "ERROR 430-12:5: samples that are not")
first = packet(24, 0, 0)
rest = "".join(packet(24, n, n // 4) for n in range(1, 24))
expect("polarity between two symbols", fsk(modulate(first) + modulate(rest, sign=-1 if first.count("0") % 2 == 0 else 1))[1], "ERROR 430-12:5: Edit Unit 0: the polarity")
second = [int.from_bytes(good[n : n + 3], "little", signed=True) for n in range(6000, 12000, 3)]
flipped = b"".join((-v).to_bytes(3, "little", signed=True) for v in second)
expect("polarity between two Edit Units", fsk(good[:6000] + flipped + good[12000:])[1], "ERROR 430-12:5: Edit Unit 1 and 1 more: the polarity")
expect("Edit Rate without code", fsk(good, Fraction(24000, 1001))[1], "ERROR 430-12:6.2.2: Edit Rate 24000/1001")
expect("44.1 kHz", fsk(good, sound_rate=44100)[1], "ERROR 430-12:6.2.2: 44100 Hz")


# --- ST 429-19 and RDD 57 section 7
def asset(raw_id, **parts):
    reel = ('<%s><Id>%s</Id><EditRate>%s</EditRate><IntrinsicDuration>%s</IntrinsicDuration>%s</%s>')
    return reel % (parts["tag"], urn(raw_id), parts.get("rate", "24 1"), parts.get("duration", "48"), parts.get("more", ""), parts["tag"].split()[0])


def sound(raw_id=UUID, **parts):
    return asset(raw_id, tag="MainSound", **parts)


def aux(raw_id=IAB_UUID, data_type="urn:smpte:ul:060e2b34.04010105.0e090604.00000000", **parts):
    return asset(raw_id, tag='ad:AuxData xmlns:ad="http://www.dolby.com/schemas/2012/AD"', more="<ad:DataType>%s</ad:DataType>" % data_type, **parts)


CONFIGURATION = "71/-,-,-,-,-,-,HI,VIN,-,-,-,-,-,FSKSync,-,-"
PROFILE = ("http://isdcf.com/ns/cplmd/app", "Application", "IAB Profile", "SMPTE-ST-2098-2:2019-P1")
MCA = ("14", "urn:smpte:ul:060e2b34.0401010d.03020110.00000000", "FSKSync", "FSK Sync")


def metadata(configuration=CONFIGURATION, profile=PROFILE, mca=None):
    out = '<m:CompositionMetadataAsset xmlns:m="http://www.smpte-ra.org/schemas/429-16/2014/CPL-Metadata"><m:MainSoundConfiguration>%s</m:MainSoundConfiguration>' % configuration
    if profile:
        out += ('<m:ExtensionMetadataList><m:ExtensionMetadata scope="%s"><m:Name>%s</m:Name><m:PropertyList><m:Property><m:Name>%s</m:Name><m:Value>%s</m:Value>'
                "</m:Property></m:PropertyList></m:ExtensionMetadata></m:ExtensionMetadataList>") % profile
    if mca:
        out += ('<c:MCASubDescriptors xmlns:c="http://isdcf.com/ns/cplmd/mca" xmlns:r="http://www.smpte-ra.org/reg/395/2014/13/1/aaf"><r:AudioChannelLabelSubDescriptor>'
                "<r:MCAChannelID>%s</r:MCAChannelID><r:MCALabelDictionaryID>%s</r:MCALabelDictionaryID><r:MCATagSymbol>%s</r:MCATagSymbol><r:MCATagName>%s</r:MCATagName>"
                "</r:AudioChannelLabelSubDescriptor></c:MCASubDescriptors>") % mca
    return out + "</m:CompositionMetadataAsset>"


def cpl(*reels, title="Film_FTR_F_EN-XX_INT_IAB_2K_20260101_SMPTE_OV"):
    body = "".join("<Reel><Id>x</Id><AssetList>%s</AssetList></Reel>" % r for r in reels)
    return ('<?xml version="1.0"?><CompositionPlaylist xmlns="http://www.smpte-ra.org/schemas/429-7/2006/CPL"><ContentTitleText>%s</ContentTitleText><ReelList>%s</ReelList>'
            "</CompositionPlaylist>" % (title, body)).encode()


FSK_OK = (True, [("INFO", "430-12:5", "read")])
SOUND = d.Asset("sound.mxf", "sound", 16, d.CONFIGURATION_4, [], Fraction(24), 48, [], FSK_OK)
IAB = d.Asset("iab.mxf", "iab", None, None, [], Fraction(24), 48, [], None)


def compose(document, sound_asset=SOUND, iab_asset=IAB, more=None):
    rep = Report()
    assets = {urn(UUID): sound_asset, urn(IAB_UUID): iab_asset, **(more or {})}
    d.check_composition(rep, d.read_cpl(document), {k: v for k, v in assets.items() if v is not None})
    return rep


GOOD = sound() + aux()
expect("composition", compose(cpl(GOOD, GOOD)).items)
expect("composition with metadata", compose(cpl(GOOD + metadata(mca=MCA), GOOD)).items)
expect("no immersive audio", compose(cpl(sound())).items, "ERROR 429-19:6.1: no AuxData")
expect("reel without AssetList", compose(cpl(GOOD).replace(b"</ReelList>", b"<Reel/></ReelList>")).items, "WARN 429-19:6.3: reel 2: no AuxData", "ERROR 429-19:6.3: reel 2: no MainSound")
expect("no MainSound with AuxData", compose(cpl(GOOD, aux())).items, "ERROR 429-19:6.2: reel 2: no MainSound")
expect("reel without AuxData", compose(cpl(GOOD, sound())).items, "WARN 429-19:6.3: reel 2: no AuxData")
expect("reel without both", compose(cpl(GOOD, "")).items, "WARN 429-19:6.3: reel 2: no AuxData", "ERROR 429-19:6.3: reel 2: no MainSound")
expect("two AuxData", compose(cpl(sound() + aux() + aux())).items, "ERROR 429-19:6.3: 2 AuxData")
expect("DataType", compose(cpl(sound() + aux(data_type="urn:smpte:ul:060e2b34.04010105.0e090605.00000000"))).items, "ERROR 429-18:14.4: DataType")
expect("AuxData EditRate", compose(cpl(sound() + aux(rate="48 1"))).items, "ERROR 429-18:14.3: EditRate 48, the Track File has 24")
expect("AuxData EditRate, not a rate", compose(cpl(sound() + aux(rate="24"))).items, "ERROR 429-18:14.3: EditRate None")
expect("AuxData duration", compose(cpl(sound() + aux(duration="49"))).items, "ERROR 429-18:14.3: IntrinsicDuration 49, the Track File has 48")
SECOND = bytes(16)
expect("number of channels", compose(cpl(GOOD, sound(SECOND) + aux()), more={urn(SECOND): SOUND._replace(channels=14)}).items, "ERROR 429-19:6.3: 14 and 16 channels")
for name, sound_asset, wanted in (
        ("ChannelAssignment", {"assignment": bytes.fromhex("060e2b340401010b0402021003010100")}, "ERROR 429-19:7.1.3: 060e2b340401010b0402021003010100, shall be Configuration 4"),
        ("no ChannelAssignment", {"assignment": None}, "ERROR 429-19:7.1.3: absent"),
        ("13 channels", {"channels": 13}, "ERROR 429-19:7.1.1: 13 channels"),
        ("label of channel 14", {"labels": [(14, d.FSK_LABEL, "FSKSync", "Sync")]}, "ERROR 429-19:6.4: the label of channel 14"),
        ("UL of channel 14", {"labels": [(14, bytes(16), "FSKSync", "FSK Sync")]}, "ERROR 429-19:6.4: the label of channel 14"),
        ("soundfield channels", {"labels": [(1, bytes(16), "L", "Left"), (2, bytes(16), "R", "Right"), (7, bytes(16), "HI", "Hearing Impaired")]}, "WARN 429-19:7.1.2: channels L, R, should"),
        ("no signal", {"fsk": (False, [])}, "ERROR 429-19:7.1.1: no synchronization signal"),
        ("bad signal", {"fsk": (True, [("ERROR", "430-12:8", "the UUID")])}, "ERROR 430-12:8: reel 1: the UUID"),
        ("not sound", {"kind": "other"}, "ERROR 429-19:7.1: is not a Sound Track File")):
    expect("sound, " + name, compose(cpl(GOOD), SOUND._replace(**sound_asset)).items, wanted)
expect("good label", compose(cpl(GOOD), SOUND._replace(labels=[(14, d.FSK_LABEL, "FSKSync", "FSK Sync"), (7, bytes(16), "HI", "Hearing Impaired")])).items)
expect("no signal in a reel without AuxData", compose(cpl(GOOD, sound(SECOND)), more={urn(SECOND): SOUND._replace(fsk=(False, []))}).items, "WARN 429-19:6.3: reel 2: no AuxData")
rep = compose(cpl(GOOD), SOUND._replace(fsk=None))
expect("encrypted sound", rep.items)
expect_text("encrypted sound", rep.unread.get("ST 429-19", ""), "encrypted")
rep = compose(cpl(GOOD), sound_asset=None)
expect("file that is not there", rep.items, "WARN 429-19:5: reel 1: the Track File urn:uuid:0f1e2d3c")
expect_text("file that is not there", rep.unread.get("ST 429-19", ""), "not in the folder")
expect("Immersive Audio Track File", compose(cpl(GOOD), iab_asset=IAB._replace(kind="sound")).items, "ERROR 429-19:7.2: iab.mxf is not an ST 429-18")
expect("errors of the Track File", compose(cpl(GOOD), iab_asset=IAB._replace(errors=["429-18:6.3: a", "b"])).items, "ERROR 429-19:7.2: iab.mxf has 2 errors of ST 429-18 and ST 2098-2, the first one: 429-18:6.3: a")
for name, options, wanted in (
        ("configuration", {"configuration": CONFIGURATION.replace("FSKSync", "-")}, ["ERROR 429-19:6.4: channel 14 is -, shall be FSKSync"]),
        ("short configuration", {"configuration": "71/HI,VIN"}, ["ERROR 429-19:6.4: channel 14 is absent"]),
        ("soundfield in the configuration", {"configuration": CONFIGURATION.replace("71/-,-", "71/L,R")}, ["WARN 429-19:7.1.2: MainSoundConfiguration: channels L, R"]),
        ("MCA UL", {"mca": (MCA[0], MCA[1].replace("03020110", "03020101")) + MCA[2:]}, ["ERROR 429-19:6.4: 060e2b340401010d0302010100000000 'FSKSync'"]),
        ("MCA symbol", {"mca": MCA[:2] + ("Sync", MCA[3])}, ["ERROR 429-19:6.4: 'Sync' 'FSK Sync'"]), ("MCA name", {"mca": MCA[:3] + ("Sync",)}, ["ERROR 429-19:6.4: 'FSKSync' 'Sync'"]),
        ("MCA without UL", {"mca": (MCA[0], "") + MCA[2:]}, ["ERROR 429-19:6.4: no label"]), ("MCA of another channel", {"mca": ("7", "", "HI", "Hearing Impaired")}, [])):
    expect("metadata, " + name, compose(cpl(GOOD + metadata(**options))).items, *wanted)

for name, title, profile, level, text in (
        ("identified", "Film_FTR_F_EN-XX_INT_IAB_2K", PROFILE, "INFO", "identified as IAB Profile 1"), ("with other audio", "Film_FTR_F_EN-XX_INT_51-HI-IAB_2K", PROFILE, "INFO", "identified"),
        ("legacy", "Film_FTR_F_EN-XX_INT_71-ATMOS_2K", None, "INFO", "legacy content"), ("IAB in the film title only", "IAB_FTR_F", None, "INFO", "legacy content"),
        ("no profile", "Film_FTR_IAB_2K", None, "WARN", "no ExtensionMetadata"), ("no name", "Film_FTR_51_2K", PROFILE, "WARN", "the Audio Type"),
        ("other scope", "Film_FTR_IAB_2K", ("http://a",) + PROFILE[1:], "WARN", "no ExtensionMetadata"), ("other value", "Film_FTR_IAB_2K", PROFILE[:3] + ("P2",), "WARN", "no ExtensionMetadata"),
        ("other name", "Film_FTR_IAB_2K", (PROFILE[0], "App") + PROFILE[2:], "WARN", "no ExtensionMetadata")):
    rep = Report()
    d.check_identification(rep, d.read_cpl(cpl(GOOD + metadata(profile=profile), title=title)))
    count += 1
    if len(rep.items) != 1 or rep.items[0][0] != level or text not in rep.items[0][2] or not rep.items[0][1].startswith("rdd57:7"):
        failures.append("identification, %s: %s" % (name, rep.items))

for name, raw, text in (("not XML", b"<a", "not XML"), ("DTD", b"<!DOCTYPE a><a/>", "DTD"), ("other XML", b"<a/>", "not an ST 429-7")):
    count += 1
    try:
        d.read_cpl(raw)
        failures.append(name + ": accepted")
    except d.NotCpl as e:
        if text not in str(e):
            failures.append("%s: %s" % (name, e))


# --- The program
def program(*arguments):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        status = tool.main(["dcp_iab_check.py", *arguments])
    gc.collect()  # Windows does not write over a file that is still mapped
    return status, out.getvalue()


def expect_program(name, status, *texts, arguments):
    global count
    count += 1
    got, output = program(*arguments)
    if got != status or any(t not in output for t in texts):
        failures.append("%s: status %d, wanted %d with %s\n%s" % (name, got, status, texts, output))


real_check = tool.check


def fake_check(path, inspect):
    """In place of the check of an Immersive Audio Track File, which bmx does not write."""
    if "iab" not in os.path.basename(path):
        return real_check(path, inspect=inspect)
    track_uid, package_uid, sequence_uid = b"\1" * 16, b"\2" * 16, b"\3" * 16
    umid = bytes(16) + IAB_UUID
    sets = [(0x37, {0x3C0A: package_uid, 0x4401: umid, 0x4701: b"\4" * 16, 0x4403: struct.pack(">II", 1, 16) + track_uid}),
            (0x3B, {0x3C0A: track_uid, 0x4801: struct.pack(">I", 1), 0x4804: struct.pack(">I", 1), 0x4B01: struct.pack(">ii", 24, 1), 0x4B02: bytes(8), 0x4803: sequence_uid}),
            (0x0F, {0x3C0A: sequence_uid, 0x0201: bytes.fromhex("060e2b34040101010103020203000000"), 0x0202: struct.pack(">q", 48), 0x1001: struct.pack(">II", 1, 16) + b"\6" * 16}),
            (0x11, {0x3C0A: b"\6" * 16}),
            (0x23, {0x3C0A: b"\5" * 16, 0x2701: umid, 0x3F07: struct.pack(">I", 1)})]
    inspect(sets=sets, ul_tags={}, containers={}, headers={}, iab={"dci": True, "frames": []}, encrypted=[], data=b"")
    rep = Report()
    if "bad" in path:
        rep.error("429-18:6.3", "two frames")
        rep.error("378:5", "another document")
    return rep, None


tool.check = fake_check
with tempfile.TemporaryDirectory() as folder:
    def write(name, raw):
        with open(os.path.join(folder, name), "wb") as out:
            out.write(raw)
        return os.path.join(folder, name)

    playlist = write("cpl.xml", cpl(GOOD))
    write("iab.mxf", bytes(100) + IAB_UUID)
    write("other.mxf", UUID)
    expect_program("no arguments", 2, "usage", arguments=[])
    expect_program("no CPL", 2, "none.xml", arguments=[os.path.join(folder, "none.xml")])
    expect_program("not a CPL", 2, "not XML", arguments=[os.path.join(folder, "iab.mxf")])
    expect_program("folder of the CPL", 0, "WARN  ST 429-19 429-19:5", "ST 429-19: no mismatch found, checked in part; not checked: the package rules of ST 429-2; Track Files", "result: PASS", arguments=[playlist])
    expect_program("RDD 57", 0, "rdd57:7.2", "RDD 57: no mismatch found, checked in part; not checked: the package rules of ST 429-2 and RDD 52; Track Files", arguments=["--rdd57", playlist, folder])
    os.rename(os.path.join(folder, "iab.mxf"), os.path.join(folder, "iab_bad.mxf"))
    expect_program("errors", 1, "iab_bad.mxf has 1 errors", "ST 429-19: 1 mismatches", "FAIL (1 errors)", arguments=[playlist])

    if len(sys.argv) > 2:
        # A Sound Track File of raw2bmx: 16 channels in one Track, with the synchronization signal in channel 14
        raw2bmx = sys.argv[2]
        os.rename(os.path.join(folder, "iab_bad.mxf"), os.path.join(folder, "iab.mxf"))
        umid = bytes.fromhex("060a2b340101010501010f2013000000") + UUID

        def sound_file(channel):
            tone = signal(24, units=48)
            frames = bytearray(16 * len(tone))
            for k in range(3):
                frames[3 * (channel - 1) + k :: 48] = tone[k::3]
            header = b"RIFF" + struct.pack("<I", 36 + len(frames)) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 16, 48000, 48000 * 48, 48, 24)
            wave = write("sound.wav", header + b"data" + struct.pack("<I", len(frames)) + frames)
            path = os.path.join(folder, "sound.mxf")
            done = subprocess.run([raw2bmx, "-t", "op1a", "-f", "24", "-o", path, "--fp-uid", umid.hex(), "--track-map", "0-15", "--audio-layout", "imf", "--wave", wave],
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            if done.returncode:
                failures.append("raw2bmx: " + done.stdout)
            return path

        path = sound_file(14)
        with open(path, "rb") as mxf:
            raw = mxf.read()
        expect_program("sound of raw2bmx", 1, "ChannelAssignment", "ST 429-19: 1 mismatches", arguments=[playlist])
        labelled = d.CONFIGURATION_4
        assignment = bytes.fromhex("060e2b340401010d0402021004010000")
        if assignment not in raw:
            failures.append("raw2bmx: no Channel Assignment of ST 2067-2")
        write("sound.mxf", raw.replace(assignment, labelled))
        expect_program("sound of raw2bmx, Configuration 4", 0, "ST 429-19: no mismatch found, checked in part; not checked: the package rules of ST 429-2\n", arguments=[playlist])
        sound_file(13)
        expect_program("signal in channel 13", 1, "430-12:5", "429-19:7.1.1", arguments=[playlist])

for line in failures:
    print("FAIL " + line)
print("%d checks, %d failures" % (count, len(failures)))
sys.exit(1 if failures else 0)
