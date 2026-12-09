# SMPTE EG 42:2015 clause matrix (MXF Descriptive Metadata guideline)

No check in `tools/smpte_check/`. EG 42 is an engineering guideline for the MXF descriptive metadata schemes (ST 380M, DMS-1, and the other frameworks). It is informative and sets no file requirement that the checker can test. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `INFO` means informative, `NOT` means no check. The result is "no mismatch found", never a certificate. The text is `eg0042-2015.md` of the normativas repository.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 1, 2, 3 | Scope, references, glossary | INFO | |
| 4 | MXF descriptive metadata: frameworks, sets and their use | INFO | Guidance on use. |
| 5 and later | Recommended use of DM frameworks, application examples | INFO | Guidance only. |
| Schemes | Descriptive metadata sets in the Header Metadata (ST 380M) | NOT | Set contents not decoded by the checker. Sets are kept as extension or known sets by `mxf_structure.py`. |

Result: no EG 42 rule is reported by `mxf_smpte_check.py`.
