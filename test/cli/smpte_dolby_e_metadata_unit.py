#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.

"""Unit test of tools/smpte_check/mxf_dolby_e_metadata.py with a stand-in for the external Dolby E reader.
The stand-in (this file, run with --reader) writes the report it is given and the samples it received.
Usage: smpte_dolby_e_metadata_unit.py CHECKER_DIR
"""

import copy
import json
import os
import sys
import tempfile

if sys.argv[1] == "--reader":
    received = sys.stdin.buffer.read() if sys.argv[3] != "deaf" else b""
    with open(sys.argv[2] + ".in", "wb") as f:
        f.write(received)
    with open(sys.argv[2], encoding="utf-8") as f:
        sys.stdout.write(f.read())
    sys.exit(int(sys.argv[4]))

sys.path.insert(0, sys.argv[1])
import mxf_dolby_e_metadata as d  # noqa: E402
import mxf_smpte_check as c  # noqa: E402

failures = []
count = 0
CLAUSE = "profile:t"
ELEMENTS = [(b"\1\2\3\4\5\6", b"\x11\x12\x13\x14\x15\x16"), (b"\7\7\7", b"\x17\x17\x17")]

MAIN = {"bsmod": 0, "acmod": 7, "lfeon": True, "xbsi1e": True, "dmixmod": 2, "sur90on": False, "compre": False, "compr1": 1, "dialnorm": 23}
STEREO = {**MAIN, "acmod": 2, "lfeon": False, "xbsi1e": False, "dmixmod": 0, "compr1": 5}


def report(config="5.1+2", programmes=(MAIN, STEREO), descriptions=None, **extra):
    run = {"firstFrame": 0, "frames": 10, "programConfigName": config, "frameRate": "25", "programmes": list(programmes)}
    return copy.deepcopy({"version": 1, "frames": 10, "damaged": {"frames": 0}, "descriptions": descriptions or [[] for _ in programmes],
                          "timecode": {"first": "00:00:00:00", "missing": 0, "breaks": 0}, "runCount": 1, "runs": [run], **extra})


