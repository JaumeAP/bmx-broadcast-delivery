# SMPTE RDD 33:2015 clause matrix (Dolby E data type in AES3, ST 337 and ST 338)

No check in `tools/smpte_check/` for the RDD 33 Dolby E burst. The writer `meta/dolby_e_delivery/dolby_e_delivery.sh` applies the rules of RDD 33 for the frame rates it supports, and the rules are listed with their sources in [dolby_e_delivery.md](dolby_e_delivery.md). The checker reads the broadcaster profile table, which does not hold the burst rules. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check, `INFO` means informative. The result is "no mismatch found", never a certificate. The text is `SMPTE_RDD33-2015.md` of the normativas repository.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 1, 2, 3 | Scope, references, definitions and acronyms | INFO | |
| 4.1 | Overview of Dolby E in AES3 | INFO | |
| 4.2 | burst_preamble | NOT | Not checked. |
| 4.3 | data_type identifier (28, Dolby E) | NOT | Not checked. |
| 4.4 | data_type_dependent | NOT | Not checked. |
| 4.5 | data_stream_number | NOT | Not checked. |
| 4.6 | Dolby E burst_payload | NOT | Not decoded. |
| 4.7 | Dolby E sampling frequency | NOT | Not checked. |
| 4.8 | Dolby E reference point | NOT | Not checked. |
| 4.9 | Standard repetition rate (Table 2) and the 29.97 sequence | NOT | Writer applies it; checker does not. |
| 4.10 | Standard decode latency | NOT | Not checked. |
| 4.11 | Dolby E reference position (Table 4) | NOT | Writer applies it; checker does not. |
| 4.12 | Guard band | NOT | Not checked. |
| 4.13 | Pause data bursts between Dolby E bursts | NOT | Not checked. |
| Annex A | Bibliography | INFO | |

Result: no RDD 33 rule is reported by `mxf_smpte_check.py`.
