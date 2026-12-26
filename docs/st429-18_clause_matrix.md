# SMPTE ST 429-18:2023 clause matrix (D-Cinema Immersive Audio Track File)

Checker: `tools/smpte_check/mxf_iab.py`, always on, active when the Header Metadata holds an Immersive Audio Data Essence Descriptor (key `060e2b34.0253.0105.0e090603`) or a partition lists the Table 2 label. The IAB bitstream is read in full, with its lossless coded audio ([st2098-2_clause_matrix.md](st2098-2_clause_matrix.md)). The ST 429-3 and ST 429-20 checks run too. The report says "verified against SMPTE ST 429-18" when no rule fails; it is not a certificate. In an encrypted file the elements are not read, and the report says so.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 5.1 to 5.3 | Frame wrapping: one Data Element for each Edit Unit; clip and custom wrapping are not used | `429-18:5.1`, `429-18:6.3` | unit |
| 5.4 | No other elements or items | `429-18:5.4` | unit |
| 6.1 | Data Element key `060E2B34.01020105.0E090601.00000001`, at least one element | `429-18:6.1` (skipped when the file holds Encrypted Triplets) | unit |
| 6.2 | Length per ST 377-1 | ST 377-1 checks | |
| 6.3 | One IABitstream frame per element, ST 2098-2 syntax | `429-18:6.3`, `2098-2:*` | unit |
| 7.2.1 | Version, SampleRate, BitDepth and FrameRate are the same in all frames | `429-18:7.2.1` | unit |
| 7.2.2 | No AudioDataPCM element | `429-18:7.2.2` | unit |
| 7.2.3 | Bit depth 24 bits | `429-18:7.2.3` | unit |
| 7.2.4 | Largest IAFrame, Table 1 | `429-18:7.2.4` | unit |
| 7.2.5 | No UserData element | `429-18:7.2.5` | unit |
| 7.2.6 | No UseCase code from 30h to FEh | `429-18:7.2.6` | unit |
| 7.2.7 | No ChannelID code above 7Fh | `429-18:7.2.7` | unit |
| 8 | Essence Container label `060E2B34.04010105.0E090605.00000000` in the descriptor and every Partition Pack (the ST 429-6 encrypted label is accepted in the packs) | `429-18:8`; the label count stays `390:8.1` | unit |
| 9 | One Immersive Audio Data Essence Descriptor | `429-18:9` | unit |
| 10 | UL of the Data Essence Coding Item in the Primer Pack, with version 05h | `429-18:10` | unit |
| 11 | Data Essence Coding label `060E2B34.04010105.0E090604.00000000` | `429-18:11` | unit |
| 12.1 | Exactly one SubDescriptor (key `…0e090606`) referenced by the descriptor; lengths of its Items | `429-18:12.1` | unit |
| 12.2 | Immersive Audio Version equal to the Version of the frames | `429-18:12.2` | unit |
| 12.3, 12.4 | Max Channel Count and Max Object Count: their lengths. The document gives no rule that compares them with the bitstream; `--cinema-profile` compares the channel count with a profile | `429-18:12.1` | unit |
| 12.5 | Immersive Audio ID is deprecated (WARN) | `429-18:12.5` | unit |
| 12.6 | First Frame is an Edit Unit of the Track | `429-18:12.6` | unit |
| 12.7 | IAB Sample Rate equal to the SampleRate of the frames | `429-18:12.7` | unit |
| 13.1 | Edit Rate of the Track from IAFrame:FrameRate | `429-18:13.1` | unit |
| 13.2 | Sample Rate of the descriptor from IAFrame:FrameRate | `429-18:13.2` | unit |
| 13.3 | Encryption per ST 429-6 | `429-6:*` | unit |
| 14, 15 | CPL extensions | outside the MXF file | |

Note: ST 429-18 requires AudioDataDLC and forbids AudioDataPCM. ST 2067-201 requires the opposite. Do not share a bitstream check between the two.

Negative cases are built in memory by `test/cli/smpte_iab_unit.py`. On 2026-12-26 the checker was also run by hand on files that asdcplib 2.13.3 wrapped, plain and encrypted, from the frames of `test/cli/create_test_iab.py`: the wrapping, the labels and the descriptors have no finding but the deprecated Immersive Audio ID; the frames fail 7.2.2 and 7.2.5, as they have to (PCM and UserData).
