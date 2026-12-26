# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The XML chunks of ITU-R BS.2088-2: the <axml>, <bxml> and <sxml> structures (5 to 7) and the Rules for XML Chunks (9).

S-ADM metadata is a <frame> element of ITU-R BS.2125; ADM metadata is an <audioFormatExtended> element of ITU-R BS.2076
outside such a frame; everything else is other metadata."""

import re
import struct
import xml.etree.ElementTree as ET
import zlib

XML_CHUNKS = (b"axml", b"bxml", b"sxml")
EXPANDED_LIMIT = 1 << 28  # bytes of XML taken from one compressed chunk

XML_DECLARATION = re.compile(rb"<\?xml\s.*?\?>", re.DOTALL)
ADM_ID = re.compile(r"(APR|ACO|AO|AVS|AB|AP|AC|AS|AT|ATU)_([0-9A-F]{4}|[0-9A-F]{8})(_[0-9A-F]{2,8})?")
WITH_COMMON_DEFINITIONS = ("AP", "AC", "AS", "AT", "AB")  # ITU-R BS.2076 6: yyyy 0001 to 0FFF
ADM_ELEMENTS = ("audioProgramme", "audioContent", "audioObject", "audioPackFormat", "audioChannelFormat", "audioBlockFormat",
                "audioStreamFormat", "audioTrackFormat", "audioTrackUID")


class XmlChunk:
    """The XML documents of one chunk and the faults of its structure."""

    def __init__(self, name, payload):
        self.name = name
        self.faults = []
        self.unread = None  # why the documents were not all read
        try:
            self.texts = {b"axml": _axml, b"bxml": _bxml, b"sxml": _sxml}[name](payload, self.faults)
        except TooLarge:
            self.texts = []
            self.unread = "expands to more than %d MiB, not read" % (EXPANDED_LIMIT >> 20)
        self.adm, self.sadm, self.other = [], [], []  # elements by the kind of their metadata
        for n, text in enumerate(self.texts):
            try:
                roots = _roots(text)
            except (ET.ParseError, LookupError, ValueError) as e:
                self.faults.append("%s is not XML 1.0 (%s)" % ("SubXMLChunk %d" % n if name == b"sxml" else "the text", e))
                continue
            for root in roots:
                self._sort(root)

    def _sort(self, element):
        tag = _local(element)
        if tag == "audioFormatExtended":
            self.adm.append(element)
        elif tag == "frame" and any(_local(e) in ("frameHeader", "audioFormatExtended") for e in element.iter()):
            self.sadm.append(element)
        else:
            self.other.append(element)
            for child in element:
                self._sort(child)


class TooLarge(Exception):
    pass


def _local(element):
    return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""


def _roots(text):
    """The top elements of a document. 5.1: a chunk may have XML fragments from more than one Schema."""
    text = text.strip(b"\0 \t\r\n")
    try:
        return [ET.fromstring(text)]
    except ET.ParseError as e:
        error = e
    try:
        wrapped = ET.fromstring(b"<fragments>" + XML_DECLARATION.sub(b"", text) + b"</fragments>")
    except ET.ParseError:
        raise error from None
    if len(wrapped) == 0 or any(t and t.strip() for t in [wrapped.text] + [e.tail for e in wrapped]):
        raise error
    return list(wrapped)


def _gunzip(data, room):
    """IETF RFC 1952, one or more members."""
    out = b""
    while True:
        member = zlib.decompressobj(31)
        out += member.decompress(data, room - len(out) + 1)
        if len(out) > room:
            raise TooLarge
        if not member.eof:
            raise zlib.error("incomplete gzip data")
        data = member.unused_data.lstrip(b"\0")
        if not data:
            return out


def _text(fmt_type, data, room, faults, where):
    """The XML text of data compressed as fmtType says, or None."""
    if fmt_type == 0:
        return data
    try:
        return _gunzip(data, room)
    except zlib.error as e:
        faults.append("%s is not gzip data (%s)" % (where, e))
        return None


def _fmt_type(payload, faults):
    if len(payload) < 2:
        faults.append("is %d bytes, has no fmtType" % len(payload))
        return None
    fmt_type = struct.unpack_from("<H", payload)[0]
    if fmt_type > 1:
        faults.append("has fmtType %04xh, shall be 0000h or 0001h" % fmt_type)
        return None
    return fmt_type


def _axml(payload, _):
    return [payload]


def _bxml(payload, faults):
    fmt_type = _fmt_type(payload, faults)
    text = None if fmt_type is None else _text(fmt_type, payload[2:], EXPANDED_LIMIT, faults, "xmlData")
    return [] if text is None else [text]


def _sxml(payload, faults):
    fmt_type = _fmt_type(payload, faults)
    if fmt_type is None:
        return []
    if len(payload) < 14:
        faults.append("is %d bytes, has no SubXMLChunk table" % len(payload))
        return []
    table_size, count = struct.unpack_from("<QI", payload, 2)
    end = 10 + table_size
    if table_size < 4 or end > len(payload):
        faults.append("has a SubXMLChunk table of %d bytes in a chunk of %d" % (table_size, len(payload)))
        return []
    texts, starts = [], {}  # starts: byte offset -> samples before the SubXMLChunk
    pos, samples, room = 14, 0, EXPANDED_LIMIT
    for n in range(count):
        size, duration = struct.unpack_from("<II", payload, pos) if pos + 8 <= end else (0, 0)
        if pos + 8 + size > end:
            faults.append("SubXMLChunk %d of %d ends after the table" % (n, count))
            return texts
        starts[pos] = samples
        text = _text(fmt_type, payload[pos + 8 : pos + 8 + size], room, faults, "SubXMLChunk %d" % n)
        if text is not None:
            texts.append(text)
            room -= len(text) if fmt_type else 0
        samples += duration
        pos += 8 + size
    if pos != end:
        faults.append("has %d bytes after the last SubXMLChunk of the table" % (end - pos))
    _alignment_points(payload[end:], starts, faults)
    return texts


def _alignment_points(table, starts, faults):
    """7.1: the alignment point table is optional."""
    if not table:
        return
    count = struct.unpack_from("<I", table)[0] if len(table) >= 4 else 0
    if len(table) != 4 + 16 * count:
        faults.append("has %d bytes for %d alignment points" % (len(table), count))
        return
    origins = set()
    for n, (offset, samples) in enumerate(struct.iter_unpack("<QQ", table[4:])):
        if offset not in starts:
            faults.append("alignment point %d is at byte %d, where no SubXMLChunk starts" % (n, offset))
        else:
            origins.add(samples - starts[offset])
    if len(origins) > 1:
        faults.append("the alignment points do not agree with the numbers of samples of the SubXMLChunks")


def _adm_id(value):
    """An ADM ID that needs a definition in the file, in capitals, or None."""
    match = ADM_ID.fullmatch((value or "").strip().upper())
    if match is None or not match[2].strip("0"):
        return None
    if match[1] in WITH_COMMON_DEFINITIONS and len(match[2]) == 8 and int(match[2][4:], 16) <= 0x0FFF:
        return None
    return match[0]


def _defined(elements):
    return {_adm_id(v) for top in elements for e in top.iter() for k, v in e.attrib.items() if k.endswith("ID")} - {None}


def _references(elements):
    return {_adm_id(e.text) for top in elements for e in top.iter() if _local(e).endswith("IDRef")} - {None}


def rule_faults(chunks):
    """9: [(True for "shall", False for "should", text)] of the XmlChunks that go together."""
    faults = []

    def names(kind):
        return sorted({c.name.decode() for c in chunks if getattr(c, kind)})

    for name in XML_CHUNKS:
        count = sum(1 for c in chunks if c.name == name)
        if count > 1:
            faults.append((True, "%d <%s> Chunks, there shall be no more than one (rule 1)" % (count, name.decode())))
    if names("adm") == ["axml", "bxml"]:
        faults.append((True, "ADM metadata in the <axml> and the <bxml> Chunk, shall be in one of them (rule 2)"))
    if "sxml" in names("adm"):
        faults.append((True, "ADM metadata in the <sxml> Chunk, shall be in <axml> or <bxml> (rule 2)"))
    for name in names("sadm"):
        if name != "sxml":
            faults.append((True, "S-ADM metadata in the <%s> Chunk, shall be in <sxml> (rule 3)" % name))

    adm = [e for c in chunks for e in c.adm]
    sadm = [e for c in chunks for e in c.sadm]
    other = [e for c in chunks for e in c.other]
    in_adm, in_sadm = _defined(adm), _defined(sadm)
    crossed = (_references(adm) - in_adm) & in_sadm | (_references(sadm) - in_sadm) & in_adm
    if crossed:
        faults.append((True, "the ADM and the S-ADM metadata reference each other (%s), shall be independent (rule 4)" % ", ".join(sorted(crossed)[:4])))

    if adm or sadm:
        repeated = sorted({_local(e) for e in other} & set(ADM_ELEMENTS))
        if repeated:
            faults.append((False, "%s outside the ADM metadata, other metadata should not repeat what it describes (rule 5b)" % ", ".join(repeated)))
    used = {_adm_id(v) for e in other for v in [e.text, *e.attrib.values()]} - {None}
    missing = sorted(used - in_adm - in_sadm - _defined(other))
    if missing:
        faults.append((True, "other metadata references %s, which no ADM or S-ADM metadata defines (rule 5c)" % ", ".join(missing[:4])))
    return faults
