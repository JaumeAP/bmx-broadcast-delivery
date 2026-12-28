<!--
Copyright (C) 2026, Jaume Puig. All rights reserved.

No licence is granted. Without the prior written permission of the copyright
holder, no one may use, copy, modify, merge, publish, distribute, sublicense
or sell this file or any part of it.
-->

# Standards layers: SMPTE base, EBU optional

bmx output is built in two layers.

1. **SMPTE (base layer, always applied).** The file structure, operational patterns and essence mappings
   follow the SMPTE standards. The delivery flavours that the test `bmx_cli_smpte_conformance` writes (OP-1A, RDD 9, D-10, AS-11 and AS-02) are checked against
   SMPTE ST 377-1:2019 by `tools/smpte_check/mxf_smpte_check.py`.
2. **EBU (optional layer).** EBU documents add broadcaster requirements on top of SMPTE: audio
   interface channel status, Broadcast Wave metadata and programme loudness. They never replace a
   SMPTE requirement. A file that meets only the SMPTE layer is a valid MXF file; a file that also
   meets the EBU layer is fit for broadcasters that ask for EBU recommendations, such as RTVE.

The code is the BBC bmx code (BSD-3-Clause, see `COPYING`) with this fork's modifications. It does
not copy text or code from EBU documents; it follows their published requirements.

## Three levels: reading, writing, profile

1. **Reading (relaxed).** bmx reads what real files hold: deviations the SMPTE documents forbid are tolerated or
   reported, not refused, so that broken masters can still be rewrapped.
2. **Writing (strict, per flavour).** Each flavour (`op1a`, `rdd9`, `as11op1a`, XAVC, ...) writes what its SMPTE
   document states. Nothing in the writer depends on a broadcaster.
3. **Profile (broadcaster delivery).** A profile fixes the choices a broadcaster adds on top of a flavour: audio track
   count, edit rates, 24-bit PCM, KAG. The writer (`meta/dolby_e_delivery/dolby_e_delivery.sh`) and the checker
   (`mxf_smpte_check.py --profile NAME`) read one table, `meta/dolby_e_delivery/profiles.tsv`, so they cannot drift
   apart: a file the script writes for a profile is consistent with that profile in the checker.

The checker never certifies. No official validator exists for these standards, and the profile table holds only what
the checker can read from the MXF metadata. `--profile` says "consistent as the checker reads it (not a certificate)".
Rules the table does not hold (Dolby E tracks, colour metadata, timecode, loudness, AS-11 framework files) stay in the
script and are not checked from the file. Tracks marked as AES3 non-audio are not held to 24 bits; only Wave Audio
descriptors are.

## SMPTE layer

