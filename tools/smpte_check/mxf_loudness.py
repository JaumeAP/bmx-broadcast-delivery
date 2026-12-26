# Copyright (C) 2026, Jaume Puig. All rights reserved.
#
# No licence is granted. Without the prior written permission of the copyright
# holder, no one may use, copy, modify, merge, publish, distribute, sublicense
# or sell this file or any part of it.
"""EBU R 128 loudness of the PCM sound of an MXF file (--loudness CHANNELS).

The samples of the chosen channels are piped to bmxloudness, which measures them. The channels of all the sound tracks
are counted from 1, in Track Number order. One channel is a mono mix, two are L R, six are L R C LFE Ls Rs. The LFE is left
out of the loudness, as ITU-R BS.1770 says, and counts for the true peak.

Limits of EBU R 128: programme loudness -23 LUFS. A file check allows 0.2 LU for the measurement; up to 1 LU is for programmes
where the target cannot be achieved in practice, such as live ones, and gives a WARN. True peak at most -1 dBTP; the
measurement tolerance is 0.3 dB, and a reading above the limit within it gives a WARN. The values are compared as they are
printed, with one decimal.
Dolby E cannot be measured: the channels that carry it are refused.
"""

import re
import subprocess
from collections import namedtuple

from mxf_profile import _non_audio
from mxf_profile_essence import _find_burst, _sound_tracks
from mxf_structure import _int_item

WEIGHTS = {1: "1", 2: "1,1", 6: "1,1,1,lfe,1.41,1.41"}  # ITU-R BS.1770 Table 3, by number of channels
TARGET, TOLERANCE, LIVE_TOLERANCE = -23.0, 0.2, 1.0
MAX_TRUE_PEAK, PEAK_TOLERANCE = -1.0, 0.3
SAMPLE_RATE = 48000
WAVE_TYPES = (0x01, 0x02, 0x03, 0x04)  # ST 382 Table 1 byte 15: Wave and AES3, frame-wrapped and clip-wrapped
BLOCK = 48000  # samples copied at a time
VALUES = ("integrated_lufs", "loudness_range_lu", "true_peak_dbtp")

# A sound channel of the file: essence element number of its track, index in the track, channels of the track, bytes per
# sample, Audio Sampling Rate item, marked as non-audio
SoundChannel = namedtuple("SoundChannel", "number index count width rate marked")


class NotMeasured(Exception):
    """The sound of the file cannot be measured."""


class ToolFailed(Exception):
    """bmxloudness gave no values: nothing can be said about the file."""


def parse_channels(text):
    """'1-2' or '1,2,3,4,9,10' as a list of channel indexes from 0. Raises ValueError."""
    channels = []
    for part in text.split(","):
        found = re.fullmatch(r"([0-9]{1,3})(?:-([0-9]{1,3}))?", part)
        if found is None or int(found.group(2) or found.group(1)) < int(found.group(1)):
            raise ValueError("%r is not a list of channels such as 1-2" % text)
        first, last = int(found.group(1)), int(found.group(2) or found.group(1))
        channels.extend(range(first - 1, last))
    if len(channels) not in WEIGHTS or min(channels) < 0 or len(set(channels)) != len(channels):
        raise ValueError("%r: takes 1 channel (mono), 2 (L R) or 6 (L R C LFE Ls Rs), counted from 1, each one once" % text)
    return channels


def check_loudness(rep, command, channels, sets, klvs, data):
    """command: the start of the bmxloudness command line. A mix that cannot be measured is an ERROR: the check was asked for.
    Raises ToolFailed when bmxloudness gives no values."""
    name = "channels %s" % ",".join(str(c + 1) for c in channels)
    try:
        values = _measure(command, channels, sets, klvs, data)
    except NotMeasured as e:
        rep.error("r128:measurement", "%s not measured: %s" % (name, e))
        return
    loudness, loudness_range, peak = values
    rep.info("r128:measurement", "%s: %.1f LUFS, loudness range %.1f LU, true peak %.1f dBTP" % (
        name, loudness, loudness_range, peak))
    away, over = round(abs(loudness - TARGET), 1), round(peak - MAX_TRUE_PEAK, 1)
    if away > LIVE_TOLERANCE:
        rep.error("r128:loudness", "%s: programme loudness %.1f LUFS, shall be %.1f (at most %.1f LU away)" % (
            name, loudness, TARGET, LIVE_TOLERANCE))
    elif away > TOLERANCE:
        rep.warn("r128:loudness", "%s: programme loudness %.1f LUFS is more than %.1f LU from %.1f, which is only for programmes "
                 "where the target cannot be achieved in practice, such as live ones" % (name, loudness, TOLERANCE, TARGET))
    if over > PEAK_TOLERANCE:
        rep.error("r128:true-peak", "%s: true peak %.1f dBTP, shall not exceed %.1f" % (name, peak, MAX_TRUE_PEAK))
    elif over > 0:
        rep.warn("r128:true-peak", "%s: true peak %.1f dBTP is above %.1f, within the measurement tolerance of %.1f dB" % (
            name, peak, MAX_TRUE_PEAK, PEAK_TOLERANCE))


