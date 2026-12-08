# SMPTE ST 429-3:2023 clause matrix (D-Cinema Sound and Picture Track File)

Checker: `tools/smpte_check/mxf_st429_3.py`, on request (`--dcinema`) and for every file with an ST 429-18 descriptor. There is no detection by label: bmx OP-Atom files of other uses do not follow these rules. Generic layers (ST 377-1, ST 378, ST 379-1, ST 390 OP-Atom) run too. Result is "no mismatch found", never a certificate. The standard text is in `mxf/docs/specs/ST429-3_2023_Sound_and_Picture_Track_File.md` of Cinema-MXF.

Samples (Cinema-MXF `validadors/data`, read-only, asdcplib output): `aux-timeline/iab_no_subdescriptor.mxf`, `aux-timeline/iab_encrypted.mxf`. Both are ST 429-3 style Track Files with IAB data essence. Observed: header, one body and footer partition (3 partitions), KAG 1, Random Index Pack at the end, closed and complete, index segment in a footer-side index partition. `iab_encrypted.mxf` fails only `390:8.1` (2 Essence Container labels in the Partition Packs and Preface). `iab_no_subdescriptor.mxf` also raises `429-18:12.1`.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 6.3.1 | Generic Container, frame-based mapping, single essence type | `379:*` generic | sample |
| 6.3.2 | No interleaving: one essence track in the Body | `429-3:6.3.2` | unit |
| 6.3.3 | No System Item | `429-3:6.3.3` | unit |
| 6.3.4, 9.2 | Synthetic time: a Time Code Sequence holds one segment | `429-3:9.2`; `378:6.5` warns when a Timecode Track is absent | unit |
| 6.3.4 | No TimecodeStream partitions | covered by the 3 partition rule | unit |
| 6.3.5 | Header, one Body, Footer; closed and complete; Header Metadata only in the Header; Random Index Pack | `429-3:6.3.5` | unit, sample, e2e |
| 6.3.6 | Standard Index Tables, Index Segments in the Footer only | `429-3:6.3.6` | unit, sample, e2e |
| 6.3.7 | KAG 1 | `429-3:6.3.7` | unit, sample |
| 6.3.8 | All picture (or sound) essence of one type: Picture Essence Coding (3201h) or Sound Essence Coding (3D06h) equal across the descriptors | `429-3:6.3.8` | unit |
| 6.3.9 | One edit rate for the essence tracks (Time Code tracks left out) | `429-3:6.3.9` | unit, e2e |
| 6.3.10 | Encryption per ST 429-6 | `429-6:*` | sample, unit |
| 6.3.11 | KLV Fill | `377-1` fill checks | sample |
| 7 | Essence Container and OP label in every Partition Pack, Preface and File Descriptor | `390:8.1`, `377-1`, `429-6:6` | sample |
| 8.2, 8.3 | Picture and Sound constraints, packetization, same sample rate and bit depth | `379:*`, essence layer | bmx samples |
| 9.2.2 to 9.2.4 | Single continuous Timecode segment per package | `429-3:9.2` (any Time Code Sequence) | unit |
| 9.3.2 | Package UID of the Top-Level File Package: basic UMID, UL byte 11 0x0f, byte 12 0x20, instance number 0 | `429-3:9.3.2` | unit, sample |
| 9.3.2 | The first 16 bytes of the UMID are `06.0a.2b.34.01.01.01.xx.01.01.0f.20.13.00.00.00`: UUID/UL material number method (byte 12 0x20, with the ST 330 basic UMID prefix and length 0x13) | `429-3:9.3.2` | unit, sample |
| 10 | DM Label (DM Schemes, 3B0Bh) in the Preface when a DM Segment is present; the DM scheme itself is not read | `429-3:10` | unit |

Known false positive: asdcplib writes two Essence Container labels (`0d010301027f0100` plus the data or encrypted label). `390:8.1` rejects that for OP-Atom. This is the same finding as for every asdcplib DCP file.

The two Cinema-MXF DCP fixtures give no `429-3` finding. `--dcinema` on a bmx OP-Atom file gives 1 finding (index outside the Footer) and on a bmx OP1a file 1 finding (4 partitions): neither is a Track File. Negative cases are built in memory by `test/cli/smpte_st429_3_unit.py`.
