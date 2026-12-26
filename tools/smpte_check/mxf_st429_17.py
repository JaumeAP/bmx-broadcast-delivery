# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The XML constraints of SMPTE ST 429-17:2017."""

import re
import xml.etree.ElementTree as ET

PROLOG = re.compile(rb"""<\?xml\s+version\s*=\s*(["'])1\.0\1\s+encoding\s*=\s*(["'])(?P<encoding>[^"']*)\2(\s+standalone\s*=\s*(["'])(?P<standalone>[^"']*)\5)?\s*\?>""")
PROHIBITED = (b"<!DOCTYPE", b"<!ELEMENT", b"<!ATTLIST", b"<![CDATA[")
COMMENT = re.compile(rb"<!--.*?-->", re.DOTALL)
BOM = b"\xef\xbb\xbf"


def xml_faults(text):
    """(root element or None, ["shall" faults], ["should" faults]) of an XML document."""
    shall, should = [], []
    if text.startswith(BOM):
        should.append("has a Byte Order Mark (4.3)")
        text = text[len(BOM) :]
    elif not text.startswith(b"<"):
        should.append("does not start with < (4.3)")
    if not re.search(rb">\r?\n\Z", text):
        should.append("does not end with one line feed after the last element (4.3)")
    prolog = PROLOG.match(text.lstrip())
    if prolog is None:
        shall.append("has no XML prolog with version 1.0 and an encoding (4.2)")
    else:
        if prolog["encoding"].upper() != b"UTF-8":
            shall.append("has the encoding %s, shall be UTF-8 (4.2)" % prolog["encoding"].decode("latin-1"))
        if prolog["standalone"] not in (None, b"no"):
            shall.append("has standalone %s, shall be no (4.2)" % prolog["standalone"].decode("latin-1"))
    try:
        text.decode("utf-8")
    except UnicodeDecodeError:
        shall.append("is not encoded in UTF-8 (4.1)")
    markup = COMMENT.sub(b"", text)
    found = [p[1:].decode() for p in PROHIBITED if p in markup]
    if found:
        shall.append("has %s, shall not be present (4.4)" % ", ".join(found))
    if found and "!DOCTYPE" in found:
        return None, shall, should  # entities are not expanded
    try:
        root = ET.fromstring(text.strip())
    except (ET.ParseError, LookupError, ValueError) as e:
        shall.insert(0, "is not well-formed: %s" % e)
        return None, shall, should
    start = re.search(rb"<([^\s>/?!]+)", re.sub(rb"<\?.*?\?>", b"", markup, flags=re.DOTALL))
    if start is not None and b":" in start[1]:
        should.append("has a top level element with a namespace prefix (4.5)")
    return root, shall, should
