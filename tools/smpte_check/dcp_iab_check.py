#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Checks a D-Cinema composition with Immersive Audio against SMPTE ST 429-19:2023, and with --rdd57 against SMPTE RDD 57:2021.

Usage: dcp_iab_check.py [--rdd57] CPL.xml [FOLDER]

The Track Files of the Composition Playlist are looked for in FOLDER (that of the CPL unless one is given) by the UUID of their
File Package. The Immersive Audio Track Files get the checks of mxf_smpte_check.py; the Sound Track Files those of ST 429-19
clause 7.1, with the synchronization signal of ST 430-12 in channel 14. The rules of ST 429-2 (the package) and RDD 52 are not
checked. Exit status 0: no error, 1: errors, 2: the CPL cannot be read."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dcp_iab import FSK_CHANNEL, Asset, NotCpl, asset_ids, check_composition, check_identification, read_cpl  # noqa: E402
from mxf_klv import KIND_SOURCE_PACKAGE, Report, standard_of  # noqa: E402
from mxf_bursts import sound_channel  # noqa: E402
from mxf_container import essence_containers  # noqa: E402
from mxf_iab import UL_TAG_NAME  # noqa: E402
from mxf_mca import KIND_AUDIO_CHANNEL, UL_CHANNEL_ID, UL_DICTIONARY_ID, UL_TAG_SYMBOL, _Items, _iso7, _utf16  # noqa: E402
from mxf_essence import track_descriptors  # noqa: E402
from mxf_rdd57 import check_rdd57  # noqa: E402
from mxf_smpte_check import NotMXF, check  # noqa: E402
from mxf_st430_12 import check_fsk  # noqa: E402
from mxf_verdict import PARTIAL  # noqa: E402
from mxf_wave import audio_rate, has_samples, sample_bytes, sound_elements  # noqa: E402

HEADER_SIZE = 1 << 20  # the Package UIDs are looked for here
IAB_DOCUMENTS = ("ST 429-18", "ST 2098-2")


def _labels(sets, ul_tags):
    """[(MCA Channel ID or None, dictionary UL, tag symbol, tag name)] of the Audio Channel labels."""
    out = []
    for kind, raw in sets:
        if kind == KIND_AUDIO_CHANNEL:
            items = _Items(raw, ul_tags)
            channel, symbol, name = items.get(UL_CHANNEL_ID), items.get(UL_TAG_SYMBOL), items.get(UL_TAG_NAME)
            out.append((int.from_bytes(channel, "big") if channel is not None else None, bytes(items.get(UL_DICTIONARY_ID) or b""),
                        _utf16(symbol) if symbol is not None else None, _utf16(name) if name is not None else None))
    return out


def _fsk(sound, uuid, edit_rate, data):
    """Asset.fsk of a Sound Element."""
    channel = sound_channel(sound, FSK_CHANNEL - 1, data)
    rep = Report()
    found = check_fsk(rep, "channel %d" % FSK_CHANNEL, channel.parts(), channel.width, audio_rate(sound.items), edit_rate, uuid)
    return found, rep.items


