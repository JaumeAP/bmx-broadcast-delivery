# Dolby E delivery script

`dolby_e_delivery.sh` wraps a video elementary stream and a multichannel WAVE into an MXF file with `raw2bmx`: one
mono track per WAVE channel (`as11-x1`: one track per soundfield group), in order, and the tracks named with `-m` marked as AES3 non-audio
(`--aes3-non-audio`), for SMPTE ST 337 data such as Dolby E. The `audio` profile wraps the WAVE alone. The script
assigns nothing: which channel holds what, and which tracks are data, is decided by whoever prepares the WAVE and
calls it.

| Profile | Clip type | Video input | Audio tracks | Colour metadata |
|---|---|---|---|---|
| `hd` | `rdd9` (XDCAM HD422 in MXF OP1a) | `--mpeg2lg_422p_hl_1080i` | 2, 4 or 8 (RDD 9) | with `-R` only: BT.709 |
| `op1a-hd` | `op1a` (XDCAM HD422 in MXF OP1a, not RDD 9) | `--mpeg2lg_422p_hl_1080i` | as many as the WAVE has (BSkyB: 12) | with `-R` only: BT.709 |
| `uhd` | `op1a --aes-3 --kag-size-512 --system-item` (SMPTE RDD 32 structure) | `--avc_high_422_intra` (the XAVC Intra class) | as many as the WAVE has | with `-R` only: BT.2020, HLG |
| `xavc-hd` | `op1a` (XAVC HD Intra, class 100 CBG, 1920x1080) | `--avc_high_422_intra` with CBG 559104 bytes (`-g SIZE` overrides) | exactly 10 (TV 2 Denmark 5.2), 25 or 50 fps | always: BT.709 |
| `ard-hdf` | `rdd9 --ard-zdf-hdf` (ARD_ZDF_HDF01a/b v1.1), 25 fps | `--mpeg2lg_422p_hl_1080i` | 8 (HDF01a) or 16 (HDF01b); marked tracks are Dolby E | always: BT.709 |
| `ard-xdf` | `op1a --ard-zdf-xdf` (ARD_ZDF_XDF01), 50 fps | `--avc_high_422` (XAVC Long GOP 1080p50) | 8 or 16 PCM | always: BT.709 |
| `as11-dpp` | `as11op1a` (AMWA AS-11 UK DPP HD), 25 fps | `--avci100_1080i` (AVC-Intra Class 100, 1080i/25) | 4 or 16 PCM | none |
| `as11-x1` | `as11op1a` (AMWA AS-11 X1), 25 or 50 fps | `--avc_high_422` (Long GOP, 3840x2160) | one per soundfield group of the MCA labels file, PCM | always: BT.2020 with PQ, HLG or SDR (`-T`) |
| `rtve-hd` | `rdd9` (RTVE section 1), 25 fps | `--mpeg2lg_422p_hl_1080i` | 8; Dolby E on 5-8 or 3-8 | always: BT.709 |
| `rtve-uhd` | as `uhd` (RTVE section 2), 50 fps | `--avc_high_422_intra`, or `--avc_high_422` with `-G` | 16; Dolby E on 3-4 | always: BT.2020, HLG |
| `rtve-signed` | `rdd9` (RTVE section 24, signed video), 25 fps | `--mpeg2lg_422p_hl_1080i` | 2, 4 or 8 PCM | always: BT.709 |
| `rtve-promo` | `rdd9` (RTVE 12.1.1, promos; also `.mxf` trailers, screening copy and making of), 25 fps | `--mpeg2lg_422p_hl_1080i` | 2, 4 or 8 PCM | always: BT.709 |
| `rtve-promo-uhd` | as `uhd` (RTVE 12.1.2), 50 fps | `--avc_high_422_intra` | 2 or more, PCM | always: BT.2020, HLG |
| `rtve-com-hd` | `op1a` (RTVE section 31, commercial master), 25 fps | `--mpeg2lg_422p_hl_1080i` | 16 PCM | always: BT.709 |
| `rtve-com-uhd` | as `uhd` (RTVE section 31), 50 fps | `--avc_high_422_intra`, or `--avc_high_422` with `-G` | 16 PCM | always: BT.2020, HLG |
| `rtve-com-wav` | `wave` (RTVE section 31, 5.1.4 soundtrack for dubbing) | none | 10 channels, 24 bits | none |
| `rtve-ad` | `wave` (RTVE section 23, audio description) | none | 1 channel, 16 bits | none |
| `audio` | `op1a`, frame wrapped at the `-f` edit rate | none | as many as the WAVE has | none |

