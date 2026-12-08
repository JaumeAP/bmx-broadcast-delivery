# SMPTE ST 429-18:2023 clause matrix (D-Cinema Immersive Audio Track File)

Checker: `tools/smpte_check/mxf_iab.py`, always on, active when the Header Metadata holds an Immersive Audio Data Essence Descriptor (key `060e2b34.0253.0105.0e090603`) or a partition lists the Table 2 label. Structure, labels and the IAFrame level of the bitstream (frame header, element list, PCM sizes); Bed, Object and audio data content are not decoded. The bitstream path is verified on the IMF sample only (same ST 2098-2 syntax); the DCI fixtures hold filler bytes, not frames. Generic layers run too. Result is "no mismatch found", never a certificate. The standard text is in the normativas repository (`SMPTE_ST429-18-2023.md`) and in `mxf/docs/specs/` of Cinema-MXF.

Samples: `aux-timeline/iab_no_subdescriptor.mxf` (no SubDescriptor, as its name says) and `aux-timeline/iab_encrypted.mxf` (4 Encrypted Triplets, test key). Observed in both: Data Element key `060e2b34.01020105.0e090601.00000001`, Immersive Audio Data Essence Descriptor set `060e2b34.02530105.0e090603.00000000`, Essence Container label `0e09060500000000` in the Partition Packs, OP label `0d01020110000000` (OP-Atom). Only `390:8.1` fails (2 labels).

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 5.1 to 5.3 | Frame, clip or custom wrapping | `379:*` generic | sample |
| 5.4 | Element and item constraints | `379:*` generic | sample |
| 6.1 | Data Element key `060E2B34.01020105.0E090601.00000001`, at least one element | `429-18:6.1` (skipped when the file holds Encrypted Triplets) | unit, sample |
| 6.2 | Length per ST 377-1 | `377-1` KLV length | sample |
| 6.3 | One IABitstream frame per element, ST 2098-2 syntax | `429-18:6.3`, `2098-2:8.1` | unit |
| 7.2.2 | No AudioDataPCM element | `429-18:7.2.2` | unit |
| 7.2.3 | Bit depth 24 bits | `429-18:7.2.3` | unit |
| 7.2.1, 7.2.4 to 7.2.6 | General, maximum frame size, UserData, UseCase, ChannelID | not checked | |
| 8 | Essence Container label `060E2B34.04010105.0E090605.00000000` in the descriptor and every Partition Pack (the ST 429-6 encrypted label is accepted in the packs) | `429-18:8`; the label count stays `390:8.1` | unit, sample |
| 9 | One Immersive Audio Data Essence Descriptor | `429-18:9` | unit, sample |
| 10 | Primer version of the Data Essence Coding UL | not checked | |
| 11 | Data Essence Coding label `060E2B34.04010105.0E090604.00000000` | `429-18:11` | unit, sample |
| 12.1 | Exactly one SubDescriptor (key `…0e090606`) referenced by the descriptor | `429-18:12.1` | unit; `iab_no_subdescriptor.mxf` raises it (its set key is `…0e09067f`) |
| 12.2 | Version equal in all frames | `429-18:12.2` | unit |
| 12.3 to 12.7 | SubDescriptor items: First Frame, IAB Sample Rate | not checked | |
| 13.1, 13.2 | Edit Rate and descriptor Sample Rate derived from IAFrame:FrameRate (descriptor Sample Rate only; the Edit Rate of the track is not compared) | `429-18:13.2` | unit |
| 13.3 | Encryption per ST 429-6 | `429-6:*` | sample (`iab_encrypted.mxf`: no finding) |
| 14, 15 | CPL extensions | outside the MXF file | |

Note: ST 429-18 requires AudioDataDLC and forbids AudioDataPCM. ST 2067-201 requires the opposite. Do not share a bitstream check between the two.

Result on the samples: `iab_encrypted.mxf` gives no `mxf_iab.py` finding. `iab_no_subdescriptor.mxf` raises `429-18:12.1`, as intended by the fixture, and `2098-2:8.1` because its four essence elements hold filler bytes (0x00, 0x01, 0x02, 0x03 patterns), not IABitstream frames. Negative cases are built in memory by `test/cli/smpte_iab_unit.py`.