def check(text, wanted=None, status=0, mode="read", rate=25):
    """Runs the check on one pair; text is what the reader writes. Returns the report and the samples the reader received."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "report.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text if isinstance(text, str) else json.dumps(text))
        saved, d.reader_command = d.reader_command, lambda: [sys.executable, os.path.abspath(__file__), "--reader", path, mode, str(status)]
        rules = d.parse_requirements("5-6=" + wanted)[4] if wanted else None
        try:
            rep = c.Report()
            d.check_dolby_e_metadata(rep, rate, CLAUSE, [("tracks 5-6", rules, lambda: iter(ELEMENTS if mode == "read" else ELEMENTS * 100000))])
        finally:
            d.reader_command = saved
        with open(path + ".in", "rb") as f:
            return rep, f.read()


def expect(name, rep, *wanted):
    """The findings other than INFO are exactly these (level, clause, start of the text)."""
    global count
    count += 1
    got = [i for i in rep.items if i[0] != "INFO"]
    if len(got) != len(wanted) or any(tuple(g[:2]) != w[:2] or not g[2].startswith("tracks 5-6: " + w[2]) for g, w in zip(got, wanted)):
        failures.append("%s: got %s, expected %s" % (name, got, list(wanted)))


def equal(name, got, wanted):
    global count
    count += 1
    if got != wanted:
        failures.append("%s: got %r, expected %r" % (name, got, wanted))


def with_main(needs, **changes):
    return check(report(programmes=({**MAIN, **changes}, STEREO)), "5.1+2" + needs)[0]


def mismatch(text):
    return ("ERROR", CLAUSE, text)


ALL = ":downmix-loro:phase-shift-off:lfe:rf-profile:timecode"
rep, samples = check(report(), "5.1+2" + ALL)
expect("everything asked for (valid)", rep)
equal("samples interleaved", samples, bytes.fromhex("010203111213040506141516070707171717"))
equal("summary", [i[2] for i in rep.items], [
    "tracks 5-6: 10 Dolby E frames; timecode from 00:00:00:00; 5.1+2; programme 1 complete main, RF profile Film Standard; "
    "programme 2 complete main, RF profile Speech"])

for changes, needs, text in (
        ({"dmixmod": 1}, ":downmix-loro", "programme 1: preferred downmix Lt/Rt, the profile takes Lo/Ro (10 Dolby E frames, the first is 0)"),
        ({"dmixmod": 0}, ":downmix-loro", "programme 1: preferred downmix not indicated"),
        ({"dmixmod": 3}, ":downmix-loro", "programme 1: preferred downmix reserved"),
        ({"xbsi1e": False}, ":downmix-loro", "programme 1: preferred downmix not indicated"),
        ({}, ":downmix-ltrt", "programme 1: preferred downmix Lo/Ro, the profile takes Lt/Rt"),
        ({"sur90on": True}, ":phase-shift-off", "programme 1: Surround Phase Shift enabled"),
        ({"lfeon": False}, ":lfe", "programme 1: the LFE channel is not indicated"),
        ({"compr1": 6}, ":rf-profile", "programme 1: no dynamic range profile for RF"),
        ({"compre": True}, ":rf-profile", "programme 1: no dynamic range profile for RF")):
    expect("%s %s" % (needs, changes), with_main(needs, **changes), mismatch(text))
    if changes:
        expect("%s not asked for" % changes, with_main("", **changes))
expect("Lt/Rt (valid)", with_main(":downmix-ltrt", dmixmod=1))
expect("RF profile none (valid)", with_main(":rf-profile", compr1=0))
expect("RF profile of programme 2", check(report(programmes=(MAIN, {**STEREO, "compr1": 9})), "5.1+2:rf-profile")[0],
       mismatch("programme 2: no dynamic range"))

for dialnorm, wanted in ((22, ()), (24, ()), (21, (mismatch("programme 2: dialnorm -21, the profile takes -23"),)),
                         (25, (mismatch("programme 2: dialnorm -25, the profile takes -23"),))):
    programmes = report(programmes=(MAIN, {**STEREO, "dialnorm": dialnorm}))
    expect("dialnorm %d" % dialnorm, check(programmes, "5.1+2:dialnorm-23")[0], *wanted)
    expect("dialnorm %d not asked for" % dialnorm, check(programmes, "5.1+2:lfe")[0])

FOUR = report("2+2+2+2", [STEREO] * 4, [["Catala"], ["Galego"], ["Euskara"], ["Valencia"]])
expect("2+2+2+2 (valid)", check(FOUR, "2+2+2+2:text")[0])
unnamed = {**FOUR, "descriptions": [["Catala"], [], ["  "], ["Valencia"]]}
expect("programmes without text", check(unnamed, "2+2+2+2:text")[0], mismatch("no description text in programmes 2,3"))
expect("text not asked for", check(unnamed, "2+2+2+2")[0])
expect("another configuration", check(FOUR, "5.1+2" + ALL)[0], mismatch("programme configuration 2+2+2+2, the profile takes 5.1+2"))
expect("any configuration without a profile", check(FOUR)[0])

untimed = report(timecode={"first": None, "missing": 10, "breaks": 0})
expect("no timecode", check(untimed, "5.1+2:timecode")[0], mismatch("10 Dolby E frames have no timecode"))
expect("timecode not asked for", check(untimed)[0])

changing = report()
first = changing["runs"][0]
later = {**copy.deepcopy(first), "firstFrame": 10, "frames": 5}
later["programmes"][0]["sur90on"] = True
changing.update(runs=[first, later, {**copy.deepcopy(later), "firstFrame": 40, "frames": 2}], runCount=3)
expect("a fault in two runs is one finding", check(changing, "5.1+2:phase-shift-off")[0],
       mismatch("programme 1: Surround Phase Shift enabled, the profile takes disabled (7 Dolby E frames, the first is 10)"))

RDD6 = d.CLAUSE
expect("more runs than listed", check(report(runCount=300))[0], ("WARN", RDD6, "the metadata changes 299 times, only the first 0 are checked"))
expect("damaged frames", check(report(damaged={"frames": 3, "first": 7}))[0], ("ERROR", RDD6, "3 damaged Dolby E frames, the first is 7"))
expect("timecode break", check(report(timecode={"first": "00:00:00:00", "missing": 0, "breaks": 2, "firstBreak": 4}))[0],
       ("WARN", RDD6, "the Dolby E timecode is not continuous: 2 breaks, the first at Dolby E frame 4"))
expect("another frame rate", check(report(), rate=24)[0], ("ERROR", RDD6, "the Dolby E metadata states 25 frames per second, the pictures ask for 24.000"))
expect("no picture rate", check(report(), rate=None)[0])
fractional = report()
fractional["runs"][0]["frameRate"] = "30000/1001"
expect("29.97 frames per second (valid)", check(fractional, rate=60000 / 1001 / 2)[0])
expect("29.97 is not 30", check(fractional, rate=30)[0], ("ERROR", RDD6, "the Dolby E metadata states 30000/1001 frames per second"))

NOT_CHECKED = "the Dolby E metadata is not checked, the reader failed: "
expect("no valid Dolby E", check("", status=1)[0], ("ERROR", RDD6, "the reader finds no valid Dolby E frame"))
for name, text, error, options in (
        ("reader error", "", "ValueError: exit status 2", {"status": 2}),
        ("reader that stops reading", "", "ValueError: exit status 2", {"status": 2, "mode": "deaf"}),
        ("not JSON", "hello", "JSONDecodeError", {}), ("not a report", "[]", "TypeError", {}),
        ("a field is missing", {"version": 1}, "KeyError", {}), ("no run", report(runs=[]), "IndexError", {}),
        ("another version", report(version=2), "ValueError: report version 2, expected 1", {})):
    expect(name, check(text, **options)[0], ("WARN", RDD6, NOT_CHECKED + error))

PAIR = [("tracks 5-6", None, lambda: iter(ELEMENTS))]
saved = os.environ.pop(d.READER_VARIABLE, None)
rep = c.Report()
d.check_dolby_e_metadata(rep, 25, None, PAIR)
equal("no reader", [(i[0], i[2]) for i in rep.items], [("INFO", "the Dolby E metadata is not checked: DOLBY_E_READER names no reader program")])
rep = c.Report()
d.check_dolby_e_metadata(rep, 25, None, [])
equal("no Dolby E pair", rep.items, [])
os.environ[d.READER_VARIABLE] = os.path.join(tempfile.gettempdir(), "no-such-reader")
rep = c.Report()
d.check_dolby_e_metadata(rep, 25, None, PAIR)
expect("reader not found", rep, ("WARN", RDD6, NOT_CHECKED + "FileNotFoundError"))
del os.environ[d.READER_VARIABLE]
if saved is not None:
    os.environ[d.READER_VARIABLE] = saved

if failures:
    print("\n".join(failures))
    print("%d of %d Dolby E metadata cases failed" % (len(failures), count))
    sys.exit(1)
print("%d Dolby E metadata cases passed" % count)
