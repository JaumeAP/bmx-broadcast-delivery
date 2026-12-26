# Standards followed by this fork's additions

This fork adds non-PCM sound support to bmx: `raw2bmx` and `bmxtranswrap` `--aes3-non-audio`, `raw2bmx`
`--sound-coding`, `raw2bmx --opatom`, `raw2bmx --system-item` and `--xavc-intra-cbg`, a `bmxtranswrap --group`
whose sound runs at an integer fraction of the picture rate, and the
[Dolby E delivery script](../meta/dolby_e_delivery/README.md). The table lists the documents those additions follow
and the clauses used. It states what the code was written and tested against; it is not a certification. The
details, with the value written for each item, are in [Dolby E in MXF deliveries](./dolby_e_delivery.md).

| Document | Clauses | What follows it |
|---|---|---|
| SMPTE ST 377-1:2019 MXF File Format | the whole document, see the [clause matrix](./st377-1_clause_matrix.md) | `-t op1a`, `-t rdd9`, `-t as11op1a`, `-t as02` output, checked by `tools/smpte_check/mxf_smpte_check.py`; `-t d10` writes the SMPTE 377M-2004 in-file version 1.2; `-t avid` is an exception, see [Standards layers](./standards_layers.md) |
| SMPTE ST 378:2004 MXF Operational Pattern 1a | operational pattern label | `-t op1a` output, the `uhd` profile of the delivery script |
| SMPTE ST 390:2011 MXF Operational Pattern OP-Atom | 6 constraints; Tables 2 and 3 operational pattern label; 8.2.4 index table in the footer; 9.1 partitioning with a CBR index table | `-t op1a --opatom` output: one clip-wrapped sound track, label `060e2b34.04010102.0d010201.10000000`, header metadata and index table in the closed complete header partition, the essence in one body partition, the index table repeated in the footer partition, the primary package set |
| SMPTE ST 382:2023 Mapping AES3 and Broadcast Wave Audio into the MXF Generic Container | Table 1 element types; 6.2 audio sample sequences; 7.2.1 Sound Essence Coding; 9.3.5 Tables 4 and 5 channel status; Annex A descriptor items | AES3 elements and AES3 audio descriptor of marked tracks; Channel Status Mode `3` FIXED with 24 bytes per channel; `--sound-coding` (item `3D06`); the split of a sound frame over two edit units |
| SMPTE ST 337:2015 Format for Non-PCM Audio and Data in an AES3 Serial Digital Audio Interface | 6.2 channel status of non-PCM data | byte 0 `0x83` locked or `0xA3` unlocked (professional, non-audio, emphasis bits `000`, 48 kHz; bit 5 from the Locked property, ST 382 Table 5), byte 2 word length, the other bytes `0`, byte 23 a valid CRCC |
| SMPTE ST 338 Format for Non-PCM Audio and Data in AES3, Data Types | data type 28 (Dolby E) | the data the mark is meant for; the `DolbyECompressedAudio` label belongs to its family in the SMPTE Labels Register |
| EBU Tech 3250 Specification of the digital audio interface (the AES/EBU interface) | channel status bytes 0 and 2; Appendix 1 CRCC | byte 2 `0x08` / `0x28` / `0x2C` for 16 / 20 / 24 bits; the CRCC, which reproduces both worked examples of Appendix 1 |
| SMPTE Labels Register | `urn:smpte:ul:060e2b34.04010101.04020202.03021c00` `DolbyECompressedAudio` | the value documented for `--sound-coding` with Dolby E; the option takes any label |
| SMPTE RDD 33:2015 Dolby E data in ST 337 | Table 2 frame rates and samples per frame; 4.9 the 29.97 sequence; 4.11 Table 4 video formats | the data rates the delivery script accepts (23.976, 24, 25, 29.97, 30) and the pairing with the video rate |
| SMPTE RDD 19:2011 Dolby E with video above 30 Hz | 3, 6, 9 | data at half the video rate with 50, 59.94 and 60 video only; any other half-rate pairing (48p, 47.952p) is refused |
| SMPTE RDD 9:2013 MXF Interoperability Specification of Sony MPEG Long GOP Products | 5.1 samples per content package; 5.4.1.1 audio tracks (2, 4 or 8); section 7 no Sound Essence Coding; Annex C video formats and rates | `-t rdd9` output and the `hd` profile: track counts, 23.98p / 25p / 29.97p / 50i / 59.94i only, no `3D06` item (except with `--ard-zdf-hdf`, which writes the Dolby E label on marked tracks) |
| SMPTE RDD 32:2017 XAVC MXF Mapping and Operating Points | 7.1 KAG 512 and the CP system item; Table 1 audio (48 kHz, 24 bits, one channel per element); Table 6 sound coding; Annex B channel status items | the `uhd` profile (`-t op1a --aes-3 --kag-size-512 --system-item`): KAG 512, a system item per frame, every audio track a mono AES3 element with Channel Status Mode and Fixed Channel Status Data (`1` MINIMUM and `0x85` for PCM), no `3D06` item |
| SMPTE ST 12-1:2014 Time and Control Code | 5.2.2, 6.2, see the [clause matrix](./st12_clause_matrix.md) | start timecode; drop-frame counting at 29.97 only |

Where the documents disagree, the standard wins over the registered disclosure document:

* RDD 9 Annex C and RDD 32 Annex D show an example descriptor with Channel Status Mode MINIMUM and byte 0 `0x87`.
  ST 337 6.2 requires emphasis bits `000` and a valid CRCC for non-PCM data, so marked tracks get FIXED and `0x83` (`0xA3` when unlocked).
* RDD 33 4.7 places the sampling frequency in channel status bits 24-27, the consumer layout. In the professional
  layout those bits are the channel number, so byte 3 stays `0` as ST 337 6.2 recommends, and byte 0 states 48 kHz.

Not covered by any document found: how a 25 Hz Dolby E frame is wrapped in a 50p MXF file. The baseband rules of
RDD 33 and RDD 19 apply to the carrier; the wrapping follows ST 382's generic sample mapping. Whether a delivery
accepts it is for its specification to say.
