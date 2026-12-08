# SMPTE ST 429-3:2023 clause matrix (D-Cinema Sound and Picture Track File)

Checker: no dedicated module. Generic layers (ST 377-1, ST 378, ST 379-1, ST 390 OP-Atom) run on a Track File. Result is "no mismatch found", never a certificate. The standard text is in `mxf/docs/specs/ST429-3_2023_Sound_and_Picture_Track_File.md` of Cinema-MXF.

Samples (Cinema-MXF `validadors/data`, read-only, asdcplib output): `aux-timeline/iab_no_subdescriptor.mxf`, `aux-timeline/iab_encrypted.mxf`. Both are ST 429-3 style Track Files with IAB data essence. Observed: header, one body and footer partition (3 partitions), KAG 1, Random Index Pack at the end, closed and complete, index segment in a footer-side index partition. `iab_encrypted.mxf` fails only `390:8.1` (2 Essence Container labels in the Partition Packs and Preface). `iab_no_subdescriptor.mxf` also raises `429-18:12.1`.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 6.3.1 | Generic Container, frame-based mapping, single essence type | `379:*` generic | sample |
| 6.3.2, 6.3.3 | No interleaving, no System Item | not checked | |
| 6.3.4 | Synthetic time, no TimecodeStream partitions | `378:6.5` warns when a Timecode Track is absent | |
| 6.3.5 | Header, one Body, Footer partitions; closed and complete; Header Metadata only in the Header; Random Index Pack at the end | `377-1` partition and RIP checks (`check_rip`), not the count of 3 | sample |
| 6.3.6 | Standard Index Tables, Index Segments in the Footer | `377-1`, `379:*` index checks | sample |
| 6.3.7 | KAG 1 | `377-1:5.2` | sample |
| 6.3.8, 6.3.9 | One essence kind per kind, same edit rate | not checked | |
| 6.3.10 | Encryption per ST 429-6 | `429-6:*` | sample, unit |
| 6.3.11 | KLV Fill | `377-1` fill checks | sample |
| 7 | Essence Container and OP label in every Partition Pack, Preface and File Descriptor | `390:8.1`, `377-1`, `429-6:6` | sample |
| 8.2, 8.3 | Picture and Sound constraints, packetization, same sample rate and bit depth | `379:*`, essence layer | bmx samples |
| 9.2.2 to 9.2.4 | Single continuous Timecode segment per package | not checked | |
| 9.3 | Package UID: basic UMID, UL byte 11 0x0f, byte 12 0x20, instance number 0 | not checked | |
| 10 | DM Label in the Preface when descriptive metadata is present | not checked | |

Known false positive: asdcplib writes two Essence Container labels (`0d010301027f0100` plus the data or encrypted label). `390:8.1` rejects that for OP-Atom. This is the same finding as for every asdcplib DCP file.

Gaps worth closing, feasible with the samples: partition count and kinds, Package UID byte constraints, single-segment timecode. Each needs a negative test before a rep.error is added (coverage gate).
