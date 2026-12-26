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

VERIFIED = ("ST 12-1", "ST 12-2", "ST 337", "ST 338", "ST 377-1", "ST 377-4", "ST 378", "ST 379-1", "ST 379-2", "ST 381-1", "ST 381-3", "ST 382", "ST 390", "ST 429-3", "ST 429-6",
            "ST 429-18", "ST 429-20", "ST 410", "ST 2019-4", "ST 2067-2", "ST 2067-5", "ST 2067-201", "ST 2067-204", "ST 2098-2", "ST 2131", "RDD 9", "RDD 19", "RDD 32", "RDD 33", "RDD 60", "EBU Tech 3250")

# document -> what is not checked
PARTIAL = {
    "EBU R 128": "bmxloudness with the four EBU recordings of Tech 3341 and Tech 3342",
    "ST 429-19": "the package rules of ST 429-2",
    "RDD 57": "the package rules of ST 429-2 and RDD 52",
}

IAB_MAPPINGS = {"RDD 60", "ST 2067-201", "ST 429-18"}
READS_ESSENCE = {"ST 12-2", "ST 337", "ST 338", "ST 379-1", "ST 379-2", "RDD 9", "RDD 19", "RDD 32", "RDD 33", "RDD 60", "ST 381-1", "ST 381-3", "ST 382", "ST 429-18", "ST 2019-4", "ST 2098-2"}


def verdicts(items, op, essence_labels, unread=None, departures=None):
    """items: Report.items. unread, departures: of the Report. op: Operational Pattern label. essence_labels: the Essence Container labels of the file.
    Returns [(document, text)], ST 377-1 first."""
    unread = unread or {}
    findings = [(level, standard_of(clause)) for level, clause, _ in items]
    applies = {name for _, name in findings if name in VERIFIED or name in PARTIAL} | {"ST 377-1"}
    if op[12:14] == b"\x01\x01":
        applies.add("ST 378")
    elif op[12] == 0x10:
        applies.add("ST 390")
    if any(ec[8:12] == b"\x0d\x01\x03\x01" for ec in essence_labels):
        applies.add("ST 379-1")
    if any(ec[8:12] == b"\x0d\x01\x03\x01" and ec[12:14] == b"\x02\x06" for ec in essence_labels):
        applies.add("ST 382")
    if "ST 429-3" in applies:
        applies.add("ST 429-20")
    if applies & IAB_MAPPINGS:
        applies.add("ST 2098-2")
    errors = {name: sum(1 for level, n in findings if level == "ERROR" and n == name) for name in applies}

    lines = []
    for name in sorted(applies, key=lambda n: (n != "ST 377-1", n.split()[0] != "ST", n)):
        if errors[name]:
            text = "%d mismatches" % errors[name]
        elif name in (departures or {}):
            text = "not followed in one point: %s" % departures[name]
        elif name in PARTIAL:
            text = "no mismatch found, checked in part; not checked: %s" % "; ".join(filter(None, (PARTIAL[name], unread.get(name))))
        elif name in unread:
            text = "no mismatch found; not read: %s" % unread[name]
        elif "ST 429-6" in applies and name in READS_ESSENCE:
            text = "no mismatch found; the essence is encrypted and was not read"
        elif errors["ST 377-1"]:
            text = "no mismatch found, but the file does not follow ST 377-1"
        else:
            text = "verified against %s%s" % ("" if name.startswith("EBU") else "SMPTE ", name)
        lines.append((name, text))
    return lines
