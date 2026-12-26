# SMPTE ST 2067-5:2020 clause matrix (IMF Essence Component)

Checker: `tools/smpte_check/mxf_imf.py`. A file does not say that it is an IMF Track File, so the checks run on request (`mxf_smpte_check.py --imf`, or `--imf-adm`) and for every ST 2067-201 file. The values of the shim parameters are those of ST 2067-2 ([st2067-2_clause_matrix.md](st2067-2_clause_matrix.md)). The rules with "should" are reported as WARN. The report says "verified against SMPTE ST 2067-5" when no rule fails, never "certified". Writer: `-t imf` ([imf_track_files.md](imf_track_files.md)). "unit" is `test/cli/smpte_imf_unit.py`; "file" is `test/cli/test_smpte_conformance.cmake`, which checks an audio and a JPEG 2000 file of raw2bmx, and an OP1a file that is not an IMF Track File.

| Clause | Subject | Checker | Test |
|---|---|---|---|
| 1 to 4 | Scope, references, overview, shims | nothing to check in a file | |
| 5.1.1 items 1 and 2, 5.1.2, 5.1.3 | MXF Generic Container, one Essence Container, one essence track, one type of essence element | `2067-5:5.1.2`, `5.1.3`, `5.1.4` | unit, file |
| 5.1.1 items 3 to 5, 5.1.7, 5.1.8 | Picture frame-wrapped, audio clip-wrapped | `2067-5:5.1.7`, `5.1.8` | unit |
| 5.1.1 item 6, 5.1.5 Table 3 | Regular partitions: the duration varies less than 1 s | `2067-5:5.1.5` | unit |
| 5.1.1 item 7, 5.1.5 | One type of data in each partition | `2067-5:5.1.5` | unit, file |
| 5.1.1 item 8, 5.3 | Header or footer partition closed and complete | `2067-5:5.1.1` | unit |
| 5.1.1 item 9, 5.1.6 | Index tables complete, and distributed (an index partition for each essence partition) | `2067-5:5.1.1`, `2067-2:5.1.4`; `mxf_iab.py` counts the entries of IAB files | unit, file |
| 5.1.1 item 10, 5.2.1 | OP1a, internal, streamable, one track | `2067-5:5.2.1` | unit, file |
| 5.1.1 item 11, 5.2.3 | No System Item | `2067-5:5.2.3` (WARN) | unit |
| 5.1.1 item 12, 5.2.5 | KAG size 1 | `2067-5:5.2.5` | unit |
| 5.1.1 item 13, 5.3 | The Primary Package is the top-level File Package | `2067-5:5.1.1` | unit |
| 5.1.1 item 14 | Fill of 8 KiB in the header partition of a new file | `2067-5:5.1.1` (WARN: a file that was extended has less) | unit |
| 5.1.1 item 15, 5.3.1 | Generation UID | `2067-5:5.3.1` (WARN). The clause says that every set shall have one, under the rules of ST 377-1, where a set without it belongs to the first Identification (7.5.2). The sample file of ST 2067-204 has none. The references are checked with ST 377-1 | unit |
| 5.1.5 | Clip-wrapped file: header, one body partition with the essence, one with the index table, footer | `2067-5:5.1.5` | unit |
| 5.1.5 | Random Index Pack | `2067-5:5.1.5` | unit |
| 5.1.8 | Constant bit rate audio has a calculated index table | `2067-5:5.1.8` | unit |
| 5.1.9 | Data | defined by the application | |
| 5.2.2 | One Essence Container label | `2067-5:5.2.2` | unit |
| 5.2.4 | Timecode | several tracks are accepted | |
| 5.3 | No Run-In, a footer partition, its Header Metadata closed and complete | `2067-5:5.3` | unit |
| 5.3, Table 9 | One Material Package with one essence track, one top-level File Package, one Essence Container Data set with different BodySID and IndexSID | `2067-5:5.3` | unit |
| 5.3, Table 9 | Track Edit Rate: the rate of the content packages, or the audio sampling rate | `2067-5:5.3` | unit |
| 5.3, Table 9 | Static Track discouraged, no Network or Text Locator | `2067-5:5.3` (WARN) | unit |
| 5.3, Table 9 | Durations of Sequences and Source Clips | ST 377-1 checks | |
| 5.3, Table 9 | Items of the MPEG Video Descriptor; Wave Audio, VBI and ANC descriptors; Multiple Descriptor for VBI with ANC only | `2067-5:5.3` | unit |
| 5.3, Table 9 | One Identification for each device that changed the file; lower-level packages kept | rule for applications | |
| 5.4.1 | Metadata schemes identified in the Preface | ST 377-1 checks of the DM Schemes | |
| 6 | Generic shim | informative form for application documents | |
