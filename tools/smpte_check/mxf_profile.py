"""Delivery profile check: --profile NAME.

The profile table meta/dolby_e_delivery/profiles.tsv is shared with the writer (dolby_e_delivery.sh). The checker
reads from the MXF metadata what the table states: clip type, audio track count, edit rate, sample rate, quantization
bits, KAG and colour (primaries, transfer characteristic, coding equations). A profile result means "consistent with the profile as the checker reads it", never a certificate of
the broadcaster's specification: rules the table does not hold are not checked. The mixes of the column "loudness" are
measured by mxf_loudness.py. The columns that need the essence (video bit rate, Dolby E tracks and metadata, video coding) are
checked by mxf_profile_essence.py, and the rows of
sound files (clip wave or bwf) by wave_profile.py.
"""

import os
import re
import struct

from mxf_dolby_e_metadata import parse_requirements
from mxf_mixes import parse_mixes

# Descriptor kinds: 0x42 Generic Sound, 0x47 AES3 Audio, 0x48 Wave Audio; 0x28 CDCI, 0x29 RGBA, 0x51 MPEG Video.
SOUND_KINDS = (0x42, 0x47, 0x48)
PICTURE_KINDS = (0x28, 0x29, 0x51)
OP1A_PREFIX = b"\x01\x01"
COLUMNS = ("profile", "clip", "channels", "rates", "bits24", "kag", "colour")
# Optional columns (after the first 7 of a row, '*' when absent): picture size WxH, scan p or i, chroma 422 or 444, video bit
# depth (list), and a Timecode Component (1) in the file. Rows with 7 columns keep their earlier meaning.
OPTIONAL_COLUMNS = ("size", "scan", "chroma", "video_bits", "tc_track", "tc_start", "dolbye_bits", "video_mbps", "dolbye_tracks",
                    "video_coding", "dolbye_metadata", "loudness", "file_name")
SCAN_LAYOUTS = {"p": 0, "i": 1}  # Frame Layout 320Ch: 0 full frame (progressive), 1 separate fields (interlaced)
CHROMA_SUBSAMPLING = {"422": (2, 1), "444": (1, 1)}  # (Horizontal Subsampling 3302h, Vertical Subsampling 3308h)
WAVE_CLIPS = ("wave", "bwf")  # rows of sound files, not MXF
VIDEO_CODINGS = ("xavc-intra-300", "xavc-longgop-200")
KIND_TIMECODE = 0x14  # ST 377-1 Table 17, Timecode Component set (Start Timecode 1501h: frame count, 8 bytes)
# Picture descriptor Items 3219h Color Primaries, 3210h Transfer Characteristic, 321Ah Coding Equations: bytes 9 to 16 of the UL
COLOURS = {
    "bt709": {0x3219: ("Color Primaries", "0401010103030000"), 0x3210: ("Transfer Characteristic", "0401010101020000"),
              0x321A: ("Coding Equations", "0401010102020000")},
    "bt2020-hlg": {0x3219: ("Color Primaries", "0401010103040000"), 0x3210: ("Transfer Characteristic", "04010101010b0000"),
                   0x321A: ("Coding Equations", "0401010102060000")},
    # AMWA AS-11 X1: BT.2020 with the PQ (ST 2084), HLG or SDR (BT.2020) transfer characteristic
    "bt2020": {0x3219: ("Color Primaries", "0401010103040000"),
               0x3210: ("Transfer Characteristic", ("04010101010a0000", "04010101010b0000", "0401010101090000")),
               0x321A: ("Coding Equations", "0401010102060000")},
}
# AMWA AS-11 X1 Channel Assignment (3D32h) of audio layout modes 0 and 1: bytes 9 to 16 of the UL
AS11_LAYOUT_MODES = ("0d01080102010000", "0d01080102020000")
DEFAULT_TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "meta", "dolby_e_delivery", "profiles.tsv")


