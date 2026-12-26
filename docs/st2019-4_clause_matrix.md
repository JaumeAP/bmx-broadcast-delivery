# SMPTE ST 2019-4:2016 (VC-3 in the Generic Container) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `2019-4:x`, module `tools/smpte_check/mxf_vc3.py`. The edition is ST 2019-4:2016 with Amendment 1:2024; the frame headers are read as ST 2019-1:2016 with Amendment 1:2023 defines them. The checks apply when an Essence Container label has byte 13 = 02h and byte 14 = 11h (Table 2).

Positive tests: bmx `--vc3*` output for 1238, 1242 and 1244 in the conformance test, and frames in memory for clip wrapping, Alpha, CRC, variable bitrate and the resolution independent (RI) rasters. By hand: frames encoded with FFmpeg for the bmx HD Compression IDs, except 1260, and FFmpeg MXF files for 1270 to 1274. Negative tests: `test/cli/smpte_codec_unit.py` and mutants `vc3_*`. No official validator exists; this page does not certify conformance.

FFmpeg writes header version 1 in 1258 and 1259 frames, where ST 2019-1 7.2.1 asks for 2, and Stored Width and Height that are not multiples of 16 for RI rasters such as 1998x1080. The checker reports both.

Thin rasters 1244, 1258, 1259 and 1260: bmx used to write Sampled Width and Display Width 1920 (1280 for 1258) with Stored Width 1440 (960). It now writes the Stored Width in both, as Table 5 and ST 377-1 G.1.2 require. The Avid flavour keeps the full raster width. The conformance test checks that 1244 passes.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5 | Introduction | INFO | |
| 6.1, Table 1 | Picture element key, byte 15 0Ch (frame) or 0Dh (clip) | CHK | The element type needs a VC-3 label with byte 15 01h or 02h. |
| 6.1.1 | Element count | CHK | Under ST 379-1. |
| 6.1.3 | Element number unique and constant | CHK | Under ST 379-1 and ST 377-1 10.6. |
| 6.2 | BER length field 4 bytes (frame), 8 bytes (clip) (should) | CHK | WARN. |
| 6.3.1 | Value: one VC-3 Compressed Frame | CHK | For each frame: header prefix, version and size, Compression ID, raster, bit depth, scan type, flags, one or two coding units in order, frame size (Tables C.1, C.2 and formula 7.1), End-Of-Frame signature. |
| 6.3.2 | Value: concatenated VC-3 Compressed Frames | CHK | The same. A clip with a variable bitrate does not say where its frames end: only the first one is read. |
| 6.3 | Compressed payload and CRC | INFO | Rules of ST 2019-1. The payload is not decoded and the CRC is not computed. |
| 7, Table 2 | Essence Container label | CHK | Bytes 15 and 16: 0100h or 0200h. |
| 8, Tables 3 and 4 | Picture Essence Compression label | CHK | Bytes 9 to 13 04 01 02 02 71; byte 14 in Table 4 and equal to the Compression ID of the frames; bytes 15 and 16 zero. |
| 9 | CDCI or RGBA descriptor for each Essence Element | CHK | Set kind 28h or 29h; RGBA only with 1256 and 1270. |
| 9 | Values match the VC-3 bitstream | CHK | Each different frame header is compared with the descriptor of its Track. |
| 9, Table 5 | Generic Picture values | CHK | HD: Stored, Sampled and Display Width and Height from Table 4; Frame Layout; Video Line Map {42,0}, {21,584}, {26,0}. RI: Stored values the coded ones in multiples of 16, Sampled the coded ones, Display the same as Sampled, Frame Layout 0. Aspect Ratio against the pixel aspect ratio of the frame, within 1 %, when the frame has one. |
| 9, Table 5 | Video Line Map of RI rasters | INFO | Amendment 1 asks for the one of the signal standard "where applicable". |
| 9, Table 5 | Transfer Characteristic | INFO | Removed by Amendment 1. |
| 9, Table 6 | CDCI values | CHK | Component Depth 8, 10 or 12 and not less than that of the frames (Amendment 1), Horizontal and Vertical Subsampling, Alpha Sample Depth equal to Component Depth when the frames have Alpha and not defined for HD frames without it. |
| 9, Table 7 | RGBA values | CHK | Component Max and Min Ref, Alpha Max and Min Ref. Pixel Layout under ST 377-1 G. No bmx RGBA VC-3 output to test against. |
| 9 | Other items use the ST 377-1 default | INFO | A statement without a "shall". |
| 10.1 | Alignment | INFO | Recommendation dropped. |
| 10.2 | Index Table | CHK | ERROR when a variable bitrate has none. WARN when a constant bitrate has none, or when VC-3 is the only element and the Edit Unit Byte Count is not constant. |
