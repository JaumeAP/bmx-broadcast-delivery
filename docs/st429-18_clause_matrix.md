# SMPTE ST 429-18:2023 clause matrix (D-Cinema Immersive Audio Track File)

Checker: no dedicated module. Generic layers run. The IAB bitstream is not parsed. Result is "no mismatch found", never a certificate. The standard text is in the normativas repository (`SMPTE_ST429-18-2023.md`) and in `mxf/docs/specs/` of Cinema-MXF.

Samples: `aux-timeline/iab_no_subdescriptor.mxf` (no SubDescriptor, as its name says) and `aux-timeline/iab_encrypted.mxf` (4 Encrypted Triplets, test key). Observed in both: Data Element key `060e2b34.01020105.0e090601.00000001`, Immersive Audio Data Essence Descriptor set `060e2b34.02530105.0e090603.00000000`, Essence Container label `0e09060500000000` in the Partition Packs, OP label `0d01020110000000` (OP-Atom). Only `390:8.1` fails (2 labels).

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 5.1 to 5.3 | Frame, clip or custom wrapping | `379:*` generic | sample |
| 5.4 | Element and item constraints | `379:*` generic | sample |
| 6.1 | Data Element key `060E2B34.01020105.0E090601.00000001` | not checked: the key is not a valid ST 379-1 UL, so ST 379-1 element checks skip it | sample (present) |
| 6.2 | Length per ST 377-1 | `377-1` KLV length | sample |
| 6.3 | One IABitstream frame per element | not checked | |
| 7.2.1 to 7.2.6 | Bitstream constraints: AudioDataDLC only, 24 bit, maximum frame size, UserData, UseCase, ChannelID | not checked (needs the ST 2098-2 parser) | |
| 8 | Essence Container label `060E2B34.04010105.0E090605.00000000` | not checked as a value; the label count is `390:8.1` | sample |
| 9 | Immersive Audio Data Essence Descriptor, Data Essence Coding present | not checked | sample (present) |
| 10 | Primer version of the Data Essence Coding UL | not checked | |
| 11 | Coding label `060E2B34.04010105.0E090604.00000000` | not checked | |
| 12.1 to 12.7 | SubDescriptor: version equal in all frames, Max Channel and Object Count ignored, Immersive Audio ID deprecated, First Frame, IAB Sample Rate | not checked | `iab_no_subdescriptor.mxf` has none |
| 13.1, 13.2 | Edit Rate and Sample Rate derived from IAFrame:FrameRate | not checked | |
| 13.3 | Encryption per ST 429-6 | `429-6:*` | sample (`iab_encrypted.mxf`: no finding) |
| 14, 15 | CPL extensions | outside the MXF file | |

Note: ST 429-18 requires AudioDataDLC and forbids AudioDataPCM. ST 2067-201 requires the opposite. Do not share a bitstream check between the two.

Feasible without the bitstream parser: Data Element key present, descriptor set key, Essence Container and Coding label values, SubDescriptor present. A missing SubDescriptor in `iab_no_subdescriptor.mxf` is currently not flagged.
