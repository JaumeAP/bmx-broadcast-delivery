# SMPTE ST 378:2004 (OP1a) clause matrix

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Status codes as there: CHK, PART, TST, PEND, INFO. Checker: `tools/smpte_check/mxf_smpte_check.py`, clause ids `378:x`. Negative tests: `test/cli/smpte_check_mutants.py`. No official validator exists; this page does not certify conformance.

The checks apply when the Operational Pattern label has Item Complexity 01h and Package Complexity 01h (OP1a).

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5.1, Table 1 | General constraints | CHK | One Material Package, one Source Clip per Material Package Essence Track, one Top-Level File Package (378:5.1, 8.3.1). Index Tables optional, Body Partitions optional: nothing to check. |
| 6.2 item 1 | One Source Clip per Material Package track | CHK | 8.3.1 Single Item. |
| 6.2 item 2 | File Package has one track per essence element | CHK | Track Numbers against essence element keys (379-1:7.3), both directions; Compound Items excluded. |
| 6.2 item 3 | Same duration of all tracks | CHK | 378:6.2, compared in seconds across Material and File Package tracks. |
| 6.2 item 4 | Material Package start time | INFO | Permitted, not testable. |
| 6.2 item 5 | Source Packages as history | INFO | |
| 6.3, Table 2 | OP label | CHK | Bytes 13 and 14 select OP1a; byte 16 shall be 00h (378:6.3). |
| 6.4 | Qualifiers | PART | Bit 1 against Essence Container Data and bit 3 against Essence Track count (8.3.3). Bit 2 (streamable) not checked. |
| 6.5 | Minimum implementation | PART | Timecode Track in Material and File Package: WARN when absent (IMF track files omit it). The required Sets are covered by Annex A and B checks. |
| 7.1 | Essence Container identification | CHK | Preface EssenceContainers equals Partition Pack EssenceContainers; each Descriptor label is listed (378:7.1). |
| 7.2.1 | Number of essence elements | INFO | |
| 7.2.2 | Interleaving | CHK | 10.6: same KLV packets in the same order in every grouping. |
| 7.2.3 | Continuity | INFO | Descriptor values constant over the track: by construction. |
| 7.2.4 | Number of essence tracks | CHK | See 6.2 item 2. |
| 7.2.5 | Body partitions | INFO | Optional for the encoder. |
