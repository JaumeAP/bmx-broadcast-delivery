# IMF Audio Track Files

The following examples demonstrate how the [IMF Flavour](./imf_track_files.md) of raw2bmx can be used to create Audio Track Files, from multichannel WAV files, that conform to version 1.2 of the [BBC UHD Delivery Document](https://www.bbc.co.uk/delivery/technical-requirements). They have wide general applicability as they follow [IMF User Group Best Practice](https://www.imfug.com/TR/audio-track-files/).

```bash
raw2bmx -o {Type}_{fp_uuid}.mxf \
-t imf \
--track-mca-labels as11 labels.txt \
--wave source.wav
```

where `labels.txt` (format described in [mca_labels_format.md](./mca_labels_format.md)) contains, for a 5.1 surround soundfield,

``` text
0
chL, chan=0
chR, chan=1
chC, chan=2
chLFE, chan=3
chLs, chan=4
chRs, chan=5
sg51, lang=en-GB, mcaaudiocontentkind=PRM, mcaaudioelementkind=FCMP, mcatitle=n/a, mcatitleversion=n/a
```

and for a stereo soundfield,

```text
0
chL, chan=0
chR, chan=1
sgST, lang=en-GB, mcaaudiocontentkind=PRM, mcaaudioelementkind=FCMP, mcatitle=n/a, mcatitleversion=n/a
```

## Immersive Audio Bitstream

An IAB Track File (SMPTE ST 2067-201) is written from a raw Immersive Audio Bitstream (SMPTE ST 2098-2):

```bash
raw2bmx -o {Type}_{fp_uuid}.mxf \
-t imf \
--track-mca-labels imf labels.txt \
--iab source.iab
```

where `labels.txt` contains, for example,

```text
0
IAB, lang=en-GB, title=Example, title_version=v1, content=PRM, use_class=FCMP
```

* The label file is optional. Without it, the required IAB Soundfield label is written without a language or title.
* The edit rate is the FrameRate of the bitstream. The IAB track is the only track of the file.
* raw2bmx checks every IAFrame against ST 2067-201 5.6 and stops at the first one that does not follow it: 24-bit AudioDataPCM only, no BedRemap or other child elements, the same Beds in every IAFrame, conditional elements only with UseCase 0xFF, and constant Object properties per MetaID. A cinema bitstream with AudioDataDLC (lossless coded audio) is therefore refused; raw2bmx does not convert it.
* Channel Count is 0, the SMPTE ST 377-1 value for "not known": the item has no meaning for Beds and objects, and ST 2067-201 5.9 says that it is ignored. Dolby's tool and asdcplib write 0 too.
* The optional IAB Max Object Count item and the recommended IAB Channel SubDescriptors are not written. `--ref-audio-align-level` sets the recommended Reference Audio Alignment Level.
* `--file-md5` and `--single-pass` cannot be used, as with other clip-wrapped sound.
* mxf2raw needs the index table, which follows the essence, to find the IAFrames. It cannot extract the bitstream from a pipe or from a file with a damaged index: it reports the error and reads 0 samples, with exit status 0.

* mxf2raw recognises IAB by its descriptor. When the Essence Container label is not an IAB label, it gives a warning and still extracts the whole bitstream.
* mxf2raw reads text objects (ADM, Dolby metadata) from the Material Package only. In an IAB file, it gives a warning for each text object that is only in the File Package, as in files of the Dolby Atmos Conversion Tool, and does not extract it.

The clauses and their checks are listed in [st2067-201_clause_matrix.md](./st2067-201_clause_matrix.md).

## Image Track Files

Creation of the corresponding Image Track File is described in [imf_prores_track_files.md](./imf_prores_track_files.md).
