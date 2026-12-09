# SMPTE 380M-2004 clause matrix (MXF Descriptive Metadata Scheme-1, DMS-1)

No check in `tools/smpte_check/` for the DMS-1 set contents. The checker reads the Header Metadata sets generically (`mxf_structure.py`) and the ST 377-4 MCA labels (`mxf_mca.py`); it does not validate the DMS-1 framework or set properties. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check, `PART` means only the listed rule is checked, `INFO` means informative. The result is "no mismatch found", never a certificate. The text is `st0380-2004.md` of the normativas repository.

| Clause | Subject | Status | Checker | Notes |
|---|---|---|---|---|
| 1, 2, 3, 4 | Scope, references, glossary, introduction, frameworks | INFO | | |
| 5.1 | Metadata coding (KLV) | PART | `mxf_structure.py` | Set keys parsed as ST 377-1 sets; DMS-1 meaning not checked. |
| 5.2 | Universal label for DM schemes | NOT | | Scheme label not compared with a list. |
| 5.3 | Generic modelling diagrams | INFO | | |
| 5.4 | DM set keys, bytes 14 and 15 (Table 3) | NOT | | Not checked. |
| 5.5 | Recommended minimum implementation | INFO | | |
| 5.6 | Language inheritance | NOT | | Not checked. |
| 5.7 | Controlled or enumerated values | NOT | | Not checked. |
| 5.8.1, 5.8.2 | Dynamic document: new sets and properties in a framework | INFO | | Dynamic document rules; any extension set is kept as `KIND_EXTENSION`. |
| Annex A | DMS-1 frameworks and set definitions (normative) | NOT | | Property-level rules not checked. |
| Annex B, C | Summary of set properties, class structure | INFO | | Informative. |
| Annex D | Implementing DMS-1 | INFO | | Informative. |

Result: no ST 380M rule is reported by `mxf_smpte_check.py`.
