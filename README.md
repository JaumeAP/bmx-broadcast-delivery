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
[docs/build.md](./docs/build.md).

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
| `as11-dpp` | AMWA AS-11 UK DPP HD |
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

The result is "no mismatch found", never a certificate.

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
