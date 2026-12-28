# bmx broadcast delivery

Library and command-line tools to read and write MXF files, with support for broadcast deliveries that carry non-PCM
sound such as Dolby E.

This is a fork of [ebu/bmx](https://github.com/ebu/bmx), the community continuation of the archived
[bbc/bmx](https://github.com/bbc/bmx).

**Licence.** The bmx code is under the BSD 3-clause licence (see [COPYING](./COPYING)). The modifications and files
added by Jaume Puig are not under that licence: all rights are reserved, and no licence is granted without written
permission. The end of [COPYING](./COPYING) has the full text.

## What this fork adds

* **Non-PCM sound in MXF.** `raw2bmx` and `bmxtranswrap` take `--aes3-non-audio <16|20|24>` to mark sound tracks as
  SMPTE ST 337 data, with the channel status of ST 337 and EBU Tech 3250. `bmxtranswrap` keeps the mark of an input
  track.
* **More `raw2bmx` options.** `--sound-coding`, `--opatom` (SMPTE ST 390 OP-Atom), `--system-item` (SMPTE RDD 32),
  `--xavc-intra-cbg`, `--ard-zdf-hdf` and `--ard-zdf-xdf`.
* **Group reader.** `bmxtranswrap --group` runs at the picture rate when the sound runs at an integer fraction of it.
* **Delivery script.** [`meta/dolby_e_delivery/dolby_e_delivery.sh`](./meta/dolby_e_delivery/README.md) wraps a video
  stream and a multichannel WAVE into the MXF layout of a delivery profile.
* **Checker.** `tools/smpte_check/mxf_smpte_check.py` checks an MXF file against SMPTE ST 377-1 and several other
  documents, and against a delivery profile.
* **Loudness meter.** `bmxloudness`, an EBU R 128 meter (optional, `-DBMX_BUILD_EBU_R128=ON`).

The full list is in the [CHANGELOG](./CHANGELOG.md).

## Build and test

You need `cmake` 3.12 or later, `git`, a C and C++ compiler, and the libraries `uriparser`, `expat` and, on Linux,
`uuid`. On Ubuntu and Debian:

```bash
sudo apt-get install cmake g++ liburiparser-dev libexpat1-dev uuid-dev
```

Build and test:

```bash
mkdir -p out/build
cd out/build
cmake ../../ -DCMAKE_BUILD_TYPE=Release
cmake --build .
ctest -j4
```

CMake configures the rest by itself: it builds `uriparser` and `expat` from source when they are not installed, and
checks out the `test/frame337` submodule for the Dolby E carrier tests. The tests of the checker need Python 3.

Install with `sudo cmake --build . --target install`. For Windows, the build options and the other platforms see
[docs/build.md](./docs/build.md). The tests and the quality checks are in [docs/quality.md](./docs/quality.md).

## Delivery script

Wrap a video stream and a WAVE as an RTVE HD master, with tracks 5 to 8 marked as Dolby E:

```bash
meta/dolby_e_delivery/dolby_e_delivery.sh rtve-hd -o OUTPUT.mxf -v VIDEO.m2v -a AUDIO8.wav -f 25 -m 5-8 -b 20 -e 25
```

Add `-n` to print the `raw2bmx` command without running it. Run the script with `-h` for every option.

| Profile | Delivery |
|---|---|
| `hd`, `op1a-hd` | MPEG-2 Long GOP 1080i, RDD 9 or OP-1A |
| `uhd`, `xavc-hd` | AVC High 4:2:2 Intra, OP-1A (SMPTE RDD 32) |
| `ard-hdf`, `ard-xdf` | ARD ZDF HDF and XDF |
| `as11-dpp`, `as11-x1` | AMWA AS-11 UK DPP HD and AS-11 X1 (UHD) |
| `rtve-hd`, `rtve-uhd` | RTVE emission masters |
| `audio` | sound only, OP-1A |
| `ed2` | Dolby Atmos over Dolby E, two OP-Atom files |

The profiles and their rules are in [meta/dolby_e_delivery](./meta/dolby_e_delivery/README.md) and
[docs/broadcaster-delivery-profiles.md](./docs/broadcaster-delivery-profiles.md).

## Checker

```bash
python3 tools/smpte_check/mxf_smpte_check.py FILE.mxf
python3 tools/smpte_check/mxf_smpte_check.py FILE.mxf --profile rtve-hd
```

For each standard whose rules are all checked, the report says "verified against SMPTE ST 378" or whichever it is. For the
others it says what is not checked. It is a verification by this checker, not a certificate from a third party.

[MediaInfo](https://mediaarea.net/MediaInfo) 26.12 or later is a second, independent reader. When it is on `PATH`, the
tests of the delivery script also compare the `ard-hdf` and `ard-xdf` files with its ARD ZDF profiles
(`mediainfo --MxfProfile=ARD_ZDF_HDF-01a FILE.mxf`, `ARD_ZDF_HDF-01b` and `ARD_ZDF_XDF-01`). Without it they are skipped.

## Standards and specifications

What this repository implements of each document, and how far that is shown by a check or a test. No official validator
exists for these standards, so nothing here is a certificate of conformance, not even the rows marked **Verified**.

| Status | Compliance | Meaning |
|---|---|---|
| **Verified** | Full, within the last column | Verified against the document: `mxf_smpte_check.py` checks each rule of the document that a file can show, and each check has a negative test. Rules that come from another document count in the row of that document. The last column says what a file cannot show or the checker does not read |
| **Partial** | Partial | Some of its rules are checked, by `mxf_smpte_check.py` or by a test. The last column says what is left out |
| **Implemented** | Partial, not measured | The tools write or read it and tests cover the output, but its rules are not checked one by one |
| **Referenced** | None | Cited or studied only. No conformance is claimed |

The year is the edition used; "n/r" means that the repository does not record it. The last column says when a later edition is in force
(checked on 2026-12-28 at SMPTE and the ITU). The links lead to the clause by clause
detail. [Requirements matrix](./docs/requirements-matrix.md) has the code and the test of each delivery rule.

### MXF container

| Document | What it covers here | Status | Not covered |
|---|---|---|---|
| [SMPTE ST 377-1:2019](./docs/st377-1_clause_matrix.md) MXF file format | Partitions, header metadata, index tables, Random Index Pack. D-10 and Avid files follow SMPTE 377M-2004 | Verified | What the text leaves to other documents: the scheme of a descriptive or application plug-in, private sets. A file that `--regtest` writes has counters in place of its identifiers: the report says so |
| [SMPTE ST 377-4:2021](./docs/st377-4_clause_matrix.md) Multichannel audio labels | `--track-mca-labels` | Verified | The label values against a dictionary; whether a track really holds dialogue |
| [SMPTE ST 378:2004](./docs/st378_clause_matrix.md) OP1a | `-t op1a`, `rdd9`, `d10`, `as11op1a` | Verified | Whether the stream keeps the descriptor values from start to end |
| [SMPTE ST 379-1:2009](./docs/st379_clause_matrix.md) Generic Container | All MXF output | Verified | What other documents define: the meaning of the System Item properties and the essence itself; the wrapping of labels the checker does not know |
| [SMPTE ST 379-2:2010](./docs/st379_clause_matrix.md) Constrained Generic Container | `--st379-2`; checked when the file signals it | Verified | The recommendations about the duration and synchronisation of the elements |
| [SMPTE ST 390:2011](./docs/st390_clause_matrix.md) OP-Atom | `-t op1a --opatom`. `-t avid` deviates on purpose | Verified | Whether the stream keeps the descriptor values from start to end |
| [SMPTE ST 12-1:2014](./docs/st12_clause_matrix.md) Timecode | Start timecode, drop frame, field mark; the checker reads the time code of the header, the System Items, the ANC packets and the VBI lines | Verified | The modulation and the electrical values of the signals; a VITC line inside a compressed picture; LTC recorded as sound; the content of ST 262 user bits |
| [SMPTE ST 12-2:2014](./docs/st12_clause_matrix.md) Ancillary Time Code | The packets in an ST 436-1 track, which bmx copies | Verified | Whether the time code is the right one for the picture |
| SMPTE ST 385, ST 326 (n/r) CP System Item | `--system-item`, as SMPTE RDD 32 describes it | Implemented | ST 326 was not read. The checker compares the System Items with ST 385 only with `--rdd9` and `--rdd32` |
| [SMPTE ST 410:2008](./docs/st410_clause_matrix.md) Generic Stream Partition | `--embed-xml`, timed text resources, ADM chunks | Verified | |
| SMPTE RP 2057 (n/r) Text objects | `--embed-xml` | Implemented | |

### Picture and data

| Document | What it covers here | Status | Not covered |
|---|---|---|---|
| [SMPTE ST 381-1:2005](./docs/st381-1_clause_matrix.md) MPEG in MXF | MPEG-2 video: labels, keys, access units, descriptor values, index | Verified | The motion vectors behind the prediction bits of the index. PES, program and transport streams, MPEG-1, MPEG-4 and MPEG audio are not read: the report says so for a file that has them |
| [SMPTE ST 381-3:2025](./docs/st381-3_clause_matrix.md) AVC in MXF | AVC and AVC-Intra video: labels, keys, access units, descriptor values, index | Verified | The slice data is not decoded. A NAL unit stream without start codes is not read: the report says so. bmx does not write field wrapping |
| [SMPTE ST 2019-4:2016](./docs/st2019-4_clause_matrix.md) with Amendment 1:2024, VC-3 in MXF | Labels, frame headers, descriptor values, index | Verified | The compressed picture is not decoded; bmx writes only the HD Compression IDs, without 1256 |
| [SMPTE RDD 9:2013](./docs/rdd9_clause_matrix.md) Sony MPEG Long GOP (XDCAM) | `-t rdd9`; checker option `--rdd9` | Verified | bmx writes SingleSequence FALSE where Annex C gives TRUE (a warning). Not read: whether the sound starts with its picture; the camera metadata of RDD 18; no Sony file compared |
| [SMPTE RDD 32:2017](./docs/rdd32_clause_matrix.md) XAVC | `--xavc-intra-cbg`, `--system-item`; checker option `--rdd32` | Verified | The checker reads the AVC headers, not the slice data. Compared with files that bmx writes from x264 streams, not with a Sony file. bmx writes HD Intra with a CDCI descriptor where B.3 uses the MPEG Video one; it does not write the Long GOP values |
| ITU-R BT.709, BT.2020, BT.2100 HLG (n/r) | Colour labels of the picture descriptor | Partial | The picture itself |
| ITU-T H.264 (n/r) | Parser, filler data of XAVC Intra CBG | Partial | The rest of the bitstream |
| ISO/IEC 21122-2 (n/r) JPEG XS | Profile codes and subsampling of the descriptor | Partial | The rest of the bitstream |
| ITU-T H.262 (n/r) MPEG-2 | Parser and wrapping | Implemented | |
| SMPTE ST 386:2004, ST 356:2001 D-10 | `-t d10`; the MXF structure is checked as ST 377-1 | Implemented | |
| SMPTE RP 2027:2012 AVC-Intra | Classes 50, 100 and 200 | Implemented | |
| SMPTE ST 422:2022, ISO/IEC 15444-1 (n/r) JPEG 2000 | [OP-1A and IMF files](./docs/imf_jpeg_2000_track_files.md), progressive only | Implemented | |
| [SMPTE RDD 36:2022](./docs/rdd36_clause_matrix.md), RDD 44:2022 ProRes | Parser, wrapping, stored size | Implemented | |
| SMPTE ST 2042-1 (n/r) VC-2 | Parser and wrapping | Implemented | |
| SMPTE ST 436-1:2013 ANC and VBI | `--anc`, `--vbi` | Implemented | |
| SMPTE RDD 6:2008, ST 2020 (n/r) Dolby E metadata in ANC | [XML import and export](./meta/rdd6_xml_creator/README.md) | Implemented | |
| W3C IMSC 1.0.1 and 1.1, SMPTE ST 429-5:2017 | [Timed text](./docs/timed_text.md) | Implemented | The TTML document is not validated. The 2023 edition of ST 429-5 was not read |

### Sound and loudness

| Document | What it covers here | Status | Not covered |
|---|---|---|---|
| [SMPTE ST 382:2023](./docs/st382_clause_matrix.md) AES3 and BWF in MXF | PCM sound of all MXF output, `--aes-3`, `--aes3-non-audio` | Verified | What the file does not show: how the source BWF or AES3 signal was mapped, the scale of the peak envelope values and the checksums of the quality chunk, which ST 382 does not define. bmx does not write the peak, quality and unknown chunk items, custom wrapping or ST 339 bursts: those checks were tested with built data only |
| [SMPTE ST 337:2015](./docs/st337_st338_clause_matrix.md) Non-PCM data in AES3 | [Channel status](./docs/dolby_e_delivery.md) of `--aes3-non-audio`; the checker reads the bursts of the sound | Verified | Whether two data streams are independent; the order of the bursts of a stream |
| [SMPTE ST 338:2016](./docs/st337_st338_clause_matrix.md), Amendment 1:2019 Data types | Data type 28, Dolby E; the checker knows all the types | Verified | The payload of each type, which its own document defines |
| [SMPTE RDD 33:2015](./docs/rdd33_rdd19_clause_matrix.md) Dolby E in ST 337 | Frame rates; the checker reads the rate, position and guard band of the bursts | Verified | The Dolby E payload is not decoded; its metadata is checked with an [external reader](./docs/dolby_e_reader.md) |
| [SMPTE RDD 19:2011](./docs/rdd33_rdd19_clause_matrix.md) Dolby E above 30 Hz | Half the video rate at 50, 59.94 and 60, in the first picture of each pair | Verified | Switchers, frame synchronisers and transport streams |
| [EBU Tech 3250:2004](./docs/tech3250_clause_matrix.md) AES/EBU interface | Channel status of the AES3 descriptors; the checker also reads the sub-frames of the D-10 sound | Verified | The electrical signal and its coding. The CRCC that ARD_ZDF_HDF01a gives is not that of this document: the report says so |
| [SMPTE ST 2131:2026](./docs/st2131_clause_matrix.md) RIFF chunks and ADM in MXF | `--adm-wave-chunk`, `--audio-layout adm` | Verified | With the Rules for XML Chunks of ITU-R BS.2088-2. A file does not show whether the metadata describes the sound |
| [EBU R 128:2023, Tech 3341:2023, Tech 3342:2023, ITU-R BS.1770-5](./docs/standards_layers.md#bmxloudness) | `bmxloudness`, optional: every test case that Tech 3341 and Tech 3342 describe for a file, and the files of Report ITU-R BS.2217-2; `mxf_smpte_check.py --loudness`: programme loudness and true peak of the PCM sound of an MXF file | Partial | The four cases whose recordings only the EBU has: Tech 3341 cases 7 and 8, Tech 3342 cases 5 and 6. The sound inside Dolby E. [BS.1770-6](./docs/standards_layers.md#bmxloudness) (12/2026) is in force: same algorithm at 48 kHz, the only rate measured |
| EBU Tech 3285, Tech 3306 (n/r), ITU-R BS.2088-2 | Broadcast Wave, RF64 and BW64 files | Implemented | |
| SMPTE ST 429-17:2017 XML constraints | Checker: the `<axml>` document of ST 2131 and ST 2067-204 files | Partial | The other XML documents |
| SMPTE ST 428-12:2013, ST 2067-8:2013 | [Channel and soundfield labels](./docs/mca_labels_format.md) | Implemented | |

### Immersive audio, IMF and digital cinema

| Document | What it covers here | Status | Not covered |
|---|---|---|---|
| [SMPTE ST 2098-2:2022](./docs/st2098-2_clause_matrix.md) Immersive audio bitstream | Checker: the whole bitstream, with the lossless audio, for the metadata of [ST 2098-1:2018](./docs/st2098-1_clause_matrix.md) | Verified | The audio after the first 4000 elements: the report says so. The rendering |
| [SMPTE RDD 60:2025](./docs/rdd60_clause_matrix.md) IAB in MXF | `-t op1a --iab` | Verified | No file from another implementation compared |
| [SMPTE ST 2067-201:2026](./docs/st2067-201_clause_matrix.md) IMF IAB | `-t imf --iab` | Verified | |
| [SMPTE ST 2067-204:2026](./docs/st2067-204_clause_matrix.md) IMF audio with ADM | `-t imf --audio-layout adm`; checker option `--imf-adm` | Verified | The Composition is outside the MXF file |
| [SMPTE ST 2067-5:2020](./docs/st2067-5_clause_matrix.md) IMF Essence Component | [`-t imf`](./docs/imf_track_files.md); checker option `--imf` | Verified | |
| [SMPTE ST 2067-2:2020](./docs/st2067-2_clause_matrix.md) IMF Core Constraints, Track Files (clause 5) | [`-t imf`](./docs/imf_track_files.md); checker option `--imf` | Verified | |
| SMPTE ST 2067-21:2023 IMF Application 2E | JPEG 2000 track files and display metadata | Implemented | Conformance is not enforced. The 2026 edition, which adds 8K, is in force and was not applied |
| SMPTE RDD 45:2022, RDD 59-1:2022 IMF ProRes | [ProRes track files](./docs/imf_prores_track_files.md) | Implemented | Conformance is not enforced |
| [SMPTE ST 429-3:2023](./docs/st429-3_clause_matrix.md) D-Cinema track file | Checker only, `--dcinema` | Verified | bmx does not write it. The image structure of pictures that are not JPEG 2000 or are encrypted is not read: the report says so |
| [SMPTE ST 429-20:2023](./docs/st429-20_clause_matrix.md) MXF constraints of D-Cinema | Checker only, `--dcinema` | Verified | bmx does not write it |
| [SMPTE ST 429-6:2023](./docs/st429-6_clause_matrix.md) Encryption | Checker only, with the key of the file in `--keys` | Verified | bmx does not write it. Without the key, the Check Value, the Padding and the MIC are not read: the report says so |
| [SMPTE ST 429-18:2023](./docs/st429-18_clause_matrix.md) D-Cinema immersive audio | Checker only | Verified | bmx does not write it. `dcp_iab_check.py` reads the CPL |
| [SMPTE ST 429-19:2023](./docs/st429-19_clause_matrix.md) Immersive audio in a DCP | Checker only: `dcp_iab_check.py CPL.xml` reads the Composition Playlist, its Sound and Immersive Audio Track Files and the synchronization signal of ST 430-12:2023 | Partial | The package rules of ST 429-2, which clause 5 asks for. Whether a sound channel is part of the immersive programme. No package from another implementation compared |
| [SMPTE RDD 57:2021](./docs/rdd57_clause_matrix.md) IAB profile for DCP | Checker only: `dcp_iab_check.py --rdd57`; `mxf_smpte_check.py --rdd57` for the bitstream alone | Partial | The package rules of ST 429-2 and RDD 52, which clause 6.1 asks for |

### Broadcaster and industry specifications

The `profile` names are those of the [delivery script](./meta/dolby_e_delivery/README.md) and of the checker. More in
[Broadcaster delivery profiles](./docs/broadcaster-delivery-profiles.md).

| Document | What it covers here | Status | Not covered |
|---|---|---|---|
| [RTVE technical specification, 07/07/2026](./docs/rtve_clause_matrix.md) | `rtve-hd`, `rtve-uhd`, `rtve-signed`, `rtve-promo`, `rtve-promo-uhd`, `rtve-com-hd`, `rtve-com-uhd`: MXF values, HD bit rate, XAVC class, Dolby E tracks. `rtve-ad`, `rtve-com-wav`: WAVE values | Partial | The loudness of the PCM mixes, the Dolby E metadata (with an external reader) and the file name are checked when the profile table names them. Not covered: loudness inside Dolby E, content, MP4 and `.mov` files. The document is not public |
| CBC program delivery, version 8 (January 2026) | `hd -R` | Partial | Bit rate, stereo layout, 23.976p |
| BSkyB commissioning specification, version 1.0 | `op1a-hd` | Partial | Dolby E metadata, loudness. Newer Sky rules are not covered |
| TV 2 Denmark delivery specification 2024, 5.2 | `xavc-hd` | Partial | The 2-track delivery |
| ARD_ZDF_HDF01a v1.1, HDF01b (IRT) | `ard-hdf` | Partial | Bit rate, track allocation. HDF01a was read in a public copy; HDF01b was not read. MediaInfo 26.12 reports the files as compliant with version 1.2 |
| AMWA AS-11 UK DPP HD (n/r) | `as11-dpp` | Partial | Metadata content, audio layout |
| [AMWA AS-11 X1 v1.0.0](https://github.com/AMWA-TV/AS-11_X1) UHD programmes | `as11-x1` | Partial | The XML against its schema, the video stream (GOP, SPS and PPS), Dolby E metadata in VANC |
| AMWA AS-02, AS-10, AS-11 (n/r) | `-t as02`, `as10`, `as11op1a`, `as11d10`. Of the AS-10 shims, `HIGH_HD_2014` is tested | Implemented | |
| ARD_ZDF_XDF01 v1.0 (January 2025) | `ard-xdf` | Partial | The document was not read: the rules come from the MediaInfo sources and a vendor preset. MediaInfo 26.12 reports the files as compliant |

### Referenced only

| Document | Why it is here |
|---|---|
| [SMPTE ST 377-2:2019](./docs/st377-2_clause_matrix.md) MXF extension syntax | Clause matrix only: extension sets are read but not interpreted |
| [SMPTE 380M-2004](./docs/st380m_clause_matrix.md), [EG 42:2015](./docs/eg42_clause_matrix.md) Descriptive metadata | Clause matrices only |
| [SMPTE RDD 29:2019](./docs/rdd29_clause_matrix.md) Dolby Atmos bitstream | Clause matrix only |
| [SMPTE ST 2067-203:2023](./docs/mga_iab_clause_matrix.md), ST 2127-1, ST 2127-10 (n/r) S-ADM | bmx can rewrap this essence, but nothing is tested or checked |
| SMPTE ST 2051:2014 Two-frame marker | Source for the half rate rule of non-PCM sound |
| SMPTE ST 377-41:2023, ITU-R BS.2076, BS.2168 (n/r) ADM vocabulary | Labels that the caller can set. The checker compares the labels of ST 2131 and ST 2067-201 files with ST 377-41 |
| SMPTE 274M, ITU-R BT.2390-8, BT.2408, EBU Tech 3264, UNE 153010, UNE 153020 | Cited by RTVE, outside what bmx checks |
| EBU R 123, EBU R 154 | Audio layouts and XAVC recommendation, not applied |
| Channel 4 programme delivery, version 5.2 | Not read; it asks for AS-11 UK DPP HD |

## Applications

* **raw2bmx**: create MXF files from raw essence files
* **bmxtranswrap**: re-wrap from one MXF file to another MXF file
* **mxf2raw**: output MXF file metadata and raw essence
* **bmxparse**: text dump raw essence files using the bmx library's parser class
* **bmxloudness**: EBU R 128 loudness meter

Dump and extraction tools: **h264dump**, **j2cdump**, **jp2extract**, **movdump**, **rdd36dump**, **vc2dump** and
**MXFDump** (from the [AAF SDK](https://sourceforge.net/projects/aaf/), built as part of [libMXF](./deps/libMXF)).

bmx includes the [libMXF](./deps/libMXF) low-level MXF C library and the [libMXF++](./deps/libMXFpp) C++ wrapper
library.

### Wrapper formats

* [AMWA AS-02](https://www.amwa.tv/specifications) MXF Versioning
* [AMWA AS-10](https://www.amwa.tv/specifications) MXF for Production
* [AMWA AS-11](https://www.amwa.tv/specifications) Media Contribution File Formats (MXF)
* [SMPTE ST 378](https://doi.org/10.5594/SMPTE.ST378.2004) MXF OP1a
* [SMPTE RDD 9](https://doi.org/10.5594/SMPTE.RDD9.2013) MXF MPEG Long GOP (Sony XDCAM)
* [SMPTE ST 386](https://doi.org/10.5594/SMPTE.ST386.2004) MXF D-10 (Sony MPEG IMX)
* [SMPTE ST 2067-5](https://doi.org/10.5594/SMPTE.ST2067-5) Interoperable Master Format (IMF) - Essence Component
* Avid native MXF OPAtom
* [WAV](https://en.wikipedia.org/wiki/WAV)

### Essence formats

* [SMPTE RP 2027](https://doi.org/10.5594/SMPTE.RP2027.2012) AVC-Intra video, class 50 / 100 / 200
* [SMPTE ST 356](https://doi.org/10.5594/SMPTE.ST356.2001) D-10 video, 30 / 40 / 50 MBit/s
* [DV](https://en.wikipedia.org/wiki/DV) video, 25 / 50 / 100 MBit/s
* [MPEG-2](https://www.itu.int/rec/T-REC-H.262) Long GOP video, 422P@HL, MP@HL (1920 and 1440) and MP@H14
* [JPEG 2000](https://www.itu.int/rec/T-REC-T.800) video
* [JPEG XS](https://jpeg.org/jpegxs/) video
* [H.264](https://www.itu.int/rec/T-REC-H.264) video
* [SMPTE ST 2019](https://pub.smpte.org/doc/2019/) VC-3 video (Avid DNxHD)
* [SMPTE ST 2042](https://pub.smpte.org/doc/2042/) VC-2 video
* [SMPTE RDD 36](https://doi.org/10.5594/SMPTE.RDD36.2022) video (Apple ProRes)
* Uncompressed video, UYVY / v210
* Avid [MJPEG](https://en.wikipedia.org/wiki/Motion_JPEG) video
* [WAV](https://en.wikipedia.org/wiki/WAV) PCM audio
* SMPTE ST 2098-2 Immersive Audio Bitstream (IAB), written frame wrapped in OP-1A per SMPTE RDD 60 (`raw2bmx -t op1a --iab`) or clip wrapped in an IMF Track File per SMPTE ST 2067-201 (`raw2bmx -t imf --iab`)
* [SMPTE ST 436](https://doi.org/10.5594/SMPTE.ST436-1.2013) encapsulated ANC and VBI data
* [IMSC 1 Timed Text](https://www.w3.org/TR/ttml-imsc1.0.1/)

## Documentation

Delivery and standards:

* [Table of standards and specifications](#standards-and-specifications)
* [Dolby E in MXF deliveries](./docs/dolby_e_delivery.md)
* [Broadcaster delivery profiles](./docs/broadcaster-delivery-profiles.md)
* [Requirements matrix](./docs/requirements-matrix.md)
* [Standards layers: SMPTE base, EBU optional](./docs/standards_layers.md)
* [Standards followed by this fork's additions](./docs/standards_followed.md)
* Clause matrices, one per standard: the `*_clause_matrix.md` files in [docs/](./docs/)
* [Test design](./test/TEST_DESIGN.md)

Format topics:

* [Timed Text](./docs/timed_text.md)
* [RDD 6 XML Creator](./meta/rdd6_xml_creator/README.md)
* [MCA Labels Format](./docs/mca_labels_format.md)
* [IMF Track Files](./docs/imf_track_files.md)
    * [IMF JPEG 2000 Track Files](./docs/imf_jpeg_2000_track_files.md)
    * [IMF Audio Track Files](./docs/imf_audio_track_files.md)
    * [IMF ProRes Image Track Files](./docs/imf_prores_track_files.md)
* [Audio Definition Model (ADM) & metadata RIFF chunks](./docs/audio_definition_model.md)

Building and distribution:

* [Build options](./docs/build.md)
* [Building external applications](./docs/external_applications.md)
* [Docker](./docs/docker.md)
* [Source and binary distributions, Conan, history](./docs/distributions.md)
* [Release process](./docs/release.md)
* [Contributing](./CONTRIBUTING.md)
