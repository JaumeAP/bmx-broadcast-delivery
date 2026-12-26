# SMPTE ST 2098-2:2022 clause matrix (Immersive Audio Bitstream)

Checker: `mxf_iab_bitstream.py` (syntax), `mxf_iab_rules.py` (rules) and `mxf_iab_dlc.py` (lossless audio), in `tools/smpte_check/`. They run on every file with IAB essence: ST 2067-201, RDD 60 and ST 429-18. The report says "verified against SMPTE ST 2098-2" when no rule fails; it is not a certificate. The first 4000 AudioDataDLC elements of a file are decoded; for a longer file the last line says how many were not. In an encrypted file the bitstream is not read, and the report says so.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 5.2 | Plex fields use the smallest size | `2098-2:5.2` | unit |
| 5.3, Table 1 | UseCase codes are not reserved | `2098-2:5.3` | unit |
| 5.4 | Object positions from 0.0 to 1.0 | `2098-2:5.4` | unit |
| 7, 8 | IABitstream frame: Preamble and IAFrame tags and lengths | `2098-2:8.1` | unit |
| 9, Tables 3 and 4 | Element syntax and sizes, which element can hold which, AlignBits and reserved fields 0 | `2098-2:8.1`, `2098-2:9`, `9.3`, `9.4` | unit |
| 9.7, Table 18 | Number of samples of AudioDataPCM | `2098-2:9.7` | unit |
| 9.8, 10.9 | AuthoringToolInfo: a URI with a fully qualified domain name that ends with its element | `2098-2:9.8`, `2098-2:10.9.1` | unit |
| 10.1.1 | ElementID is not reserved (WARN: a decoder skips it) | `2098-2:10.1.1` | unit |
| 10.2.1 to 10.2.4 | Version 1; SampleRate, BitDepth and FrameRate codes | `2098-2:10.2.1` to `10.2.4` | unit |
| 10.2.5 | MaxRendered is the largest number of channels and objects that a Target Environment renders | `2098-2:10.2.5` | unit |
| 10.3.1 | No two elements of one kind with the same MetaID in an IAFrame | `2098-2:10.3.1` | unit |
| 10.3.2, 10.5.1 | One active child at most for each Bed and Object in a Target Environment | `2098-2:10.3.2`, `2098-2:10.5.1` | unit |
| 10.3.5, 10.4.4, Table 19 | ChannelID and DestinationChannelID: not reserved, not repeated, all of one configuration | `2098-2:10.3.5`, `2098-2:10.4.4` | unit |
| 10.3.6 | AudioDataID refers to an audio element of the frame | `2098-2:10.3.6` | unit |
| 10.3.7, 10.3.10, 10.4.5, 10.5.5, 10.5.13, 10.5.18, 10.6.2 | Gain, decorrelation and zone prefixes are not reserved | the same numbers | unit |
| 10.3.12, 10.3.13 | AudioDescription and its ASCII text | `2098-2:10.3.12`, `2098-2:10.3.13` | unit |
| 10.4.2 | SourceChannels of a BedRemap equal to the channels of its Bed | `2098-2:10.4.2` | unit |
| 10.7.1 | AudioDataID not 0 and not repeated | `2098-2:10.7.1` | unit |
| 10.7.2, Annex B | DLCSize, and the whole lossless decoding of AudioDataDLC with its reserved codes | `2098-2:9.6`, `2098-2:10.7` and the clauses below it | unit |
| 10.2.3 | The decoded samples fit the bit depth | `2098-2:10.2.3` | unit |
| 10.10 | UserID is a SMPTE Universal Label | `2098-2:10.10.1` | unit |
| Annex C | Limits: MaxRendered, levels of nested elements, length of the AudioDescriptionText | `2098-2:C.1` | unit |

Not findings, because a file does not show them: what a decoder or renderer has to do, and whether a mix describes the sound that its author wanted.

Tests: `test/cli/smpte_iab_bitstream_unit.py` builds the frames by hand and breaks one rule in each case; `test/cli/create_test_iab.py` writes the bitstreams that `raw2bmx` wraps in the tests.
