# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""EBU R 128 loudness of the PCM sound of an MXF file (--loudness CHANNELS).

The chosen channels are copied to a temporary WAVE file, and bmxloudness measures it. The channels of all the sound tracks
are counted from 1, in Track Number order. One channel is a mono mix, two are L R, six are L R C LFE Ls Rs. The LFE is left
out of the loudness, as ITU-R BS.1770 says, and counts for the true peak.

Limits of EBU R 128: programme loudness -23 LUFS. A file check allows 0.2 LU for the measurement; up to 1 LU is for programmes
where the target cannot be achieved in practice, such as live ones, and gives a WARN. True peak at most -1 dBTP; the
measurement tolerance is 0.3 dB, and a reading above the limit within it gives a WARN.
Dolby E cannot be measured: the channels that carry it are refused.
"""

import os
import re
import subprocess
import tempfile

from mxf_profile import _non_audio
from mxf_profile_essence import _find_burst, _sound_tracks

WEIGHTS = {1: "1", 2: "1,1", 6: "1,1,1,lfe,1.41,1.41"}  # ITU-R BS.1770 Table 3, by number of channels
TARGET, TOLERANCE, LIVE_TOLERANCE, MAX_TRUE_PEAK, PEAK_TOLERANCE = -23.0, 0.2, 1.0, -1.0, 0.3
SAMPLE_RATE = 48000
WAVE_TYPES = (0x01, 0x02, 0x03, 0x04)  # ST 382 Table 1 byte 15: Wave and AES3, frame-wrapped and clip-wrapped
BLOCK = 48000  # samples copied at a time
MAX_DATA = 0xFFFFFFFF - 36  # of a RIFF file


class NotMeasured(Exception):
    pass


def parse_channels(text):
    """'1-2' or '1,2,3,4,9,10' as a list of channel indexes from 0. Raises ValueError."""
    channels = []
    for part in text.split(","):
        found = re.fullmatch(r"([0-9]{1,3})(?:-([0-9]{1,3}))?", part)
        if found is None:
            raise ValueError("%r is not a list of channels such as 1-2" % text)
        first, last = int(found.group(1)), int(found.group(2) or found.group(1))
        channels.extend(range(first - 1, last))
    if len(channels) not in WEIGHTS or min(channels) < 0 or len(set(channels)) != len(channels):
        raise ValueError("%r: takes 1 channel (mono), 2 (L R) or 6 (L R C LFE Ls Rs), counted from 1, each one once" % text)
    return channels


def check_loudness(rep, command, channels, sets, klvs, data):
    """command: the start of the bmxloudness command line. A mix that cannot be measured is an ERROR: the check was asked for."""
    name = "channels %s" % ",".join(str(c + 1) for c in channels)
    try:
        values = _measure(command, channels, sets, klvs, data)
    except NotMeasured as e:
        rep.error("r128:measurement", "%s not measured: %s" % (name, e))
        return
    loudness, peak = values["integrated_lufs"], values["true_peak_dbtp"]
    rep.info("r128:measurement", "%s: %s LUFS, loudness range %s LU, true peak %s dBTP" % (
        name, loudness, values["loudness_range_lu"], peak))
    if values["loudness_target"] != "pass":
        rep.error("r128:loudness", "%s: programme loudness %s LUFS, shall be %.1f (at most %.1f LU away)" % (
            name, loudness, TARGET, LIVE_TOLERANCE))
    elif round(abs(float(loudness) - TARGET), 1) > TOLERANCE:
        rep.warn("r128:loudness", "%s: programme loudness %s LUFS is more than %.1f LU from %.1f, which is only for programmes "
                 "where the target cannot be achieved in practice, such as live ones" % (name, loudness, TOLERANCE, TARGET))
    if values["true_peak_limit"] != "pass" and round(float(peak) - MAX_TRUE_PEAK, 1) <= PEAK_TOLERANCE:
        rep.warn("r128:true-peak", "%s: true peak %s dBTP is above %.1f, within the measurement tolerance of %.1f dB" % (
            name, peak, MAX_TRUE_PEAK, PEAK_TOLERANCE))
    elif values["true_peak_limit"] != "pass":
        rep.error("r128:true-peak", "%s: true peak %s dBTP, shall not exceed %.1f" % (name, peak, MAX_TRUE_PEAK))


def _measure(command, channels, sets, klvs, data):
    """The 'name: value' lines of bmxloudness, with the first word of each value."""
    with tempfile.TemporaryDirectory(prefix="mxf_loudness_") as folder:
        path = os.path.join(folder, "mix.wav")
        with open(path, "wb") as out:
            _write_mix(out, channels, sets, klvs, data)
        try:
            done = subprocess.run(command + ["--weights", WEIGHTS[len(channels)], "--target", str(TARGET), "--tolerance",
                                             str(LIVE_TOLERANCE), "--max-tp", str(MAX_TRUE_PEAK), path],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False)
        except OSError as e:
            raise NotMeasured("bmxloudness does not run: %s" % e) from e
    values = dict(re.findall(r"^(\w+): (\S+)", done.stdout, re.MULTILINE))
    wanted = {"integrated_lufs", "loudness_range_lu", "true_peak_dbtp", "loudness_target", "true_peak_limit"}
    if done.returncode not in (0, 1) or not wanted <= set(values):
        raise NotMeasured("bmxloudness failed with exit status %d: %s" % (done.returncode, done.stderr.strip()[:200]))
    return values


def _number(items, tag, size):
    raw = items.get(tag)
    return int.from_bytes(raw, "big") if raw is not None and len(raw) == size else None


def _pick(channels, sets):
    """[(essence element number, channel in the track, channels of the track, bytes per sample)] of the chosen channels."""
    found = []
    for number, kind, items in _sound_tracks(sets):
        count, bits = _number(items, 0x3D07, 4), _number(items, 0x3D01, 4)
        if not count or count > 256:
            raise NotMeasured("a sound track with no valid Channel Count")
        marked = kind == 0x47 and _non_audio(items)
        rate = items.get(0x3D03)
        found.extend((number, c, count, bits, rate, marked) for c in range(count))
    if max(channels) >= len(found):
        raise NotMeasured("the file has %d sound channels" % len(found))
    chosen = [found[c] for c in channels]
    if any(marked for *_, marked in chosen):
        raise NotMeasured("marked as non-audio, such as Dolby E")
    if any(rate != SAMPLE_RATE.to_bytes(4, "big") + (1).to_bytes(4, "big") for *_, rate, _marked in chosen):
        raise NotMeasured("the sample rate is not 48 kHz")
    widths = {((bits or 0) + 7) // 8 for _number_, _c, _count, bits, *_ in chosen}
    if len(widths) != 1 or not widths <= {2, 3}:
        raise NotMeasured("the samples are not all of 16 bits or all of 24 bits")
    width = widths.pop()
    if any(number[2] not in WAVE_TYPES for number, *_ in chosen):
        raise NotMeasured("the sound is not in Wave or AES3 elements (ST 382)")
    return [(number, c, count, width) for number, c, count, *_ in chosen]


def _blocks(parts, data, size):
    """The essence of one track, whose elements are at parts [(position, length)], in blocks of size bytes."""
    block = bytearray()
    for at, length in parts:
        end = at + length
        while at < end:
            take = min(end - at, size - len(block))
            block += data[at : at + take]
            at += take
            if len(block) == size:
                yield bytes(block)
                block = bytearray()
    if block:
        yield bytes(block)


def _write_mix(out, channels, sets, klvs, data):
    chosen = _pick(channels, sets)
    width = chosen[0][3]
    aligns = {number: count * width for number, _c, count, _w in chosen}
    parts = {number: [] for number in aligns}
    for _pos, key, vpos, length in klvs:
        if key[4:6] == b"\x01\x02" and key[12:16] in parts:
            parts[key[12:16]].append((vpos, length))
    lengths = {sum(length for _at, length in parts[number]) / align for number, align in aligns.items()}
    samples = lengths.pop()
    if lengths or not samples or samples != int(samples):
        raise NotMeasured("no sound essence, or tracks of different lengths")
    frame = len(channels) * width
    size = int(samples) * frame
    if size > MAX_DATA:
        raise NotMeasured("the mix is longer than a WAVE file can hold")
    out.write(b"RIFF" + (36 + size).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little")
              + (1).to_bytes(2, "little") + len(channels).to_bytes(2, "little") + SAMPLE_RATE.to_bytes(4, "little")
              + (SAMPLE_RATE * frame).to_bytes(4, "little") + frame.to_bytes(2, "little") + (8 * width).to_bytes(2, "little")
              + b"data" + size.to_bytes(4, "little"))
    numbers = list(aligns)
    for blocks in zip(*(_blocks(parts[number], data, BLOCK * aligns[number]) for number in numbers)):
        block = dict(zip(numbers, blocks))
        planes = [_plane(block[number], c, count, width) for number, c, count, _w in chosen]
        # An unmarked Dolby E pair would be measured as noise
        if width == 3 and any(_find_burst(a, b) is not None for a, b in zip(planes, planes[1:])):
            raise NotMeasured("carries Dolby E")
        mix = bytearray(sum(len(p) for p in planes))
        for i, plane in enumerate(planes):
            for byte in range(width):
                mix[i * width + byte :: frame] = plane[byte::width]
        out.write(mix)


def _plane(block, channel, count, width):
    """The samples of one channel of an interleaved block."""
    if count == 1:
        return block
    plane = bytearray(len(block) // count)
    for byte in range(width):
        plane[byte::width] = block[channel * width + byte :: count * width]
    return bytes(plane)
