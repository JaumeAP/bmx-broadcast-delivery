# Broadcaster profiles

The MXF side of each broadcaster master: the container and video the script writes, the frame rate and timecode, the
track count, which tracks are marked as AES3 non-audio, and the `dolby_e_delivery.sh` command line. The `wrap`
commands run from the root of this repository.

| File | Master |
|---|---|
| `RTVE/rtve-hd.json` | RTVE HD emission master, 8 tracks (technical specification of 07/07/2026, section 1); `marks` per audio variant |
| `RTVE/rtve-uhd.json` | RTVE UHD HDR emission master, 16 tracks (section 2) |

The RTVE profiles `rtve-ad`, `rtve-promo` and `rtve-promo-uhd` are defined only in `../profiles.tsv`; they have no JSON file. `rtve-ad` is the MXF of
the signed video (section 24), not the audio description, which is a Broadcast Wave file (section 23).

The Dolby E side (encoding, Dolby E metadata, what each track holds, and the alignment check) is out of scope here.
Profiles that are only Dolby E metadata, such as the 3Cat genres, have no MXF side and are not kept here.
