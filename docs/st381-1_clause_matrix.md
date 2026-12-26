# SMPTE ST 381-1:2005 (MPEG in the Generic Container) clause matrix

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md) and [st379_clause_matrix.md](st379_clause_matrix.md). Status codes as there. Checker clause ids `381-1:x`, modules `tools/smpte_check/mxf_mpeg.py` (labels, keys) and `mxf_mpeg2.py` (MPEG-2 video streams). The checks apply when an Essence Container label has byte 13 = 02h and byte 14 = 04h, 07h, 08h or 09h (Table 5). The same module checks ST 381-3 (AVC), see [st381-3_clause_matrix.md](st381-3_clause_matrix.md). Positive tests: bmx MPEG-2 long GOP output (`-t op1a --mpeg2lg_*`, `-t rdd9`, `-t as10`). Negative tests: mutants `mpeg_*` on the MPEG-2 long GOP file and `test/cli/smpte_mpeg2_unit.py`. PES, program and transport streams, MPEG-1, MPEG-4, MPEG audio and custom wrapping are not read as streams: the report then says "not read" and not "verified". No official validator exists; this page does not certify conformance.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 4.3 | MXF tracks, Origin for long GOP | INFO | Origin choice depends on the source stream. Material Package and Top-Level File Package durations for OP1a: see ST 378 6.2. |
| 4.5.3 | TS/PS demultiplexing order, zero-duration elements | INFO | Needs the source multiplex. |
| 5 | Multiplexes split into their component streams | INFO | |
| 5.1, 5.1.1, 5.1.2 | Frame wrapping: one video access unit per Content Package, audio and data aligned to it | CHK | Every element is parsed: one frame, or two fields of opposite parity. |
| 5.1.3 | 3:2 sequences | INFO | |
| 5.2 | Clip wrapping | CHK | The clip is parsed as one stream. |
| 5.3 | Custom wrapping | PART | Length field consistency only. |
| 6 | Video in Picture, audio in Sound, other streams in Data elements | CHK | From the stream_id of the label. |
| 6.1.2, 6.2.2, 6.3.2 | Element type byte 15: 05h frame, 06h clip, 07h custom | CHK | Frame and clip element types need an MPEG label with byte 16 01h or 02h. |
| 6.1.3, 6.2.3, 6.3.3 | Element number unique within an item | CHK | Under ST 379-1 7.1 and ST 379-2 8.5.1. |
| 6.1.4, 6.2.4, 6.3.4 | BER length field 4 bytes (frame), 8 bytes (clip), consistent (custom) | CHK | Per element key over the whole file. |
| 6.1.5, 6.2.5, 6.3.5 | Element value is the access unit or the clip | CHK | Starts with a sequence, GOP or picture header. |
| 6.4.1 to 6.4.4 | Fill, other elements, system elements, KAG | INFO | ST 377-1 and ST 379-1 rules apply and are checked there. |
| 7, Tables 5 and 6 | Essence Container label | CHK | Byte 16 in Table 6 (00h and 09h to 7Eh refused); PS and TS (08h, 09h): byte 15 equals byte 14 and byte 16 is 02h. ES and PES: byte 15 is a stream_id of the kind of the descriptor. |
| 8 | Multiple Descriptor for several elements | INFO | ST 377-1 rule. |
| 8.1, Table 7 | MPEG Video Descriptor for MPEG-2 long GOP | CHK | Set kind 51h for a stream with P or B pictures. Every Item that is present, the coding label, the stored and sampled sizes and the subsampling against the stream; WARN for an Edit Rate that is not the rate of the stream. |
| 8.1.1, Table 8 | Descriptor key | CHK | Set kind 01.51h is how the descriptor is recognised. |
| 8.1.2 | MPEG descriptors copied into MXF | INFO | |
| Annex A.1 | Edit units and index tables | INFO | |
| Annex A.2 | Index Entry flags of MPEG-2 long GOP | CHK | Picture type, Sequence Header, Random Access, Temporal and Key Frame Offsets of every entry against the stream. Entries with bit 3 (offsets out of range) skip the offset checks. The prediction bits are compared with the picture type and the closed GOP; whether a B picture of an open GOP uses only one direction needs its motion vectors, not read. |
| Annex A.3, A.4 | Delta entries for extra items | CHK | A Delta Entry for every element; each leads to the start of its element (ST 377-1 11.2.3). |
| Annex A.5 | Indexing of fill items | INFO | |
| Annexes B to E | Informative | INFO | |
