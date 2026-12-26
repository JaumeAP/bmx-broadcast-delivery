# SMPTE ST 382:2023 clause matrix (AES3 and BWF audio in the Generic Container)

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Status codes as there. Checker clause ids `382:x`, modules `mxf_wave.py` (labels, elements, samples, Wave and AES3 descriptors), `mxf_wave_chunks.py` (peak envelope, physical descriptor, unknown chunks) and `mxf_st337.py` (ST 339 bursts) in `tools/smpte_check`. The checks on the essence apply when the Partition Packs list an AES-BWF Essence Container label (kind 02h, mapping 06h). Positive tests: the bmx files of `test/cli/test_smpte_conformance.cmake`, which have Wave and AES3 sound, frame and clip wrapped. Custom wrapping, the BWF chunks and the ST 339 bursts, which bmx does not write, are tested only with the built data of `test/cli/smpte_wave_unit.py`, which also has the negative tests. No official validator exists; this page does not certify conformance. bmx `-t avid` audio uses a 9-byte BER length for clip wrapping, which 6.5.5 does not allow; the checker reports it.

A Sound Element without a Descriptor, and encrypted essence, are not read, and the file is not "verified against" this document.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 6 | Packaging of audio samples | CHK | The bits below the Quantization Bits are zero in every sample; Channel Assignment is a label (382:6). One track per mapped stream: 379-1:7.3. The byte order and the channel order do not show in the file. |
| 6.1 | Sample validity | INFO | For the reader. |
| 6.2 | Frame-wrapped content | CHK | Whole samples; element sizes constant within 5 samples; equal when the sound is locked and the sample rate is a multiple of the Edit Rate; the aggregate rate over all elements, exact within 5 samples when locked, within 0.02 % more when not; Sequence Offset 0 to 4 (382:6.2). An element can hold several frames when the container has other elements. |
| 6.3 | Clip-wrapped content | CHK | One element with all the sound (382:6.3), long enough for the Track (382:6.5.6). |
| 6.4 | Custom-wrapped elements | CHK | With the labels of constant duration, all the elements but the first and the last have the same size (382:6.4). |
| 6.5.1 to 6.5.4 | Sound element key | CHK | The element type against the labels of the Partition Packs and of the Descriptor (382:10); count, number and ranges: 379-1:7.1. |
| 6.5.5 | Element length | CHK | Frame wrapping: 4-byte BER; clip wrapping: 8-byte BER (382:6.5.5). |
| 6.5.6 | Element value | CHK | Clip wrapping: see 6.3. The synchronism of picture and sound does not show in the file. |
| 6.6 | KAG | INFO | No requirement. |
| 6.7, E | Channel IDs of Material Package Source Clips | CHK | From 1 to the number of channels, or of subframes for ST 337 data; the stream fields only for ST 337 data, with the Stream Flag (382:E). |
| 7.1, 7.2, D | fmt chunk to Wave Audio Essence Descriptor | CHK | Block Align and Average Bytes Per Second for PCM; Block Align a number of subframes for ST 337 data; INFO, WARN for clips, when the Sample Rate of a file with sound only is not the Audio Sampling Rate (382:7.2). |
| 7.2.1 | Sound essence compression | CHK | Sound Essence Coding is a label; INFO when it is present for uncompressed sound, which RDD 32 asks for (382:7.2.1). |
| 7.3 | bext chunk | CHK | Bext Coding History is a UTF-16 string (382:A.3). The date, the time and the time reference go to Items of ST 377-1; that they are those of the source file does not show. |
| 7.4.1, G | Peak envelope (levl chunk) | CHK | All the Items or none (382:7.4.1), their lengths and values, the size of the data, the number of peak frames, and the position of the peak of peaks against the samples (382:G.2). The scale of the peak points is not defined, so their values are not compared. |
| 7.4.2, H | Quality (qlty) chunk | CHK | The Wave Audio Physical Descriptor is in a lower-level Source Package (382:7.4.2); rows, characters, variables and quality parameters (382:H.1, 382:H.2). The checksum of the file security codes is not defined, only its range is checked. |
| 7.4.3 | Other chunks | INFO | Dark Items. |
| 7.4.4, A.4 | Unknown chunks | CHK | References in both directions (382:7.4.4); required Items, Chunk Length (382:A.4). |
| 8 | ST 339 time stamps and V-sync | CHK | In sound with a data label of ST 338 or marked as data by the channel status: a frame-wrapped element starts at its V-sync burst, within one AES3 frame; WARN for time stamps with no Timecode Track; the Origin of the Sound Track against the sample number and delay of the first time stamp, within one Edit Unit (382:8). |
| 9.1, 9.2 | Block Start Offset | CHK | 0 to 191 (382:9.2). |
| 9.3 | Channel status | CHK | Values of Channel Status Mode; FIXED has its data; the bits of Table 5 against the Items of the Descriptor (382:9.3.5). The word length bits (byte 2, bits 3 to 5) are not compared: Quantization Bits gives the container words. |
| 9.4 | User data | CHK | User Data Mode is four bits, the same as in the channel status (382:9.4, 382:9.3.5). |
| 10 | Essence Container label | CHK | Values of Table 6 (382:10). |
| A.1 to A.4 | Descriptor sets | CHK | Required Items, fixed lengths, arrays with one entry for each channel; WARN for a set length that is not a 4-byte BER (382:A, 382:A.1 to A.4). |
| B, C | Examples, comparisons | INFO | |
| F | Multiple ST 339 time stamps | CHK | Linked Timecode Track ID, required with several Timecode Tracks, names one of the package; ST 337 Data Stream Number is 0 to 6, is found in the data, and is present in each of the Descriptors of one Track (382:F.1). |