def read_asset(path, uuid, rep=None):
    """The Asset of a Track File. rep: with --rdd57, gets the findings on the bitstream."""
    facts = {"kind": "other", "channels": None, "assignment": None, "labels": [], "fsk": None}

    def inspect(sets, ul_tags, containers, headers, iab, encrypted, data):
        header = next(iter(essence_containers(sets, ul_tags).values()), None)
        track = header.tracks[0] if header is not None and header.tracks else None
        facts["edit_rate"], facts["duration"] = (track.rate, track.duration) if track is not None else (None, None)
        if iab["dci"]:
            facts["kind"] = "iab"
            if rep is not None:
                check_rdd57(rep, iab["frames"])
            return
        items = next((items for kind, items in sets if kind in (0x47, 0x48)), None)
        if items is None:
            return
        facts.update(kind="sound", channels=int.from_bytes(items.get(0x3D07, b""), "big"), assignment=items.get(0x3D32), labels=_labels(sets, ul_tags))
        sound = next(iter(sound_elements(containers, headers, track_descriptors(sets))), None)
        if not encrypted and sound is not None and facts["channels"] >= FSK_CHANNEL and has_samples(sound.items) and sample_bytes(sound.items) in (2, 3):
            facts["fsk"] = _fsk(sound, uuid, facts["edit_rate"], data)

    try:
        findings, _ = check(path, inspect=inspect)
    except NotMXF as e:
        return Asset(path, "other", None, None, [], None, None, [str(e)], None)
    errors = ["%s: %s" % (clause, text) for level, clause, text in findings.items if level == "ERROR" and standard_of(clause) in IAB_DOCUMENTS]
    return Asset(path=os.path.basename(path), errors=errors, **facts)


def find_assets(folder, wanted, rep=None):
    """{Id: Asset} of the MXF files in the folder. wanted: Ids as urn:uuid."""
    ids = {}
    for identity in wanted:
        try:
            ids[bytes.fromhex(identity.rpartition(":")[2].replace("-", ""))] = identity
        except ValueError:
            continue
    out = {}
    for parent, _, names in sorted(os.walk(folder)):
        for name in sorted(names):
            if not name.lower().endswith(".mxf"):
                continue
            path = os.path.join(parent, name)
            with open(path, "rb") as f:
                head = f.read(HEADER_SIZE)
            for uuid, identity in ids.items():
                if identity not in out and uuid in head and _is_file_package(path, uuid):
                    out[identity] = read_asset(path, uuid, rep)
    return out


def _is_file_package(path, uuid):
    """ST 429-3: the Track File Id is the material number of the Package UID of its File Package."""
    found = []

    def inspect(sets, **_):
        found.extend(bytes(items.get(0x4401, b""))[16:32] for kind, items in sets if kind == KIND_SOURCE_PACKAGE and 0x4701 in items)

    try:
        check(path, inspect=inspect)
    except NotMXF:
        return False
    return uuid in found


def main(argv):
    args = [a for a in argv[1:] if a != "--rdd57"]
    rdd57 = "--rdd57" in argv[1:]
    if not 1 <= len(args) <= 2 or args[0].startswith("-"):
        print("usage: dcp_iab_check.py [--rdd57] CPL.xml [FOLDER]", file=sys.stderr)
        return 2
    try:
        with open(args[0], "rb") as f:
            root = read_cpl(f.read())
        folder = args[1] if len(args) == 2 else os.path.dirname(os.path.abspath(args[0]))
        rep = Report()
        assets = find_assets(folder, asset_ids(root), rep if rdd57 else None)
    except (OSError, NotCpl) as e:
        print("%s: %s" % (args[0], e))
        return 2
    check_composition(rep, root, assets)
    documents = ["ST 429-19"]
    if rdd57:
        check_identification(rep, root)
        documents.append("RDD 57")
    print("== %s" % args[0])
    for level, clause, text in rep.items:
        print("   %-5s %s %s: %s" % (level, standard_of(clause), clause, text))
    for document in documents:
        own = {"ST 429-19", "ST 429-18", "ST 430-12", document}  # RDD 57 6.1: with the constraints of ST 429-19
        errors = sum(1 for level, clause, _ in rep.items if level == "ERROR" and standard_of(clause) in own)
        missing = dict.fromkeys(filter(None, (PARTIAL[document], rep.unread.get("ST 429-19"), rep.unread.get(document))))
        print("   %s: %s" % (document, "%d mismatches" % errors if errors else "no mismatch found, checked in part; not checked: %s" % "; ".join(missing)))
    print("   result: %s" % ("FAIL (%d errors)" % rep.errors() if rep.errors() else "PASS"))
    return 1 if rep.errors() else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
