# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The RIFF chunks of a Broadcast Wave file in the Header Metadata of SMPTE ST 382, for mxf_smpte_check.py: the peak envelope
(Annex G), the quality chunk (Annex H) and the Unknown Chunk Sets."""

import re
import struct

from mxf_klv import *  # noqa: F401,F403
from mxf_structure import Model, _int_item, batch_refs

KIND_PHYSICAL, KIND_UNKNOWN_CHUNK = 0x50, 0x4F
CHUNK_KINDS = (KIND_PHYSICAL, KIND_UNKNOWN_CHUNK)

PEAK_ITEMS = {0x3D29: ("Peak Envelope Version", 4), 0x3D2A: ("Peak Envelope Format", 4), 0x3D2B: ("Points Per Peak Value", 4),
              0x3D2C: ("Peak Envelope Block Size", 4), 0x3D2D: ("Peak Channels", 4), 0x3D2E: ("Peak Frames", 4),
              0x3D2F: ("Peak Of Peaks Position", 8), 0x3D30: ("Peak Envelope Timestamp", 8), 0x3D31: ("Peak Envelope Data", None)}
UNKNOWN_POSITION = (0xFFFFFFFF, 0xFFFFFFFFFFFFFFFF)

TIME = r"([01]\d|2[0-3]):[0-5]\d:[0-5]\d:\d"
EVENT = r"[MA](?!000)\d{3}"
# Annex H: Item of the physical descriptor -> (name, the letters its rows start with, the format of the value after them)
QUALITY_ITEMS = {0x3D22: ("Qlty Basic Data", "B", None), 0x3D23: ("Qlty Start Of Modulation", "SM", TIME),
                 0x3D24: ("Qlty Quality Event", "Q", EVENT), 0x3D25: ("Qlty End Of Modulation", "EM", TIME),
                 0x3D26: ("Qlty Quality Parameter", "P", None), 0x3D27: ("Qlty Operator Comment", "T", None),
                 0x3D28: ("Qlty Cue Sheet", "C", r"N(?!000)\d{3}")}
VARIABLES = {
    "AN": r".{0,32}", "TT": r".{0,256}", "TD": TIME, "DD": r"\d{4}:(0\d|1[0-2]):([0-2]\d|3[01])", "OP": r".{0,64}", "CS": r".{0,64}",
    "SC": r"[0-9A-Fa-f]{1,8} ?H", "PRI": r"[1-5]", "TS": TIME, "E": r"QP:.*|.{0,16}", "S": r".{0,16}", "QF": r"[0-5]", "IN": r".{0,64}",
    "FS": r"[YNU]"}
PARAMETERS = {
    "MaxPeak": r"-\d{1,2}\.\d ?dBFSL; ?-\d{1,2}\.\d ?dBFSR", "MeanLevel": r"-\d{1,2}\.\d ?dBFSL; ?-\d{1,2}\.\d ?dBFSR",
    "Correlation": r"[+-](0\.\d|1\.0)", "Dynamic": r"\d{1,2}\.\d ?dBL; ?\d{1,2}\.\d ?dBR", "ClippedSamples": r"\d{1,4} ?smpL; ?\d{1,4} ?smpR",
    "SNR": r"\d{1,2}\.\d ?dBL; ?\d{1,2}\.\d ?dBR", "Bandwidth": r"(1?\d{1,4}|20000) ?HzL; ?(1?\d{1,4}|20000) ?HzR",
    "Azimuth": r"L=?[+-]\d{1,2}\.\d ?smp", "Balance": r"L:?[+-]\d\.\d ?dB", "DC-Offset": r"\d\.\d ?%L; ?\d\.\d ?%R",
    "Speech": r"\d{1,2}\.\d ?%", "Stereo": r"\d{1,2}\.\d ?%"}
ROW_LIMIT = 256


def check_peak_envelope(rep, items, samples):
    """7.4.1 and Annex G: all the parameters of the chunk, their values, and the size of the data. samples: of each channel in
    the essence, or None."""
    present = [tag for tag in PEAK_ITEMS if tag in items]
    if not present:
        return
    for tag, (name, size) in PEAK_ITEMS.items():
        if tag not in items:
            rep.error("382:7.4.1", "%s (%04Xh) missing, all the parameters of the levl chunk shall be copied" % (name, tag))
        elif size is not None and len(items[tag]) != size:
            rep.error("382:A.1", "%s (%04Xh) is %d bytes, shall be %d" % (name, tag, len(items[tag]), size))
    kind, points, block, channels, frames = (_int_item(items, tag, ">I", 4) for tag in (0x3D2A, 0x3D2B, 0x3D2C, 0x3D2D, 0x3D2E))
    for name, value, allowed in (("Peak Envelope Format", kind, (1, 2)), ("Points Per Peak Value", points, (1, 2))):
        if value is not None and value not in allowed:
            rep.error("382:G.2", "%s %d, shall be 1 or 2" % (name, value))
    if block == 0:
        rep.error("382:G.2", "Peak Envelope Block Size 0")
    data = items.get(0x3D31)
    if data is not None and kind in (1, 2) and None not in (points, channels, frames) and len(data) != kind * points * channels * frames:
        rep.error("382:G.2", "Peak Envelope Data of %d bytes, %d frames of %d channels, %d points and %d bytes need %d" % (
            len(data), frames, channels, points, kind, kind * points * channels * frames))
    if samples and block and frames is not None and frames not in (-(-samples // block), samples // block + 1):
        rep.error("382:G.2", "%d Peak Frames, %d samples in blocks of %d need %d" % (frames, samples, block, -(-samples // block)))
    position = _int_item(items, 0x3D2F, ">Q", 8)
    if samples and position is not None and position not in UNKNOWN_POSITION and position >= samples:
        rep.error("382:G.2", "Peak Of Peaks Position %d, the essence has %d samples" % (position, samples))
    stamp = items.get(0x3D30, b"")
    if len(stamp) == 8 and any(stamp):
        _, month, day, hour, minute, second, quarter = struct.unpack(">HBBBBBB", stamp)
        if not (1 <= month <= 12 and 1 <= day <= 31 and hour < 24 and minute < 60 and second < 60 and quarter < 250):
            rep.error("382:G.2", "Peak Envelope Timestamp %s is not a date and time" % stamp.hex())


def check_chunks(rep, sets):
    """7.4.2, 7.4.4, A.3 and A.4: the Wave Audio Physical Descriptors and the Unknown Chunk Sets."""
    physical = [items for kind, items in sets if kind == KIND_PHYSICAL]
    unknown = {items.get(0x3C0A): items for kind, items in sets if kind == KIND_UNKNOWN_CHUNK}
    if not physical and not unknown:
        return
    model = Model(sets)
    top_level = {items.get(0x2701) for kind, items in sets if kind == 0x23}
    owners = {package.get(0x4701): uid for uid, (kind, package) in model.packages.items() if kind == KIND_SOURCE_PACKAGE}
    referenced = set()
    for items in physical:
        owner = owners.get(items.get(0x3C0A))
        if owner is None or owner in top_level:
            rep.error("382:7.4.2", "Wave Audio Physical Descriptor is not the Descriptor of a lower-level Source Package")
        refs = batch_refs(items[0x3D33]) if 0x3D33 in items else []
        if refs is None or any(ref not in unknown for ref in refs):
            rep.error("382:7.4.4", "Unknown BWF Chunks (3D33h) does not reference Unknown Chunk Sets")
        referenced |= set(refs or [])
        for tag in (0x3D15, 0x3D16):
            if tag in items and (len(items[tag]) != 4 or _int_item(items, tag, ">I", 4) > 1 << 31):
                rep.error("382:H.2", "file security code %04Xh %s is not a 32-bit value up to 80000000h" % (tag, items[tag].hex()))
        if len(items.get(0x3D21, b"")) % 2:
            rep.error("382:A.3", "Bext Coding History (3D21h) is not a UTF-16 string")
        for tag in QUALITY_ITEMS:
            if tag in items:
                _check_quality(rep, tag, items[tag])
    for uid, items in unknown.items():
        for tag, name, size in ((0x4F01, "Chunk ID", 4), (0x4F02, "Chunk Length", 4), (0x4F03, "Chunk Data", None)):
            if tag not in items or size is not None and len(items[tag]) != size:
                rep.error("382:A.4", "Unknown Chunk Set: %s (%04Xh) missing or not of %s bytes" % (name, tag, size or "any number of"))
        length = _int_item(items, 0x4F02, ">I", 4)
        if length is not None and 0x4F03 in items and length != len(items[0x4F03]):
            rep.error("382:A.4", "Unknown Chunk Set: Chunk Length %d, the Chunk Data has %d bytes" % (length, len(items[0x4F03])))
        if uid not in referenced:
            rep.error("382:7.4.4", "Unknown Chunk Set that no Wave Audio Physical Descriptor references")


def _check_quality(rep, tag, raw):
    """H.1 and H.2: the rows of an Item of the quality chunk."""
    name, letters, value_format = QUALITY_ITEMS[tag]
    try:
        text = bytes(raw).decode("utf-16-be").rstrip("\0")
    except UnicodeDecodeError:
        rep.error("382:A.3", "%s (%04Xh) is not a UTF-16 string" % (name, tag))
        return
    if not text.isascii():
        rep.error("382:H.1", "%s has characters that are not ASCII" % name)
    if text and not text.endswith("\r\n"):
        rep.warn("382:H.1", "%s: the last row should end with CR LF" % name)
    for row in text.split("\r\n"):
        if not row:
            continue
        if len(row) > ROW_LIMIT:
            rep.error("382:H.1", "%s: row of %d characters, up to %d" % (name, len(row), ROW_LIMIT))
        if not row.startswith(letters + "="):
            rep.error("382:H.2", "%s: row %r does not start with %s=" % (name, row[:40], letters))
            continue
        parts = [p.strip() for p in row[len(letters) + 1 :].split(",")]
        if value_format is not None and not re.fullmatch(value_format, parts.pop(0)):
            rep.error("382:H.2", "%s: value of the row %r not in the format of Annex H" % (name, row[:40]))
        if letters == "T":
            continue
        for part in parts:
            fault = _variable_fault(part)
            if fault:
                rep.error("382:H.2", "%s: %s in the row %r" % (name, fault, row[:40]))


def _variable_fault(part):
    """What is wrong in one variable of a row, or None. Text that is no variable of Annex H is a comment."""
    if part.startswith("QP:"):
        key, _, value = part[3:].partition(":") if ":" in part[3:] else (part[3:], "", "")
        if key.startswith("Balance "):  # "Balance L:+2.1dB" in the example of H.3
            key, value = "Balance", "L" + value
        if key not in PARAMETERS:
            return "unknown quality parameter %r" % key
        return None if re.fullmatch(PARAMETERS[key], value.strip()) else "quality parameter %s with the value %r" % (key, value)
    key, equals, value = part.partition("=")
    if not equals or key not in VARIABLES:
        return None
    return None if re.fullmatch(VARIABLES[key], value.strip()) else "%s with the value %r" % (key, value)
