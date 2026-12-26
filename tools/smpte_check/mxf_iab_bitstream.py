# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Reads an Immersive Audio Bitstream (SMPTE ST 2098-2:2022): the IABitstream frames and the tree of the elements of each IAFrame.

Bytes that do not follow the syntax of clauses 7 and 9 raise ValueError. A field that breaks a rule and can still be read goes
to the "faults" of its frame. mxf_iab_rules.py checks the rules between fields, mxf_iab_dlc.py decodes the audio."""

import re

FRAME_RATES = {0: (24, 1), 1: (25, 1), 2: (30, 1), 3: (48, 1), 4: (50, 1), 5: (60, 1), 6: (96, 1), 7: (100, 1), 8: (120, 1),
               9: (24000, 1001)}  # ST 2098-2 Table 17
SAMPLE_COUNT = {0: 2000, 1: 1920, 2: 1600, 3: 1000, 4: 960, 5: 800, 6: 500, 7: 480, 8: 400, 9: 2002}  # Table 18, at 48 kHz
SAMPLE_RATES = {0: 48000, 1: 96000}  # Table 15
ID_FRAME, ID_BED, ID_BED_REMAP, ID_OBJECT, ID_DLC, ID_PCM = 0x08, 0x10, 0x20, 0x40, 0x200, 0x400  # Table 14
ALWAYS_USE = 0xFF  # Table 1


class _Bits:
    def __init__(self, data, faults=None):
        self.data, self.pos = data, 0
        self.faults = faults if faults is not None else []  # (level, clause, text, values) of the rules that a field breaks

    def fault(self, clause, text, *values, level="ERROR"):
        self.faults.append((level, clause, text, values))

    def left(self):
        return len(self.data) * 8 - self.pos

    def read(self, n):
        if n > self.left():
            raise ValueError("ends inside a %d-bit field" % n)
        value = 0
        for _ in range(n):
            value = (value << 1) | ((self.data[self.pos >> 3] >> (7 - (self.pos & 7))) & 1)
            self.pos += 1
        return value

    def plex(self, n):
        """ST 2098-2 5.2: a field of n bits, all ones escapes to a field of twice the size."""
        size = n
        while True:
            value = self.read(size)
            if value != (1 << size) - 1:
                if size > n and value < (1 << (size // 2)) - 1:
                    self.fault("5.2", "a Plex field of %d bits holds %d, shall use the smallest size", size, value)
                return value
            if size >= 32:
                raise ValueError("Plex(%d) value above 0xFFFFFFFE" % n)
            size *= 2

    def align(self):
        if self.read(-self.pos & 7) != 0:
            self.fault("9", "the AlignBits of an element are not 0")


ID_ZONE19, ID_TOOL, ID_USER = 0x80, 0x100, 0x101
SUB_BLOCKS = {0: 8, 1: 8, 2: 8, 3: 4, 4: 4, 5: 4, 6: 2, 7: 2, 8: 2, 9: 8}  # Table 23, by FrameRate code


def _description(bits):
    """AudioDescription and its optional NULL-terminated text (Tables 6 and 8)."""
    bits.align()
    description = bits.read(8)
    text = b""
    if description & 0x80:
        while True:
            c = bits.read(8)
            if c == 0:
                break
            text += bytes([c])
    if description & 0x41 == 0x40:
        bits.fault("10.3.12", "AudioDescription %#x has the reserved bit 40h", description)
    _ascii(bits, "10.3.13", "AudioDescriptionText", text)
    if len(text) > 63:
        bits.fault("C.1", "AudioDescriptionText has %d bytes with its terminator, shall not exceed 64", len(text) + 1)
    return description, text


def _ascii(bits, clause, name, text):
    if any(c > 0x7F for c in text):
        bits.fault(clause, name + " is not ASCII")


def _prefix(bits, clause, name, size):
    """A prefix of 2 bits and the code of `size` bits that follows when it is above 1 (Tables 20, 21, 25 and 27). Returns the prefix."""
    prefix = bits.read(2)
    if prefix == 3:
        bits.fault(clause, name + " 3 is reserved")
    if prefix > 1:
        bits.read(size)
    return prefix


def _bed(sub):
    element = {"meta_id": sub.plex(8), "conditional": sub.read(1)}
    element["use_case"] = sub.read(8) if element["conditional"] else None
    element["channels"] = sub.plex(4)
    element["channel_ids"], element["audio_ids"], element["gains"], element["decorrelation"] = [], [], [], False
    for _ in range(element["channels"]):
        element["channel_ids"].append(sub.plex(4))
        element["audio_ids"].append(sub.plex(8))
        element["gains"].append(_prefix(sub, "10.3.7", "ChannelGainPrefix", 10))
        if sub.read(1):
            element["decorrelation"] = True
            if sub.read(4) != 0:
                raise ValueError("BedDefinition: reserved ChannelDecor bits are not 0")
            _prefix(sub, "10.3.10", "ChannelDecorCoefPrefix", 8)
    if sub.read(10) != 0x180:
        raise ValueError("BedDefinition: reserved field is not 0x180")
    element["description"] = _description(sub)
    return element


def _remap(sub, blocks, channels):
    """BedRemap (Table 7). blocks: None when the FrameRate is reserved, and the matrix cannot be read."""
    element = {"meta_id": sub.plex(8), "conditional": 1, "use_case": sub.read(8), "source": sub.plex(4), "destination": sub.plex(4), "outputs": []}
    if element["source"] != channels:
        sub.fault("10.4.2", "SourceChannels is %d, the Bed has %d channels", element["source"], channels)
    if blocks is None:
        return element
    for number in range(blocks):
        if number and not sub.read(1):
            continue
        outputs = []
        for _ in range(element["destination"]):
            outputs.append(sub.plex(4))
            for _ in range(element["source"]):
                _prefix(sub, "10.4.5", "RemapGainPrefix", 10)
        element["outputs"].append(outputs)
    sub.align()
    if sub.plex(8) != 0:
        sub.fault("9.3", "the reserved field of a BedRemap is not 0")
    return element


def _zones(sub, count, clause):
    return tuple(_prefix(sub, clause, "ZoneGainPrefix", 10) for _ in range(count))


def _object(sub, blocks):
    element = {"meta_id": sub.plex(8), "audio_ids": [sub.plex(8)]}
    element["conditional"] = sub.read(1)
    if element["conditional"]:
        if sub.read(1) != 1:
            raise ValueError("ObjectDefinition: reserved bit after ConditionalObject is not 1")
        element["use_case"] = sub.read(8)
    else:
        element["use_case"] = None
    if sub.read(1) != 0:
        raise ValueError("ObjectDefinition: reserved bit is not 0")
    element["panning"] = []  # one for each sub block that has it
    for number in range(blocks):
        if number and not sub.read(1):
            continue
        panning = {"gain": _prefix(sub, "10.5.5", "ObjectGainPrefix", 10), "snap_tolerance": False, "zones": None}
        if sub.read(3) != 1:
            raise ValueError("ObjectDefinition: reserved field is not 0b001")
        for axis in "XY":
            position = sub.read(16)
            if position < 0x7FFF:
                sub.fault("5.4", "ObjectPos%s is %#x, shall be at least 0x7fff (0.0)", axis, position)
        sub.read(16)  # ObjectPosZ: every value is a position
        if sub.read(1):  # ObjectSnap
            if sub.read(1):
                panning["snap_tolerance"] = True
                sub.read(12)
            if sub.read(1) != 0:
                sub.fault("9.4", "the reserved bit after ObjectSnapTolerance is not 0")
        if sub.read(1):  # ObjectZoneControl
            panning["zones"] = _zones(sub, 9, "10.5.13")
        mode = panning["spread"] = sub.read(2)
        if mode == 0:
            sub.read(8)
        elif mode == 2:
            sub.read(12)
        elif mode == 3:
            sub.read(36)
        if sub.read(4) != 0:
            sub.fault("9.4", "the reserved bits after ObjectSpread are not 0")
        panning["decorrelation"] = _prefix(sub, "10.5.18", "ObjectDecorCoefPrefix", 8)
        element["panning"].append(panning)
    element["description"] = _description(sub)
    return element


# Table 4, and how many the parent can hold (Figure 2)
CHILDREN = {"frame": {ID_BED, ID_OBJECT, ID_DLC, ID_PCM, ID_TOOL, ID_USER}, "bed": {ID_BED, ID_BED_REMAP}, "object": {ID_OBJECT, ID_ZONE19}}
KNOWN = set.union({ID_FRAME}, *CHILDREN.values())


def _children(bits, count, blocks, parent, channels=0):
    elements = []
    for _ in range(count):
        element_id, element_size = bits.plex(8), bits.plex(8)
        bits.align()
        start = bits.pos // 8
        if element_size > bits.left() // 8:
            raise ValueError("element %#x of %d bytes runs past its parent" % (element_id, element_size))
        element = {"id": element_id, "size": element_size, "children": []}
        element.update(_element(element_id, bits.data[start : start + element_size], blocks, parent, channels, bits.faults))
        bits.pos += element_size * 8
        elements.append(element)
        if element_id not in KNOWN:
            bits.fault("10.1.1", "ElementID %#x is reserved, a decoder skips it", element_id, level="WARN")
        elif element_id not in CHILDREN[parent]:
            bits.fault("9", "element %#x is a child of a %s, Table 4 does not allow it", element_id, parent)
    for element_id, name in ((ID_TOOL, "AuthoringToolInfo"), (ID_ZONE19, "ObjectZoneDefinition19")):
        if sum(1 for e in elements if e["id"] == element_id) > 1:
            bits.fault("9", "more than one " + name + " element in its parent")
    return elements


def _end(sub):
    if sub.left() >= 8:
        raise ValueError("%d bytes after the last sub-element" % (sub.left() // 8))


# RFC 3986 with an authority whose host is a domain name of two labels or more
_TOOL_URI = re.compile(rb"[A-Za-z][A-Za-z0-9+.-]*://([!-~]*@)?([A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]([A-Za-z0-9-]*[A-Za-z0-9])?"
                       rb"\.?(:[0-9]*)?([/?#][A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]*)?")


def _element(element_id, payload, blocks, parent, channels, faults):
    """Fields of one element used by the checks; its own children are read too. ValueError names the element."""
    sub = _Bits(payload, faults)
    out = {}
    try:
        if element_id == ID_BED_REMAP:
            if parent != "bed":
                raise ValueError("BedRemap outside a BedDefinition")
            out.update(_remap(sub, blocks, channels))
            if blocks is not None:
                _end(sub)
        elif element_id == ID_ZONE19:
            if parent != "object":
                raise ValueError("ObjectZoneDefinition19 outside an ObjectDefinition")
            for number in range(blocks or 0):
                if number == 0 or sub.read(1):
                    _zones(sub, 19, "10.6.2")
            if blocks is not None:
                sub.align()
                _end(sub)
        elif element_id == ID_BED:
            out.update(_bed(sub))
            out["children"] = _children(sub, sub.plex(8), blocks, "bed", out["channels"])
            _end(sub)
        elif element_id == ID_OBJECT and blocks is None:  # reserved FrameRate: reported elsewhere, content unreadable
            out.update({"meta_id": sub.plex(8), "conditional": 0, "use_case": None, "description": (0, b""), "audio_ids": [], "panning": []})
        elif element_id == ID_OBJECT:
            out.update(_object(sub, blocks))
            out["children"] = _children(sub, sub.plex(8), blocks, "object")
            _end(sub)
        elif element_id == ID_PCM:
            out["audio_id"] = sub.plex(8)
            out["pcm_bytes"] = sub.left() // 8
        elif element_id == ID_DLC:
            out["audio_id"], size = sub.plex(8), sub.read(16)
            out["dlc"] = payload[sub.pos // 8 :]
            if size != len(out["dlc"]):
                sub.fault("10.7.2", "DLCSize is %d, %d bytes follow", size, len(out["dlc"]))
        elif element_id == ID_TOOL:
            text, end, rest = payload.partition(b"\0")
            if not end or rest:
                sub.fault("9.8", "AuthoringToolURI does not end with the element")
            _ascii(sub, "10.9.1", "AuthoringToolURI", text)
            if not _TOOL_URI.fullmatch(text):
                sub.fault("10.9.1", "AuthoringToolURI %r is not a URI with a fully qualified domain name", text[:60])
        elif element_id == ID_USER:
            sub.read(128)
            if payload[:4] != b"\x06\x0e\x2b\x34":
                sub.fault("10.10.1", "UserID %s is not a SMPTE Universal Label", payload[:16].hex())
    except ValueError as e:
        raise ValueError("element %#x: %s" % (element_id, e))
    return out


def parse_iaframe(body):
    """The IAFrame element of one IABitstream frame (Tables 3 and 5): header fields and the tree of its sub-elements.
    Raises ValueError with the reason when the bytes do not follow ST 2098-2."""
    bits = _Bits(body)
    if bits.plex(8) != ID_FRAME:
        raise ValueError("first element is not the IAFrame (ElementID 0x08)")
    size = bits.plex(8)
    bits.align()
    if size != bits.left() // 8:
        raise ValueError("IAFrame ElementSize %d, %d bytes follow" % (size, bits.left() // 8))
    frame = {"version": bits.read(8), "sample_rate": bits.read(2), "bit_depth": bits.read(2), "frame_rate": bits.read(4)}
    frame["max_rendered"] = bits.plex(8)
    bits.align()
    count = bits.plex(8)
    frame["elements"] = _children(bits, count, SUB_BLOCKS.get(frame["frame_rate"]), "frame")
    if bits.left() >= 8:
        raise ValueError("%d bytes after the last of %d sub-elements" % (bits.left() // 8, count))
    frame["faults"] = bits.faults
    return frame


def walk(elements):
    """Every element of a frame, children included."""
    for e in elements:
        yield e
        yield from walk(e["children"])


def parse_bitstream(value):
    """Frames of one Generic Container element value: Preamble (tag 1) and IAFrame (tag 2) pairs, Table 2. "offset" is the
    position of the frame's Preamble in the value."""
    frames, pos = [], 0
    while pos < len(value):
        offset = pos
        for tag, name in ((1, "Preamble"), (2, "IAFrame")):
            if pos + 5 > len(value):
                raise ValueError("frame %d ends inside the %s header" % (len(frames) + 1, name))
            if value[pos] != tag:
                raise ValueError("frame %d: %sTag is %#x, shall be %#x" % (len(frames) + 1, name, value[pos], tag))
            length = int.from_bytes(value[pos + 1 : pos + 5], "big")
            if pos + 5 + length > len(value):
                raise ValueError("frame %d: %sLength %d runs past the element" % (len(frames) + 1, name, length))
            body = value[pos + 5 : pos + 5 + length]
            pos += 5 + length
        try:
            frames.append(dict(parse_iaframe(body), offset=offset, size=pos - offset))
        except ValueError as e:
            raise ValueError("frame %d: %s" % (len(frames) + 1, e))
    return frames
