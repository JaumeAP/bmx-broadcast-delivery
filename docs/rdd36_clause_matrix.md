# SMPTE RDD 36:2022 clause matrix (Apple ProRes Bitstream Syntax and Decoding Process)

No check in `tools/smpte_check/`. The ProRes bitstream is read by bmx's parser `src/essence_parser/RDD36EssenceParser.cpp` when it writes IMF ProRes Image Track Files (RDD 45, see [imf_prores_track_files.md](imf_prores_track_files.md)). That parser raises a bmx exception on some header fields (rows marked PART). The exceptions apply to reading the bitstream while writing; they are not MXF file checks, and the checker never runs them. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check, `INFO` means informative. The result is "no mismatch found", never a certificate. The text is `SMPTE_RDD36-2022.md` of the normativas repository.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 1 to 3 | Scope, references, notation | INFO | |
| 4 | ProRes frame structure | NOT | Frame layout not validated as a whole. |
| 5.1.1 | Frame header syntax: frame_identifier `icpf` | PART | Parser: exception if not `icpf`. |
| 5.1.1 | Frame header: bitstream version | PART | Parser: exception if version unsupported. |
| 5.1.1 | Frame header: horizontal_size, vertical_size | PART | Parser: exception if either is 0. |
| 5.1.1 | Frame header: chroma_format | PART | Parser: exception if unsupported. |
| 5.1.1 | Frame header: interlace_mode | PART | Parser: exception unless progressive, TFF or BFF. |
| 5.1.2 | Stuffing syntax, zero_byte | NOT | Not checked. |
| 5.2, 5.2.1 | Picture syntax and header, picture_size, slice table | NOT | Not checked. |
| 5.3, 5.3.1 to 5.3.3 | Slice, scanned coefficients, scanned alpha | NOT | Not checked. |
| 6.1, 6.1.1 | Frame semantics: frame_size, frame_identifier, frame_rate_code, colour and matrix values | NOT | frame_rate_code is ignored by readers (RDD 45); other values not checked. |
| 6.1.2 | Stuffing semantics | NOT | Not checked. |
| 6.2, 6.2.1 | Picture semantics: width_in_mb, height_in_mb, slice_size_in_mb, log2 slice size | NOT | Not checked. |
| 7 and annexes | Decoding process, quantization matrices, alpha | INFO | Decoding is not performed by bmx. |

Result: the parser rows are exercised by the RDD 36 test files of the bmx test suite (`test/` set `rdd36`). No rule of this matrix is in `mxf_smpte_check.py`.