def _measure(command, channels, sets, klvs, data):
    """The VALUES that bmxloudness prints, as numbers."""
    found = _sound_channels(sets)
    chosen = _pick(channels, found)
    blocks = _mix(channels, found, klvs, data)
    options = ["--weights", WEIGHTS[len(channels)], "--pcm", "%d,%d" % (len(channels), 8 * chosen[0].width), "-"]
    try:
        with subprocess.Popen(command + options, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
            try:
                for block in blocks:
                    process.stdin.write(block)
            except BrokenPipeError:
                pass  # it stopped: its exit status and message say why
            except BaseException:
                process.kill()
                raise
            output, errors = (text.decode("utf-8", "replace") for text in process.communicate())
    except OSError as e:
        raise ToolFailed("bmxloudness does not run: %s" % e) from e
    values = dict(re.findall(r"^(\w+): (-?(?:[0-9.]+|inf))\s*$", output, re.MULTILINE))
    if process.returncode != 0 or any(name not in values for name in VALUES):
        raise ToolFailed("bmxloudness failed with exit status %d: %s" % (process.returncode, errors.strip()[:200]))
    return [float(values[name]) for name in VALUES]


def _sound_channels(sets):
    """The SoundChannel of every channel of the file, in order."""
    found = []
    for number, kind, items in _sound_tracks(sets):
        count, bits = _int_item(items, 0x3D07, ">I", 4), _int_item(items, 0x3D01, ">I", 4)
        if not count or count > 256:
            raise NotMeasured("a sound track with no valid Channel Count")
        marked = kind == 0x47 and _non_audio(items)
        found.extend(SoundChannel(number, c, count, ((bits or 0) + 7) // 8, items.get(0x3D03), marked) for c in range(count))
    return found


def _pick(channels, found):
    """The chosen channels, all of them of a kind that can be measured."""
    if max(channels) >= len(found):
        raise NotMeasured("the file has %d sound channels" % len(found))
    chosen = [found[c] for c in channels]
    if any(channel.marked for channel in chosen):
        raise NotMeasured("marked as non-audio, such as Dolby E")
    if any(channel.rate != SAMPLE_RATE.to_bytes(4, "big") + (1).to_bytes(4, "big") for channel in chosen):
        raise NotMeasured("the sample rate is not 48 kHz")
    if len({channel.width for channel in chosen}) != 1 or chosen[0].width not in (2, 3):
        raise NotMeasured("the samples are not all of 16 bits or all of 24 bits")
    if any(channel.number[2] not in WAVE_TYPES for channel in chosen):
        raise NotMeasured("the sound is not in Wave or AES3 elements (ST 382)")
    return chosen


def _track_samples(channel, klvs, size):
    """([(position, length)] of the elements of the channel's track, its samples per channel)."""
    parts = [(vpos, length) for _pos, key, vpos, length in klvs if key[4:6] == b"\x01\x02" and key[12:16] == channel.number]
    if any(at + length > size for at, length in parts):
        raise NotMeasured("the sound essence is truncated")
    return parts, sum(length for _at, length in parts) / (channel.count * channel.width)


def _pairs(channels, found, tracks, samples):
    """The channel pairs of the file (1-2, 3-4...) with a chosen channel, where Dolby E would be. The other channel of the
    pair may not be chosen; its track is added to tracks."""
    pairs = []
    for first in sorted({c // 2 * 2 for c in channels if c // 2 * 2 + 1 < len(found)}):
        pair = found[first], found[first + 1]
        if {c.width for c in pair} == {found[channels[0]].width} and all(samples(channel) == samples(found[channels[0]]) for channel in pair):
            tracks.update({channel.number: channel for channel in pair})
            pairs.append(pair)
    return pairs


def _mix(channels, found, klvs, data):
    """The interleaved samples of the chosen channels, in blocks."""
    chosen = [found[c] for c in channels]
    width = chosen[0].width
    measured = {}

    def track(channel):
        if channel.number not in measured:
            measured[channel.number] = _track_samples(channel, klvs, len(data))
        return measured[channel.number]

    lengths = {track(channel)[1] for channel in chosen}
    samples = lengths.pop()
    if lengths or not samples or samples != int(samples):
        raise NotMeasured("no sound essence, or tracks of different lengths")
    tracks = {channel.number: channel for channel in chosen}
    pairs = _pairs(channels, found, tracks, lambda channel: track(channel)[1])
    readers = [_blocks(track(channel)[0], data, BLOCK * channel.count * width) for channel in tracks.values()]
    for blocks in zip(*readers):
        block = dict(zip(tracks, blocks))
        # An unmarked Dolby E pair would be measured as noise
        for pair in pairs:
            if _find_burst(*(_as_24_bits(_plane(block[channel.number], channel), width) for channel in pair)) is not None:
                raise NotMeasured("carries Dolby E")
        mix = bytearray(len(blocks[0]) // next(iter(tracks.values())).count * len(chosen))
        for i, channel in enumerate(chosen):
            plane = _plane(block[channel.number], channel)
            for byte in range(width):
                mix[i * width + byte :: len(chosen) * width] = plane[byte::width]
        yield bytes(mix)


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


def _plane(block, channel):
    """The samples of one channel of an interleaved block of its track."""
    if channel.count == 1:
        return block
    plane = bytearray(len(block) // channel.count)
    for byte in range(channel.width):
        plane[byte :: channel.width] = block[channel.index * channel.width + byte :: channel.count * channel.width]
    return bytes(plane)


def _as_24_bits(plane, width):
    if width == 3:
        return plane
    wide = bytearray(len(plane) // 2 * 3)
    wide[1::3], wide[2::3] = plane[0::2], plane[1::2]
    return bytes(wide)