def load_profile(name, path=None):
    """The row of NAME in the table as a dict. Raises ValueError for an unknown profile or a malformed table."""
    path = path or os.environ.get("DOLBY_E_PROFILES") or DEFAULT_TABLE
    rows = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if line.startswith("#") or not line.strip():
                continue
            fields = line.split("\t")
            if not len(COLUMNS) <= len(fields) <= len(COLUMNS) + len(OPTIONAL_COLUMNS):
                raise ValueError("%s: row with %d columns, expected %d to %d: %r" % (
                    path, len(fields), len(COLUMNS), len(COLUMNS) + len(OPTIONAL_COLUMNS), line))
            fields = fields + ["*"] * (len(COLUMNS) + len(OPTIONAL_COLUMNS) - len(fields))
            if fields[4] not in ("0", "1", "16") or (fields[4] == "16" and fields[1] not in WAVE_CLIPS):
                raise ValueError("%s: WAVE bits column of %s is %r, expected 0 or 1, or 16 for a sound file" % (path, fields[0], fields[4]))
            if fields[6] != "*" and fields[6] not in COLOURS:
                raise ValueError("%s: colour column of %s is %r, expected * or one of %s" % (path, fields[0], fields[6], ", ".join(COLOURS)))
            size, scan, chroma, bits, tc, tc_start, dolbye, mbps, layouts, codings, metadata, loudness, file_name = fields[7:]
            if size != "*" and not re.fullmatch(r"[0-9]+x[0-9]+", size):
                raise ValueError("%s: size column of %s is %r, expected * or WxH" % (path, fields[0], size))
            if scan not in ("*", "p", "i") or chroma not in ("*", "422", "444", "422,444") or not (bits == "*" or re.fullmatch(r"[0-9]+(,[0-9]+)*", bits)) or tc not in ("*", "0", "1") or not (tc_start == "*" or re.fullmatch(r"[0-9]+", tc_start)) or not (dolbye == "*" or re.fullmatch(r"[0-9]+", dolbye)):
                raise ValueError("%s: optional columns of %s (scan %r, chroma %r, bits %r, tc %r) out of range" % (
                    path, fields[0], scan, chroma, bits, tc))
            if not (mbps == "*" or re.fullmatch(r"[1-9][0-9]*", mbps)) or not (layouts in ("*", "none") or _valid_layouts(layouts)) \
                    or not (codings == "*" or set(codings.split(",")) <= set(VIDEO_CODINGS)):
                raise ValueError("%s: optional columns of %s (video Mbps %r, Dolby E tracks %r, video coding %r) out of range" % (
                    path, fields[0], mbps, layouts, codings))
            if metadata != "*":
                try:
                    parse_requirements(metadata)
                except ValueError as e:
                    raise ValueError("%s: Dolby E metadata column of %s: %s" % (path, fields[0], e)) from e
            if loudness != "*":
                try:
                    parse_mixes(loudness)
                except ValueError as e:
                    raise ValueError("%s: loudness column of %s: %s" % (path, fields[0], e)) from e
            if file_name != "*" and not re.fullmatch(r"\w+", file_name, re.ASCII):
                raise ValueError("%s: file name column of %s is %r, expected * or a word" % (path, fields[0], file_name))
            if fields[1] in WAVE_CLIPS and (loudness != "*" or file_name != "*"):
                raise ValueError("%s: %s: the loudness and file name columns are for MXF files" % (path, fields[0]))
            if fields[0] in rows:
                raise ValueError("%s: profile %s twice" % (path, fields[0]))
            rows[fields[0]] = fields
    if name not in rows:
        raise ValueError("unknown profile %r; the table has %s" % (name, ", ".join(rows)))
    row = dict(zip(COLUMNS + OPTIONAL_COLUMNS, rows[name]))
    for key in ("channels", "rates", "kag"):
        row[key] = None if row[key] == "*" else row[key].split(",")
    row["wave_bits"] = {"0": None, "1": 24}.get(row["bits24"], 16)
    row["bits24"] = row["bits24"] == "1"
    row["colour"] = None if row["colour"] == "*" else row["colour"]
    row["size"] = None if row["size"] == "*" else row["size"]
    row["scan"] = None if row["scan"] == "*" else row["scan"]
    row["chroma"] = None if row["chroma"] == "*" else row["chroma"].split(",")
    row["video_bits"] = None if row["video_bits"] == "*" else [int(b) for b in row["video_bits"].split(",")]
    row["tc_track"] = None if row["tc_track"] == "*" else row["tc_track"] == "1"
    row["tc_start"] = None if row["tc_start"] == "*" else int(row["tc_start"])
    row["dolbye_bits"] = None if row["dolbye_bits"] == "*" else int(row["dolbye_bits"])
    row["video_mbps"] = None if row["video_mbps"] == "*" else int(row["video_mbps"])
    row["dolbye_tracks"] = {"*": None, "none": []}.get(row["dolbye_tracks"], row["dolbye_tracks"].split(","))
    row["video_coding"] = None if row["video_coding"] == "*" else row["video_coding"].split(",")
    row["dolbye_metadata"] = None if row["dolbye_metadata"] == "*" else parse_requirements(row["dolbye_metadata"])
    row["loudness"] = None if row["loudness"] == "*" else parse_mixes(row["loudness"])
    row["file_name"] = None if row["file_name"] == "*" else row["file_name"]
    return row