`op1a-hd`, `xavc-hd`, `ard-hdf`, `ard-xdf`, `as11-dpp`, `as11-x1` and the RTVE profiles need a 24-bit WAVE, except `rtve-ad`,
which needs a 16-bit one; so does any profile with `-R`.

The audio track count, edit rates, 24-bit WAVE, KAG size and colour of each profile are in `profiles.tsv`, one table that the script and `tools/smpte_check/mxf_smpte_check.py --profile NAME` both read (`DOLBY_E_PROFILES` names another table). The checker reads those values from the MXF metadata and reports consistency with the table, never a certificate of the broadcaster's specification. For the RTVE profiles it also reads the essence: the MPEG-2 bit rate, the XAVC coding with its picture sizes or rate, and which tracks carry Dolby E, whether they are marked and whether each burst is aligned with the picture. The `-m` and `-e` options and the AS-11 framework files are kept by the script alone.

## RTVE

```sh
dolby_e_delivery.sh rtve-hd -o OUTPUT.mxf -v VIDEO.m2v -a AUDIO8.wav -f 25 -m 5-8 -b 20 -e 25
dolby_e_delivery.sh rtve-uhd -o OUTPUT.mxf -v VIDEO.h264 -a AUDIO16.wav -f 50 -m 3-4 -b 20 -e 25
dolby_e_delivery.sh rtve-uhd -G -o OUTPUT.mxf -v LONG_GOP.h264 -a AUDIO16.wav -f 50 -m 3-4 -b 20 -e 25
dolby_e_delivery.sh rtve-signed -o OUTPUT.mxf -v VIDEO.m2v -a STEREO.wav -f 25
dolby_e_delivery.sh rtve-promo -o OUTPUT.mxf -v VIDEO.m2v -a STEREO.wav -f 25
dolby_e_delivery.sh rtve-promo-uhd -o OUTPUT.mxf -v VIDEO.h264 -a STEREO.wav -f 50
dolby_e_delivery.sh rtve-com-hd -o OUTPUT.mxf -v VIDEO.m2v -a AUDIO16.wav -f 25
dolby_e_delivery.sh rtve-com-uhd -o OUTPUT.mxf -v VIDEO.h264 -a AUDIO16.wav -f 50
dolby_e_delivery.sh rtve-com-wav -o OUTPUT.wav -a AUDIO10.wav
dolby_e_delivery.sh rtve-ad -o OUTPUT.wav -a MONO16BIT.wav
```

`rtve-hd` and `rtve-uhd` follow the RTVE technical specification of 07/07/2026 (sections 1 and 2). They write what
`hd -R` and `uhd -R` write, and also check what RTVE fixes:

1. `rtve-hd`: 25 fps (1080i/25) and exactly 8 tracks, "even if some are empty". Tracks 1-2 are the Castilian Lt/Rt in
   PCM. Dolby E takes one of the two layouts RTVE 1.3 gives, and nothing else: `-m 5-8` (Castilian: AES 3 and 4) or
   `-m 3-8` (co-official: AES 2 holds the 2+2+2+2 languages, then AES 3 and 4).
2. `rtve-uhd`: 50 fps and exactly 16 tracks. Dolby E (5.1+2, the original version) goes on tracks 3-4 (`-m 3-4`,
   required). Tracks
   1-2 (Castilian L/R), 5-14 (the Dolby Atmos 5.1.4 bed: L R C LFE Ls Rs Tfl Tfr Tbl Tbr) and 15-16 (audio
   description) are PCM. RTVE's "Dolby Atmos" is this channel bed: the specification asks for no ADM, IAB or object
   metadata. Dolby E has no 50 fps rate, so it runs at 25 inside the 50p file (`-e 25`, SMPTE RDD 33 Table 4).
3. Both: a 24-bit WAVE, Dolby E at 20 bits (`-b 20`) and at 25 frames per second (`-e 25`, both required; RTVE 1.3
   and 2.3 ask for Dolby E at the video rate), the timecode from 00:00:00:00 (RTVE 1.1, 2.1; `-t` takes no other
   value), the colour metadata of `-R`. `-R` itself is refused.

The other RTVE profiles carry PCM only and refuse `-m`:

1. `rtve-signed`: the signed video (section 24). The programme sound goes on tracks 1-2; the timecode starts at
   00:00:00:00, where the programme master starts.
2. `rtve-promo` and `rtve-promo-uhd`: promos (section 12). `rtve-promo` also fits the `.mxf` trailers, screening copy
   and making of (sections 28, 29, 35 and 36). The timecode is free. UHD promos are XAVC Intra 300 only.
