# Broadcaster profiles

The MXF side of each broadcaster master: the container and video the script writes, the frame rate and timecode, the
track count, which tracks are marked as AES3 non-audio, and the `dolby_e_delivery.sh` command line. The `wrap`
commands run from the root of this repository.

| File | Master |
|---|---|
| `RTVE/rtve-hd.json` | RTVE HD emission master, 8 tracks (technical specification of 07/07/2026, section 1); `marks` per audio variant |
| `RTVE/rtve-uhd.json` | RTVE UHD HDR emission master, 16 tracks (section 2) |

The Dolby E side (encoding, Dolby E metadata, what each track holds, and the alignment check) is kept in the owner's
Dolby E repository (`JaumeAP/dolby-e`, private), under `docs/standards/<broadcaster>/profiles`; each file here names
its counterpart in `dolbyEProfile`. Profiles that are only Dolby E metadata, such as the 3Cat genres, have no MXF
side and are not kept here.
