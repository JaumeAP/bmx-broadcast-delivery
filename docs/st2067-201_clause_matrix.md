# SMPTE ST 2067-201:2026 clause matrix (IMF Immersive Audio Bitstream Level 0 plug-in, MXF part)

Checker: no dedicated module. Generic layers run (ST 377-1, ST 378, ST 379-1, ST 377-4 for the MCA labels it knows). The IAB bitstream is not parsed. `mxf_adm.py` only skips IAB Generic Streams. Result is "no mismatch found", never a certificate. The standard text is in `SMPTE_ST2067-201-2026.md` of the normativas repository.

Sample: Cinema-MXF `validadors/data/mxf/object_x1_y1_z0p5_imf_iab.mxf` (read-only). Result: PASS with 2 WARN `378:6.5` (no Timecode Track in OP1a). Observed: OP1a label `0d01020101010100`, Essence Container labels `0d010301027f0100` and `0d010301021d0101` (Table 5), clip-wrapped element key `060e2b34.01020101.0d010301.16010d01` (Table 2, cc 01 nn 01), IAB Essence Descriptor `…0d010101.01017b00`, IAB Soundfield Label SubDescriptor `…0d010101.01017c00`, two Generic Stream partitions, closed complete footer.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 5.2, Annex B | ConformsToSpecifications holds IMF IAB Track File Level 0 UL `060E2B34.0401010D.01010201.02000000` | not checked | |
| 5.3, 5.4 | One Sound Essence Track, Edit Rate equals descriptor Sample Rate, one Edit Unit per IAB frame | `378`, `377-1` generic | sample |
| 5.5, Table 2 | Single Sound Element, key `060E2B34.01020101.0D010301.16cc0Dnn` | `379:*` generic element checks | sample |
| 5.6.1, 5.6.2 | BitDepth, FrameRate, SampleRate constant; 24 bit; AudioDataPCM only | not checked (needs ST 2098-2 parser) | |
| 5.6.3 | BedDefinition, BedRemap, conditional and ObjectDefinition constraints | not checked | |
| 5.7.1, 5.7.2 | Index Edit Rate equals track Edit Rate; entries mark the KL start | `377-1`, `379` index checks | sample |
| 5.8, 5.9 | IAB Essence Descriptor (key `…01017B00`), one per track, Sample Rate, Codec absent, Sound Essence Coding Table 6, Audio Sampling Rate, Electro-Spatial 15, Quantization Bits | not checked: the descriptor is unknown to the item checks | sample (present) |
| 5.9, Table 5 | Essence Container label `060E2B34.0401010D.0D010301.021D0101` | not checked as a value | sample (present) |
| 5.10.2 | Exactly one IAB Soundfield Label SubDescriptor; none of the other MCA subdescriptors | not checked | sample (one) |
| 5.10.3, Table 7 | MCA Tag Name present, Spoken Language rule, MCA Content and Use Class values | not checked: set kind unknown to `mxf_mca.py` | |
| 5.10.4, Tables 8, 9 | Dictionary ID `060E2B34.0401010D.03020221.00000000`, Tag Symbol and Name `IAB` | not checked | |
| C.2 | MCA Channel ID absent | not checked | |
| 6 | Composition, IAB Virtual Track | CPL XML, outside the MXF file | |

Feasible without the bitstream parser: Table 2, Table 5, Table 6 and Table 9 values, exactly one SubDescriptor of key `…01017C00`, Tag Symbol and Name `IAB`, MCA Channel ID absent, ConformsToSpecifications UL. The sample gives a positive case. Negative cases need byte patches or unit mutations, each with a test (coverage gate).