| Document | Checked by | Output |
|---|---|---|
| SMPTE ST 377-1:2019 MXF File Format | `mxf_smpte_check.py`, test `bmx_cli_smpte_conformance`; clause list in [st377-1_clause_matrix.md](./st377-1_clause_matrix.md) | the whole document: partitions, KLV Alignment Grid, Header Metadata and its repetitions, sets and references, operational pattern, Descriptors, Index Tables, Random Index Pack |
| SMPTE ST 378:2004 OP1a | `mxf_smpte_check.py` (label, packages, durations, Essence Container labels, qualifier bits, minimum implementation); [st378_clause_matrix.md](./st378_clause_matrix.md) | `-t op1a`, `-t as11op1a`, `-t rdd9`, `-t d10` |
| SMPTE ST 390:2011 OP-Atom | `mxf_smpte_check.py` (label complexity, one Top-Level File Package and Essence Track, Primary Package, partitions, footer index, Essence Container labels, recommended layout); [st390_clause_matrix.md](./st390_clause_matrix.md); [Dolby E in MXF deliveries](./dolby_e_delivery.md) | `-t op1a --opatom` |
| SMPTE ST 379-1/2 Generic Container | `mxf_smpte_check.py` (element keys, grouping, Track Numbers, label, System Item coding, frame and clip wrapping, KLV Fill, index); [st379_clause_matrix.md](./st379_clause_matrix.md) | all MXF output |
| SMPTE ST 377-4:2021 Multichannel Audio Labeling | `mxf_mca.py` (set keys, required Items, Tag Symbol, Link IDs, links within the File Package, Channel IDs, paired Items, language tags); [st377-4_clause_matrix.md](./st377-4_clause_matrix.md) | `--track-mca-labels` |
| SMPTE ST 381-1:2005 MPEG in the Generic Container | `mxf_mpeg.py` (label, element type and length field, MPEG Video Descriptor, long GOP index flags); [st381-1_clause_matrix.md](./st381-1_clause_matrix.md) | `--mpeg2lg_*`, `-t rdd9`, `-t as10` |
| SMPTE ST 381-3:2025 AVC in the Generic Container | `mxf_mpeg.py` (label, element type and length field, AVC Sub Descriptor Items), `mxf_avc_mapping.py` and `mxf_avc.py` (AVC stream, coding label, descriptor values, Index Entries); [st381-3_clause_matrix.md](./st381-3_clause_matrix.md) | `--avc*`, `--avci*` |
| SMPTE RDD 9:2013 Sony MPEG Long GOP | `mxf_smpte_check.py --rdd9`, `mxf_rdd9.py` (System Items, MPEG-2 stream, ANC packets, alignment, index layout, Annex B and the values of Annex C); [rdd9_clause_matrix.md](./rdd9_clause_matrix.md) | `-t rdd9` |
| SMPTE RDD 32:2017 XAVC MXF Mapping | `mxf_smpte_check.py --rdd32`, `mxf_rdd32.py` (structure, Content Package keys, System Item, descriptors, labels, CBE and VBE index), `mxf_xavc.py` and `mxf_avc.py` (AVC stream, operating points, descriptor values); [rdd32_clause_matrix.md](./rdd32_clause_matrix.md) | `--xavc-intra-cbg`, `--system-item`, `--aes-3`, `--kag-size-512` |
| SMPTE ST 2019-4:2016 VC-3 in the Generic Container | `mxf_vc3.py` (label, element type, compression label, frame headers and sizes, descriptor values against them, index); [st2019-4_clause_matrix.md](./st2019-4_clause_matrix.md) | `--vc3*` |
| SMPTE ST 2067-203 (MGA S-ADM) | not checked: bmx writes no MGA; [mga_iab_clause_matrix.md](./mga_iab_clause_matrix.md) | none |
| SMPTE ST 429-19, RDD 57 (IAB in a DCP) | `dcp_iab_check.py` on the Composition Playlist, with `dcp_iab.py`, `mxf_st430_12.py` and `mxf_rdd57.py`; the package rules of ST 429-2 and RDD 52 are not checked; clause matrices: [st429-19](./st429-19_clause_matrix.md), [rdd57](./rdd57_clause_matrix.md) | none |
| SMPTE RDD 60 (frame-wrapped IAB in the Generic Container) | element key, container label, descriptor, coding label, one IAFrame per element, frame rate, no clip wrapping and constant IAFrame header in `mxf_iab.py`; [rdd60_clause_matrix.md](./rdd60_clause_matrix.md) | `raw2bmx -t op1a --iab` |
| SMPTE ST 429-3, ST 429-18, ST 2067-201 (D-Cinema Track File, IAB) | ST 429-18 and ST 2067-201 structure and labels in `mxf_iab.py`; the ST 2098-2 bitstream in `mxf_iab_bitstream.py`, `mxf_iab_rules.py` and `mxf_iab_dlc.py`; ST 429-3 and ST 429-20 in `mxf_st429_3.py` and `mxf_st429_20.py` (`--dcinema`, and for ST 429-18 files); clause matrices: [st2098-2](./st2098-2_clause_matrix.md), [st429-20](./st429-20_clause_matrix.md), [st429-3](./st429-3_clause_matrix.md), [st429-18](./st429-18_clause_matrix.md), [st2067-201](./st2067-201_clause_matrix.md) | `raw2bmx -t imf --iab` (ST 2067-201); none for ST 429-3 and ST 429-18 |
| Cinema profiles IAB Cinema and Dolby Cinema (ST 429-18 track files) | `mxf_smpte_check.py --cinema-profile NAME --cinema-table FILE`, `mxf_cinema_profile.py`; the table file is given on the command line: frame rates, sample rate, bit depth, KAG, Beds, channels per Bed, MaxChannelCount, Immersive Audio Version | none |
| SMPTE ST 2067-5:2020 and ST 2067-2:2020 clause 5, IMF Track Files | `mxf_smpte_check.py --imf`, `mxf_imf.py` (container, partitions, index tables, Header Metadata, descriptors, audio labels, integrity check); [st2067-5_clause_matrix.md](./st2067-5_clause_matrix.md), [st2067-2_clause_matrix.md](./st2067-2_clause_matrix.md) | `-t imf` |
| SMPTE ST 410:2008 Generic Stream Partition | `mxf_st410.py`; [st410_clause_matrix.md](./st410_clause_matrix.md) | `--embed-xml`, timed text, `--adm-wave-chunk` |
| SMPTE ST 2067-204:2026 IMF Audio with ADM Metadata | `mxf_smpte_check.py --imf-adm`, `mxf_imf_adm.py` (ADM Audio Track File: one Wave track with the ST 2131 framework label, Standard ADM Constraints, ADM Soundfield Groups only, Table 2 and Operational Mode A Table 7 against the `<axml>` audioProgrammes); [st2067-204_clause_matrix.md](./st2067-204_clause_matrix.md) | `-t imf --audio-layout adm` |
| SMPTE ST 2131:2026 RIFF Chunks and ADM in MXF | `mxf_adm.py` (RIFF Chunk definitions and references, Generic Stream Partitions, ADM_CHNA mappings, ADM Audio Metadata, ADM Soundfield Groups); [st2131_clause_matrix.md](./st2131_clause_matrix.md) | `--adm-wave-chunk`, `--audio-layout adm` |
| SMPTE ST 12-1:2014 and ST 12-2:2014 Time code | `mxf_st12.py`, `mxf_vitc.py` (Timecode Components, System Items, Ancillary Time Code packets, VITC lines); [st12_clause_matrix.md](./st12_clause_matrix.md) | `-t` start timecode, `--system-item` |
| SMPTE ST 382:2023 AES3 and BWF in MXF | `mxf_smpte_check.py` (keys, labels, length fields, element sizes, unused bits, Wave, AES3 and physical descriptors, channel status, Channel IDs, peak, quality and unknown chunks, ST 339 bursts); [st382_clause_matrix.md](./st382_clause_matrix.md); [Dolby E in MXF deliveries](./dolby_e_delivery.md) | sound tracks |
| SMPTE ST 386 D-10 in MXF | in-file version 1.2 (SMPTE 377M-2004) | `-t d10`, `-t as11d10` |

