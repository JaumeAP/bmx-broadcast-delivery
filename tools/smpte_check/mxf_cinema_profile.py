#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Cinema profile check: --cinema-profile NAME --cinema-table FILE.

The table of cinema profiles lives with the files it describes, in the Cinema-MXF repository
(mxf/profiles/cinema_profiles.tsv). It states what an ST 429-18 Immersive Audio Track File of that profile holds: frame
rates, sample rate, bit depth, KAG, number of Beds, Bed channels, MaxChannelCount and the Immersive Audio Version. The
checker reads these from the IAB frames and the SubDescriptor. A result means "consistent with the profile as the
checker reads it", never a certificate. Encrypted files are checked on the header only: their frames are not read.
"""

import os

from mxf_iab import FRAME_RATES, SAMPLE_RATES, UL_IA_VERSION, UL_MAX_CHANNEL_COUNT, walk, ID_BED

COLUMNS = ("profile", "rates", "sample_rate", "bit_depth", "kag", "max_beds", "bed_channels", "max_channel_count", "version")
NUMBERS = ("sample_rate", "bit_depth", "kag", "max_beds", "bed_channels", "max_channel_count", "version")


def load_cinema_profile(name, path=None):
    """The row of NAME as a dict ("*" becomes None). Raises ValueError for an unknown profile or a malformed table."""
    path = path or os.environ.get("CINEMA_MXF_PROFILES")
    if not path:
        raise ValueError("no cinema profile table: give --cinema-table FILE or set CINEMA_MXF_PROFILES")
    rows = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if line.startswith("#") or not line.strip():
                continue
            fields = line.split("\t")
            if len(fields) != len(COLUMNS):
                raise ValueError("%s: row with %d columns, expected %d: %r" % (path, len(fields), len(COLUMNS), line))
            if fields[0] in rows:
                raise ValueError("%s: profile %s twice" % (path, fields[0]))
            row = dict(zip(COLUMNS, fields))
            for key in NUMBERS:
                if row[key] != "*" and not row[key].isdigit():
                    raise ValueError("%s: %s column of %s is %r, expected a number or *" % (path, key, fields[0], row[key]))
            rates = row["rates"].split(",")
            known = {"%d/%d" % r for r in FRAME_RATES.values()}
            if row["rates"] != "*" and any(r not in known for r in rates):
                raise ValueError("%s: rates of %s are %r, expected * or a list of %s" % (path, fields[0], row["rates"], ", ".join(sorted(known))))
            rows[fields[0]] = row
    if name not in rows:
        raise ValueError("unknown cinema profile %r; the table has %s" % (name, ", ".join(rows)))
    row = rows[name]
    out = {"profile": name, "rates": None if row["rates"] == "*" else row["rates"].split(",")}
    for key in NUMBERS:
        out[key] = None if row[key] == "*" else int(row[key])
    return out


def check_cinema_profile(rep, profile, facts, kags):
    """Compare an ST 429-18 file with one row. Every finding has the clause 'profile:NAME'."""
    clause = "profile:%s" % profile["profile"]
    if not facts["dci"]:
        rep.error(clause, "not an ST 429-18 Immersive Audio Track File: no Immersive Audio Data Essence Descriptor")
        return
    if profile["kag"] is not None and sorted(kags) != [profile["kag"]]:
        rep.error(clause, "KAG size %s, the profile states %d" % (",".join(str(k) for k in sorted(kags)), profile["kag"]))
    sub = facts["sub"]
    for key, ul, size, text in (("max_channel_count", UL_MAX_CHANNEL_COUNT, 2, "MaxChannelCount"), ("version", UL_IA_VERSION, 1, "Immersive Audio Version")):
        if profile[key] is None:
            continue
        raw = sub.get(ul) if sub is not None else None
        if raw is None or len(raw) != size:
            rep.error(clause, "the SubDescriptor has no %s: the profile states %d" % (text, profile[key]))
        elif int.from_bytes(raw, "big") != profile[key]:
            rep.error(clause, "%s %d, the profile states %d" % (text, int.from_bytes(raw, "big"), profile[key]))
    frames = facts["frames"]
    if not frames:
        rep.info(clause, "no IAB frame was read (encrypted or malformed): frame rate, sample rate, bit depth and Beds not compared")
        return
    first = frames[0]
    if profile["rates"] is not None:
        rate = FRAME_RATES.get(first["frame_rate"])
        if rate is None or "%d/%d" % rate not in profile["rates"]:
            rep.error(clause, "frame rate %s, the profile takes %s" % ("%d/%d" % rate if rate else "code %d" % first["frame_rate"], " or ".join(profile["rates"])))
    if profile["sample_rate"] is not None and SAMPLE_RATES.get(first["sample_rate"]) != profile["sample_rate"]:
        rep.error(clause, "sample rate %s, the profile states %d" % (SAMPLE_RATES.get(first["sample_rate"], "code %d" % first["sample_rate"]), profile["sample_rate"]))
    if profile["bit_depth"] is not None and {0: 16, 1: 24}.get(first["bit_depth"]) != profile["bit_depth"]:
        rep.error(clause, "bit depth code %d, the profile states %d bits" % (first["bit_depth"], profile["bit_depth"]))
    beds = [[e for e in walk(f["elements"]) if e["id"] == ID_BED] for f in frames]
    if profile["max_beds"] is not None and max(len(b) for b in beds) > profile["max_beds"]:
        rep.error(clause, "%d BedDefinition elements in one frame, the profile takes %d" % (max(len(b) for b in beds), profile["max_beds"]))
    if profile["bed_channels"] is not None:
        widest = max((e["channels"] for b in beds for e in b), default=0)
        if widest > profile["bed_channels"]:
            rep.error(clause, "a Bed with %d channels, the profile takes %d" % (widest, profile["bed_channels"]))
