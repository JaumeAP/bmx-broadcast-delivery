# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The controlled vocabulary of SMPTE ST 377-41:2023 for the MCA labels of SMPTE ST 377-4."""

import re

from mxf_mca import (UL_ADDITIONAL_ATTRIBUTES, UL_CONTENT, UL_PARTITION_KIND, UL_PARTITION_NUMBER, UL_SPOKEN_LANGUAGE_ATTRIBUTE,
                     UL_USE_CLASS, _iso7, _ul, _utf16)

UL_CONTENT_SUBTYPE = _ul("060e2b34.0101010e.03020102.24000000")
PARTITION_KINDS = {"FL", "REEL", "ACT", "PART"}  # Table 1
FCMP, ICMP, SMPL, SING = "FCMP", "ICMP", "SMPL", "SING"  # Table 3
# Tables 2 and 4: MCA Content -> the MCA Use Class values that go with it
USE_CLASSES = {
    "PRM": {FCMP, SMPL}, "SAP": {FCMP, SMPL}, "HI": {FCMP}, "DV": {FCMP}, "CM": {FCMP, SING}, "DX": {ICMP, SMPL}, "MX": {ICMP, SMPL},
    "FX": {ICMP, SMPL}, "ME": {ICMP, SMPL}, "OP": {ICMP, SMPL}, "MESP": {ICMP, SMPL}, "DME": {ICMP, SMPL}, "NDME": {ICMP, SMPL},
    "FFX": {ICMP, SMPL}, "PNAR": {SING}, "ONAR": {SING}, "LCM": {SING}, "VO": {SING}, "VI": {SING}, "MOS": {FCMP, SMPL}, "ADR": {ICMP},
    "GRP": {ICMP}, "CRD": {ICMP}, "WLA": {ICMP}, "VOC": {ICMP, SMPL}, "FOL": {ICMP}, "BG": {ICMP},
}
CUSTOM_CONTENT = re.compile(r"x-.{1,4}")
CONTENT_SUBTYPES = {"DIR", "TECH", "WRT", "CAST", "ANN", "CTR", "FS", "PRP", "CL", "OTHER"}  # Table 6
LANGUAGE_ATTRIBUTES = {"ORIGINAL", "DUBBED"}  # Table 7


def content_faults(view):
    """5.4 and 5.5: the faults of MCA Content and MCA Use Class of a label (mxf_mca._Items), [text]."""
    content, use_class = _utf16(view.get(UL_CONTENT) or b""), _utf16(view.get(UL_USE_CLASS) or b"")
    faults = []
    if content and content not in USE_CLASSES and not CUSTOM_CONTENT.fullmatch(content):
        faults.append("MCA Content %r is not a value of ST 377-41 Table 2" % content)
    if use_class and use_class not in (FCMP, ICMP, SMPL, SING):
        faults.append("MCA Use Class %r is not a value of ST 377-41 Table 3" % use_class)
    elif content and use_class and use_class not in USE_CLASSES.get(content, {use_class}):
        faults.append("MCA Use Class %s does not go with MCA Content %s (ST 377-41 Table 4)" % (use_class, content))
    return faults


def vocabulary_faults(view):
    """5.2 to 5.8: the faults of all the Items of the vocabulary."""
    faults = content_faults(view)
    kind, number = view.get(UL_PARTITION_KIND), view.get(UL_PARTITION_NUMBER)
    if kind is not None and _utf16(kind) not in PARTITION_KINDS:
        faults.append("MCA Partition Kind %r is not a value of ST 377-41 Table 1" % _utf16(kind))
    if kind is not None and _utf16(kind) == "FL" and number is not None and _utf16(number) != "1":
        faults.append("MCA Partition Number %r of a full length programme is not 1 (ST 377-41 5.3)" % _utf16(number))
    subtype = view.get(UL_CONTENT_SUBTYPE)
    if subtype is not None and _utf16(subtype) not in CONTENT_SUBTYPES:
        faults.append("MCA Content Subtype %r is not a value of ST 377-41 Table 6" % _utf16(subtype))
    attribute = view.get(UL_SPOKEN_LANGUAGE_ATTRIBUTE)
    if attribute is not None and _iso7(attribute) not in LANGUAGE_ATTRIBUTES:
        faults.append("MCA Spoken Language Attribute %r is not a value of ST 377-41 Table 7" % _iso7(attribute))
    others = _iso7(view.get(UL_ADDITIONAL_ATTRIBUTES) or b"").split()
    if set(others) - LANGUAGE_ATTRIBUTES:
        faults.append("MCA Additional Language Attributes %r are not values of ST 377-41 Table 7" % " ".join(others))
    return faults
