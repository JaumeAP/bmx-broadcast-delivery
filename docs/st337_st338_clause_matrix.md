# SMPTE ST 337:2015 and SMPTE ST 338:2016 (with Amendment 1:2019) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `337:x` and `338:x`, module `tools/smpte_check/mxf_bursts.py`. Negative tests: `test/cli/smpte_st337_unit.py`, with the three data modes, frame and subframe mode, and each of the 32 data types. No official validator exists.

The sound is read as pairs of channels of an AES3 interface, from the first element to the last one:

* the samples of the Wave and AES3 elements of SMPTE ST 382, of 16 or 24 bits, two channels of an element or two elements of one channel;
* the 8-channel AES3 element of SMPTE ST 331 (D-10), with the channel status when the element has it.

A pair that the file marks as data is read whole. A pair that is not marked is searched for a burst in its first 131072 frames, and it is read whole when there is one.

## ST 337

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5 | Frame mode and subframe mode | CHK | Found from the place of Pa and Pb. A PCM channel beside a data channel is left to EBU Tech 3250. |
| 6.1 | Subframes between the bursts are zero | CHK | A sound that starts with the end of a burst (an edit) is a WARN, `337:7.1`. |
| 6.2, Tables 2 to 5 | Channel status bytes 0, 1, 2 and 23 | CHK | Professional use, non-audio, bits that shall be zero, word length against the data mode, CRCC. A CRCC of ARD_ZDF_HDF01a (39h) is reported in the closing line as a point that is not followed. The lock and frequency bits are checked with the descriptor (`382:9.3.5`) and EBU Tech 3250. |
| 6.2 | Other channel status bytes zero | CHK | WARN, a recommendation. |
| 6.3 | Sample rate synchronisation | INFO | The document places no requirement. |
| 7.1 | Marked data has bursts | CHK | ERROR when the Sound Essence Coding is an ST 338 label. WARN with only the non-audio mark, which data of other formats may also have. |
| 7.2.1, Table 6 | Pa and Pb of the three modes, time slots 8 to 11 zero in the 16-bit mode | CHK | Time slots 4 to 7 of the preamble: WARN, a recommendation. |
| 7.2.1 | Preamble of six subframes with data type 31 | CHK | Also the high bits of Pe in the 20-bit and 24-bit modes. |
| 7.2.2, 7.2.3 | Place of the preamble in the subframes | CHK | |
| 7.2.4.1, Table 7 | Reserved bits of burst_info | CHK | |
| 7.2.4.3, Table 8 | data_mode agrees with the preamble, 3 is reserved | CHK | Also the unused time slots of the payload. |
| 7.2.4.4 | error_flag | CHK | WARN: the writer says that the payload may have errors. |
| 7.2.4.5 | data_type_dependent | INFO | Defined by the document of each data type. |
| 7.2.4.6 | data_stream_number | CHK | One stream has the number 0; number 7 is for the time stamps, and only for them. Whether two streams are independent cannot be known. |
| 7.2.5 | length_code | CHK | The payload ends before the next burst that has the extended sync code. A sound that ends inside a burst is a WARN. |
| 7.3 | Unused bits after the payload are zero | CHK | |
| 7.4 | A burst after four subframes of zeros in each 4096 frames | CHK | Only while there are bursts. |
| 7.4 | Order of the bursts of a stream | INFO | Not visible in the bursts. |
| 7.5 | Fields that depend on the data type | INFO | The time stamps of ST 339 are checked by `382:8`. |
| 8, Annexes | Consumer format, detection, compatibility | INFO | Informative. |

## ST 338

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 4, Table 1 | data_type values, the reserved ones | CHK | |
| 4 | The ST 338 label of the Sound Essence Coding is that of the bursts | CHK | |
| 5, Table 2, Amendment 1 | extended_data_type: reserved and forbidden values | CHK | |
| 4, 5 | The payload of each data type | INFO | Defined by the document of each data type. |
