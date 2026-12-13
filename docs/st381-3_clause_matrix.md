# SMPTE ST 381-3:2025 (AVC in the Generic Container) clause matrix

Complements [st381-1_clause_matrix.md](st381-1_clause_matrix.md). Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `381-3:x`, module `tools/smpte_check/mxf_mpeg.py`. The checks apply when an Essence Container label has byte 13 = 02h and byte 14 = 0Fh or 10h (Table 2). AVC Sub Descriptor Items use dynamic Local Tags, found through the Primer Pack. Positive tests: bmx `--avc_high_422_intra`, AVC-Intra and `--avc` long GOP output. Negative tests: mutants `avc_*`. No official validator exists; this page does not certify conformance.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5 | Technical introduction | INFO | |
| 6 | Frame, clip or custom wrapping per ST 379-1 and 379-2 | CHK | Under ST 379-1 and ST 379-2. |
| 7.1, Table 1 | MPEG Picture Element key, byte 15 05h/06h/07h | CHK | Frame and clip element types need an AVC (or MPEG) label with byte 16 01h, 09h or 02h. |
| 7.2 | BER length field 4 bytes (frame), 8 bytes (clip), constant (custom) | CHK | Per element key over the whole file. |
| 7.3 | Element value: complete NAL units, fields per frame or field wrapping | PART | Field wrapping (label byte 16 09h) maps to element type 05h. NAL unit content and Track Edit Rate against field rate not checked. |
| 8.1, Table 2 | Essence Container label | CHK | Byte 16 in 01h, 02h, 03h, 06h to 09h; 00h, 04h and 0Ah to 7Eh refused. Label version (NOTE 2, informative): WARN when it is not 0Ah, or 0Dh for 09h. |
| 8.2, Tables 3 and 4 | Picture Essence Coding label byte 14 | CHK | 31h (predictive) or 32h (intra) when the descriptor carries an AVC Essence Container label. Bytes 15 and 16 against the Labels Register not checked. |
| 9.1, Table 5 | AVC Sub Descriptor should be used; required AVC Decoding Delay | CHK | WARN when an AVC descriptor has no AVC Sub Descriptor (bmx AVC-Intra output). ERROR when the Sub Descriptor lacks AVC Decoding Delay. Item values not compared with the stream. |
| 9.1, Table 6 | AVC Coded Content Kind | CHK | Values 5 to 15 reserved. |
| 9.1, Tables 7 and 8 | Sequence and Picture Parameter Set Flags | CHK | Reserved bits 3 to 0 zero. |
| 9.2, Table 9 | AVC Sub Descriptor key 01.6Eh | CHK | Set kind is how the Sub Descriptor is recognised. |
| 10, Tables 10 and 11 | Index Entry flags | PART | Picture type bits 1-0 = 01 refused; I picture with Key Frame Offset 0; Key Frame Offset never positive (entries with bit 3 skip the offset checks). Bit 2 (IDR, Br), random access and SPS bits need the stream. |
| Annexes A, B | Informative | INFO | |