3. `rtve-com-hd` and `rtve-com-uhd`: the commercial master (section 31), 16 tracks. The contract says which of the two
   RTVE layouts applies; the script does not check it. `rtve-com-wav` is the 5.1.4 soundtrack for dubbing.
4. `rtve-ad`: the audio description (section 23), a Broadcast Wave file and not an MXF file. Until this version the
   name `rtve-ad` meant the signed video in the profile table.

`rtve-com-wav` and `rtve-ad` copy the samples: they refuse a WAVE with another bit depth or channel count.

Not checked by the script: loudness (EBU R 128), the Dolby E metadata, the 2 s of black before the first picture with Dolby E 5.1,
the 10 s of black before textless material, the file name, the video bit rate, and what each track holds. Check the finished file with
`python3 tools/smpte_check/mxf_smpte_check.py --profile rtve-hd OUTPUT.mxf` (or any other RTVE profile; the WAVE
ones too): bit rate of the HD video, XAVC coding, Dolby E marks, tracks and alignment. ProRes in `.mov`, which RTVE also
accepts for UHD, and the `.mp4` files are not written.

The MXF side of the RTVE HD and UHD masters (container, video, track count, marked tracks and the command line) is
in [profiles](profiles/README.md).

## ARD ZDF

`ard-hdf` follows ARD_ZDF_HDF01a v1.1 (IRT, June 2015): RDD 9 with the IRT settings `raw2bmx --ard-zdf-hdf` applies,
XDCAM HD422 1080i/25, 8 AES3 tracks of PCM or Dolby E, 24 bits; HDF01b has 16 tracks. Every track has Channel Status
Mode 2 STANDARD with one entry: PCM `85 00 04 ... 60`, Dolby E (`-m`) `83 00 04 ... 39` whatever `-b` says (16-bit
Dolby E is stuffed to 24 bits), and the marked tracks carry the Dolby E label
`urn:smpte:ul:060e2b34.04010101.04020202.03021c00`. The CRCC values of the profile are the AES3 polynomial taken most
significant bit first; outside this profile bmx computes the CRCC as EBU Tech 3250 does. `mxf2raw -i` reports the
marked tracks as `aes3_non_audio: 24`. The ARD/ZDF/ORF production guideline (section 2.4.2) sets which track carries
what; the script does not check it. The HDF01a document was read through a copy at silo.tips; the IRT download did not
open.

The picture descriptor always has an Active Format Descriptor: `-F` takes the codes 0 (undefined, the default), 4, 8 and
9 of SMPTE ST 2016-1, the four that MediaInfo 26.12 accepts for this profile.

`ard-xdf` writes `raw2bmx -t op1a --ard-zdf-xdf` with `--avc_high_422` video at 50 fps, BT.709 colour labels and 8 or 16
mono AES3 PCM tracks. The XDF01 document itself was not available: the rules come from the source of MediaInfo 26.12,
which checks the profile (version 1.0, January 2025: XAVC Long GOP 50 Mbit/s 1080p50, 8 or 16 tracks); a vendor preset
has 8 tracks. The script refuses `-m`.

MediaInfo 26.12 or later checks a finished file: `mediainfo --MxfProfile=ARD_ZDF_HDF-01a OUTPUT.mxf` (`ARD_ZDF_HDF-01b`
with 16 tracks, or `ARD_ZDF_XDF-01`). It prints `Compliant with` and the profile, or `Conformance errors` with each
difference; differences in the video bitstream are the encoder's.

## AS-11 UK DPP HD

```sh
dolby_e_delivery.sh as11-dpp -o OUTPUT.mxf -v VIDEO -a AUDIO.wav -f 25 -A CORE.txt -U UKDPP.txt -S SEGMENTS.txt
```

