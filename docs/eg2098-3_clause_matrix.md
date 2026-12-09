# SMPTE EG 2098-3:2020 clause matrix (Immersive Audio Renderer Expectations and Testing Recommendations)

No check is implemented for this document. It is an engineering guideline for renderer behaviour and renderer listening tests. It defines no file structure, labels or bitstream syntax, so nothing in an MXF file can be checked against it. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check, `INFO` means informative or no testable file requirement. The result is "no mismatch found", never a certificate. The text is `SMPTE_EG2098-3-2020.md` of the normativas repository.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 3 | Terms: Active and Conditional Metadata, Renderer, Renderer Configuration, Ideal Environment, Test Vector, RLP, Room Coordinate Model | INFO | Definitions only. |
| 4, 8, 9 | Renderer testing process, test conditions, test procedure | INFO | Listening and rendering tests, outside the file checker. |
| 5, 5.1 | Metadata items that affect rendering, systemwide constants | NOT | Constants could be compared with ST 2098-1 values; not done. |
| 6.1 | Subjective attributes | INFO | Perceptual, not testable from a file. |
| 6.2 | Channel-based expectations (routing, remap, conditional bed) | INFO | Renderer behaviour. |
| 6.3.1 to 6.3.6 | Object expectations: position, snap tolerance, spread, gain, decorrelation, zone exclusions | INFO | Renderer behaviour. |
| 7 | Expectations in non-ideal environments | INFO | Loudspeaker layout dependent. |
| 10 | Example tests | INFO | Test designs. |

Related: the metadata rules that a file can be checked against are in ST 2098-1 (see [st2098-1_clause_matrix.md](st2098-1_clause_matrix.md)).
