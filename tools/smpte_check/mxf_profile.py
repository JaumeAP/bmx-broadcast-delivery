"""Delivery profile check: --profile NAME.

The profile table meta/dolby_e_delivery/profiles.tsv is shared with the writer (dolby_e_delivery.sh). The checker
reads from the MXF metadata what the table states: clip type, audio track count, edit rate, sample rate, quantization
bits and KAG. A profile result means "consistent with the profile as the checker reads it", never a certificate of
the broadcaster's specification: rules the table does not hold (Dolby E tracks, colour, timecode, loudness) are not
checked.
"""

import os
import struct

# Descriptor kinds: 0x42 Generic Sound, 0x47 AES3 Audio, 0x48 Wave Audio; 0x28 CDCI, 0x29 RGBA, 0x51 MPEG Video.
SOUND_KINDS = (0x42, 0x47, 0x48)
PICTURE_KINDS = (0x28, 0x29, 0x51)
OP1A_PREFIX = b"\x01\x01"
COLUMNS = ("profile", "clip", "channels", "rates", "bits24", "kag")
DEFAULT_TABLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "meta", "dolby_e_delivery", "profiles.tsv")


def load_profile(name, path=None):
    """The row of NAME in the table as a dict. Raises ValueError for an unknown profile or a malformed row."""
    path = path or os.environ.get("DOLBY_E_PROFILES") or DEFAULT_TABLE
    names = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or not line.strip():
                continue
            fields = line.rstrip("\n").split("\t")
            if len(fields) != len(COLUMNS):
                raise ValueError("%s: row with %d columns, expected %d: %r" % (path, len(fields), len(COLUMNS), line.rstrip()))
            names.append(fields[0])
            if fields[0] == name:
                row = dict(zip(COLUMNS, fields))
                for key in ("channels", "rates", "kag"):
                    row[key] = None if row[key] == "*" else row[key].split(",")
                row["bits24"] = row["bits24"] == "1"
                return row
    raise ValueError("unknown profile %r; the table has %s" % (name, ", ".join(names)))


def wants_rdd9(profile):
    return profile["clip"] == "rdd9"


def _rate(raw):
    if raw is None or len(raw) != 8:
        return None
    num, den = struct.unpack(">ii", raw)
    return "%d/%d" % (num, den) if den else None


def check_profile(rep, profile, sets, header_op, kags):
    """Compare the metadata with one table row. Every finding has the clause 'profile:NAME'."""
    clause = "profile:%s" % profile["profile"]
    name = profile["profile"]

    if header_op[12:14] != OP1A_PREFIX and profile["clip"] != "ed2":
        rep.error(clause, "%s is an OP1a clip (%s), the file has operational pattern %s" % (name, profile["clip"], header_op.hex(".")))

    if profile["kag"] is not None and [str(k) for k in kags] != profile["kag"]:
        rep.error(clause, "KAG size %s, the profile states %s" % (",".join(str(k) for k in kags), ",".join(profile["kag"])))

    sound = [items for kind, items in sets if kind in SOUND_KINDS]
    pictures = [items for kind, items in sets if kind in PICTURE_KINDS]

    if profile["channels"] is not None:
        # A Multiple Descriptor carries one sound descriptor per track; a descriptor holding several channels counts all.
        total = 0
        for items in sound:
            raw = items.get(0x3D07)
            total += struct.unpack(">I", raw)[0] if raw is not None and len(raw) == 4 else 1
        if str(total) not in profile["channels"]:
            rep.error(clause, "%d audio channels, the profile takes %s" % (total, " or ".join(profile["channels"])))

    for items in sound:
        raw = items.get(0x3D03)
        if raw is not None and len(raw) == 8 and _rate(raw) != "48000/1":
            rep.error(clause, "Audio Sampling Rate %s, every profile takes 48000/1" % _rate(raw))
            break

    if profile["bits24"]:
        # Only Wave Audio descriptors (PCM in Broadcast Wave elements) are held to 24 bits: a track marked as AES3
        # non-audio is an AES3 descriptor that carries the data word length (20 for Dolby E in the RTVE masters).
        for kind, items in sets:
            raw = items.get(0x3D01) if kind == 0x48 else None
            if raw is not None and len(raw) == 4 and struct.unpack(">I", raw)[0] != 24:
                rep.error(clause, "Quantization Bits %d in a PCM track, the profile needs 24" % struct.unpack(">I", raw)[0])
                break

    if profile["rates"] is not None:
        rates = {_rate(items.get(0x3001)) for items in pictures if 0x3001 in items}
        for rate in sorted(r for r in rates if r):
            if rate not in profile["rates"]:
                rep.error(clause, "edit rate %s, the profile takes %s" % (rate, " or ".join(profile["rates"])))
        if not rates and pictures:
            rep.warn(clause, "no Sample Rate (3001h) in the picture descriptor: the edit rate was not compared")

