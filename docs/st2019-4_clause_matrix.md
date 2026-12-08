# SMPTE ST 2019-4:2016 (VC-3 in the Generic Container) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `2019-4:x`, module `tools/smpte_check/mxf_vc3.py`. The checks apply when an Essence Container label has byte 13 = 02h and byte 14 = 11h (Table 2). Positive tests: bmx `--vc3*` output for 1235, 1237, 1238, 1241, 1242, 1243, 1250, 1251, 1252 and 1253, frame and clip wrapped. Negative tests: mutants `vc3_*`. No official validator exists; this page does not certify conformance.

Known bmx deviation: for the thin rasters 1244, 1258, 1259 and 1260 bmx writes Sampled Width and Display Width 1920 (1280 for 1258) with Stored Width 1440 (960). Table 5 gives the same value for all three, and ST 377-1 G.1.2 does not allow Sampled Width above Stored Width. The conformance test expects exactly these errors for 1244.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5 | Introduction | INFO | |
| 6.1, Table 1 | Picture element key, byte 15 0Ch (frame) or 0Dh (clip) | CHK | The element type needs a VC-3 label with byte 15 01h or 02h. |
| 6.1.1 | Element count | CHK | Under ST 379-1. |
| 6.1.3 | Element number unique and constant | CHK | Under ST 379-1 and ST 377-1 10.6. |
| 6.2 | BER length field 4 bytes (frame), 8 bytes (clip) (should) | CHK | WARN. |
| 6.3 | Value: one VC-3 frame, or concatenated frames | INFO | Needs the VC-3 bitstream parser. |
| 7, Table 2 | Essence Container label | CHK | Bytes 15 and 16: 0100h or 0200h. |
| 8, Tables 3 and 4 | Picture Essence Compression label | CHK | Bytes 9 to 13 04 01 02 02 71; byte 14 in Table 4; bytes 15 and 16 zero. |
| 9 | CDCI or RGBA descriptor | CHK | Set kind 28h or 29h. |
| 9, Table 5 | Generic Picture values | PART | HD: Stored, Sampled and Display Width and Height from Table 4; Frame Layout; Video Line Map {42,0}, {21,584}, {26,0}. RI: Stored Width and Height multiples of 16; sampled and display ranges not checked. Aspect Ratio and Transfer Characteristic not checked. |
| 9, Table 6 | CDCI values | PART | HD: Component Depth from Table 4, Vertical Subsampling 1. Horizontal Subsampling and Alpha Sample Depth not checked. |
| 9, Table 7 | RGBA values | INFO | No bmx RGBA VC-3 output to test against. |
| 10.1 | Alignment | INFO | Recommendation dropped. |
| 10.2 | Index Table | PART | An Index Table shall be present for VBR; the checker requires one whenever VC-3 is present (CBR files without one are reported too, where the standard only recommends it). |
