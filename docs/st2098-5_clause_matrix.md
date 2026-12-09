# SMPTE ST 2098-5:2018 clause matrix (D-Cinema Immersive Audio Channels and Soundfield Groups)

No check is implemented for this document. It names channels and soundfield groups (Table 1, Table 2) for use with the ST 428-12 parameters and the ST 2098-2 bitstream labels, but the checker does not map channel names or soundfield group compositions. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check. The result is "no mismatch found", never a certificate. The standard text is `SMPTE_ST2098-5-2018.md` of the normativas repository.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5 | ST 428-12 parameters apply to Immersive Audio Channels and Soundfield Groups, except the UL and the Soundfield Group symbol | NOT | Not checked. |
| 6, Table 1 | Immersive Audio Channel names and abbreviations (Lh, Rh, Ch, Lsh, Rsh, Lssh, Rssh, Lrsh, Rrsh, Lts, Rts, Ts) used when referencing channels | NOT | Channel labels are not mapped to names. |
| 7, Table 2 | Soundfield Group composition: 9.1OH, 9.1HT, 11.1HT, 13.1HT, 15.1HT | NOT | Group contents are not compared with the channels of the file. |
| Annex B | Immersive Loudspeakers | INFO | Informative. |
| Annex C | Immersive Soundfield Configuration diagrams | INFO | Informative. |

Related rules that do run: IAB and D-Cinema Immersive checks in `mxf_iab.py` (ST 2067-201, ST 429-18), which do not read these names.