`as11-dpp` follows AMWA AS-11 UK DPP HD (https://amwa-tv.github.io/AS-11_UK_DPP_HD/AMWA_AS_11_UK_DPP_HD.html):
`raw2bmx -t as11op1a` with AVC-Intra Class 100 1080i/25 video and a 24-bit WAVE of exactly 4 or 16 channels, one
PCM track each. `-A`, `-U` and `-S` are the AS-11 Core, UK DPP and segmentation text files `raw2bmx` reads
(`--dm-file as11`, `--dm-file dpp`, `--seg`; examples in `test/as11`); the Core file's `ShimName` must be `UK DPP HD`.
The specification carries Dolby E metadata in VANC (SMPTE 2020 in ST 436), not in a sound track, so `-m` is refused.
Not checked: that the audio layout matches `AudioTrackLayout` (EBU R 123 4b, 4c, 16c, 16d, 16f or R 48 2a with
silent tracks 3 and 4), the rest of the metadata, and the video itself.

## AS-11 X1 (UHD)

```sh
dolby_e_delivery.sh as11-x1 -o OUTPUT.mxf -v VIDEO.h264 -a AUDIO.wav -f 50 -D PROGRAMME.xml -L LABELS.txt \
    -S SEGMENTS.txt -T hlg -l 1
```

`as11-x1` follows AMWA AS-11 X1 v1.0.0 (https://github.com/AMWA-TV/AS-11_X1), finished UHD programmes for the
broadcasters of the Digital Production Partnership: `raw2bmx -t as11op1a` with AVC High 4:2:2 Long GOP video,
3840x2160 at 25 or 50 fps, and a 24-bit WAVE.

1. `-L` is an MCA labels file ([format](../../docs/mca_labels_format.md)). Each track is one soundfield group and takes as
   many channels of the WAVE as it has channel labels, in order: with a stereo and a 5.1 track, channels 1-2 and 3-8.
   Every track needs a `chan` for each channel, one `sg` line with `lang`, and at least one `gg` line; `lang` does not go
   on the other lines.
2. `-l` is the audio layout mode. Mode 0 (the default) sets no order. Mode 1 is the stereo main programme (L R) on the
   first track and the 5.1 main programme (L R C LFE Ls Rs) on the second, if there is one.
3. `-D` is the descriptive metadata: an XML document with the root element `Programmes_DM`, in UTF-8 without a byte-order
   mark and of at most 65535 bytes, which goes in the header metadata. The specification has examples.
4. `-T` is the transfer characteristic: `pq`, `hlg` or `sdr`. Colour primaries and coding equations are BT.2020.
5. `-S` is the segmentation file, as for `as11-dpp`.

The file has partitions of 60 seconds, each followed by its index table, and 4,000,000 bytes of fill after the header
metadata. Dolby E tracks (`-m`) are refused: the specification carries PCM only. Not checked: the XML against its schema,
and the GOP length and parameter sets of the video. The script does not look at the picture size either;
`python3 tools/smpte_check/mxf_smpte_check.py --profile as11-x1 OUTPUT.mxf` does.

## ED2 (Dolby Atmos over Dolby E)

```sh
dolby_e_delivery.sh ed2 -o OUTPUT.mxf -a AUDIO.wav -b BITS [-r RAW2BMX] [-n]
```

`ed2` has no video. `AUDIO.wav` is a 4-channel, 48 kHz WAVE that holds the two AES3 pairs of an ED2 carrier: channels
1-2 are AES1 and channels 3-4 are AES2. The script writes two SMPTE ST 390 OP-Atom files, `OUTPUT_AES1.mxf` and
`OUTPUT_AES2.mxf` (`OUTPUT` must end in `.mxf`). ST 390 allows one essence track per OP-Atom file, so each pair goes
in its own companion file as one 2-channel sound track, marked AES3 non-audio (`--aes3-non-audio BITS`) with the
Dolby E sound coding label `urn:smpte:ul:060e2b34.04010101.04020202.03021c00` (`--sound-coding`). `-b` is required
and must not exceed the WAVE word length. `-v`, `-f`, `-m`, `-e`, `-s`, `-g`, `-t` and `-R` are refused.

The AES1/AES2 split follows the two AES3 pairs of an ED2 carrier; the choice of two OP-Atom files rests on ST 390
(one essence track per file). The script wraps a carrier that is already encoded in the WAVE; it does not encode
one, and it does not check that the WAVE holds ST 337 data.

MediaInfo 26.10 reads each output file as `OP-Atom`, `Dolby E`, `Clip (AES)`, 2 channels, 48 kHz, 24 bits. FFmpeg 9.1
opens each as MXF, operational pattern OP-Atom, 2.000 s, timecode `00:00:00:00`. The timecode tracks of an
OP-Atom file run at the frame rate (`-f`, 25 by default), not at the 48000 sound rate, so MediaInfo reports the last
frame of a 2 s file as `00:00:01:24`.

```sh
dolby_e_delivery.sh hd|op1a-hd|uhd|xavc-hd -o OUTPUT.mxf -v VIDEO -a AUDIO.wav -f RATE [-m TRACKS -b BITS] [options]
dolby_e_delivery.sh audio -o OUTPUT.mxf -a AUDIO.wav -f RATE [-m TRACKS -b BITS [-s UL]] [options]

# Print the raw2bmx command only
dolby_e_delivery.sh uhd -n -o out.mxf -v video.h264 -a audio.wav -f 50 -m 3-4 -b 20

# Sound only: tracks 3-4 a 25 fps Dolby E pair with the Dolby E Sound Essence Coding
dolby_e_delivery.sh audio -o out.mxf -a audio.wav -f 25 -m 3-4 -b 20 -e 25 \
    -s urn:smpte:ul:060e2b34.04010101.04020202.03021c00
```

Options: `-f` the video frame rate, or with `audio` the edit rate (required; `num`, `num/den`, `23976`, `2997`,
`5994` or a decimal such as `29.97`, `59.94`), `-m` the tracks to mark (1-based numbers and ranges, e.g. `3,4` or `3-8`), `-b` the
word length written in their channel status (16, 20 or 24; required with `-m`), `-e` the data's frame rate, which
must equal the video rate, or be half of it with 50, 59.94 or 60 video only (25 in 25 or 50p, 29.97 in 29.97 or
59.94p, 30 in 30 or 60p, 24 in 24p, 23.976 in 23.976p; 48p and 47.952p are refused; see the table in the docs; with
`audio` it must equal the edit rate; never above 30, which Dolby E does not have), `-s` (`audio` only, with `-m`) the marked tracks' Sound Essence Coding
(`raw2bmx --sound-coding`, SMPTE ST 382 7.2.1; RDD 9 and RDD 32 files carry none, except `ard-hdf`, which writes the
Dolby E label on its marked tracks by itself; the video profiles refuse `-s`),
`-g` (`uhd`, `xavc-hd`, `rtve-uhd`, `rtve-promo-uhd` and `rtve-com-uhd`; the RTVE ones take only `1250304`) XAVC Intra CBG with the given coded frame size in bytes
(`raw2bmx --xavc-intra-cbg`; SMPTE RDD 32 Tables C.2 and C.3, e.g. `1250304` for 4K Class 300, `1999872` for 4K Class 480;
`xavc-hd` defaults to `559104`, the 1920x1080 Class 100 size at 25 and 50 fps of Table C.2; without `-g` the other
profiles use the VBE index, as for Intra VBR), `-G` (`rtve-uhd` and `rtve-com-uhd`, not with `-g`) the video is XAVC Long GOP 200, `-t` the start timecode
(default `00:00:00:00`), `-c` the channel count when the WAVE header cannot be read, `-r` the `raw2bmx` binary,
`-n` dry run, `-R` (not with `audio`) RTVE MXF settings (RTVE technical specification of 07/07/2026, sections 1 and 2): colour
metadata (`hd`, `op1a-hd`: BT.709 primaries, coding equations and transfer; `uhd`: BT.2020 primaries and coding
equations, HLG transfer) and a required 24-bit WAVE. The output must not exist.

The script gives `raw2bmx` the WAVE twice, plain and after `--aes3-non-audio`, and builds a `--track-map` that takes
each marked track from the second copy. In an RDD 9 file every audio track is an AES3 element: unmarked tracks
carry the channel status byte `0x85` (professional, audio, 48 kHz) and marked ones `0x83` (non-audio, SMPTE ST 337 6.2; `0xA3` when unlocked) with the word
length. The `uhd` profile passes `--aes-3`, so the same holds there: every track is an AES3 element, PCM tracks
with `0x85` and Channel Status Mode `1` MINIMUM (RDD 32 Annex B). The `audio` profile does not pass `--aes-3`:
unmarked tracks are Broadcast Wave elements and only marked tracks are AES3 elements. The test
`bmx_aes3_non_audio_delivery_audio` runs that profile and checks the elements, the marks, the label and the essence.

To lint the script, `meta/setup-shellcheck-scratch.sh SCRATCH_DIR` installs the official ShellCheck release
binary (checked against its SHA-256) under `SCRATCH_DIR/tools` and prints its path:
`"$(meta/setup-shellcheck-scratch.sh "$SCRATCH")" meta/dolby_e_delivery/dolby_e_delivery.sh` gives no warning with
ShellCheck 0.11.0, even with `-o all`. The `ShellCheck` GitHub workflow runs the same binary with `-o all` on every
`meta/*.sh` script on each push and pull request.

The script checks the track count against RDD 9 and the track numbers against the channel count; it does not check
the video or that marked tracks really hold ST 337 data. A Dolby E carrier keeps its own frame rate inside a file of
twice that rate. Background and findings: [docs/dolby_e_delivery.md](../../docs/dolby_e_delivery.md).
