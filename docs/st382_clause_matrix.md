# SMPTE ST 382:2023 clause matrix (AES3 and BWF audio in the Generic Container)

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Status codes as there. Checker clause ids `382:x`. The checks apply when the Partition Packs list an AES-BWF Essence Container label (kind 02h, mapping 06h). No official validator exists; this page does not certify conformance. bmx `-t avid` audio uses a 9-byte BER length for clip wrapping, which 6.5.5 does not allow; the checker reports it.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 6 | Packaging of audio samples | PART | Little-endian, MSB-aligned samples not checked. One track per mapped stream: 379-1:7.3. |
| 6.1 | Sample validity | INFO | |
| 6.2 | Frame-wrapped content | PART | Element size constant within 5 samples; exactly constant when the sample rate is a multiple of the Edit Rate (382:6.2). Needs the Descriptor and the File Package track. |
| 6.3 | Clip-wrapped content | PART | 8-byte length field (6.5.5). |
| 6.4 | Custom-wrapped elements | PEND | No bmx output; keys and labels accepted. |
| 6.5.1 to 6.5.4 | Sound element key | PART | Content Kind of the key against the Essence Container labels (382:10); Item type, ranges: 379-1:7.1. |
| 6.5.5 | Element length | CHK | Frame wrapping: 4-byte BER; clip wrapping: 8-byte BER (382:6.5.5). |
| 6.5.6 | Element value | INFO | |
| 6.6 | KAG | INFO | |
| 6.7 | Channel IDs of Material Package Source Clips | PEND | Annex E semantics not checked. |
| 7.1, 7.2 | fmt chunk to Wave Audio Essence Descriptor | PART | Block Align and Average Bytes Per Second required; fixed lengths; for linear PCM (no Sound Essence Coding) Block Align = channels * ceil(bits / 8) and Average Bytes Per Second = rate * Block Align (382:7.2, A.1). |
| 7.2.1 | Sound essence compression | INFO | |
| 7.3 | bext chunk | PEND | Wave Audio Physical Descriptor not checked. |
| 7.4 | levl, qlty and unknown chunks | PEND | |
| 8 | ST 339 time stamps | PEND | |
| 9 | AES3 channel status and user data | PEND | AES3 Audio Essence Descriptor (kind 47h) required Items and lengths only (A.2). |
| 10 | Essence Container label | CHK | Content Kind of the label for frame and clip wrapping matches the element key (382:10). |
| A.1, A.2 | Wave and AES3 Audio Essence Descriptor | PART | Required Items, fixed lengths; optional Items not checked. |
| A.3, A.4 | Physical Descriptor, Unknown Chunk Set | PEND | |
| B to D | Informative and terminology annexes | INFO | |
| E | Channel ID semantics | PEND | |
| F | Multiple ST 339 time stamps | PEND | |
| G | Peak envelope chunk | PEND | |
| H | Quality chunk | PEND | |
