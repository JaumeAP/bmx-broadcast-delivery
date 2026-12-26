# SMPTE ST 390:2011 (OP-Atom) clause matrix

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Status codes as there. Checker clause ids `390:x`; the checks apply when Operational Pattern label byte 13 is 10h. Positive test: bmx `--opatom` output. Negative tests: mutants `atom_*`, `test/cli/smpte_structure_unit.py`. No official validator exists; this page does not certify conformance. bmx `-t avid` output deviates on purpose (see standards_layers.md).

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
| 7.3.1 | Minimum implementation recommendation | CHK | WARN: one Preface, Content Storage and Essence Container Data Set, one or more Identification Sets, Timecode Track in the Material Package (390:7.3.1). |
| 8.1 | Essence Container identification | CHK | One entry in each Partition Pack batch and in the Preface EssenceContainers batch, both equal to the Descriptor label (390:8.1). |
| 8.2.1 | One Descriptor, no Multiple Descriptor | CHK | 390:8.2.1. |
| 8.2.1 | Descriptor values constant over the Essence Track | INFO | The header holds one value per property; whether the stream follows it is a rule of each essence mapping. |
| 8.2.2 | One Essence Track | CHK | 390:8.2.2. |
| 8.2.3 | Number of essence elements | INFO | Minority of unreferenced elements not measurable. |
| 8.2.4 | Index Tables | CHK | See 5. WARN when FooterPartition is 0 and there is no Random Index Pack. |
| 8.2.5 | Open headers while writing | INFO | Informative. |
| 9.1, 9.2 | Recommended partitioning | CHK | WARN: essence outside a Body Partition, an Index Table in a Body Partition that has no essence (390:9). The shall-level rules of clause 5 cover the rest. |
| Annex B | Synchronization examples | INFO | |
