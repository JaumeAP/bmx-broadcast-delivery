# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""Dolby E metadata (SMPTE RDD 6), read by an optional external program.

The checker does not decode Dolby E. The environment variable DOLBY_E_READER may name a program that does; its interface
is in docs/dolby_e_reader.md. Without it the check reports that the metadata is not checked, and everything else works.
Every Dolby E pair is checked for damaged frames, frame rate and timecode continuity (clause 'rdd6:metadata'). A delivery profile
may ask for more in its column "Dolby E metadata" (clause 'profile:NAME').
"""

import contextlib
import json
import os
import re
import subprocess
import tempfile

READER_VARIABLE = "DOLBY_E_READER"
REPORT_VERSION = 1
EXIT_NO_DOLBY_E = 1
SAMPLE_BYTES = 3
CLAUSE = "rdd6:metadata"
NEEDS = ("downmix-loro", "downmix-ltrt", "phase-shift-off", "lfe", "rf-profile", "timecode", "text", "dialnorm-23")  # what a profile may ask for
DOWNMIX = {0: "not indicated", 1: "Lt/Rt", 2: "Lo/Ro"}  # RDD 6 Table 7-10
RF_PROFILES = {0: "none", 1: "Film Standard", 2: "Film Light", 3: "Music Standard", 4: "Music Light", 5: "Speech"}  # RDD 6 Table 7-18
SERVICES = ("complete main", "music and effects", "visually impaired", "hearing impaired", "dialogue", "commentary",
            "emergency", "voice over or karaoke")  # ATSC A/52 Table 5.7, bsmod


def parse_requirements(text):
    """The profile column: '5-6=5.1+2:lfe:timecode,7-8=5.1+2' as {index of the first track: (configuration, needs)}."""
    found = {}
    for item in text.split(","):
        match = re.fullmatch(r"([1-9][0-9]*)-([1-9][0-9]*)=([0-9][0-9.+x]*)((?::[a-z0-9-]+)*)", item)
        if not match:
            raise ValueError("%r is not like 3-4=5.1+2:lfe" % item)
        first, last, needs = int(match[1]), int(match[2]), match[4].split(":")[1:]
        if first % 2 != 1 or last != first + 1:
            raise ValueError("%d-%d is not a track pair" % (first, last))
        if not set(needs) <= set(NEEDS):
            raise ValueError("%r is not made of %s" % (match[4], ", ".join(NEEDS)))
        found[first - 1] = (match[3], needs)
    return found


def reader_command():
    """The command of the external reader, or None."""
    path = os.environ.get(READER_VARIABLE)
    return [path] if path else None


def interleave(first, second):
    """Two elements of mono 24-bit samples as one of stereo samples."""
    size = min(len(first), len(second))
    out = bytearray(2 * size)
    for byte in range(SAMPLE_BYTES):
        out[byte::2 * SAMPLE_BYTES] = first[byte:size:SAMPLE_BYTES]
        out[SAMPLE_BYTES + byte::2 * SAMPLE_BYTES] = second[byte:size:SAMPLE_BYTES]
    return bytes(out)


def check_dolby_e_metadata(rep, rate, profile_clause, pairs):
    """rate: Dolby E frames per second that the pictures ask for, or None. pairs: [(name such as 'tracks 5-6', the
    (configuration, needs) of the profile or None, function that returns the (first, second) elements)]."""
    if not pairs:
        return
    command = reader_command()
    if command is None:
        rep.info(CLAUSE, "the Dolby E metadata is not checked: %s names no reader program" % READER_VARIABLE)
        return
    for name, wanted, elements in pairs:
        try:
            status, output = _run(command, elements())
            if status == EXIT_NO_DOLBY_E:
                rep.error(CLAUSE, "%s: the reader finds no valid Dolby E frame" % name)
                continue
            if status != 0:
                raise ValueError("exit status %d" % status)
            report = json.loads(output)
            errors, warnings = examine(report, rate)
            mismatches = compare(report, *wanted) if wanted else []
            summary = _summary(report)
        except (OSError, ValueError, LookupError, ArithmeticError, TypeError, AttributeError) as error:
            rep.warn(CLAUSE, "%s: the Dolby E metadata is not checked, the reader failed: %s: %s" % (name, type(error).__name__, error))
            continue
        for text in errors:
            rep.error(CLAUSE, "%s: %s" % (name, text))
        for text in warnings:
            rep.warn(CLAUSE, "%s: %s" % (name, text))
        for text in mismatches:
            rep.error(profile_clause, "%s: %s" % (name, text))
        rep.info(CLAUSE, "%s: %s" % (name, summary))


def _run(command, elements):
    """(exit status, standard output) of the reader. The output goes to a file, so that neither side waits for the other."""
    with tempfile.TemporaryFile() as output:
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=output, stderr=subprocess.DEVNULL) as process:
            try:
                for first, second in elements:
                    process.stdin.write(interleave(first, second))
                process.stdin.close()
            except OSError:  # the reader stopped before the end of the input: its exit status tells why
                with contextlib.suppress(OSError):
                    process.stdin.close()
        output.seek(0)
        return process.returncode, output.read()


class _Findings:
    """Texts in the order found, each with the first Dolby E frame and the number of frames it applies to."""

    def __init__(self):
        self.items = {}

    def add(self, run, text):
        first, frames = self.items.get(text, (run["firstFrame"], 0))
        self.items[text] = (first, frames + run["frames"])

    def texts(self):
        return ["%s (%d Dolby E frames, the first is %d)" % (text, frames, first) for text, (first, frames) in self.items.items()]


def _rate(text):
    """'25' or '30000/1001' as a number."""
    numerator, _, denominator = text.partition("/")
    return int(numerator) / int(denominator or 1)


def examine(report, rate):
    """(errors, warnings) of the rules that hold for every Dolby E pair."""
    if report["version"] != REPORT_VERSION:
        raise ValueError("report version %r, expected %d" % (report["version"], REPORT_VERSION))
    errors, warnings, wrong = [], [], _Findings()
    damaged, timecode, runs = report["damaged"], report["timecode"], report["runs"]
    if damaged["frames"]:
        errors.append("%d damaged Dolby E frames, the first is %d" % (damaged["frames"], damaged["first"]))
    if timecode["breaks"]:
        warnings.append("the Dolby E timecode is not continuous: %d breaks, the first at Dolby E frame %d" % (
            timecode["breaks"], timecode["firstBreak"]))
    if report["runCount"] > len(runs):
        warnings.append("the metadata changes %d times, only the first %d are checked" % (report["runCount"] - 1, len(runs) - 1))
    for run in runs:
        if rate is not None and abs(_rate(run["frameRate"]) - rate) > 0.001:
            wrong.add(run, "the Dolby E metadata states %s frames per second, the pictures ask for %.3f" % (run["frameRate"], rate))
    return errors + wrong.texts(), warnings


def compare(report, configuration, needs):
    """Differences between the report and what a profile asks of the pair."""
    texts, found = [], _Findings()
    if "timecode" in needs and report["timecode"]["missing"]:
        texts.append("%d Dolby E frames have no timecode" % report["timecode"]["missing"])
    if "text" in needs:
        unnamed = [str(number) for number, lines in enumerate(report["descriptions"], 1) if not any(line.strip() for line in lines)]
        if unnamed:
            texts.append("no description text in programmes %s" % ",".join(unnamed))
    for run in report["runs"]:
        if run["programConfigName"] != configuration:
            found.add(run, "programme configuration %s, the profile takes %s" % (run["programConfigName"], configuration))
            continue
        for text in _compare_programmes(run["programmes"], needs):
            found.add(run, text)
    return texts + found.texts()


def _compare_programmes(programmes, needs):
    main = programmes[0]
    downmix = DOWNMIX.get(main["dmixmod"] if main["xbsi1e"] else 0, "reserved")
    for need, wanted in (("downmix-loro", "Lo/Ro"), ("downmix-ltrt", "Lt/Rt")):
        if need in needs and downmix != wanted:
            yield "programme 1: preferred downmix %s, the profile takes %s" % (downmix, wanted)
    if "phase-shift-off" in needs and main["sur90on"]:
        yield "programme 1: Surround Phase Shift enabled, the profile takes disabled"
    if "lfe" in needs and not main["lfeon"]:
        yield "programme 1: the LFE channel is not indicated"
    for number, programme in enumerate(programmes, 1):
        if "rf-profile" in needs and _rf_profile(programme) is None:
            yield "programme %d: no dynamic range profile for RF" % number
        if "dialnorm-23" in needs and abs(programme["dialnorm"] - 23) > 1:
            yield "programme %d: dialnorm -%d, the profile takes -23, 1 dB more or less" % (number, programme["dialnorm"])


def _rf_profile(programme):
    """Name of the RF compression profile, or None: a reserved code, or a gain word in its place (compre)."""
    return None if programme["compre"] else RF_PROFILES.get(programme["compr1"])


def _summary(report):
    """Counts, first timecode, and the metadata of the first run."""
    run = report["runs"][0]
    parts = ["%d Dolby E frames" % report["frames"], "timecode from %s" % (report["timecode"]["first"] or "none"), run["programConfigName"]]
    parts += ["programme %d %s, RF profile %s" % (number, SERVICES[programme["bsmod"]], _rf_profile(programme) or "not given")
              for number, programme in enumerate(run["programmes"], 1)]
    return "; ".join(parts)
