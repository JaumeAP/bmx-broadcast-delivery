# SMPTE EG 42:2015 clause matrix (MXF Descriptive Metadata guideline)

No check in `tools/smpte_check/`. EG 42 is an engineering guideline for the MXF descriptive metadata schemes (ST 380M, DMS-1, and the other frameworks). It is informative and sets no file requirement that the checker can test. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `INFO` means informative, `NOT` means no check. The result is "no mismatch found", never a certificate. The text is `eg0042-2015.md` of the normativas repository.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| Introduction, 1, 2, 3 | Use dimensions, user requirements, scope, references, glossary | INFO | |
| 4.1 to 4.4 | DM tracks (timeline, event, static), DM segments, DM source clips | NOT | Track and segment structure not checked by `mxf_smpte_check.py`. |
| 4.5 | Identification of DM schemes through the UL | NOT | Scheme ULs not compared with a list. |
| 4.6, 6.2 | Multiple DM schemes in one MXF file | NOT | Not checked. |
| 5.1, 5.1.1, 5.1.2 | KLV coding, primer pack local tags, strong and weak references | PART | Primer pack and local tags are parsed by `mxf_structure.py` (ST 377-1 checks); reference rules not checked. |
| 5.2, 5.2.1, 5.2.2 | XML coding of MXF metadata | INFO | Not used by the checker. |
| 6.1 | Non-MXF DM schemes carried in MXF | INFO | Guidance. |
| 7.1, 7.1.1, 7.1.2 | File recovery and partial restore | INFO | Operational guidance. |
| Annex A | DM characteristics | INFO | Informative. |

Result: no EG 42 rule is reported by `mxf_smpte_check.py`.
