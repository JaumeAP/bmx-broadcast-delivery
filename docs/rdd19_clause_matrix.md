# SMPTE RDD 19:2011 clause matrix (Dolby E with video above 30 Hz, guideline)

No check in `tools/smpte_check/`. RDD 19 is a guideline for synchronisation, switching and detection of Dolby E with progressive video at 50, 59.94 and 60 Hz. It concerns the broadcast chain, not the MXF file structure. Its rules apply to the Dolby E timing that the writer `meta/dolby_e_delivery/dolby_e_delivery.sh` produces, and the table of the Dolby E carriage is in [dolby_e_delivery.md](dolby_e_delivery.md). Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check, `INFO` means informative or outside the MXF file. The result is "no mismatch found", never a certificate. The text is `SMPTE_RDD19-2011.md` of the normativas repository.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 1, 2, 3, 4 | Scope, related documents, introduction, terms | INFO | |
| 5 | Synchronisation of Dolby E and progressive video at 50, 59.94 and 60 Hz | INFO | Broadcast timing, not checked from the file. |
| 6 | Switching of Dolby E with progressive video at 50, 59.94 and 60 Hz | INFO | Broadcast operation. |
| 7 | Dolby E detection | INFO | Receiver behaviour. |
| 8 | Medium and long term view | INFO | |
| 9 | Guidelines for MPEG encoding | INFO | Encoder guidance, outside the checker. |
| 10 | Dolby E pass-through | INFO | Broadcast chain. |

Result: no RDD 19 rule is reported by `mxf_smpte_check.py`. Scope note: RDD 19 is not an MXF file rule; keep or drop it from the list according to the MXF-only rule.
