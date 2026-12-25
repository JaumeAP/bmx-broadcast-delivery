# Broadcaster delivery profiles

This page maps the MXF delivery specifications of several broadcasters to the profiles of the Dolby E delivery
script (`meta/dolby_e_delivery`). It is a summary written for this repository: it quotes no specification text. The
specifications belong to their publishers and are not copied here. For each
requirement, the code that applies it, the test that checks it and the gaps, see
[requirements-matrix.md](requirements-matrix.md).

Each row gives the rule that matters for the MXF file, whether the script meets it, and what is left to the caller or
to a later change. The checks cover what the script can see: the container, the WAVE header, the track count, the frame
rate and the colour flags. The script does not see the picture content, the loudness, or the Dolby E metadata.

## Profiles

| Profile | Clip and video | Audio | Colour metadata |
|---|---|---|---|
| `hd` | `rdd9`: XDCAM HD422, MPEG-2 422P@HL 1080i, OP1a | 2, 4 or 8 tracks (RDD 9); 48 kHz | with `-R` only: BT.709 |
| `op1a-hd` | `op1a`: XDCAM HD422, MPEG-2 422P@HL 1080i, OP1a (not RDD 9) | any number of tracks; 48 kHz, 24 bits | with `-R` only: BT.709 |
| `uhd` | `op1a` with AVC High 4:2:2 Intra (XAVC Intra, RDD 32 structure) | any number of tracks; 48 kHz | with `-R` only: BT.2020, HLG |
| `xavc-hd` | `op1a` with AVC High 4:2:2 Intra 1920x1080 (XAVC HD Intra class 100); CBG 559104 bytes, `-g` overrides | exactly 10 tracks; 48 kHz, 24 bits; 25 or 50 fps | always: BT.709 |
| `ard-hdf` | `rdd9 --ard-zdf-hdf`: XDCAM HD422, MPEG-2 422P@HL 1080i/25 (ARD_ZDF_HDF01a/b) | 8 or 16 tracks; 48 kHz, 24 bits; Dolby E tracks get the profile's channel status and label | always: BT.709, with the Active Format Descriptor (`-F`) |
| `ard-xdf` | `op1a --ard-zdf-xdf`: AVC High 4:2:2 (XAVC Long GOP) 1080p50 (ARD_ZDF_XDF01) | 8 or 16 PCM tracks; 48 kHz, 24 bits | always: BT.709 |
| `as11-dpp` | `as11op1a`: AVC-Intra Class 100 1080i/25 (AMWA AS-11 UK DPP HD) | exactly 4 or 16 PCM tracks; 48 kHz, 24 bits | none |
| `as11-x1` | `as11op1a`: AVC High 4:2:2 Long GOP 3840x2160 at 25 or 50 fps (AMWA AS-11 X1) | one PCM track per soundfield group, from the MCA labels file; 48 kHz, 24 bits | always: BT.2020 with PQ, HLG or SDR transfer (`-T`) |
| `rtve-hd` | `rdd9`: XDCAM HD422, MPEG-2 422P@HL 1080i/25 (RTVE section 1) | exactly 8 tracks; 48 kHz, 24 bits; Dolby E at 20 bits and 25 fps on 5-8 or 3-8; timecode from 00:00:00:00 | always: BT.709 |
| `rtve-uhd` | as `uhd` at 50 fps (RTVE section 2); XAVC Long GOP 200 with `-G` | exactly 16 tracks (5-14 the Dolby Atmos 5.1.4 bed in PCM); 48 kHz, 24 bits; Dolby E at 20 bits and 25 fps on 3-4; timecode from 00:00:00:00 | always: BT.2020, HLG |
| `rtve-signed`, `rtve-promo` | as `rtve-hd` (RTVE 24, signed video; 12.1.1, promos) | 2, 4 or 8 PCM tracks; 48 kHz, 24 bits; signed video from 00:00:00:00 | always: BT.709 |
| `rtve-promo-uhd` | as `uhd` at 50 fps, XAVC Intra 300 (RTVE 12.1.2) | 2 or more PCM tracks; 48 kHz, 24 bits | always: BT.2020, HLG |
| `rtve-com-hd`, `rtve-com-uhd` | `op1a` with the video of `rtve-hd`; as `rtve-uhd` (RTVE 31, commercial master) | exactly 16 PCM tracks; 48 kHz, 24 bits; timecode from 00:00:00:00 | always: BT.709; BT.2020, HLG |
| `rtve-com-wav`, `rtve-ad` | no video, `wave` (RTVE 31, 5.1.4 soundtrack; 23, audio description) | 10 channels, 24 bits; 1 channel, 16 bits; 48 kHz | none |
| `ed2` | no video; two ST 390 OP-Atom files (`op1a --opatom`), `_AES1` and `_AES2` | 4-channel WAVE split in two 2-channel AES3 non-audio pairs; 48 kHz | none |

