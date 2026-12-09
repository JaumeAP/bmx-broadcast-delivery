# SMPTE ST 429-19:2023 clause matrix (D-Cinema Packaging, DCP Operational Constraints for Immersive Audio)

Checker: the Immersive Audio Track File rule of ST 429-18 (`mxf_iab.py`, `429-18:*`) covers clause 7.2 only. The other clauses concern the DCP packaging and the CPL, and the MainSound sound track files, which are outside the single MXF file the checker reads. The Sound Track File rules of 7.1 are not checked. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `PART` means only the listed rule is checked, `NOT` means no check, `INFO` means outside the MXF file. The result is "no mismatch found", never a certificate. The text is `SMPTE_ST429-19-2023.md` of the normativas repository.

| Clause | Subject | Status | Checker | Notes |
|---|---|---|---|---|
| 5 | DCP packaging per ST 429-2 | INFO | | DCP packaging, outside the MXF file. |
| 6.1 to 6.4 | Immersive Audio Composition, minimum contents, AuxData track, CPL extension, FSKSync token | INFO | | CPL, outside the MXF file. |
| 7.1.1 | MainSound track files in an Immersive reel carry an FSK sync signal on channel 14 | NOT | | Sound Track File not read. |
| 7.1.2 | Sound Track Files carry no Immersive Sound programme essence | NOT | | Not checked. |
| 7.1.3 | ChannelAssignment label Configuration 4 (ST 429-2) | NOT | | Not checked on the sound track file. |
| 7.2 | Immersive Audio Track Files wrapped as ST 429-18 | PART | `429-18:6.1`, `429-18:8`, `429-18:9`, `429-18:11`, `429-18:12.1`, `429-18:6.3`, `429-18:7.2.2` | Immersive Audio Track File checks of ST 429-18 apply; see [st429-18_clause_matrix.md](st429-18_clause_matrix.md). |

Result: 7.2 is checked by the ST 429-18 rules only. No rule for 7.1 or the CPL is in `mxf_smpte_check.py`.
