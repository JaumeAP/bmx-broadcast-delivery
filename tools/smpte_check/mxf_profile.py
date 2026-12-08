"""Delivery profile check: --profile NAME.

The profile table meta/dolby_e_delivery/profiles.tsv is shared with the writer (dolby_e_delivery.sh). The checker
reads from the MXF metadata what the table states: clip type, audio track count, edit rate, sample rate, quantization
bits, KAG and colour (primaries, transfer characteristic, coding equations). A profile result means "consistent with the profile as the checker reads it", never a certificate of
the broadcaster's specification: rules the table does not hold (Dolby E tracks, timecode, loudness) are not
checked.
"""

import os
import struct

# Descriptor kinds: 0x42 Generic Sound, 0x47 AES3 Audio, 0x48 Wave Audio; 0x28 CDCI, 0x29 RGBA, 0x51 MPEG Video.
SOUND_KINDS = (0x42, 0x47, 0x48)
PICTURE_KINDS = (0x28, 0x29, 0x51)
OP1A_PREFIX = b"\x01\x01"
COLUMNS = ("profile", "clip", "channels", "rates", "bits24", "kag", "colour")
# Picture descriptor Items 3219h Color Primaries, 3210h Transfer Characteristic, 321Ah Coding Equations: bytes 9 to 16 of the UL
COLOURS = {
    "bt709": {0x3219: ("Color Primaries", "0401010103030000"), 0x3210: ("Transfer Characteristic", "0401010101020000"),
              0x321A: ("Coding Equations", "0401010102020000")},
    "bt2020-hlg": {0x3219: ("Color Primaries", "0401010103040000"), 0x3210: ("Transfer Characteristic", "04010101010b0000"),
                   0x321A: ("Coding Equations", "0401010102060000")},
}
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
            if len(fields) != len(COLUMNS):
                raise ValueError("%s: row with %d columns, expected %d: %r" % (path, len(fields), len(COLUMNS), line))
            if fields[4] not in ("0", "1"):
                raise ValueError("%s: 24-bit column of %s is %r, expected 0 or 1" % (path, fields[0], fields[4]))
            if fields[6] != "*" and fields[6] not in COLOURS:
                raise ValueError("%s: colour column of %s is %r, expected * or one of %s" % (path, fields[0], fields[6], ", ".join(COLOURS)))
            if fields[0] in rows:
                raise ValueError("%s: profile %s twice" % (path, fields[0]))
            rows[fields[0]] = fields
    if name not in rows:
        raise ValueError("unknown profile %r; the table has %s" % (name, ", ".join(rows)))
    row = dict(zip(COLUMNS, rows[name]))
    for key in ("channels", "rates", "kag"):
        row[key] = None if row[key] == "*" else row[key].split(",")
    row["bits24"] = row["bits24"] == "1"
    row["colour"] = None if row["colour"] == "*" else row["colour"]
    return row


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

    if profile["channels"] is not None and str(len(sound)) not in profile["channels"]:
        rep.error(clause, "%d audio tracks, the profile takes %s" % (len(sound), " or ".join(profile["channels"])))
    if not ed2:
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
                elif bytes(value[8:]).hex() != expected:
                    rep.error(clause, "%s %s, the profile needs %s (%s)" % (what, bytes(value).hex(), profile["colour"], expected))


def _non_audio(items):
    """True when the AES3 descriptor's FixedChannelStatusData (3D11h, ST 382 Table 5: array of 24-byte entries) marks the
    first channel as non-audio (byte 0, bit 1)."""
    raw = items.get(0x3D11)
    if raw is None or len(raw) < 8 + 24:
        return False
    count, size = struct.unpack(">II", raw[:8])
    return count > 0 and size == 24 and bool(raw[8] & 0x02)