`ed2` is not a broadcaster profile: it carries Dolby Atmos over Dolby E (ED2). ST 390 allows one essence track per
OP-Atom file, so each AES pair is its own file. The ED2 payload (substream pairing and metadata) is not public: the
script wraps an already-encoded carrier and does not encode it. Verified only with synthetic data: `mxf2raw --info`
shows 2 channels, `aes3_non_audio` and the Dolby E sound coding label in each file, and MediaInfo 26.10 reads each
file as OP-Atom with a Dolby E audio track in clip (AES) wrapping. No specification covers ED2 in MXF, so none
validates the two-file layout.

## Status per broadcaster

| Broadcaster and specification | Profile | What the script checks | What the caller or a later change must supply |
|---|---|---|---|
| CBC Program Delivery, version 8 (January 2026), section 8.4 | `hd` with `-R` | OP1a; XDCAM HD422 (RDD 9); 2, 4 or 8 tracks (RDD 9 limit; CBC asks for stereo, track 1 left and track 2 right, and the script does not enforce exactly 2); 48 kHz; 24-bit WAVE; BT.709 colour; frame rate 25 or 30000/1001 | Pass `-R`: without it the 24-bit check and the BT.709 flags are not applied. The specification accepts 23.976p, 25i, 25p, 29.97p and 29.97i; the script accepts 25 and 30000/1001 only, because the profile writes the 1080i picture type, which has no 23.976 entry. The CBC file rate and bit rate (50 Mbps preferred) are not checked |
| BSkyB Communications specification, version 1.0 | `op1a-hd` | OP1a; 48 kHz; 24-bit WAVE; any track count (12 in the tape layout, with Dolby E on tracks 3-10 marked with `-m 3-10 -b 20 -e 25`) | The Dolby E carrier itself (dialnorm -23 dB, metadata settings of Appendix 4); loudness to EBU R 128 within 2 dB; the SMPTE 436 track carrying the VANC SMPTE 2020 metadata, which `raw2bmx --anc` can write from raw ST 436 data but the script does not pass; the colour metadata is not stated in the converted text |
| TV 2 Denmark technical specifications for delivery, 2024, section 5.2 (1080p50) | `xavc-hd` | OP1a; XAVC HD Intra class 100 (AVC High 4:2:2 Intra) at 1920x1080; BT.709 colour; 48 kHz; 24-bit WAVE; exactly 10 tracks; 25 or 50 fps; CBG 559104 bytes (RDD 32:2017 Table C.2, 1920x1080 Class 100 at 25 and 50 fps; `-g` overrides) | A 2-track delivery: the specification rejects a delivery that is not 2 or 10 tracks, and the script requires 10. Not verified: the package-level timecode tracks the specification requires |
| ARD_ZDF_HDF01a v1.1 (IRT, June 2015) and HDF01b | `ard-hdf` | RDD 9 with `--ard-zdf-hdf`; 25 fps; 8 or 16 tracks; 48 kHz; 24-bit WAVE; BT.709; Channel Status Mode 2 with `85 00 04 ... 60` (PCM) and `83 00 04 ... 39` (Dolby E); the Dolby E label on marked tracks; an Active Format Descriptor of 0, 4, 8 or 9. MediaInfo 26.12 reports an 8-track file with PCM and Dolby E tracks, from a decodable MPEG-2 422P@HL stream, as compliant with its HDF-01a profile (version 1.2, November 2018) | The track allocation of the ARD/ZDF/ORF production guideline (2.4.2); the video bit rate (50 Mbit/s) and GOP rules; HDF01b needs prior agreement with the broadcaster |
| ARD_ZDF_XDF01 (IRT) | `ard-xdf` | OP1a with `--ard-zdf-xdf`; 50 fps; 8 or 16 PCM tracks; 48 kHz; 24-bit WAVE; BT.709 | Not read: the XDF01 document was not available. The rules, 8 or 16 tracks included, come from the source of MediaInfo 26.12 (which names version 1.0, January 2025); a public vendor preset has 8 mono tracks. MediaInfo reports the 8 and 16 track files as compliant. The video stream (bit rate, GOP of at most 24 pictures, 4 slices, SEI messages) is the encoder's |
| AMWA AS-11 UK DPP HD (asked by Channel 4, ITV, Channel 5 and STV; Channel 4 programme delivery version 5.2) | `as11-dpp` | `as11op1a`; AVC-Intra Class 100 1080i/25; 48 kHz; 24-bit WAVE; exactly 4 or 16 tracks; AS-11 Core, UK DPP and segmentation files required; ShimName `UK DPP HD`; no Dolby E tracks | The metadata content and the audio layout against `AudioTrackLayout`; Dolby E metadata in VANC (ST 436), which the script does not pass; the Channel 4 document itself was not read |
| AMWA AS-11 X1 v1.0.0 (UK DPP broadcasters, UHD programmes) | `as11-x1` | `as11op1a`, KAG 1; AVC High 4:2:2 at 25 or 50 fps; partitions of 60 seconds with their index; 4,000,000 bytes of fill after the header metadata; BT.2020 with PQ, HLG or SDR; 48 kHz; 24-bit WAVE; MCA labels with one soundfield group per track, the language on it, and its groups of soundfield groups; layout mode 0 or 1; an XML document with the root element `Programmes_DM` of at most 65535 bytes without a byte-order mark; segmentation; the AS-11 X1 specification labels | The XML against its schema; the video stream (GOP of 2 seconds at most, SPS and PPS in each GOP); Dolby E metadata in VANC, which is optional; the DPP delivery document, which was not read |
| RTVE technical specification of 07/07/2026, sections 1 (HD) and 2 (UHD HDR); 12, 23, 24 and 31 | `rtve-hd`, `rtve-uhd`; the other `rtve-*` profiles above | HD: RDD 9 at 25 fps, 8 tracks, Dolby E on 5-8 or 3-8 at 25. UHD: 50 fps, 16 tracks, Dolby E on 3-4 at 25. Both: 48 kHz, 24-bit WAVE, Dolby E at 20 bits with `-e 25`, timecode from 00:00:00:00, colour metadata (BT.709; BT.2020 and HLG) | Loudness, Dolby E metadata, the 2 s and 10 s blacks, the file name, the video bit rate, the content of each track. ProRes and `.mp4` files are not written. Full rule list in [dolby_e_delivery.md](dolby_e_delivery.md#rtve-delivery-specification) |
| EBU R 123 (audio track allocation for file exchange) | none | Not applicable | Reference only; not read in this revision |

## Verification

The profiles were run with a `raw2bmx` built from this tree (CMake 4.5.1, Release) on synthetic essence from the bmx
test generator `create_test_essence`. The test input is not broadcaster material.

1. `hd`, 2 tracks with `-R`: written, 3 tracks in `mxf2raw --info` (1 picture, 2 sound).
2. `hd`, 12 tracks: refused by the script (RDD 9 takes 2, 4 or 8).
3. `hd`, 8 tracks with tracks 3-8 marked: written, marked tracks show `aes3_non_audio: 20`.
4. `op1a-hd`, 12 tracks with tracks 3-10 marked and `-R`: written, 13 tracks.
5. `op1a-hd` and `xavc-hd` with a 16-bit WAVE: refused.
6. `xavc-hd` with `-g 1`: refused by `raw2bmx` (frame larger than the coded size). With `-g 4000000`: written.
   Without `-g` the script uses 559104 (RDD 32 Table C.2); see item 1 of "What is missing" for what was run.
7. `xavc-hd` with 2 tracks, with 30000/1001 fps, or with a 44.1 kHz WAVE: refused. `hd` and `uhd` with 44.1 kHz:
   refused.
8. `hd` with and without `-R`: `mxf2raw --info` shows the same fields. `mxf2raw` does not print the colour fields, so the
   BT.709 flags are verified only in the `raw2bmx` command line, not in the file.
9. ShellCheck 0.11.0 with `-o all`: no warning.

## What is missing

1. A written-file test of `xavc-hd` with the default 559104 size (TV 2 Denmark). The size comes from RDD 32:2017 Table C.2
   (PDF page 24); the test checks the `raw2bmx` command line only. The bmx test generator's AVC Intra frame is 568832
   bytes, and `raw2bmx` correctly refuses it (`AVC frame size 568832 exceeds the CBG coded frame size 559104`), so a
   written file needs a real XAVC HD Class 100 frame.
2. Dolby E metadata and loudness (BSkyB). These belong to the Dolby E encoder and the programme, not to the script.
3. The SMPTE 436 ancillary track (BSkyB). `raw2bmx --anc` needs raw ST 436 data; the script does not take it.
4. The package timecode tracks (CBC, TV 2 Denmark). The start timecode is set with `-t`; the timecode tracks were not
   confirmed in the file.

## Corrections to earlier notes

1. The TV 2 Denmark 2024 specification uses discrete mono tracks in AES groups. It does not carry Dolby E. An earlier
   search summary had said it puts Dolby E on tracks 3 and 4; that was wrong.
2. The CBC specification's audio requirement is 24-bit linear PCM, not Dolby E. Its `hd` mapping is therefore a stereo
   file with no data tracks.
3. The BSkyB 12-track layout does not need new C++ code: `raw2bmx -t op1a` already writes it. What was missing was the
   `op1a-hd` profile in the script.