def _valid_layouts(text):
    """Ranges of whole track pairs such as 5-8 or 5-8,3-8."""
    for layout in text.split(","):
        found = re.fullmatch(r"([1-9][0-9]*)-([1-9][0-9]*)", layout)
        if not found or int(found[1]) % 2 != 1 or int(found[2]) % 2 != 0 or int(found[1]) > int(found[2]):
            return False
    return True


def check_file_name(rep, profile, path):
    """Column "file name": TITLE_YEAR_NAME, of unaccented letters, digits and underscores. A WARN: the file itself is not wrong."""
    wanted = profile["file_name"]
    stem = os.path.splitext(os.path.basename(path))[0]
    if wanted is not None and not re.fullmatch(r"\w+_[0-9]{4}_" + wanted, stem, re.ASCII):
        rep.warn("profile:%s" % profile["profile"], "file name %r, the profile takes TITLE_YEAR_%s, of unaccented letters, digits and "
                 "underscores" % (stem, wanted))


def is_wave(profile):
    return profile["clip"] in WAVE_CLIPS


def wants_rdd9(profile):
    return profile["clip"] == "rdd9"


def _rate(raw):
    if raw is None or len(raw) != 8:
        return None
    num, den = struct.unpack(">ii", raw)
    return "%d/%d" % (num, den) if den else None


def check_profile(rep, profile, sets, header_op, kags):
    """Compare the metadata with one table row. Every finding has the clause 'profile:NAME'.

    Sound tracks are counted as sound descriptors of the header metadata (the writer makes one mono descriptor per
    track; ed2 writes one 2-channel track per OP-Atom file). Descriptors are not traced from the Source Package.
    """
    name = profile["profile"]
    clause = "profile:%s" % name
    ed2 = name == "ed2"

    want = b"\x10\x00" if ed2 else OP1A_PREFIX
    if header_op[12:14] != want:
        rep.error(clause, "%s writes %s, the file has operational pattern %s" % (name, "OP-Atom" if ed2 else "OP1a", header_op.hex(".")))

    if profile["kag"] is not None:
        wanted = sorted(int(k) for k in profile["kag"])
        if sorted(kags) != wanted:
            rep.error(clause, "KAG size %s, the profile states %s" % (",".join(str(k) for k in sorted(kags)), ",".join(str(k) for k in wanted)))

    sound = [(kind, items) for kind, items in sets if kind in SOUND_KINDS]
    pictures = [items for kind, items in sets if kind in PICTURE_KINDS]

    if profile["channels"] is not None and not _tracks_allowed(len(sound), profile["channels"]):
        rep.error(clause, "%d audio tracks, the profile takes %s" % (len(sound), " or ".join(profile["channels"])))
    if name == "as11-x1":
        _check_as11_x1_sound(rep, clause, sound)
    elif not ed2:
        for kind, items in sound:
            raw = items.get(0x3D07)
            count = struct.unpack(">I", raw)[0] if raw is not None and len(raw) == 4 else None
            if count != 1:
                rep.error(clause, "sound descriptor with Channel Count %s, the profile writes one channel per track" % count)
                break

    for kind, items in sound:
        raw = items.get(0x3D03)
        if _rate(raw) != "48000/1":
            rep.error(clause, "Audio Sampling Rate %s, every profile takes 48000/1" % _rate(raw))
            break

    if profile["bits24"]:
        # Generic Sound and Wave Audio descriptors are PCM. An AES3 descriptor is PCM unless its first channel status
        # byte marks non-audio (bit 1, as raw2bmx --aes3-non-audio writes it: Dolby E carries its own word length, 20
        # bits in the RTVE masters, and is not held to 24).
        pcm = [items for kind, items in sound if kind in (0x42, 0x48) or (kind == 0x47 and not _non_audio(items))]
        if not pcm:
            rep.info(clause, "no PCM sound descriptor: 24-bit PCM not compared")
        for items in pcm:
            raw = items.get(0x3D01)
            bits = struct.unpack(">I", raw)[0] if raw is not None and len(raw) == 4 else None
            if bits != 24:
                rep.error(clause, "Quantization Bits %s in a PCM track, the profile needs 24" % bits)
                break

    if profile["rates"] is not None:
        rates = {_rate(items.get(0x3001)) for items in pictures} - {None}
        if not rates:
            rep.error(clause, "no picture descriptor with a valid Sample Rate (3001h): the profile takes %s" % " or ".join(profile["rates"]))
        for rate in sorted(rates):
            if rate not in profile["rates"]:
                rep.error(clause, "edit rate %s, the profile takes %s" % (rate, " or ".join(profile["rates"])))

    if profile["colour"] is not None:
        for items in pictures:
            for tag, (what, expected) in COLOURS[profile["colour"]].items():
                value = items.get(tag)
                if value is None or len(value) != 16:
                    rep.error(clause, "picture descriptor has no %s (%04Xh), the profile needs %s" % (what, tag, profile["colour"]))
                elif bytes(value[8:]).hex() not in ((expected,) if isinstance(expected, str) else expected):
                    rep.error(clause, "%s %s, the profile needs %s (%s)" % (
                        what, bytes(value).hex(), profile["colour"], expected if isinstance(expected, str) else " or ".join(expected)))

    _check_picture(rep, clause, profile, pictures, sets)


