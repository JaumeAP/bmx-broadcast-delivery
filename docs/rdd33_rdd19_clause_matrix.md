# SMPTE RDD 33:2015 and SMPTE RDD 19:2011 (Dolby E) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `rdd33:x` and `rdd19:x`, module `tools/smpte_check/mxf_dolby_e_bursts.py`, on the bursts that the check of [SMPTE ST 337](st337_st338_clause_matrix.md) finds. Negative tests: `test/cli/smpte_dolby_e_bursts_unit.py`, with each rate and position of the tables. The example carriers of Dolby (23.976, 24, 25, 29.97 and 30 frames per second) follow the repetition rates and guard bands. No official validator exists.

The start of the first sound sample is taken as the start of the first picture. A limit of a table may be passed by one AES3 frame (21 microseconds), as the tables have rounded values.

## RDD 33

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 4.1 | Burst with preamble, one Dolby E frame, zeros up to the next one, 16, 20 or 24 bits | CHK | By `337:x`. |
| 4.3 | data_type 28 | CHK | These are the bursts that are checked. An ST 338 label of Dolby E on other data is `338:4`. |
| 4.4, 4.5 | data_type_dependent 0, data_stream_number 0 | CHK | |
| 4.6 | The payload is a Dolby E frame | CHK | There is a payload. Its format is in a manual of Dolby, not in this document: it is not decoded. |
| 4.7 | AES3 frame frequency equal to the sampling frequency | INFO | The sampling frequency of the coded sound is in the Dolby E frame. The document places the frequency in channel status bits 24 to 27, which is the consumer layout; the professional one has it in byte 0 (EBU Tech 3250). |
| 4.8, 4.9, Table 2 | Repetition rate | CHK | Against the picture rate. A sound file without picture has to follow one of the five rates. |
| 4.10, Table 3 | Decode latency | INFO | Property of a decoder. |
| 4.11, Table 4 | Position against the picture | CHK | ERROR outside the earliest and latest valid positions, or when the burst ends after the picture. INFO for a safe position that is not the ideal one. |
| 4.12, Table 5 | Guard band | CHK | The Dolby E frame leaves at least the AES3 frames of the table. The example carriers of Dolby show that the preamble is not part of the frame. The metadata block of ED2 (Dolby Atmos over Dolby E) goes after the frame in the same burst, in the guard band: a whole block with a correct CRC is not counted as frame, and INFO gives its size. Neither the document nor any other public one covers it: the place is the one that MediaInfoLib (`File_DolbyE.cpp`) reads. A block with a wrong CRC is counted as frame. |
| 4.13 | Gaps and pause bursts | CHK | A gap is permitted: WARN. The first pause burst has the place of the missing one. The repetition rate of the pause bursts may change. |

## RDD 19

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 3, 5 | Dolby E at half the rate of 50, 59.94 and 60 pictures per second | CHK | By `rdd33:4.9`. |
| 5 | Frame synchronisers drop or repeat two pictures | INFO | A repeated or dropped picture leaves the bursts in the other picture of the pair (`rdd19:6`). |
| 6 | The burst starts in the first picture of a pair | CHK | The first picture of the file is the first of a pair, unless the Start Timecode counts the pictures and is odd. |
| 7.1, 7.2 | Detection in a switcher | INFO | |
| 7.3, Table 1 | Position against the picture | CHK | At 50, 59.94 and 60 pictures per second. The table for interlaced video is replaced by Table 4 of RDD 33, which is later. |
| 8 | Two-frame marker, time code of the pairs | INFO | Explains other documents. The time code flags are checked by `12-2:x`. |
| 9, 10 | MPEG transport streams, receivers | INFO | |