The checker reports `ERROR` for a "shall" that is not met and `WARN` for a "should" or for the
SMPTE 377M-2004 in-file version. The file is memory-mapped, so its size does not matter. Also tested: DV25, uncompressed, VC-2, RDD-36, JPEG 2000 (CDCI and RGBA) and an IMF JPEG 2000 track file. Not checked by the test: OP-Atom (`--opatom`) and AS-10 output. Checked by hand only, with no error: AS-10 (HIGH_HD_2014, CNN_HD_2012, NRK_HD_2012 shims) and single-sound-track OP-Atom. Run it on any file:

```
python3 tools/smpte_check/mxf_smpte_check.py file.mxf
```

### Results per flavour

| Flavour | In-file version | Result |
|---|---|---|
| `-t op1a` (with `--part`, `--min-part`, `--single-pass`) | 1.3 | pass |
| `bmxtranswrap -t rdd9` | 1.3 | pass |
| `-t rdd9` | 1.3 | pass |
| `-t as11op1a` | 1.3 | pass |
| `-t as02` | 1.3 | pass |
| `-t d10`, `-t as11d10` | 1.2 | pass, `WARN` for the 377M-2004 in-file version |
| `-t avid` | 1.2, Preface 1.1 | exception, see below |

### Exceptions

* **D-10 (`-t d10`, `-t as11d10`).** SMPTE ST 386 and the D-10 (IMX, XDCAM SD) equipment that reads
  these files use SMPTE 377M-2004. ST 377-1:2019 5.2.1 defines minor version 2 as the in-file
  version of 377M-2004, so these files are valid SMPTE files of that revision. For a D-10 essence
  file with the current in-file version, use `-t op1a --d10_50 ...`, which writes 1.3.
