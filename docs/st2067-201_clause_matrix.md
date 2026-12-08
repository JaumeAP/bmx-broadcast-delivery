# SMPTE ST 2067-201:2026 clause matrix (IMF Immersive Audio Bitstream Level 0 plug-in, MXF part)

Checker: `tools/smpte_check/mxf_iab.py`, always on, active when the Header Metadata holds an IAB Essence Descriptor (set kind 7Bh) or a partition lists the IMF IAB Essence Container label. Structure, labels and the IAB bitstream down to Bed and Object metadata (frame header, element tree, PCM sizes, Bed channels, Object pan blocks, use cases, AudioDescription); the audio samples and the DLC payload are not decoded. Generic layers run too. Result is "no mismatch found", never a certificate. The standard text is in `SMPTE_ST2067-201-2026.md` of the normativas repository.

Sample: Cinema-MXF `validadors/data/mxf/object_x1_y1_z0p5_imf_iab.mxf` (read-only). Result: PASS with 2 WARN `378:6.5` (no Timecode Track in OP1a). Observed: OP1a label `0d01020101010100`, Essence Container labels `0d010301027f0100` and `0d010301021d0101` (Table 5), clip-wrapped element key `060e2b34.01020101.0d010301.16010d01` (Table 2, cc 01 nn 01), IAB Essence Descriptor `…0d010101.01017b00`, IAB Soundfield Label SubDescriptor `…0d010101.01017c00`, two Generic Stream partitions, closed complete footer.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 5.2, Annex B | ConformsToSpecifications holds IMF IAB Track File Level 0 UL `060E2B34.0401010D.01010201.02000000` | `2067-201:5.2` | unit, sample |
| 5.3 | Essence Container holds IABitstream frames (Preamble tag 1, IAFrame tag 2, lengths, Plex fields, element sizes) | `2098-2:8.1` | unit, sample (48 frames read) |
| 5.4, 5.9 | Edit Rate equals descriptor Sample Rate, and both follow the IAFrame FrameRate code (Table 17) | `2067-201:5.9` | unit, sample |
| 5.4 | One Sound Essence Track, one Edit Unit per IAB frame | `378`, `377-1` generic | sample |
| 5.5, Table 2 | Single Sound Element, key `060E2B34.01020101.0D010301.16cc0Dnn` (bytes 13 and 15 checked, not cc and nn) | `2067-201:5.5` | unit, sample |
| 5.6.1 | BitDepth, FrameRate, SampleRate constant across frames | `2067-201:5.6.1` | unit, sample |
| 5.6.2 | No AudioDataDLC element | `2067-201:5.6.2` | unit |
| 2098-2 10.2, 9.7 | Version 1, reserved SampleRate and FrameRate codes, AudioDataPCM size from Table 18 | `2098-2:10.2.1`, `10.2.2`, `10.2.4`, `9.7` | unit, sample |
| 5.6.2, 5.9 | 24 bit: descriptor Quantization Bits is 24 | `2067-201:5.6.2` | unit, sample |
| 5.6.3.2 | Same BedDefinition MetaIDs (nested Beds too) in every IAFrame | `2067-201:5.6.3.2` | unit |
| 5.6.3.3 | No BedRemap, nested ones included; a BedRemap outside a Bed is a syntax error (ST 2098-2 9.3) | `2067-201:5.6.3.3`, `2098-2:8.1` | unit |
| 5.6.3.4 | Conditional Bed or Object only with UseCase 0xFF | `2067-201:5.6.3.4` | unit |
| 5.6.3.5 | ObjectDefinition elements with the same MetaID agree on ConditionalObject, UseCase, AudioDescription and text | `2067-201:5.6.3.5` | unit, sample |
| 2098-2 10.3.1 | No two elements of one kind with the same MetaID in an IAFrame | `2098-2:10.3.1` | unit, sample |
| 5.8.2 | IAB Max Object Count, when present, equals the largest ObjectDefinition count of an IAFrame | `2067-201:5.8.2` | unit (the sample has none) |
| 5.7.1, 5.7.2 | Index Edit Rate equals track Edit Rate; entries mark the KL start | `377-1`, `379` index checks | sample |
| 5.8, 5.9 | One IAB Essence Descriptor; Codec item absent; Sound Essence Coding Table 6; Electro-Spatial Formulation 15 when present | `2067-201:5.9` | unit, sample |
| 5.9, Table 5 | Essence Container label `060E2B34.0401010D.0D010301.021D0101` in the descriptor | `2067-201:5.9` | unit, sample |
| 5.9 | Audio Sampling Rate equals the IAFrame SampleRate (48000 or 96000) | `2067-201:5.9` | unit, sample |
| 5.10.2 | Exactly one IAB Soundfield Label SubDescriptor; no AudioChannel, SoundfieldGroup or GroupOfSoundfieldGroups label | `2067-201:5.10.2` | unit, sample |
| 5.10.3, Table 7 | MCA Tag Name present | `2067-201:5.10.3` | unit, sample |
| 5.10.3, Table 7 | Spoken Language rule, MCA Content and Use Class values | not checked | |
| 5.10.4, Tables 8, 9 | Dictionary ID `060E2B34.0401010D.03020221.00000000`, Tag Symbol and Name `IAB` | `2067-201:5.10.4` | unit, sample |
| C.2 | MCA Channel ID absent | `2067-201:C.2` | unit, sample |
| 6 | Composition, IAB Virtual Track | CPL XML, outside the MXF file | |

Result on the sample: no finding from `mxf_iab.py` (PASS, 2 WARN `378:6.5`); its 48 IAFrames parse to the end (one conditional Object with UseCase 0xFF and the text `Test`, 24 bit PCM). The sample holds no Bed, so the Bed syntax is tested on hand-built frames only. Byte-patched copies (BitDepth 16, Version 2, FrameRate 10) raise `5.6.1`, `5.6.2`, `10.2.1` and `10.2.4` as expected. Negative cases are built in memory by `test/cli/smpte_iab_unit.py`, because the sample is outside this repository.
