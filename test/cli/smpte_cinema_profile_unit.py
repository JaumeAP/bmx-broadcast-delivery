#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Negative unit test of tools/smpte_check/mxf_cinema_profile.py (--cinema-profile).

The table is read from a test file and from files with broken rows; the facts of an ST 429-18 file (frames and
SubDescriptor items) are built by hand and compared with each row, then broken one rule at a time. The valid variant of each
case must not raise the finding. Usage: smpte_cinema_profile_unit.py CHECKER_DIR TABLE
"""

import copy
import os
import struct
import sys
import tempfile

checker_dir, table = sys.argv[1:3]
sys.path.insert(0, checker_dir)
import mxf_cinema_profile as p  # noqa: E402
import mxf_iab as iab  # noqa: E402
import mxf_klv as k  # noqa: E402

failures = []
count = 0


def expect(rep, name, text, present):
    global count
    count += 1
    hit = any(i[0] == "ERROR" and text in i[2] and i[1].startswith("profile:") for i in rep.items)
    if hit != present:
        failures.append("%s: %r %s\n    got: %s" % (name, text, "not raised" if present else "raised on valid input", [i[1:] for i in rep.items][:6]))


class Sub:
    def __init__(self, values):
        self.values = values

    def get(self, ul):
        return self.values.get(bytes(ul))


def bed(channels):
    return {"id": iab.ID_BED, "channels": channels, "children": []}


def frame(frame_rate=0, sample_rate=0, bit_depth=1, beds=(10,), nested=()):
    elements = [dict(bed(c), children=[bed(n) for n in nested]) if i == 0 else bed(c) for i, c in enumerate(beds)]
    return {"frame_rate": frame_rate, "sample_rate": sample_rate, "bit_depth": bit_depth, "version": 1, "elements": elements}


def facts(frames=None, version=1, max_channels=128, dci=True, sub=True):
    values = {bytes(iab.UL_IA_VERSION): bytes([version]), bytes(iab.UL_MAX_CHANNEL_COUNT): struct.pack(">H", max_channels)}
    return {"dci": dci, "imf": False, "frames": [frame()] if frames is None else frames, "sub": Sub(values) if sub else None}


def run(name, f, kags=(1,)):
    rep = k.Report()
    p.check_cinema_profile(rep, p.load_cinema_profile(name, table), f, list(kags))
    return rep


def case(label, profile, bad, text, kags=(1,)):
    expect(run(profile, facts(), ), label + " (valid)", text, False)
    expect(run(profile, bad, kags), label, text, True)


for name in ("iab-cinema", "dolby-cinema"):
    n = name + ": "
    case(n + "not an ST 429-18 file", name, facts(dci=False), "not an ST 429-18 Immersive Audio Track File")
    case(n + "KAG", name, facts(), "KAG size 512, the profile states 1", kags=(512,))
    case(n + "two KAGs", name, facts(), "KAG size 1,512", kags=(1, 512))
    case(n + "MaxChannelCount", name, facts(max_channels=10), "MaxChannelCount 10, the profile states 128")
    case(n + "no MaxChannelCount", name, facts(sub=False), "no MaxChannelCount")
    case(n + "version", name, facts(version=0), "Immersive Audio Version 0, the profile states 1")
    case(n + "frame rate", name, facts([frame(frame_rate=6)]), "frame rate 96/1, the profile takes")
    case(n + "reserved frame rate", name, facts([frame(frame_rate=12)]), "frame rate code 12")
    case(n + "23.976", name, facts([frame(frame_rate=9)]), "frame rate 24000/1001")
    case(n + "sample rate", name, facts([frame(sample_rate=1)]), "sample rate 96000, the profile states 48000")
    case(n + "reserved sample rate", name, facts([frame(sample_rate=2)]), "sample rate code 2")
    case(n + "bit depth", name, facts([frame(bit_depth=0)]), "bit depth code 0, the profile states 24 bits")
    case(n + "bed channels", name, facts([frame(beds=(11,))]), "a Bed with 11 channels, the profile takes 10")
    case(n + "nested bed channels", name, facts([frame(nested=(12,))]), "a Bed with 12 channels")
# One Bed (IAB Cinema) against several (Dolby Cinema)
two = facts([frame(beds=(10, 2))])
expect(run("iab-cinema", two), "iab-cinema two beds", "2 BedDefinition elements in one frame, the profile takes 1", True)
expect(run("iab-cinema", facts()), "iab-cinema one bed", "BedDefinition elements", False)
expect(run("dolby-cinema", two), "dolby-cinema two beds", "BedDefinition elements", False)
# No frames (encrypted file): header rules only, an info says so
rep = run("iab-cinema", facts(frames=[]))
expect(rep, "no frames", "frame rate", False)
if not any(i[0] == "INFO" and "no IAB frame was read" in i[2] for i in rep.items):
    failures.append("no frames: no INFO")
count += 1
# A profile without constraints accepts anything
expect(run("open", facts([frame(frame_rate=6, sample_rate=1, bit_depth=0, beds=(40, 3))], version=7, max_channels=1), (512,)), "open profile", "profile", False)

# Table reading
os.environ.pop("CINEMA_MXF_PROFILES", None)


def load_error(text, rows=None, name="x", path=None):
    global count
    count += 1
    with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False) as f:
        f.write(rows if rows is not None else "")
        tmp = f.name
    try:
        p.load_cinema_profile(name, path if path is not None else tmp)
        failures.append("table %r: no error" % text)
    except ValueError as e:
        if text not in str(e):
            failures.append("table %r: wrong error %s" % (text, e))
    finally:
        os.unlink(tmp)


GOOD = "x\t24/1\t48000\t24\t1\t1\t10\t128\t1\n"
count += 1
try:
    row = p.load_cinema_profile("iab-cinema", table)
    assert row["rates"] == ["24/1", "25/1", "30/1", "48/1", "50/1", "60/1"] and row["max_beds"] == 1 and row["kag"] == 1, row
    assert p.load_cinema_profile("dolby-cinema", table)["max_beds"] is None
    assert p.load_cinema_profile("open", table)["rates"] is None
except AssertionError as e:
    failures.append("table row: %s" % e)
load_error("no cinema profile table", name="iab-cinema", path="")
load_error("unknown cinema profile", GOOD, name="no-such")
load_error("row with 3 columns", "x\t1\t2\n")
load_error("profile x twice", GOOD + GOOD)
load_error("sample_rate column of x is 'fast'", GOOD.replace("48000", "fast"))
load_error("rates of x are '7/1'", GOOD.replace("24/1", "7/1"))
count += 1
os.environ["CINEMA_MXF_PROFILES"] = table
try:
    p.load_cinema_profile("iab-cinema")
except ValueError as e:
    failures.append("table from the environment: %s" % e)
del os.environ["CINEMA_MXF_PROFILES"]
count += 1
try:
    p.load_cinema_profile("x", "/no/such/dir/table.tsv")
    failures.append("missing file: no error")
except OSError:
    pass

if failures:
    print("\n".join(failures))
    print("%d of %d cinema profile cases failed" % (len(failures), count))
    sys.exit(1)
print("%d cinema profile cases passed" % count)
