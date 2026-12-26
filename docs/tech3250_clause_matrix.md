# EBU Tech 3250 (the AES/EBU interface, third edition) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `3250:x`, module `tools/smpte_check/mxf_tech3250.py`. Negative tests: `test/cli/smpte_tech3250_unit.py`, with every state of every field and the two CRCC examples of Appendix 1. No official validator exists; this page does not certify conformance.

An MXF file has two parts of the interface:

* the Fixed Channel Status Data of an AES3 Audio Descriptor (SMPTE ST 382), 24 bytes for each channel, with the samples of its elements;
* the 8-channel AES3 element of SMPTE ST 331 (D-10), with the V, U, C and P bits of each sub-frame and the start of each block. When its header says that these bits are not there, as in the files that bmx writes, there is no channel status to check.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 2.1.1 | One sampling frequency in an interface | CHK | Channels 1 and 2, 3 and 4, and so on, of a descriptor. |
| 2.1.4, 2.5 | Validity bit | INFO | Both values are valid. |
| 2.1.6, 3 | User data | INFO | Any use is permitted. |
| 2.1.7, 2.2.1 | Even parity | CHK | 8-channel AES3 element. |
| 2.1.8, 2.3, 2.4 | Preambles, channel coding | INFO | Properties of the signal. |
| 2.1.11 | Blocks of 192 frames | CHK | 8-channel AES3 element. With the earlier definition of its F bit the blocks cannot be found: the report says so. |
| 2.2.1 | Unused low bits are zero | CHK | Against the word length of byte 2. The four low bits are left out when they are auxiliary bits. |
| 2.2.2 c | Monophonic mode: the second sub-frame is equal or zero | CHK | Samples of an AES3 Audio Descriptor. |
| 4, byte 0 | Professional use, audio or data, emphasis, lock, sampling frequency | CHK | Reserved states. ST 382 compares the fields with the descriptor (`382:9.3.5`). |
| 4, byte 1 | Channel mode, user bits management | CHK | Reserved states. |
| 4, byte 2 | Auxiliary bits, word length, alignment level | CHK | Reserved states. |
| 4, byte 3 | Channel number, multichannel mode | CHK | Reserved modes. The channel number may be any (note 2). |
| 4, byte 4 | Reference signal, sampling frequency, scaling flag | CHK | Reserved states, and the frequency against byte 0 and against the Audio Sampling Rate. |
| 4, byte 5 | Zero | CHK | |
| 4, bytes 6 to 13 | Origin and destination in ISO 646 | CHK | |
| 4, bytes 14 to 21 | Sample addresses | INFO | Any value is valid. |
| 4, byte 22 | Reliability flags, bits 0 to 3 zero | CHK | |
| 4, byte 23, Appendix 1 | CRCC | CHK | Zero is the default value and is accepted without mode STANDARD. The values that ARD_ZDF_HDF01a v1.1 gives (60h and 39h) come from the polynomial with the bits in the other order: they are a WARN, and the closing line says that the file does not follow this point. |
| 5.2.1 | Minimum implementation: professional use | CHK | |
| 5.2.2 | Standard implementation: CRCC present | CHK | Channel Status Mode STANDARD. |
| 5.1, 5.3 | Documentation, receivers | INFO | |
| 6, Appendix 2 | Electrical requirements, connectors, wiring | INFO | |
