# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""The place and rhythm of the Dolby E data bursts of an MXF file, for mxf_smpte_check.py: SMPTE RDD 33, and SMPTE RDD 19 for
pictures at more than 30 per second. The bursts are those that mxf_bursts.py finds; the Dolby E frame is not decoded."""

import struct
from fractions import Fraction

from mxf_klv import *  # noqa: F401,F403
from mxf_sdticp import Faults
from mxf_structure import _int_item

DOLBY_E, PAUSE = 28, 3  # ST 338
PICTURE_KINDS = (0x28, 0x29, 0x51)
RATES = (Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001), Fraction(30))  # RDD 33 Table 2
GUARD_BAND = (100, 100, 96, 80, 80)  # RDD 33 Table 5, AES3 frames that the Dolby E frame (the payload without its ED2 block) leaves
# RDD 33 Table 4, microseconds after the start of the picture, the same for all the formats of a rate: the earliest and the
# latest valid position, and the limits of the ideal one
POSITIONS = ((390, 3610, 890, 1050), (390, 3610, 890, 1050), (450, 1860, 650, 810), (510, 1400, 610, 770), (510, 1530, 610, 770))
# RDD 19 Table 1: the earliest and the latest valid position with pictures at twice the rate
POSITIONS_19 = {Fraction(25): (390, 1950), Fraction(30000, 1001): (450, 1470), Fraction(30): (450, 1470)}
FASTEST = 30  # pictures per second that Dolby E can follow
SAMPLE_RATE = 48000


def check_dolby_e_bursts(rep, sets, streams):
    """streams: check_bursts()."""
    pictures = _picture_rate(sets)
    for group, stream in streams:
        bursts = [b for b in stream.bursts if b.type == DOLBY_E]
        if bursts:
            _check_stream(rep, group[0].where, sets, pictures, stream, bursts, group[0].rate)


def _picture_rate(sets):
    """The Sample Rate of the picture descriptor as a Fraction, or None."""
    for kind, items in sets:
        raw = items.get(0x3001, b"")
        if kind in PICTURE_KINDS and len(raw) == 8:
            num, den = struct.unpack(">ii", raw)
            if num > 0 and den > 0:
                return Fraction(num, den)
    return None


def _check_stream(rep, where, sets, pictures, stream, bursts, sound_rate):
    faults = Faults(where + ", Dolby E burst")
    for n, b in enumerate(bursts):
        if b.dependent:
            faults.add("error", "rdd33:4.4", n, "data_type_dependent is %d, shall be 0" % b.dependent)
        if b.stream:
            faults.add("error", "rdd33:4.5", n, "data_stream_number is %d, shall be 0" % b.stream)
        if not b.length:
            faults.add("error", "rdd33:4.6", n, "no payload, shall be a Dolby E frame")
    if sound_rate != SAMPLE_RATE:
        rep.not_read("RDD 33", "the place of the bursts, the tables of the document are for 48 kHz")
    else:
        _check_rhythm(rep, faults, where, sets, pictures, stream, bursts)
    faults.finish(rep)


def _check_rhythm(rep, faults, where, sets, pictures, stream, bursts):
    double = pictures is not None and pictures > FASTEST
    rate = pictures / 2 if double else pictures
    spacing = sorted(b.at - a.at for a, b in zip(bursts, bursts[1:]))
    middle = spacing[len(spacing) // 2] if spacing else None
    if pictures is None:
        rate = next((r for r in RATES if middle is not None and abs(middle - SAMPLE_RATE / r) < 1), None)
        if middle is not None and rate is None:
            rep.error("rdd33:4.9", "%s: Dolby E bursts at every %d AES3 frames, a repetition rate that Table 2 does not have" % (where, middle))
    elif rate not in RATES or double and rate not in POSITIONS_19:
        rep.error("rdd33:4.9", "%s: Dolby E with %s pictures per second, a rate that Table 2 does not have" % (where, _number(pictures)))
        return
    if rate is None:
        return
    period = SAMPLE_RATE / rate
    if middle is not None and abs(middle - period) > 1:
        rep.error("rdd33:4.9", "%s: Dolby E bursts at every %d AES3 frames, the pictures give %s" % (where, middle, _number(period)))
        return
    guard = GUARD_BAND[RATES.index(rate)]
    for n, b in enumerate(bursts):
        size = -(-(b.words - 4 - b.block) // stream.step)
        if size > period - guard:
            faults.add("error", "rdd33:4.12", n, "a Dolby E frame of %d AES3 frames, the guard band of Table 5 has %d of the %s frames" % (size, guard, _number(period)))
    blocks = [b.block for b in bursts if b.block]
    if blocks:
        rep.info("rdd33:4.12", "%s: %d bursts with an ED2 metadata block of up to %d words after the Dolby E frame, in the guard band" % (
            where, len(blocks), max(blocks)))
    _check_gaps(faults, stream.bursts, period)
    if pictures is None:
        rep.not_read("RDD 33", "the place of the bursts, the file has no picture")
        return
    shift = period / 2 if double and _starts_in_second_picture(sets, pictures) else 0
    _check_places(rep, faults, where, bursts, stream.step, rate, shift, double)


def _number(value):
    return "%g" % round(float(value), 3)


def _starts_in_second_picture(sets, pictures):
    """RDD 19 section 8 and ST 12-1: two pictures have one time address, so that a Start Timecode that counts the pictures says
    which one of the two is the first in the file."""
    for kind, items in sets:
        if kind == KIND_TIMECODE and _int_item(items, 0x1502, ">H", 2) == round(pictures):
            return bool((_int_item(items, 0x1501, ">q", 8) or 0) & 1)
    return False


def _check_gaps(faults, bursts, period):
    """4.13: the first pause burst of a gap is where the next Dolby E burst would be."""
    last, paused = None, False
    dolby = [b.at for b in bursts if b.type == DOLBY_E] + [None]
    following = iter(dolby)
    upcoming = next(following)
    for n, b in enumerate(bursts):
        if b.type == DOLBY_E:
            last, paused, upcoming = b.at, False, next(following) if b.at == upcoming else upcoming
        elif b.type == PAUSE and last is not None and not paused and (upcoming is None or upcoming - last > period + 1):
            paused = True
            if abs(b.at - last - period) > 1:
                faults.add("error", "rdd33:4.13", dolby.index(last), "the first pause burst of the gap after it is at %d AES3 frames, shall be at %s" % (
                    b.at - last, _number(period)))


def _check_places(rep, faults, where, bursts, step, rate, shift, double):
    """RDD 33 4.11 and RDD 19 Table 1: the start of each burst against its picture. shift: AES3 frames to the first whole Dolby E
    frame of the file. The tables have whole microseconds and approximate values: one AES3 frame is allowed at the limits."""
    period = SAMPLE_RATE / rate
    earliest, latest, ideal_first, ideal_last = POSITIONS[RATES.index(rate)]
    unit = Fraction(1000000, SAMPLE_RATE)
    seen, far = set(), 0
    outside, outside_19 = [], []  # (burst number, microseconds)
    for n, b in enumerate(bursts):
        number = (b.at - shift + 1) // period  # the pictures at 29.97 do not start at a whole AES3 frame
        frames = b.at - shift - number * period
        place = frames * unit
        if number in seen:
            faults.add("error", "rdd33:4.9", n, "a second burst in the time of one Dolby E frame")
            continue
        seen.add(number)
        if double and frames >= period / 2:
            faults.add("error", "rdd19:6", n, "starts in the second picture of its pair")
            continue
        if not earliest - unit <= place <= latest + unit:
            outside.append((n, place))
        elif not ideal_first - unit <= place <= ideal_last + unit:
            far += 1
        if double and not POSITIONS_19[rate][0] - unit <= place <= POSITIONS_19[rate][1] + unit:
            outside_19.append((n, place))
        if frames + -(-b.words // step) > period:
            faults.add("error", "rdd33:4.11", n, "ends after the end of the picture")
    for clause, table, found, limits in (("rdd33:4.11", 4, outside, (earliest, latest)), ("rdd19:7.3", 1, outside_19, POSITIONS_19.get(rate))):
        if found:
            rep.error(clause, "%s: %d Dolby E bursts are not aligned with the picture, the first one is burst %d, %d microseconds after its start; Table %d takes %d to %d" % (
                (where, len(found)) + found[0] + (table,) + limits))
    missing = max(seen) - min(seen) + 1 - len(seen)
    if missing:
        rep.warn("rdd33:4.13", "%s: %d gaps of one Dolby E frame between the first and the last burst" % (where, missing))
    if far:
        rep.info("rdd33:4.11", "%s: %d bursts in a safe position, more than 80 microseconds from the ideal one" % (where, far))
    rep.info("rdd33:4.9", "%s: %d Dolby E bursts at %s frames per second" % (where, len(bursts), _number(rate)))
    if double:
        rep.info("rdd19:5", "%s: one Dolby E frame for each two pictures" % where)