def _check_as11_x1_sound(rep, clause, sound):
    """AMWA AS-11 X1: Wave Audio descriptors only, one per soundfield group, with the Channel Assignment (3D32h) of a layout
    mode, the same on every track, and no Electro-Spatial Formulation (3D05h). The MCA labels are checked against ST 377-4
    elsewhere (mxf_mca.py)."""
    if any(kind != 0x48 for kind, _items in sound):
        rep.error(clause, "a sound descriptor is not a Wave Audio Essence Descriptor")
    if any(0x3D05 in items for _kind, items in sound):
        rep.error(clause, "a sound descriptor has an Electro-Spatial Formulation (3D05h)")
    layouts = {bytes(items.get(0x3D32, b"")[8:]).hex() for _kind, items in sound}
    if len(layouts) > 1:
        rep.error(clause, "the sound tracks have different Channel Assignments (3D32h)")
    for layout in sorted(layouts):
        if layout not in AS11_LAYOUT_MODES:
            rep.error(clause, "Channel Assignment (3D32h) %s, the profile takes audio layout mode 0 or 1" % (layout or "absent"))


def _tracks_allowed(count, allowed):
    """Entries are a track count, or N+ for at least N tracks (RTVE audio description: tracks 1 and 2 at least)."""
    for entry in allowed:
        if entry.endswith("+"):
            if count >= int(entry[:-1]):
                return True
        elif count == int(entry):
            return True
    return False


def _u32(items, tag):
    raw = items.get(tag)
    return struct.unpack(">I", raw)[0] if raw is not None and len(raw) == 4 else None


