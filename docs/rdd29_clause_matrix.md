# SMPTE RDD 29:2019 clause matrix (Dolby Atmos Bitstream Specification)

No check in `tools/smpte_check/` for the RDD 29 bitstream. RDD 29 defines the ATMOSFrame, BedDefinition, ObjectDefinition and AudioDataDLC syntax. The checker parses the ST 2098-2 IAB bitstream (`mxf_iab.py`). Whether that parser reads the RDD 29 syntax unchanged is not verified in this matrix, so no row is marked as checked. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check, `INFO` means informative. The result is "no mismatch found", never a certificate. The text is `SMPTE_RDD29-2018.md` of the normativas repository.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 1, 2 | Scope, bitstream organization (ATMOSFrame, BedDefinition, ObjectDefinition, AudioDataDLC) | INFO | |
| 3.1 to 3.4 | Position, relative distance, amplitude gain, Plex coding | NOT | Coding not checked. |
| 4.1 | ReadElement() syntax | NOT | Not checked against RDD 29. |
| 4.2 | ATMOSFrame() syntax | NOT | Not checked against RDD 29. |
| 4.3 | BedDefinition1() syntax | NOT | Not checked against RDD 29. |
| 4.4 | ObjectDefinition1() syntax | NOT | Not checked against RDD 29. |
| 4.5 | AudioDataDLC() syntax | NOT | Not checked against RDD 29. |
| 5.1 | ReadElement() data fields: ElementID, ElementSize | NOT | Not checked. |
| 5.2.1 to 5.2.4 | ATMOSFrame() data fields: ATMOSVersion, SampleRate, BitDepth, FrameRate | NOT | Not checked against RDD 29 values. |

Result: no RDD 29 rule is reported by `mxf_smpte_check.py`.
