# SMPTE ST 429-3:2023 clause matrix (D-Cinema Sound and Picture Track File)

Checker: `tools/smpte_check/mxf_st429_3.py`, on request (`--dcinema`) and for every file with an ST 429-18 descriptor. There is no detection by label: bmx OP-Atom files of other uses do not follow these rules. The checks of ST 377-1, ST 379-1, ST 390 (OP-Atom) and ST 429-20, which 6.1 requires, run too. The report says "verified against SMPTE ST 429-3" when no rule fails; it is not a certificate.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 6.1 | Conformance to ST 377-1, ST 429-20, ST 390 and ST 379-1 | their own checks | [st429-20](st429-20_clause_matrix.md), [st390](st390_clause_matrix.md), [st379](st379_clause_matrix.md) |
| 6.2 | OP-Atom, one Top-Level File Package and one Material Package | `429-3:6.2`, `390:*` | unit |
| 6.3.1, 8.2.3, 8.3.3 | Frame wrapping: as many elements as the Track has Edit Units; two in each for the stereoscopic files of ST 429-10 | `429-3:6.3.1` | unit |
| 6.3.2 | No interleaving: one essence track in the Body | `429-3:6.3.2` | unit |
| 6.3.3 | No System Item | `429-3:6.3.3` | unit |
| 6.3.4, 9.2.1 | Synthetic time code only: no Timecode Stream set, and the 3 partition rule leaves no place for its data | `429-3:9.2.1`, `429-3:6.3.5` | unit |
| 6.3.5, 9.1 | Header, one Body, Footer; closed and complete; Header Metadata only in the Header; Random Index Pack | `429-3:6.3.5` | unit, e2e |
| 6.3.6 | Standard Index Tables, Index Segments in the Footer only | `429-3:6.3.6` | unit, e2e |
| 6.3.7 | KAG 1 | `429-3:6.3.7` | unit |
| 6.3.8 | All picture (or sound) essence of one type: Picture Essence Coding (3201h) or Sound Essence Coding (3D06h) equal across the descriptors | `429-3:6.3.8` | unit |
| 6.3.9 | One edit rate for the essence tracks (Time Code tracks left out) | `429-3:6.3.9` | unit, e2e |
| 6.3.10 | The Essence Container says that it is encrypted (ST 429-6) | `429-6:6` | unit |
| 6.3.11 | KLV Fill allowed | ST 377-1 checks | |
| 7 | Essence Container and Operational Pattern labels in every Partition Pack, Preface and File Descriptor; bit 0 of byte 14 is 0 | `390:8.1`, ST 377-1 checks, `429-3:7` | unit |
| 8.2.1, 8.3.1 | The elements are Generic Container Picture (or Sound) Elements, one in each Content Package | `429-3:8.2.1`, `429-3:8.3.1`, `429-3:6.3.1` | unit |
| 8.2.2 | All pictures have the same image structure: the sizes and components of the JPEG 2000 SIZ marker segment. For another coding, or encrypted pictures without a clear header, the last line of the report says that it was not read | `429-3:8.2.2` | unit |
| 8.3.2 | One sample rate and bit depth | `429-3:8.3.2` | unit |
| 9.2.2, 9.2.3 | A Timecode Track in the Material Package and in the Top-Level File Package | `429-3:9.2.2`, `429-3:9.2.3` | unit |
| 9.2.2 to 9.2.4 | A single continuous Timecode segment in each package | `429-3:9.2` | unit |
| 9.2.3 | The start time matches the historical Source Package, when the file has one with a Timecode Track of the same rate | `429-3:9.2.3` | unit |
| 9.3.2 | Package UID of the Top-Level File Package: the first 16 bytes are `06.0a.2b.34.01.01.01.05.01.01.0f.20.13.00.00.00`, and the material number is not 0 | `429-3:9.3.2` | unit |
| 10 | Descriptive metadata in a DM Segment of a Static Track, with a DM Label in the Preface | `429-3:10` | unit |

Not findings, because one file does not show them: that sound and picture partitions have the same duration "when possible" (6.3.5), how the channels should be packed (8.3.3) and the file names (11).

Known finding on other writers: asdcplib writes two Essence Container labels (`0d010301027f0100` plus the one of the essence, or the encrypted one), and `390:8.1` rejects that for OP-Atom.

Negative cases are built in memory by `test/cli/smpte_st429_3_unit.py`. On 2026-12-26 the checker was also run by hand on JPEG 2000 (2D and stereoscopic) and PCM Track Files of asdcplib 2.13.3, plain and encrypted: no ST 429-3 or ST 429-20 finding, and the MXF Interop variant fails 6.3.5. `--dcinema` on a bmx file fails: bmx writes no D-Cinema Track File.
