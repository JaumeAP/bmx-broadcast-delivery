# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The closing lines of the report: one for each document that applies to the file.

A document whose rules are all checked, as far as a file can show them, is "verified against"; for any other the line
says what the checker leaves out. The two tables follow the status column of the README (test/cli/smpte_verdict_unit.py
compares them)."""

from mxf_klv import standard_of

VERIFIED = ("ST 377-4", "ST 378", "ST 381-1", "ST 390", "ST 2019-4", "RDD 9", "RDD 60")

# document -> what is not checked
PARTIAL = {
    "ST 377-1": "KAG alignment, some references",
    "ST 379-1": "System Item contents",
    "ST 379-2": "wrapping types, index semantics",
    "ST 381-3": "NAL unit contents, writing field wrapping",
    "ST 382": "bext, peak and quality chunks, ST 339 time stamps",
    "ST 429-3": "rules outside the Track File structure",
    "ST 429-6": "decryption, MIC",
    "ST 429-18": "some descriptor items",
    "ST 2067-5": "everything but the complete index table of IAB files",
    "ST 2067-201": "some label values, the CPL",
    "ST 2067-204": "the ADM model against the audio, the CPL",
    "ST 2098-2": "audio samples, positions, gains, zones",
    "ST 2131": "XML validity, recommended vocabularies",
    "RDD 32": "the CBG size for each frame rate",
    "EBU R 128": "the sound channels that --loudness does not name, loudness metadata",
}

IAB_MAPPINGS = {"RDD 60", "ST 2067-201", "ST 429-18"}
READS_ESSENCE = {"RDD 9", "RDD 60", "ST 381-1", "ST 2019-4"}


def verdicts(items, op, essence_labels, unread=None):
    """items: Report.items. unread: Report.unread. op: Operational Pattern label. essence_labels: the Essence Container labels of the file.
    Returns [(document, text)], ST 377-1 first."""
    findings = [(level, standard_of(clause)) for level, clause, _ in items]
    applies = {name for _, name in findings if name in VERIFIED or name in PARTIAL} | {"ST 377-1"}
    if op[12:14] == b"\x01\x01":
        applies.add("ST 378")
    elif op[12] == 0x10:
        applies.add("ST 390")
    if essence_labels:
        applies.add("ST 379-1")
    if any(ec[8:12] == b"\x0d\x01\x03\x01" and ec[12:14] == b"\x02\x06" for ec in essence_labels):
        applies.add("ST 382")
    if applies & IAB_MAPPINGS:
        applies.add("ST 2098-2")
    errors = {name: sum(1 for level, n in findings if level == "ERROR" and n == name) for name in applies}

    lines = []
    for name in sorted(applies, key=lambda n: (n != "ST 377-1", n.split()[0] != "ST", n)):
        if errors[name]:
            text = "%d mismatches" % errors[name]
        elif name in PARTIAL:
            text = "no mismatch found, checked in part; not checked: %s" % PARTIAL[name]
        elif unread and name in unread:
            text = "no mismatch found; not read: %s" % unread[name]
        elif errors["ST 377-1"]:
            text = "no mismatch found, but the file does not follow ST 377-1"
        elif "ST 429-6" in applies and name in READS_ESSENCE:
            text = "no mismatch found; the essence is encrypted and was not read"
        else:
            text = "verified against SMPTE %s" % name
        lines.append((name, text))
    return lines