* **Avid OP-Atom (`-t avid`).** The Preface Version is 1.1, the AAF SDK version that Avid
  applications expect, while the partitions are 1.2. ST 377-1 5.2.1 requires the Preface Version
  to match (258 for 377M-2004). The label byte 14 is 03h, the Preface has no Primary
  Package (ST 390 7.2), the Descriptor carries an Essence Container label of Avid instead of the one in the Partition
  Packs (ST 390 8.1), and clip-wrapped audio uses a 9-byte BER length (ST 382 6.5.5). This flavour
  is for Avid editing systems, not for delivery; use `-t op1a --opatom` for an SMPTE ST 390
  OP-Atom delivery file.

## EBU layer (optional)

| Document | Requirement | How bmx meets it | Default |
|---|---|---|---|
| EBU Tech 3250 (AES/EBU interface) | channel status bytes 0 and 2, CRCC | `--aes-3`, `--aes3-non-audio`; see [Dolby E in MXF deliveries](./dolby_e_delivery.md) and the [clause matrix](./tech3250_clause_matrix.md) of the checker | off |
| EBU Tech 3285 (BWF) | `bext` chunk | `-t wave` output | on for WAVE |
| EBU R 128, EBU Tech 3341 / 3342 | programme loudness -23 LUFS, loudness range, maximum true peak | `bmxloudness`, built with `-DBMX_BUILD_EBU_R128=ON`; AS-11 UK DPP metadata can state `EBU_R_128` | off |
| EBU Tech 3264 (EBU-STL subtitles) | subtitle file | outside bmx: a separate file in the delivery | n/a |

### bmxloudness

`bmxloudness` measures a 48 kHz PCM WAVE file (16, 24 or 32 bit integer, or 32 bit float), such as
the audio that `bmxtranswrap -t wave` takes from an MXF file. It is built only with the CMake
option `BMX_BUILD_EBU_R128` (off by default) and needs no other library.

A file with more tracks than the programme mix (for example stereo, M&E and audio description in
one delivery) is measured over every channel with a weight above 0: give weight `0` to the channels
that are not part of the mix, e.g. `--weights 1,1,0,0,0,0,0,0` for a stereo mix on tracks 1 and 2.
The true peak and sample peak are taken over the channels with a weight above 0 and the LFE.

| Value | Method |
|---|---|
| `integrated_lufs` | ITU-R BS.1770-5: K-weighting, 400 ms blocks with 75 % overlap, absolute gate -70 LUFS, relative gate -10 LU |
| `max_momentary_lufs` | EBU Tech 3341: the loudest 400 ms, not gated, in steps of 10 ms |
| `max_short_term_lufs` | EBU Tech 3341: the loudest 3 s, not gated, in steps of 10 ms; `-inf` for a shorter file |
| `loudness_range_lu` | EBU Tech 3342: 3 s short-term windows every 100 ms, absolute gate -70 LUFS, relative gate -20 LU, 10th to 95th percentile |
| `true_peak_dbtp` | 4x oversampling with a Kaiser-windowed sinc interpolator (BS.1770-5 Annex 2 accepts any interpolator of that accuracy) |
| `sample_peak_dbfs` | largest sample |

Channel weights follow BS.1770-5 Table 3 and are given with `--weights`, in channel order: `1.0`
for L, R and C, `1.41` for Ls and Rs, `lfe` for the LFE,
which BS.1770 leaves out of the loudness and not out of the true peak, and `0` for channels outside the mix. The default is `1.0` for every channel.

ITU-R BS.1770-6 (12/2026) replaces BS.1770-5. Its filters at 48 kHz, gates, channel weights and true-peak filter are the same; Table 4 is now
Table 7. It adds a normative method for sampling rates above 48 kHz (Attachment 2 to Annex 1), which does not apply here: `bmxloudness`
refuses any other rate than 48 kHz.

With `--pcm <channels>,<bits>` the input is integer PCM samples with no header, from a file or from the standard input (`-`).

With `--target`, `--tolerance` and `--max-tp` the exit status is `0` when the file meets them and
`1` when it does not. For RTVE:

```
bmxtranswrap -t wave --track-map 0-1 -o programme_mix.wav programme.mxf   # channels 1-2 must have the same bit depth
bmxloudness --target -23 --tolerance 1 --max-tp -1 programme_mix.wav
```

