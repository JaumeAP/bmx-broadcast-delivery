#!/usr/bin/env python3
# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""bmxloudness on the official test files, which are not in this repository. It is run by hand:

* Report ITU-R BS.2217-2, the compliance material of ITU-R BS.1770: https://www.itu.int/oth/R1102000001/en
* the EBU loudness test set, the signals of EBU Tech 3341 and Tech 3342: https://tech.ebu.ch/loudness

Every WAVE file under DIR whose name is known is measured. A name that is not known is listed.
Usage: test_official_sets.py BMXLOUDNESS DIR
"""

import os
import re
import subprocess
import sys

STEREO_51 = "1,1,1,lfe,1.41,1.41"
# Weights of Report ITU-R BS.2217-2, by number of channels
WEIGHTS = {1: "1", 2: "1,1", 5: "1,1,1,1.41,1.41", 6: STEREO_51, 8: STEREO_51 + ",1,1", 10: STEREO_51 + ",1,1,1,1",
           12: STEREO_51 + ",1,1,1,1,1,1", 24: "1.41,1.41,1,lfe,1,1,1,1,1,lfe,1.41,1.41" + ",1" * 12}
I, M, S, LRA, PEAK = "integrated_lufs", "max_momentary_lufs", "max_short_term_lufs", "loudness_range_lu", "true_peak_dbtp"
LOUDNESS, RANGE, TRUE_PEAK = (0.1, 0.1), (1.0, 1.0), (0.4, 0.2)  # tolerance below and above

EBU_3341 = {1: [(i, -23.0) for i in (I, M, S)], 2: [(i, -33.0) for i in (I, M, S)], 9: [(I, -23.0), (S, -23.0)],
            10: [(S, -23.0)], 12: [(I, -23.0), (M, -23.0)], 13: [(M, -23.0)], 19: [(PEAK, 3.0)]}
EBU_3341.update({n: [(I, -23.0)] for n in range(3, 9)})
EBU_3341.update({n: [(PEAK, -6.0)] for n in range(15, 19)})
EBU_3341.update({n: [(PEAK, 0.0)] for n in range(20, 24)})
EBU_3342 = {1: 10.0, 2: 5.0, 3: 20.0, 4: 15.0, 5: 5.0, 6: 15.0}
LIVE_ONLY = (11, 14)


def expected(name):
    """[(value name, expected value)] of a file, or None when its name is not known."""
    if "RelGateTest" in name:
        return [(I, -10.0)]
    if "AbsGateTest" in name:
        return [(I, -69.5)]
    if "ChannelCheckLFE" in name:
        return [(I, float("-inf"))]
    itu = re.match(r"1770.*?-?(18|23|24)LKFS", name)
    if itu:
        return [(I, -float(itu[1]))]
    values = []
    meter = re.search(r"seq-3341-(?:2011-)?(\d+)", name)
    if meter:
        values += [] if int(meter[1]) in LIVE_ONLY else EBU_3341.get(int(meter[1]), [])
    loudness_range = re.search(r"seq-3342-(\d+)", name)
    if loudness_range:
        values += [(LRA, EBU_3342[int(loudness_range[1])])]
    return values or ([] if meter else None)


def measure(program, path):
    """The values that bmxloudness prints, with the weights of the number of channels."""
    def run(*options):
        done = subprocess.run([program, *options, path], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
        return dict(re.findall(r"^(\w+): (\S+)$", done.stdout, re.MULTILINE)), done.stdout
    values, output = run()
    if "channels" not in values:
        raise SystemExit("%s: %s" % (path, output))
    return run("--weights", WEIGHTS[int(values["channels"])])[0]


def main(program, folder):
    count = failures = 0
    for root, _folders, names in sorted(os.walk(folder)):
        for name in sorted(n for n in names if n.lower().endswith(".wav")):
            wanted = expected(name)
            if not wanted:
                print("----  %s: %s" % (name, "for live meters" if wanted == [] else "not a known name"))
                continue
            values = measure(program, os.path.join(root, name))
            for item, value in wanted:
                below, above = {LRA: RANGE, PEAK: TRUE_PEAK}.get(item, LOUDNESS)
                got = float(values[item])
                good = got == value or -below - 1e-6 <= got - value <= above + 1e-6
                count += 1
                failures += not good
                print("%s  %s: %s %.1f, expected %.1f" % ("ok  " if good else "FAIL", name, item, got, value))
    print("%d of %d values differ" % (failures, count))
    return 1 if failures or not count else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
