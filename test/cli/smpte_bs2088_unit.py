#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Unit test of tools/smpte_check/mxf_bs2088.py: valid XML chunks give no fault, and each broken one gives its own.

The chunks are built here from the structures of ITU-R BS.2088-2, clauses 5 to 7.
Usage: smpte_bs2088_unit.py CHECKER_DIR
"""

import gzip
import struct
import sys

sys.path.insert(0, sys.argv[1])
import mxf_bs2088 as b  # noqa: E402

failures = []
count = 0

ADM = b"""<?xml version="1.0" encoding="UTF-8"?>
<ebuCoreMain xmlns="urn:ebu:metadata-schema:ebuCore_2015"><coreMetadata><format><audioFormatExtended>
<audioProgramme audioProgrammeID="APR_1001"><audioContentIDRef>ACO_1001</audioContentIDRef></audioProgramme>
<audioContent audioContentID="ACO_1001"><audioObjectIDRef>AO_1001</audioObjectIDRef></audioContent>
<audioObject audioObjectID="AO_1001"><audioPackFormatIDRef>AP_00010002</audioPackFormatIDRef></audioObject>
</audioFormatExtended></format></coreMetadata></ebuCoreMain>
"""
SADM = b"""<frame><frameHeader><frameFormat frameFormatID="FF_00000001"/></frameHeader><audioFormatExtended>
<audioObject audioObjectID="AO_2001"><audioTrackUIDRef>ATU_00000009</audioTrackUIDRef></audioObject>
</audioFormatExtended></frame>"""
OTHER = b"<note>words</note>"


def bxml(text, fmt_type=1):
    return struct.pack("<H", fmt_type) + (gzip.compress(text) if fmt_type else text)


def sxml(texts, fmt_type=0, points=(), extra=b"", size=None, number=None, samples=1920):
    table = struct.pack("<I", len(texts) if number is None else number)
    for text in texts:
        data = gzip.compress(text) if fmt_type else text
        table += struct.pack("<II", len(data), samples) + data
    table += extra
    out = struct.pack("<HQ", fmt_type, len(table) if size is None else size) + table
    if points:
        out += struct.pack("<I", len(points)) + b"".join(struct.pack("<QQ", *p) for p in points)
    return out


def check(name, got, wanted):
    """wanted: None for no fault, or the text of the only fault."""
    global count
    count += 1
    if not (len(got) == 1 and wanted in got[0] if wanted else not got):
        failures.append("%s: %s, wanted %r" % (name, got, wanted))


def structure(name, chunk, payload, wanted, texts=None):
    c = b.XmlChunk(chunk, payload)
    check(name, c.faults, wanted)
    if texts is not None and c.texts != texts:
        failures.append("%s: texts %s" % (name, c.texts))
    return c


# --- 5 to 7: structure
SECOND = 14 + 8 + len(SADM)
structure("<axml>", b"axml", ADM, None, [ADM])
structure("<axml> with padding", b"axml", ADM + bytes(5), None)
structure("<axml> with fragments", b"axml", ADM + b'<?xml version="1.0"?>' + OTHER, None)
structure("<axml> broken", b"axml", b"<a><b></a>", "the text is not XML 1.0")
structure("<axml> empty", b"axml", b"", "the text is not XML 1.0")
structure("<axml> with text between fragments", b"axml", OTHER + b"x" + OTHER, "the text is not XML 1.0")
structure("<bxml> gzip", b"bxml", bxml(ADM), None, [ADM])
structure("<bxml> uncompressed", b"bxml", bxml(ADM, 0), None, [ADM])
structure("<bxml> of two gzip members", b"bxml", bxml(ADM[:200]) + gzip.compress(ADM[200:]), None, [ADM])
structure("<bxml> fmtType", b"bxml", b"\2\0" + ADM, "has fmtType 0002h")
structure("<bxml> fmtType in the wrong byte order", b"bxml", b"\0\1" + gzip.compress(ADM), "has fmtType 0100h")
structure("<bxml> without fmtType", b"bxml", b"\1", "has no fmtType")
structure("<bxml> not gzip", b"bxml", b"\1\0" + ADM, "xmlData is not gzip data")
structure("<bxml> cut", b"bxml", bxml(ADM)[:-12], "xmlData is not gzip data")
structure("<sxml>", b"sxml", sxml([SADM, SADM]), None, [SADM, SADM])
structure("<sxml> gzip", b"sxml", sxml([SADM, SADM], 1), None, [SADM, SADM])
structure("<sxml> with alignment points", b"sxml", sxml([SADM, SADM], points=[(14, 0), (SECOND, 1920)]), None)
structure("<sxml> fmtType", b"sxml", b"\3\0" + sxml([SADM])[2:], "has fmtType 0003h")
structure("<sxml> without a table", b"sxml", bytes(10), "has no SubXMLChunk table")
structure("<sxml> table size", b"sxml", sxml([SADM], size=5000), "has a SubXMLChunk table of 5000 bytes")
structure("<sxml> table size without the count", b"sxml", sxml([SADM], size=3), "has a SubXMLChunk table of 3 bytes")
structure("<sxml> count too high", b"sxml", sxml([SADM], number=2), "SubXMLChunk 1 of 2 ends after the table")
structure("<sxml> count too low", b"sxml", sxml([SADM, SADM], number=1), "bytes after the last SubXMLChunk")
structure("<sxml> bytes in the table", b"sxml", sxml([SADM], extra=b"abc"), "has 3 bytes after the last SubXMLChunk")
structure("<sxml> not gzip", b"sxml", b"\1\0" + sxml([SADM])[2:], "SubXMLChunk 0 is not gzip data")
structure("<sxml> broken XML", b"sxml", sxml([SADM, b"<a>"]), "SubXMLChunk 1 is not XML 1.0")
structure("<sxml> alignment table size", b"sxml", sxml([SADM], points=[(14, 0)])[:-1], "bytes for 1 alignment points")
structure("<sxml> alignment table cut", b"sxml", sxml([SADM]) + b"\0", "has 1 bytes for 0 alignment points")
structure("<sxml> alignment point offset", b"sxml", sxml([SADM], points=[(15, 0)]), "alignment point 0 is at byte 15")
structure("<sxml> alignment point samples", b"sxml", sxml([SADM, SADM], points=[(14, 0), (SECOND, 1000)]), "do not agree with the numbers of samples")

limit, b.EXPANDED_LIMIT = b.EXPANDED_LIMIT, len(ADM)
check("size limit (at the limit)", [c.unread for c in [b.XmlChunk(b"bxml", bxml(ADM))] if c.unread], None)
check("size limit", [c.unread for c in [b.XmlChunk(b"bxml", bxml(ADM + b" "))] if c.unread], "not read")
b.EXPANDED_LIMIT = limit


# --- 9: Rules for XML Chunks
def rules(name, chunks, wanted, shall=True):
    parsed = [b.XmlChunk(n, payload) for n, payload in chunks]
    check(name + " (structure)", [f for c in parsed for f in c.faults], None)
    got = b.rule_faults(parsed)
    check(name, [text for _, text in got], wanted)
    if wanted and got and got[0][0] != shall:
        failures.append("%s: level %s" % (name, got[0][0]))


def adm_with(old, new):
    return ADM.replace(old, new)


AX, BX, SX = (b"axml", ADM), (b"bxml", bxml(ADM)), (b"sxml", sxml([SADM]))
rules("ADM in <axml>", [AX], None)
rules("ADM in <bxml>", [BX], None)
rules("ADM in <axml>, S-ADM in <sxml>", [AX, SX], None)
rules("ADM in <axml>, other metadata in <bxml>", [AX, (b"bxml", bxml(OTHER))], None)
rules("ADM and other metadata in <axml>", [(b"axml", ADM + OTHER)], None)
rules("rule 1", [(b"axml", OTHER), (b"axml", OTHER)], "2 <axml> Chunks")
rules("rule 1, <sxml>", [SX, SX], "2 <sxml> Chunks")
rules("rule 2, both", [AX, BX], "ADM metadata in the <axml> and the <bxml> Chunk")
rules("rule 2, <sxml>", [(b"sxml", sxml([ADM]))], "ADM metadata in the <sxml> Chunk")
rules("rule 3, <axml>", [(b"axml", SADM)], "S-ADM metadata in the <axml> Chunk")
rules("rule 3, <bxml>", [(b"bxml", bxml(SADM))], "S-ADM metadata in the <bxml> Chunk")
CORE_FRAME = SADM.replace(b"<audioFormatExtended>", b"<coreMetadata><format><audioFormatExtended>").replace(b"</audioFormatExtended>", b"</audioFormatExtended></format></coreMetadata>")
rules("S-ADM with coreMetadata", [AX, (b"sxml", sxml([CORE_FRAME]))], None)
rules("rule 4, S-ADM references ADM", [AX, (b"sxml", sxml([SADM.replace(b"</audioObject>", b"<audioObjectIDRef>AO_1001</audioObjectIDRef></audioObject>")]))], "(AO_1001), shall be independent")
rules("rule 4, ADM references S-ADM", [(b"axml", adm_with(b">AO_1001<", b">AO_2001<")), SX], "(AO_2001), shall be independent")
rules("rule 4, one ID in both", [AX, (b"sxml", sxml([SADM.replace(b"AO_2001", b"AO_1001").replace(b"</audioObject>", b"<audioObjectIDRef>AO_1001</audioObjectIDRef></audioObject>")]))], None)
rules("rule 5b", [(b"axml", ADM + b"<audioObject/>")], "audioObject outside the ADM metadata", False)
rules("ADM names without ADM metadata", [(b"axml", b"<audioObject/>")], None)
rules("rule 5c, element", [(b"axml", ADM + b"<note>AO_1002</note>")], "other metadata references AO_1002")
rules("rule 5c, attribute", [(b"axml", OTHER), (b"bxml", bxml(b'<note about="apr_1002"/>'))], "other metadata references APR_1002")
rules("rule 5c, defined in ADM", [AX, (b"bxml", bxml(b"<note>AO_1001</note>"))], None)
rules("rule 5c, defined in S-ADM", [SX, (b"axml", b"<note>AO_2001</note>")], None)
rules("rule 5c, common definition", [(b"axml", ADM + b"<note>AP_00010002</note>")], None)
rules("rule 5c, null ID", [(b"axml", ADM + b"<note>AT_00000000_00</note>")], None)
rules("rule 5c, own definition of a type", [(b"axml", ADM + b"<note>AP_00031001</note>")], "references AP_00031001")

if failures:
    print("\n".join(failures))
    print("%d of %d BS.2088 cases failed" % (len(failures), count))
    sys.exit(1)
print("%d BS.2088 cases passed" % count)
