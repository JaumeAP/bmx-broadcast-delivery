# SMPTE ST 381-1:2005 (MPEG in the Generic Container) clause matrix

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md) and [st379_clause_matrix.md](st379_clause_matrix.md). Status codes as there. Checker clause ids `381-1:x`, module `tools/smpte_check/mxf_mpeg.py`. The checks apply when an Essence Container label has byte 13 = 02h and byte 14 = 04h, 07h, 08h or 09h (Table 5). The same module checks ST 381-3 (AVC), see [st381-3_clause_matrix.md](st381-3_clause_matrix.md). Positive tests: bmx MPEG-2 long GOP output (`-t op1a --mpeg2lg_*`, `-t rdd9`, `-t as10`). Negative tests: mutants `mpeg_*` on the MPEG-2 long GOP file. No official validator exists; this page does not certify conformance.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 4.3 | MXF tracks, Origin for long GOP | INFO | Origin choice depends on the source stream. Material Package and Top-Level File Package durations for OP1a: see ST 378 6.2. |
| 4.5.3 | TS/PS demultiplexing order, zero-duration elements | INFO | Needs the source multiplex. |
| 5 | Multiplexes split into their component streams | INFO | |
| 5.1, 5.1.1, 5.1.2 | Frame wrapping: one video access unit per Content Package, audio and data aligned to it | PART | Content Package layout under ST 379-1 and ST 377-1 10.6. Access unit boundaries need the elementary stream parser, not done. |
| 5.1.3 | 3:2 sequences | INFO | |
| 5.2 | Clip wrapping | PART | Length field size only (6.x.4). |
| 5.3 | Custom wrapping | PART | Length field consistency only. |
| 6 | Video in Picture, audio in Sound, other streams in Data elements | INFO | Stream type needs the elementary stream. |
| 6.1.2, 6.2.2, 6.3.2 | Element type byte 15: 05h frame, 06h clip, 07h custom | CHK | Frame and clip element types need an MPEG label with byte 16 01h or 02h. |
| 6.1.3, 6.2.3, 6.3.3 | Element number unique within an item | CHK | Under ST 379-1 7.1 and ST 379-2 8.5.1. |
| 6.1.4, 6.2.4, 6.3.4 | BER length field 4 bytes (frame), 8 bytes (clip), consistent (custom) | CHK | Per element key over the whole file. |
| 6.1.5, 6.2.5, 6.3.5 | Element value is the access unit or the clip | INFO | Needs the elementary stream parser. |
| 6.4.1 to 6.4.4 | Fill, other elements, system elements, KAG | INFO | ST 377-1 and ST 379-1 rules apply and are checked there. |
| 7, Tables 5 and 6 | Essence Container label | CHK | Byte 16 in Table 6 (00h and 09h to 7Eh refused); PS and TS (08h, 09h): byte 15 equals byte 14 and byte 16 is 02h. Byte 15 stream_id for ES not checked against the stream. |
| 8 | Multiple Descriptor for several elements | INFO | ST 377-1 rule. |
| 8.1, Table 7 | MPEG Video Descriptor for MPEG-2 long GOP | PART | WARN when an MPEG-1/2 video descriptor (coding label byte 14 0xh or 1xh) is not set kind 51h: the coding label does not separate long GOP from I-frame only. Items are optional; values not compared with the stream. |
| 8.1.1, Table 8 | Descriptor key | CHK | Set kind 01.51h is how the descriptor is recognised. |
| 8.1.2 | MPEG descriptors copied into MXF | INFO | |
| Annex A.1 | Edit units and index tables | INFO | |
| Annex A.2 | Index Entry flags of MPEG-2 long GOP | PART | Random Access (bit 7) implies Sequence Header (bit 6); I frame (bits 1-0 = 00) has Key Frame Offset 0; Key Frame Offset never positive. Entries with bit 3 (offsets out of range) skip the offset checks. Strict prediction bits 5 and 4 need the stream. Applies to IndexSIDs whose File Package has an MPEG Video Descriptor. |
| Annex A.3, A.4 | Delta entries for extra items | PART | Delta Entry Array structure under ST 377-1 11.2.3; element-by-element order not compared with the Content Package. |
| Annex A.5 | Indexing of fill items | INFO | |
| Annexes B to E | Informative | INFO | |
