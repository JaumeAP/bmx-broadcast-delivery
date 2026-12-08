# SMPTE ST 390:2011 (OP-Atom) clause matrix

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Status codes as there. Checker clause ids `390:x`; the checks apply when Operational Pattern label byte 13 is 10h. Positive test: bmx `--opatom` output. Negative tests: mutants `atom_*`. No official validator exists; this page does not certify conformance. bmx `-t avid` output deviates on purpose (see standards_layers.md).

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5 | One Top-Level File Package, one Essence Track, one internal Essence Container | CHK | Package and track counts, Essence Container Data link, Multiple Descriptor refused (390:5, 8.2.1, 8.2.2). |
| 5 | Primary Package is the Top-Level File Package | CHK | 390:7.2. |
| 5 | Run-in zero | CHK | 390:5. |
| 5 | Header Partition closed and complete | CHK | Footer Partition too (390:6.1). |
| 5 | Index Table in the Footer Partition, not sparse | CHK | Footer index durations sum to the essence duration, compared in seconds (390:8.2.4). |
| 5 | No Header Metadata repetition | CHK | Header Metadata outside the header partition is an error. |
| 5 | One data stream per partition, each stream in one partition | CHK | Essence and index in one partition, or essence of one BodySID in several partitions. |
| 6.1, Table 1 | General constraints | CHK | One Material Package, one Top-Level File Package. Source Clips per track: 1 or more, nothing to check. |
| 7.2 | Constraints on the packages | CHK | See 5. |
| 7.3, Tables 2 and 3 | OP label | CHK | Bytes 15 and 16 zero; byte 14 bits 0 and 1 against the Material Package; bits 2 to 7 zero; Registry Version 2 (WARN). |
| 7.3.1 | Minimum implementation | PART | Timecode Track in the Material Package not checked here. |
| 8.1 | Essence Container identification | CHK | One entry per Partition Pack batch (390:8.1). Preface batch under 378:7.1 applies to OP1a only. |
| 8.2.1 | Continuity | PART | Single Descriptor only; constant values not checked. |
| 8.2.3 | Number of essence elements | INFO | Minority of unreferenced elements not measurable. |
| 8.2.4 | Index Tables | CHK | See 5. WARN when FooterPartition is 0 and there is no Random Index Pack. |
| 9 | Recommended partitioning | PART | Only the shall-level rules above. |
| Annex B | Synchronization examples | INFO | |