The checker measures the sound inside an MXF file, with no conversion by hand:

```
mxf_smpte_check.py --loudness 1-2 --bmxloudness path/to/bmxloudness programme.mxf
```

`--loudness` takes the sound channels of one mix, counted from 1 over all the sound tracks: one channel (mono), two (L R),
five (L R C Ls Rs), six (L R C LFE Ls Rs; the LFE is left out of the loudness only) or ten (5.1.4: L R C LFE Ls Rs Tfl Tfr Tbl
Tbr, the last four with the weight 1.00 of BS.1770 for overhead channels). A `/` separates the mixes of a file with
more than one: `1-2/3-8`. The report names the channels that are in no mix. Without `--bmxloudness`, the program is
looked for on `PATH`; when it gives no values, the exit status is 2 and the file gets no result. The sound is 48 kHz PCM of 16
or 24 bits, frame-wrapped or clip-wrapped, and of any length: the samples are piped to `bmxloudness --pcm`. The limits are
compared with the values as printed, with one decimal.

A delivery profile can name the mixes itself, in the column "loudness" of its table, in the same format. `--profile NAME` then
measures them, and a mix that is digital silence is reported as silent, without an error. Without `bmxloudness` the report says
that the loudness is not checked. `--loudness` goes before the column. No profile of
[profiles.tsv](../meta/dolby_e_delivery/profiles.tsv) names a mix; `DOLBY_E_PROFILES` names another table.

| Finding | Limit |
|---|---|
| `r128:loudness` ERROR | more than 1 LU from -23 LUFS |
| `r128:loudness` WARN | more than 0.2 LU from -23 LUFS: R 128 leaves this for programmes where the target cannot be achieved in practice, such as live ones |
| `r128:true-peak` ERROR | more than 0.3 dB above -1 dBTP |
| `r128:true-peak` WARN | above -1 dBTP by at most 0.3 dB, the measurement tolerance of R 128 |
| `r128:measurement` ERROR | the mix cannot be measured, for example Dolby E, which has to be decoded first |

ADM metadata can state the loudness of a programme (`loudnessMetadata`). It is not compared with the measurement, which would need
a renderer; the report says so.

The limits are those of EBU R 128, not of a broadcaster. The test `bmx_ebu_r128_mxf` measures files that raw2bmx writes.

The test `bmx_ebu_r128` checks the meter with the signals of EBU Tech 3341:2023 Table 1 (±0.1 LU, true peak +0.2 / -0.4 dB) and
Tech 3342:2023 Table 1 (±1 LU), made by `make_r128_signals.py`. It leaves out:

* Tech 3341 cases 7 and 8 and Tech 3342 cases 5 and 6: recordings of programmes, which only the EBU has.
* Tech 3341 cases 11 and 14: for live meters. Cases 10 and 13 are their equivalent for a file.

`test/ebu_r128/test_official_sets.py`, run by hand, measures the official files, which are not in this repository. With the 57 files of
Report ITU-R BS.2217-2, the compliance material of ITU-R BS.1770 (tones, gating, and real mixes in mono, stereo and 5.1, up to 22.2
channels), every value is the expected one.

## RTVE delivery (07-07-2026 specification)

| RTVE requirement | Layer | bmx |
|---|---|---|
| MXF OP1a wrapper | SMPTE | `-t op1a` / `-t rdd9` |
| SMPTE timecode, synchronous with the audio | SMPTE | `-t` start timecode, ST 12-1 |
| XAVC Intra 300 / XAVC Long GOP 200 | SMPTE (RDD 32) | `rtve-uhd` profile of the delivery script; `-G` for Long GOP |
| R 128 loudness, -23 LUFS ±1 LU, true peak limit | EBU | `bmxloudness --target -23 --tolerance 1 --max-tp -1` on the stereo mix (tracks 1-2), or `mxf_smpte_check.py --loudness 1-2/5-14` on the UHD master (stereo and 5.1.4); the RTVE text reads "1 dBTP", R 128 sets -1 dBTP, the stricter value |
| EBU-STL subtitles (Tech 3264) | EBU | outside bmx |
| Audio description as BWF | EBU | `rtve-ad` profile of the delivery script (`-t wave`) |
