# SMPTE ST 2067-201:2026 clause matrix (IMF Immersive Audio Bitstream Level 0 plug-in, MXF part)

Checker: `tools/smpte_check/mxf_iab.py`, always on, active when the Header Metadata holds an IAB Essence Descriptor (set kind 7Bh) or a partition lists the IMF IAB Essence Container label, and not when the file carries the RDD 60 frame-wrapped label instead ([rdd60_clause_matrix.md](rdd60_clause_matrix.md)). Structure, labels and the whole IAB bitstream ([st2098-2_clause_matrix.md](st2098-2_clause_matrix.md)). Generic layers run too. The report says "verified against SMPTE ST 2067-201" when no rule fails, never "certified".

Writer: `raw2bmx -t imf --iab <file>` (`src/mxf_op1a/OP1AIABTrack.cpp`). `IMFIABConstraints` checks 5.6.2 and 5.6.3 on every IAFrame while writing, and the IAB track itself checks 5.6.1. Not written: the optional IAB Max Object Count (5.8.2) and the recommended IAB Channel SubDescriptors (Annex E). The spoken language, title, title version, content and use class of 5.10.3 come from the label file of `--track-mca-labels`; raw2bmx does not require them. In the test column, "file" is `bmx_cli_raw2bmx_iab`, which writes IMF files and passes them to the checker.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 5.2, Annex B | ConformsToSpecifications holds IMF IAB Track File Level 0 UL `060E2B34.0401010D.01010201.02000000` | `2067-201:5.2` | unit |
| 5.3 | Essence Container holds IABitstream frames (Preamble tag 1, IAFrame tag 2, lengths, Plex fields, element sizes) | `2098-2:8.1` | unit |
| 5.4, 5.9 | Edit Rate of the essence Tracks equals descriptor Sample Rate, and the Sample Rate follows the IAFrame FrameRate code (Table 17) | `2067-201:5.9` | unit |
| 5.4 | One Sound Essence Track, one Edit Unit per IAB frame | `378`, `377-1` generic | generic layer, no dedicated test |
| 5.5, Table 2 | Single Sound Element, key `060E2B34.01020101.0D010301.16cc0Dnn` (bytes 13 and 15 checked, not cc and nn); more than one Generic Container element is an error | `2067-201:5.5` | unit, file |
| 5.6.1 | BitDepth, FrameRate, SampleRate constant across frames | `2067-201:5.6.1` | unit |
| 5.6.2 | No AudioDataDLC element | `2067-201:5.6.2` | unit |
| 2098-2 10.2, 9.7 | Version 1, reserved SampleRate and FrameRate codes, AudioDataPCM size from Table 18 | `2098-2:10.2.1`, `10.2.2`, `10.2.4`, `9.7` | unit |
| 5.6.2, 5.9 | 24 bit: descriptor Quantization Bits is 24 | `2067-201:5.6.2` | unit |
| 5.6.3.2 | Same BedDefinition MetaIDs in every IAFrame, with the same ConditionalBed, BedUseCase, ChannelCount, ChannelIDs, AudioDescription and text; no child element in a Bed or Object | `2067-201:5.6.3.2` | unit, file |
| 5.6.3.3 | No BedRemap, nested ones included; a BedRemap outside a Bed is a syntax error (ST 2098-2 9.3) | `2067-201:5.6.3.3`, `2098-2:8.1` | unit |
| 5.6.3.4 | Conditional Bed or Object only with UseCase 0xFF | `2067-201:5.6.3.4` | unit |
| 5.6.3.5 | ObjectDefinition elements with the same MetaID agree on ConditionalObject, UseCase, AudioDescription and text | `2067-201:5.6.3.5` | unit |
| 2098-2 10.3.1 | No two elements of one kind with the same MetaID in an IAFrame | `2098-2:10.3.1` | unit |
| 5.8.2 | IAB Max Object Count, when present, equals the largest ObjectDefinition count of an IAFrame | `2067-201:5.8.2` | unit |
| 5.7.1 | Index Edit Rate equals track Edit Rate | `2067-201:5.7.1` | unit |
| 5.7.2 | Stream Offset of each Index Entry marks its IAFrame and counts the KL of the element (first entry 24 for a 16-byte key and an 8-byte length), unlike ST 377-1 11.1.4 | `2067-201:5.7.2` | unit, file |
| 2067-5 5.1.1 item 9 (applied by 2067-2 5.1) | Complete index table: present, with an entry for every IAFrame | `2067-5:5.1.1` | unit, file |
| 5.8, 5.9 | One IAB Essence Descriptor; Codec item absent; Sound Essence Coding Table 6; Electro-Spatial Formulation 15 when present | `2067-201:5.9` | unit |
| 5.9, Table 5 | Essence Container label `060E2B34.0401010D.0D010301.021D0101` in the descriptor | `2067-201:5.9` | unit |
| 5.9 | Audio Sampling Rate present, and equal to the IAFrame SampleRate (48000 or 96000) | `2067-201:5.9` | unit |
| 5.9 | Channel Count is ignored | not checked | file; bmx writes 0, the ST 377-1 F.5 value for "not known" |
| 5.9 | Reference Image Edit Rate and Reference Audio Alignment Level present (should) | `2067-201:5.9` (WARN) | unit |
| 5.10.2, Annex E | An IAB Channel SubDescriptor for each channel of the Beds (should), with the values of the bitstream (shall); the Audio Description Text present when bit 80h is set, and only then | `2067-201:5.10.2` (WARN), `2067-201:E.2`, `E.2.4`, `E.2.5` | unit |
| 5.10.2 | Exactly one IAB Soundfield Label SubDescriptor; no AudioChannel, SoundfieldGroup or GroupOfSoundfieldGroups label | `2067-201:5.10.2` | unit |
| 5.10.3, Table 7 | MCA Tag Name present | `2067-201:5.10.3` | unit |
| 5.10.3, Table 7 | MCA Title, Title Version, Content and Use Class present (should), the last two with the values of ST 377-41 | `2067-201:5.10.3` (WARN) | unit |
| 5.10.3, Table 7 | RFC 5646 Spoken Language present when there is a primary spoken language | the language tag is checked with ST 377-4; whether there is one is not in the file | |
| 5.1 | ST 2067-5 and ST 2067-2 clause 5.1 | [st2067-5](st2067-5_clause_matrix.md), [st2067-2](st2067-2_clause_matrix.md) | unit, file |
| 5.10.4, Tables 8, 9 | Dictionary ID `060E2B34.0401010D.03020221.00000000`, Tag Symbol and Name `IAB` | `2067-201:5.10.4` | unit |
| C.2 | MCA Channel ID absent | `2067-201:C.2` | unit |
| 6 | Composition, IAB Virtual Track | CPL XML, outside the MXF file | |

Negative cases are built in memory by `test/cli/smpte_iab_unit.py`; the Bed syntax is tested on hand-built frames. The writer's rules are tested by `test_imf_iab_constraints` in `test/unit/test_essence_parser.cpp`. The bitstreams of both are synthetic. On 2026-12-25 the reader and the checker were also run by hand on 16 files of the Netflix Photon test resources, written with the Dolby Atmos Conversion Tool and with asdcplib `as-02-wrap-iab`; bmx and asdcplib extract the same bytes from the unaltered ones. Those files are not in this repository.