def _check_picture(rep, clause, profile, pictures, sets):
    """Optional columns: picture size, scan, chroma, video bit depth and the Timecode Component."""
    if profile.get("size") is not None:
        width, height = (int(v) for v in profile["size"].split("x"))
        for items in pictures:
            # ST 377-1 G.2.7: the heights are those of a field for SEPARATE_FIELDS (layout 1), of the frame otherwise. The
            # Stored Height of MPEG-2 is that of whole macroblocks (RDD 9 Annex B: 544 for 1080i, 1088 for 1080p) and
            # the Display Height states the picture.
            raw = items.get(0x320C)
            fields = 2 if raw is not None and len(raw) == 1 and raw[0] == 1 else 1
            expected_h = height // fields
            coded_h = (height + 15) // 16 * 16 // fields
            stored = (_u32(items, 0x3203), _u32(items, 0x3202))
            display = (_u32(items, 0x3209), _u32(items, 0x3208))
            if stored not in ((width, expected_h), (width, coded_h)):
                rep.error(clause, "picture stored size %s, the profile takes %dx%d (stored height is the field height for separate fields)" % (
                    "%sx%s" % stored if None not in stored else "absent", width, expected_h))
            elif display != (width, expected_h) and (display != (None, None) or stored[1] != expected_h):
                rep.error(clause, "picture display size %s, the profile takes %dx%d (display height is the field height for separate fields)" % (
                    "%sx%s" % display if None not in display else "absent", width, expected_h))
    if profile.get("scan") is not None:
        for items in pictures:
            raw = items.get(0x320C)
            layout = raw[0] if raw is not None and len(raw) == 1 else None
            if layout != SCAN_LAYOUTS[profile["scan"]]:
                rep.error(clause, "Frame Layout %s, the profile takes %s (%s)" % (
                    layout, profile["scan"], "progressive" if profile["scan"] == "p" else "interlaced"))
    if profile.get("chroma") is not None:
        for items in pictures:
            h, v = _u32(items, 0x3302), _u32(items, 0x3308)
            if (h, v) not in [CHROMA_SUBSAMPLING[c] for c in profile["chroma"]]:
                rep.error(clause, "chroma subsampling %s:%s, the profile takes %s" % (
                    h, v, " or ".join(profile["chroma"])))
    if profile.get("video_bits") is not None:
        for items in pictures:
            bits = _u32(items, 0x3301)
            if bits not in profile["video_bits"]:
                rep.error(clause, "Component Depth %s, the profile takes %s" % (
                    bits, " or ".join(str(b) for b in profile["video_bits"])))
    if profile.get("tc_start") is not None:
        starts = [items for kind, items in sets if kind == KIND_TIMECODE and 0x1501 in items]
        for items in starts:
            value = int.from_bytes(items[0x1501], "big") if len(items[0x1501]) == 8 else None
            if value != profile["tc_start"]:
                rep.error(clause, "Start Timecode %s frames, the profile takes %d (00:00:00:00)" % (value, profile["tc_start"]))
    if profile.get("dolbye_bits") is not None:
        for kind, items in sets:
            if kind not in SOUND_KINDS:
                continue
            if kind == 0x47 and _non_audio(items):
                bits = _channel_status_bits(items)
                if bits != profile["dolbye_bits"]:
                    rep.error(clause, "Dolby E (non-audio AES3) channel status word length %s, the profile takes %d" % (bits, profile["dolbye_bits"]))
    if profile.get("tc_track") is not None:
        found = any(kind == KIND_TIMECODE for kind, _items in sets)
        if found != profile["tc_track"]:
            rep.error(clause, "%s Timecode Component in the file, the profile %s one" % (
                "no" if not found else "a", "requires" if profile["tc_track"] else "forbids"))


def _channel_status_bits(items):
    """Word length of the first FixedChannelStatusData entry: byte 2 bits 0-2 give the maximum (20 or 24 bits), bits 3-5
    the length below it (EBU Tech 3250), or None. The Quantization Bits item (3D01h) is that of the container words, 24
    in RDD 9 HD422 (Annex B), and does not state the length of the data."""
    value = items[0x3D11][8 + 2]
    longest = {0b000: 20, 0b010: 20, 0b100: 24}.get(value & 7)
    below = {0b101: 0, 0b001: 4, 0b110: 3, 0b010: 2, 0b100: 1}.get(value >> 3 & 7)
    return None if longest is None or below is None else longest - below


def _non_audio(items):
    """True when the AES3 descriptor's FixedChannelStatusData (3D11h, ST 382 Table 5: array of 24-byte entries) marks the
    first channel as non-audio (byte 0, bit 1)."""
    raw = items.get(0x3D11)
    if raw is None or len(raw) < 8 + 24:
        return False
    count, size = struct.unpack(">II", raw[:8])
    return count > 0 and size == 24 and bool(raw[8] & 0x02)
