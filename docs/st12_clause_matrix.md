# SMPTE ST 12-1:2014 (time code) and ST 12-2:2014 (Ancillary Time Code) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `12-1:x` and `12-2:x`, modules `tools/smpte_check/mxf_st12.py` and `mxf_vitc.py`. Negative tests: `test/cli/smpte_st12_unit.py`, which builds the codewords, packets and lines from the bit tables of the two documents. No file of another maker with ATC packets or VITC lines was available to compare. No official validator exists; this page does not certify conformance.

The checker reads the time code of an MXF file in these places:

* the Timecode Components of the Header Metadata (Start Timecode, Rounded Timecode Base, Drop Frame);
* the System Items: the creation date and user date of the System Metadata Pack and the Metadata Blocks of type 81h (SMPTE ST 385, ST 331 9.2), and the time code array of System Scheme 1;
* the ANC packets with DID 60h and SDID 60h (SMPTE ST 436-1);
* the VI lines (SMPTE ST 436-1) that hold a VITC codeword, with 1, 8 or 10 bits for a sample.

Not read: a VITC line inside a compressed picture (D-10 with 608 lines), and LTC recorded as the sound of a Track.

## ST 12-1

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 1 | Nominal rates 23.98 to 60 | CHK | A Timecode Component of another rate is reported (INFO): the document has no count for it. |
| 5.1, 6.1, 7.1 | Real time and NTSC time | INFO | Definitions. |
| 5.2, 6.2, 7.2 | Address 00:00:00:00 to 23:59:59 and frames to 29, 24 or 23 | CHK | Also the Start Timecode of a Timecode Component. |
| 5.2, 6.2, 7.2 | Unique address for each frame | CHK | An address that repeats is an error. |
| 5.2, 6.2, 7.2 | Frames numbered successively | CHK | WARN: an edited recording may keep the time code of its source. |
| 5.2.2 | Frames 00 and 01 omitted each minute but the tenth ones | CHK | The omitted numbers are an error. |
| 5.2.2 | Compensation for NTSC time | CHK | Drop frame at 30 or 60 frames per second exactly: WARN. |
| 5.3, 6.3 | Color frame identification | INFO | The color field sequence of a composite signal is not in an MXF file. |
| 8.1, 8.2 | Structure, decimal digits | CHK | |
| 8.3.1 | Drop frame flag | CHK | Set with a count of 25 or 24: error in a Timecode Component, WARN in a codeword (9.2.2 tells that some devices use the bit). Zero with a count that omits frames 00 and 01: error. |
| 8.3.2 | Color frame flag | CHK | Only that 24-frame systems do not use it. |
| 8.4.1, 8.4.2, 8.4.3 | Unspecified and 8-bit binary groups | INFO | Any content is valid. |
| 8.4.4 | Flags 011 reserved | CHK | |
| 8.4.5, 8.4.7 | Date and time zone of ST 309 | CHK | Decimal digits, a real date, time zone codes that ST 309 Table 2 defines. |
| 8.4.6, 8.4.8 | Page and line of ST 262 | INFO | The content follows ST 262, another document. |
| 8.5 | Reference to a clock | INFO | Not decidable from the file. |
| 9.1, 9.2.1, 9.2.4 | LTC bit positions | CHK | The place of each field, as ST 331 Figure 6 and ST 12-2 Table 6 carry it. |
| 9.2.2, 10.2.2 | Unused flag bits zero | CHK | WARN. |
| 9.2.3 | Polarity correction bit | INFO | The bit is right when no correction is wanted, and the codeword does not tell. |
| 9.2.5 | Synchronization word | INFO | No carrier of an MXF file holds it. |
| 9.3 to 9.6 | LTC modulation, timing, electrical interface | INFO | Properties of a signal. |
| 10.1, 10.2.1 to 10.2.3 | VITC codeword | CHK | |
| 10.2.4 | Field mark: 0 in field 1, 1 in field 2 | CHK | |
| 10.2.5 | Synchronization bit pairs | CHK | They tell a VITC line from another VI line, so a line with a wrong pair is not taken as VITC. |
| 10.2.6 | CRC | CHK | |
| 10.4 | Bit period, 1/115 of a line within 2 % | CHK | WARN: measured in the samples. |
| 10.5 | Position in the line | CHK | WARN: measured in the samples of a line of 720, with the timing of ITU-R BT.601. |
| 10.6, 10.6.1, 10.6.2 | Lines 10 to 20 (273 to 283) or 6 to 22 (319 to 335), the same in each field | CHK | The preferred lines are not a requirement. |
| 10.6.3 | In the luma channel | CHK | |
| 10.7 | Repeated lines with the same address and flags | CHK | |
| 10.8.1 | Logic levels | CHK | WARN: measured in samples of 8 or 10 bits. |
| 10.8.2, 10.8.3 | Rise time, distortion | INFO | Properties of the analog signal: 200 ns are fewer than three samples. |
| 11 | LTC and VITC correspondence | CHK | `12-2:6.2.1`, for the ATC packets of one frame. How a device converts one to the other is not in the file. |
| 12.1 | Above 30 frames per second the count goes up every other frame | CHK | |
| 12.1 | Field mark for the two frames of a pair (should) | CHK | `12-2:7.2` and `12-2:9.2`. |

## ST 12-2

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5 | DID 60h, SDID 60h, data count 10h | CHK | |
| 5 | Packet format of ST 291-1 | CHK | Checksum, when the packet is stored with 10 bits. |
| 6.1.1 | Parity bits | CHK | Packets of 10 bits. |
| 6.1.2, 6.3 | Mapping of the codeword, Table 6 | CHK | The codeword then follows the rules of ST 12-1 above. |
| 6.1.4 | Bits b2 to b0 zero | CHK | |
| 6.2.1, Table 2 | Payload types | CHK | 80h to FFh are reserved. The other types are reported with their place only: their content is user defined or belongs to SMPTE RP 201. |
| 6.2.1.2, 6.2.1.3 | VITC and LTC packets with the same address (should) | CHK | WARN. |
| 6.2.2.1, Table 4 | VITC line select number | CHK | Standard definition, not zero. |
| 6.2.2.2 | Line duplication flag | CHK | With the range of Table 4 for repeated lines. |
| 6.2.2.3 | Validity and process bits | INFO | Both values are valid. |
| 7.2 | LTC packet in every frame, VITC packet in every field or frame | CHK | Once the file has one. |
| 7.2 | Payload type and field mark in progressive systems (should) | CHK | WARN. |
| 8.1 | Any place is permitted | INFO | |
| 8.2.1 | High definition: in the Y stream | CHK | |
| 8.2.1, Table 7 | HANC lines 9, 10 and 571 (should) | CHK | WARN, for 1125 and 750 lines. |
| 8.2.2 | Standard definition: early in VANC | INFO | A preference with no line number. |
| 9 | The address belongs to the frame of the packet | CHK | Two packets of one type and frame with different addresses. Whether the address is the right one for the picture is not in the file. |
| 9.1 | Field mark of interlaced systems | CHK | |
| 9.2 | Field mark of the two frames of a pair | CHK | A flag that is always zero is accepted, as the note of the clause says. |
