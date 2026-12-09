# SMPTE RDD 6:2008 clause matrix (Dolby E and Dolby Digital metadata payload)

No check is implemented for this document. RDD 6 defines the serial metadata frame and the payload of Dolby E and Dolby Digital metadata in AES3 data. The checker reads no Dolby E or Dolby Digital payload from the file. `meta/dolby_e_delivery/dolby_e_delivery.sh` writes Dolby E tracks but does not check RDD 6 fields. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check, `INFO` means informative. The result is "no mismatch found", never a certificate. The text is `SMPTE_RDD6-2008.md` of the normativas repository. The Dolby E carriage rules are in [dolby_e_delivery.md](dolby_e_delivery.md) (RDD 33, RDD 19).

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 1, 2, 3 | Scope, related documents, introduction | INFO | |
| 4.1, 4.2 | Serial metadata stream structure on an asynchronous link; metadata frame timing | NOT | Carriage in AES3 is covered by RDD 33 and ST 337, see dolby_e_delivery.md. |
| 5.1, 5.1.1, 5.1.2, 5.2 | Metadata subframe, sync and data segments, metadata frame fields | NOT | Not decoded. |
| 6.1, 6.1.1, 6.1.2 | Dolby E Complete Metadata data segment | NOT | Not decoded. |
| 6.2, 6.2.1, 6.2.2 | Dolby E Essential Metadata data segment | NOT | Not decoded. |
| 7.1 to 7.3 | Dolby Digital program metadata data segments | NOT | Not decoded. |
| Annex A | Dynamic Range Control: dialnorm, compr, compr2 | INFO | Informative. |

Result: none. No rule of this matrix is in `mxf_smpte_check.py` or `mxf_iab.py`.
