# Dolby E in MXF deliveries

This fork adds `--aes3-non-audio <bits>` to `raw2bmx` and `bmxtranswrap`: it marks sound tracks as non-PCM data
(SMPTE ST 337, such as a Dolby E carrier) in an AES3 audio descriptor, with a fixed channel status that says
professional, non-audio, 48 kHz and the given word length (16, 20 or 24). It is available for the `op1a` and `rdd9`
clip types. In `raw2bmx` the option applies to the input that follows it, so in a file that mixes PCM and Dolby E
only the Dolby E tracks carry the mark.

The script [meta/dolby_e_delivery](../meta/dolby_e_delivery/README.md) builds both files below (`hd` and `uhd`; `op1a-hd` and `xavc-hd` are the broadcaster profiles in [broadcaster-delivery-profiles.md](broadcaster-delivery-profiles.md); the `ed2` profile writes the two OP-Atom companion files of a Dolby Atmos over Dolby E (ED2) carrier, see the script README)
from a video stream and a multichannel WAVE, and with its `audio` profile a sound-only OP-1A file from the WAVE alone,
to be joined with video later (`bmxtranswrap --group`). Neither the script nor this page assigns tracks: what each
track carries, and which ones are data, is the caller's choice. Track numbers in the examples are placeholders.

This page records what was found when building such files, and the standard behind each rule (see
[Standards](#standards)). The data tracks tested held Dolby E carriers: 24-bit samples whose upper 20 bits hold the
ST 337 bursts.

## The non-audio mark

What `--aes3-non-audio` writes in the AES3 audio descriptor of each marked track:

| Item | Value | Standard |
|---|---|---|
| Essence element type (key byte 15) | `03h` AES3 frame-wrapped (`04h` clip-wrapped) | ST 382 Table 1 |
| Channel Status Mode (`3D10`) | `3` FIXED, one entry per channel | ST 382 9.3.5 Table 4 |
| Fixed Channel Status Data (`3D11`) | 24 bytes per channel, below | ST 382 A.2 Table A.3 |
| Byte 0 | `0x83` locked, `0xA3` unlocked: bit 0 professional, bit 1 non-audio, bits 2-4 `000`, bit 5 the Locked property (`0` locked, the default; `1` with `--locked false`), bits 6-7 `01` 48 kHz (written bit 6 first, so bit 7 is set) | ST 337 6.2 Table 2; ST 382 Table 5; EBU Tech 3250 section 4, Byte 0 table |
| Byte 2 | `0x08` 16 bits, `0x28` 20 bits, `0x2C` 24 bits; bits 6-7 `00` | ST 337 6.2 (word length from the data mode; bits 6-7 `00` required); the numeric values are EBU Tech 3250 section 4, Byte 2 table |
| Bytes 1, 3-22 | `0` | ST 337 6.2: byte 1 bits 0-3 `0000` are required; bytes 3-22 are undefined, recommended `0`; byte 1 bits 4-7 follow AES3-2 and are written `0` |
| Byte 23 | CRCC, x^8 + x^4 + x^3 + x^2 + 1 preset to ones, bit 0 first; never `0x00` | ST 337 6.2; EBU Tech 3250 Byte 23 table and Appendix 1 (polynomial, preset, bit order, worked examples) |

Bits are numbered from the least significant bit of each byte, as ST 382 maps them ("lsb to lsb"). In byte 2, bits
0-2 give the maximum word length (`000` 20 bits, `001` = bit 2 set: 24 bits) and bits 3-5 the length within it
(`100` = bit 3: 16 of 20; `101` = bits 3 and 5: 20 of 20 or 24 of 24). The CRCC matches both worked examples of EBU
Tech 3250 Appendix 1.

The reader (`MXFSoundTrackInfo::aes3_non_audio`) takes the mark from the first fixed channel status of an AES3
audio descriptor when byte 0 has professional use and non-audio set, and decodes byte 2 as above.

The Sound Essence Compression item (`3D06`) is not written by `--aes3-non-audio`. ST 382 7.2.1 asks for a label
from the Labels Register for non-PCM sound essence, so `raw2bmx --sound-coding <ul>` sets it on the following input,
e.g. `urn:smpte:ul:060e2b34.04010101.04020202.03021c00` (`DolbyECompressedAudio`, SMPTE Labels Register). It is
written in OP-1A only: RDD 9 section 7 describes sound without that property (uncompressed by default; RDD 32
Table 6 and Table B.1 list it with the uncompressed label), so an RDD 9 clip ignores the option with a warning, except with `--ard-zdf-hdf` (ARD_ZDF_HDF01a lists the
Dolby E label), and `bmxtranswrap` does not copy the label. Which
label, if any, a delivery needs is for its specification to say; bmx readers do not depend on it.

## HD: XDCAM HD422 in RDD 9 (OP1a)

```sh
raw2bmx -t rdd9 -f RATE -o out.mxf \
    --mpeg2lg_422p_hl_1080i video.m2v \
    --wave pcm.wav \
    --aes3-non-audio 20 --wave data.wav
```

* RDD 9 takes 2, 4 or 8 audio tracks (RDD 9 5.4.1.1). With 16 tracks `bmxtranswrap -t rdd9` warns
  `There are 16 audio tracks; RDD9 requires 2, 4, or 8 audio tracks`.
* RDD 9 writes every audio track as an AES3 frame-wrapped element (RDD 9 Table 3, Annex B.1); only the tracks after
  `--aes3-non-audio` are marked non-audio. Unmarked tracks keep bmx's RDD 9 channel status (`0x85`, Channel Status
  Mode `1` MINIMUM, as RDD 9 Annex C Table C.2 shows).
* RDD 9 HD422 at 1920x1080 runs at 23.98p, 25p, 29.97p, 50i or 59.94i (RDD 9 Annex C Table C.1). The `hd` profile
  writes the 1080i picture type, which `raw2bmx` takes at 25 and 30000/1001 only, so `-f` is 25 or 30000/1001; 23.98p
  needs the 1080p type, which the profile does not select.
* The audio is trimmed to the video duration. The last Dolby E frame is dropped when the carrier is one frame
  longer than the video; a decoder then holds back the end of the preceding frame (the last 71 samples in a
  test at 25 fps).
* `raw2bmx -t rdd9` refuses a clip with no sound track (`Require at least 1 sound track`).

## Marking some tracks of one multichannel WAVE

`--aes3-non-audio` marks a whole input. When PCM and data channels share one N-channel WAVE, the same file is given
twice, once plain and once after `--aes3-non-audio`, and `--track-map` takes each output track from the right copy.
Input channels are numbered from 0 across all inputs in order, so track k (1-based) comes from channel `k - 1` of
the first copy when it is PCM and from channel `N + k - 1` of the second copy when it is data. For example, with
N = 4 and tracks 3 and 4 as data:

```sh
raw2bmx -t op1a -f RATE -o out.mxf \
    --track-map '0;1;6;7' \
    --avc_high_422_intra video.h264 \
    --wave audio.wav \
    --aes3-non-audio 20 --wave audio.wav
```

`--dump-track-map` prints the mapping. In OP1a the marked tracks are AES3 elements (element type `0x03`) and the
others BWF (`0x01`), unless `--aes-3` makes every track an AES3 element. The same was checked with 16 tracks; `mxf2raw -i` reports no warning.

## Frame rates of the data and the video

The delivery script (`-e`) accepts a Dolby E data rate equal to the video rate (1:1), or half of it for 50p, 59.94p
and 60p (2:1): 23.976, 24, 25, 29.97 and 30 at 1:1; 25, 29.97 and 30 at 2:1; 48p and 47.952p are refused.
`raw2bmx -f` takes the video rate and the data keeps its own rate inside the file. The Dolby E side of these
rules (RDD 33 and RDD 19 tables, samples per frame, the 29.97 sequence, what was checked with real carriers) is out
of scope here.

## UHD: OP1a with AVC High 4:2:2 Intra (XAVC Intra class)

* `raw2bmx -t op1a --aes-3 --kag-size-512 --system-item --avc_high_422_intra` wraps the video; audio tracks follow
  (RDD 32 B.1 asks for two or more AES3 frame-wrapped sound elements). The options give the RDD 32 structure: KAG 512
  (7.1 Table 7, B.1) and a CP system item in every content package (5.2, 5.3.2, B.1), and every audio track an AES3
  element.
* RDD 32 Annex B lists Channel Status Mode and Fixed Channel Status Data on every AES3 descriptor (Table B.1; the
  values are shown in Annex D Table D.8). With `--aes-3`,
  PCM tracks get Channel Status Mode `1` MINIMUM and byte 0 `0x85`, as RDD 9 does; marked tracks get the ST 337
  non-audio status (`3` FIXED, `0x83`).
* The index table follows the essence in a body partition of its own (RDD 32 7.3.2), and the file ends with a
  random index pack.
* `--avc_high_422_intra` alone gives a VBE index, the layout of XAVC Intra VBR and Long GOP (RDD 32 7.3.1.3 and 7.3.2.1 name VBE for them; 7.4.2 gives the index values).
* `--xavc-intra-cbg <size>` writes XAVC Intra CBG (RDD 32 7.3.1.1, 7.4.2), for AVC High 10 or High 4:2:2 Intra
  video in OP-1A:
  * the slice data of each frame is padded with a filler data NAL unit (H.264 7.3.2.7: start code, NAL header `0x0C`, `0xFF`
    bytes, `0x80`; Annex B `trailing_zero_8bits` when the gap is under 6 bytes) to `<size>`, the coded
    frame size of the operating point (RDD 32 Tables C.2 and C.3, e.g. `1250304` for 4K Class 300 and `1999872` for
    4K Class 480); a frame with more slice data stops the wrap;
  * the coded frame size is the slice data and the padding (RDD 32 C.1.1, Note). The access unit delimiter, the parameter
    sets and the SEI are not counted: they get the space of those of the first frame, rounded up to 512 bytes, and a
    later frame that needs more stops the wrap. An x264 Class 300 picture element has 9728 + 1250304 bytes;
  * the index table and the essence go in the header partition, with no body partition;
  * one CBE index segment with Index Start Position and Index Duration `0`, the Edit Unit Byte Count, Slice Count
    `0` and an empty Index Entry Array, in a 512-byte index;
  * without HRD parameters in the SPS, AVC Maximum Bitrate is the coded frame size x the rounded frame rate x 8
    (RDD 32 Table D.4 note).
  Checked with x264 `avcintra-class` video, 4K 50p Class 300, 1080p50 Class 100 and 1080i50 Class 200: the decoded frames equal those of the input stream and `mxf2raw -i` reads
  the file. A real XAVC Intra CBG file from a Sony device has not been compared: none was available.
* The system item follows RDD 32 5.3.3 (SMPTE ST 385, ST 326):
  * a 57-byte System Metadata Pack with bitmap `0x5C` (`0x5E` when a data item is recorded), the content package
    rate, a continuity count that keeps rising and returns to 0 after FFFFh, the `MultipleWrappings` label of the
    Multiple Descriptor, a blank (zero) Creation Date, and the timecode in the User Date (CP tag `0x81`);
  * at 50p and 59.94p the timecode runs at half the frame rate (RDD 32 5.3.3), and the field mark is set on the second
    frame of each pair (the polarity is ST 12-1 12.1, Table 7 gives the bit);
  * the Package Metadata Set holds one block, the Body UMID (RDD 32 5.3.4): CP tag `0x83`, length 64, an extended
    UMID. That its basic part is the material package UMID with the length byte `0x33` (SMPTE ST 330), followed by a
    zero Source Pack, is not in RDD 32: SMPTE ER 0998 4.5.3.3 recommends the material package UMID as the basic part
    and allows a zero Source Pack;
  * the whole item fills one KAG of 512 bytes.
* A Dolby E carrier keeps its own frame rate inside a file of twice that rate (see the table above). Wrapping from
  WAVE with `raw2bmx` and joining an audio-only MXF file with `bmxtranswrap --group` both work.
* `raw2bmx` warns `AVC support is work-in-progress`.

## Re-wrapping MXF files: bmxtranswrap

`bmxtranswrap` joins an audio-only MXF file that already carries AES3 non-audio tracks with a video MXF file
(`bmxtranswrap -t op1a --group video.mxf audio.mxf`, or `-t rdd9`):

* A track keeps the non-audio mark of its input, with the word length its channel status states, in OP-1A and
  RDD 9 output. Other clip types cannot carry it: the track is written as PCM and a warning says so.
* `--aes3-non-audio <16|20|24>` marks every output sound track instead (OP-1A and RDD 9 only; refused otherwise).
* Video at twice the sound edit rate (50p with 25 fps sound, 59.94p with 29.97, 60p with 30): the group runs at the video rate and each sound frame is split into two edit units following the
  48 kHz sample sequence of the video rate (960 at 50p; 801, 801, 800, 801, 801 at 59.94p, which pairs back into
  1602, 1601, ...). This applies when every member at the lower rate holds only frame-wrapped 48 kHz PCM sound and
  every other member runs at one rate that is an integer multiple of it; otherwise the group keeps the lowest
  member rate, as upstream does. Before this, the clip took the sound's rate and dropped the video
  (`edit rate 50/1 does not equals clip edit rate 25/1`).
* Inputs whose start timecodes differ need `--group`, otherwise it stops with
  `Timecode discontinuity between sequence track segments`.

Checked for the split: 8-track OP-1A audio files with a Dolby E pair at 25, 29.97, 30, 24 and 23.976 joined with AVC
Intra video at twice the rate, and the 1:1 pairings at 25 and 29.97: the clip runs at the video rate, the video and
every sound track equal their inputs byte for byte, the Dolby E tracks stay AES3 non-audio, `mxf2raw -i` reports no
warning and the Dolby E decode equals the input's. bmx's own test suite (121 tests, run serially) passes.

Checked: a 16-track OP-1A audio file and an 8-track one, each with one Dolby E pair, joined with 25 fps video into
OP-1A and RDD 9 files. The Dolby E tracks keep the non-audio mark and the word length, the PCM tracks stay `0x85`
(RDD 9) or BWF (OP-1A), every extracted track equals its input sample for sample, `mxf2raw -i` reports no warning,
and a Dolby E decoder gives the same output as from the input file.

## Reading the sound back: bmxtranswrap -t wave

A tool that reads WAVE only, such as a Dolby E decoder, gets the sound of an MXF file through
`bmxtranswrap -t wave -o sound.wav input.mxf`: one WAVE channel per sound channel, in track order (a multichannel
track gives its channels in order), at the tracks' word length. Picture and data tracks are left out. The WAVE cannot
carry the non-audio mark, so a marked track is written as PCM with a warning; the decoder finds the pair carrying
Dolby E in the samples. `mxf2raw -i` lists each track's index with its `aes3_non_audio` word length and
`sound_coding` label, and `--disable-tracks`, an input option given before the file, leaves tracks out by that
index, so only the data pair is extracted: in an RDD 9 file with the picture as track 0, PCM as tracks 1-2 and the
marked pair as 3-4, `bmxtranswrap -t wave -o pair.wav --disable-tracks 1,2 input.mxf` writes a two-channel WAVE of
tracks 3 and 4.

Checked: every WAVE channel equals its track's samples byte for byte for frame-wrapped OP-1A mono tracks at 16 and 24
bits, a four-channel track, clip-wrapped OP-1A, an RDD 9 file with MPEG-2 video and two marked tracks, and
single-track OP-Atom files (SMPTE ST 390, as `raw2bmx --opatom` writes and the Dolby E encoder's own writer), where a
Dolby E pair's channels equal the WAVE carrier they were wrapped from.

The WAVE is a complete copy of the sound; a tool that must not stage it reads the MXF file in place.

## Checks

* `mxf2raw -i out.mxf` lists each track's `track_number`: `0x1610 03 nn` for AES3 elements, `0x1610 01 nn` for BWF
  ones (the third byte is the element type).
* `mxf2raw --ess-out prefix out.mxf` extracts each track's samples; a Dolby E track extracted this way holds the
  carrier as written.
* `MXFDump` shows `ChannelStatusMode` and `FixedChannelStatusData` of each AES3 descriptor.

## RTVE delivery specification

RTVE's "Entrega de materiales en RTVE - Especificaciones técnicas" (07/07/2026, 19 pages) sets the rules for
masters delivered to RTVE. The `rtve-hd` and `rtve-uhd` profiles of the delivery script cover its emission masters
(section 1 for HD, section 2 for UHD); the other RTVE profiles cover the deliveries below the masters in this table; `hd -R` and `uhd -R` write the same files without the RTVE track and rate
checks. Status of each rule against bmx:

| RTVE rule | Section | Status in bmx |
|---|---|---|
| HD master: OP1a, XDCAM HD422 at 50 Mbps, 1920x1080, 25 fps interlaced, 4:2:2, at least 8 bits | 1.1, 1.2 | `hd` profile (RDD 9, `mpeg2lg_422p_hl_1080i`); the script does not check the bit rate, `mxf_smpte_check.py --profile rtve-hd` does |
| Audio: PCM 24 bits, 48 kHz | 1.3, 2.3 | Checked by the script from the WAVE header: 48 kHz for every profile, 24 bits with `-R`, `rtve-hd` and `rtve-uhd` |
| Dolby E frames at 20 bits | 1.3, 2.3 | `-b 20`; required by `rtve-hd` and `rtve-uhd` |
| Dolby E at the video frame rate, no delay | 1.3, 2.3 | HD: 25 in 25 (1:1). UHD at 50p: Dolby E has no 50 fps rate (SMPTE RDD 33 Table 2), so it runs at 25, one Dolby E frame per two pictures (RDD 33 Table 4, RDD 19); `rtve-hd` and `rtve-uhd` require `-e 25`. The script refuses `-e` above 30. Professional practice, backed by RDD 33 and RDD 19: with 50, 59.94 and 60 video, Dolby E always runs at half the video rate; the RTVE text does not say it. The burst alignment itself is the encoder's; `mxf_smpte_check.py --profile` checks it in the finished file |
| HD audio: 8 tracks even if some are empty; 1-2 Castilian Lt/Rt (PCM); 3-4 Original or Soundtrack Lt/Rt (PCM), or the co-official 2+2+2+2 (Dolby E); 5-6 Castilian Dolby E; 7-8 Original or Soundtrack Dolby E | 1.3 | `rtve-hd` takes exactly 8 tracks and requires one of the two Dolby E layouts: `-m 5-8` or `-m 3-8`. What each track holds is not checked |
| UHD audio: 16 tracks; 1-2 Castilian L/R; 3-4 Dolby E original (5.1+2); 5-14 Dolby Atmos 5.1.4 Castilian (L R C LFE Ls Rs Tfl Tfr Tbl Tbr); 15-16 audio description; PCM 24 bits except the Dolby E pair | 2.3 | `rtve-uhd` takes exactly 16 tracks and requires Dolby E on 3-4 (`-m 3-4`). The Atmos bed is 10 PCM tracks, written as any other PCM track; no ADM, IAB or object metadata is asked for or written. What each track holds is not checked |
| Immersive audio "in Dolby Atmos" | 2 | Met by the 5.1.4 channel bed of 2.3, carried as PCM. A 5.1.4 soundtrack for dubbing (section 31) is a separate 24-bit WAVE (`rtve-com-wav`) |
| Loudness -23 LUFS ±1 LU, Maximum Permitted True Peak Level -1 dBTP, measured per EBU R128 and EBU Tech 3341 | 1.3, 2.3 | The script does not check it; `mxf_smpte_check.py` measures the PCM mixes that `--loudness` or the profile table names ([standards_layers.md](standards_layers.md)), not the sound inside Dolby E. RTVE prints the true peak as "1 dBTP" without a sign (pages 2-4, 6-7); it is read as -1 dBTP: professional practice, the maximum of EBU R 128, and what the 3Cat guide writes. RTVE asks ±1 LU for every programme; R 128 (2023) keeps that tolerance only where the target level is not achievable in practice, such as live programmes, so RTVE's wording follows an earlier R 128 edition. Neither edition is named |
| Dolby E metadata: dynamic range profile for RF, downmix Lo/Ro, Surround Phase Shift Disabled, LFE present; SMPTE timecode inside the Dolby E, synchronous with the audio; for the co-official 2+2+2+2, the language of each pair in the metadata (pair 1 Catalan, 2 Galician, 3 Basque, 4 Valencian; a missing language leaves its pair silent) | 1.3, 2.3 | Not written: bmx does not set Dolby E metadata; the caller's encoder does. The checker reads it with an external reader ([dolby_e_reader.md](dolby_e_reader.md)) |
| HD colorimetry: ITU-R BT.709 colour space | 1.2, 12.1.1 | Written with `-R`: the script passes BT.709 primaries, coding equations and transfer to `raw2bmx`, and `mxf_smpte_check.py --profile` compares them in the file. The picture itself is not checked |
| UHD colorimetry and HDR: ITU-R BT.2020 colour space, ITU-R BT.2100 HLG, HLG curve per BBC White Paper 309, exposure levels per ITU-R BT.2390-8 and BT.2408 | 2.1 (12.1.2 repeats the picture format, 4:2:2 or 4:4:4, BT.2020, 10 bits, OP1a and XAVC Intra 300, not HLG, BT.2100 or the timecode) | With `-R` on `uhd` the script passes BT.2020 primaries and coding equations and the HLG transfer to `raw2bmx`. The HLG curve, the exposure levels and the picture itself are not checked; the video input must already meet them |
| Black of 2 s before the first image when the sound is Dolby E 5.1 | 1.1 | Not added: the video input must carry it |
| Timecode starts at 00:00:00:00 | 1.1, 2.1 | Default of the script (`-t`); `rtve-hd` and `rtve-uhd` refuse any other start |
| HD: 25 frames, interlaced | 1.2 | `rtve-hd` refuses any other rate (`hd` also takes 23.98 and 29.97) |
| UHD: 3840x2160, 50 fps, YCrCb 4:2:2 or 4:4:4, BT.2020, HLG, at least 10 bits | 2.1 | `rtve-uhd` refuses any rate but 50 and writes BT.2020 and HLG (AVC High 4:2:2 Intra); the picture size, bit depth and picture must already meet these values |
| UHD: XAVC Intra 300 or XAVC Long GOP 200 in `.mxf`, or ProRes in `.mov` | 2.2 | `rtve-uhd` writes XAVC Intra. Without `-g`, as in the profile's `wrap` command and the README example, the index is VBE (Intra VBR); `-g 1250304` writes Class 300 CBG. RTVE does not say whether Class 300 must be CBG: 2.2 and 12.1.2 name only XAVC Intra 300. `-G` takes XAVC Long GOP 200 video instead, the RTVE executive producer's choice. ProRes in `.mov` is not written by the script |
| Promos: HD as the master, UHD in XAVC Intra 300 only; stereo PCM, 24 bits. Trailers, screening copy and making of in `.mxf`: XDCAM HD 50 PAL 4:2:2 | 12, 28, 29, 35, 36 | `rtve-promo` and `rtve-promo-uhd`, PCM only. The `.mp4` versions are not written |
| Audio description: Broadcast Wave, PCM 16 bits, 48 kHz, mono | 23 | `rtve-ad` (`raw2bmx -t wave`); a WAVE that is not mono and 16-bit is refused, not converted |
| Signed video: XDCAM HD422 as the HD master, programme sound on tracks 1-2, timecode track starting with the programme's | 24 | `rtve-signed`, PCM only |
| Commercial master: the video of the emission masters, 16 PCM tracks in one of two layouts set by the contract, and a 5.1.4 soundtrack for dubbing as a 24-bit WAVE | 31 | `rtve-com-hd`, `rtve-com-uhd` (also with `-G`) and `rtve-com-wav`. Which layout, and what each track holds, is not checked |
| Textless material after 10 s of black | 1.1 | Not added: the video input must carry it |
| File names: `Title_Year_MATERIAL`, no accents, spaces, punctuation or ñ | 1.4, 2.4 | The script accepts any name in `-o`; the checker warns when the profile table names the last part (column "file name") |

Items outside bmx: subtitles (EBU-STL), `.mp4` and `.mov` files, images, press material and documents.

## Standards

| Document | Used for |
|---|---|
| SMPTE ST 337:2015 Format for Non-PCM Audio and Data in an AES3 Serial Digital Audio Interface | 6.2 channel status of non-PCM data (byte 0, byte 2, CRCC); 7.4 no burst placement rule of its own |
| SMPTE ST 338 Format for Non-PCM Audio and Data in AES3 — Data Types | data type 28 Dolby E, referring to RDD 33 |
| SMPTE RDD 33:2015 Dolby E data in ST 337 | Table 2 standard repetition rate (AES3 frames) for each frame rate; 4.3 data type 28; 4.9 repetition rate and the 29.97 sequence; 4.11 Table 4 video formats and burst alignment, including 50p/59.94p/60p |
| SMPTE RDD 19:2011 Dolby E with video above 30 Hz | 3, 5, 6, Table 1: Dolby E at 25/29.97/30 with video at 50/59.94/60 Hz, one Dolby E block per two pictures (implicit in 3 and Figure 1; literal in 9 item 4.2, which is about MPEG transport streams) |
| SMPTE ST 2051:2014 Two-frame marker | the generic Fr/2 rule for non-PCM data at 48(/1.001), 50 and 60(/1.001) Hz |
| SMPTE ST 382:2023 Mapping AES3 and Broadcast Wave Audio into the MXF Generic Container | Table 1 element types; 6.2 audio sample sequences (the 29.97 pattern; the 59.94 split is derived in bmx); 7.2.1 Sound Essence Compression (its tag 3D06 is in ST 377-1 F.5); 9.3.5 Tables 4 and 5 channel status mapping; A.2 Table A.3 descriptor items |
| SMPTE RDD 9:2013 MXF Interoperability Specification of Sony MPEG Long GOP Products | 5.4.1.1 audio track count; Table 3 and Annex B.1 AES3 elements; Annex C video formats and rates |
| SMPTE ST 377-1:2019 MXF File Format, ST 378:2004 Operational Pattern 1a | operational pattern labels, partitions, index tables |
| EBU Tech 3250 Specification of the digital audio interface (AES/EBU) | channel status byte 0 and byte 2 coding; Appendix 1 CRCC with worked examples (the AES3 text itself is not freely available) |
| SMPTE ST 12-1:2014 Time and Control Code | drop-frame counting of 30-frame timecode (5.2.2, 6.2); field mark flag (Table 7, 10.2.4) and its polarity (12.1) |
| SMPTE 274M (cited in RTVE §1.2, §12.1.1) 1920x1080 HD video | Referenced by RTVE for the HD master picture format; bmx does not check it |
| ITU-R BT.709 (cited as "ITU-709" in RTVE §1.2, §12.1.1) | HD colour space; the delivery script writes its labels with `-R` (and always for `xavc-hd`); the picture is not checked |
| ITU-R BT.2020 (cited as "ITU-2020" in RTVE §2.1, §12.1.2) | UHD colour space; the delivery script writes its primaries and coding equations with `-R` on `uhd`; the picture is not checked |
| ITU-R BT.2100 | HDR colour and HLG reference for UHD; referenced by RTVE §2.1; the HLG transfer label is written with `-R` on `uhd`, the rest is not checked |
| ITU-R BT.2390-8 and ITU-R BT.2408 | HDR exposure levels for production; referenced by RTVE §2.1, not checked by bmx |
| BBC White Paper 309 | HLG transfer curve for UHD delivery; referenced by RTVE §2.1; the HLG transfer label is written with `-R` on `uhd`, the curve is not checked |
| EBU R128 and EBU Tech 3341 | Loudness measurement (-23 LUFS, -1 dBTP; RTVE prints "1 dBTP"); referenced by RTVE §1.3, §2.3, measured by `bmxloudness` |
| EBU TECH 3264 | EBU-STL subtitle file format; referenced by RTVE §22, outside bmx |
| UNE 153010 | Subtitling norm; referenced by RTVE §22, outside bmx |
| UNE 153020 | Audio description norm; referenced by RTVE §23, outside bmx |
| Dolby Atmos 5.1.4 audio layout | Immersive audio track layout in RTVE §2.3 and §31: a 10-channel bed carried as PCM tracks 5-14 of `rtve-uhd`; bmx writes no Atmos metadata and RTVE asks for none |
