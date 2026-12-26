# SMPTE ST 2067-2:2020 clause matrix (IMF Core Constraints)

Checker: `tools/smpte_check/mxf_imf.py`, with the checks of ST 2067-5 ([st2067-5_clause_matrix.md](st2067-5_clause_matrix.md)): on request (`mxf_smpte_check.py --imf`, or `--imf-adm`) and for every ST 2067-201 file. The rules with "should" are reported as WARN. The report says "verified against SMPTE ST 2067-2" when no rule of clause 5 fails, never "certified"; for timed text, VBI and ANC files, and for the files of the test mode of the writer, it says what was not read. Clauses 6 to 8 are about the Composition Playlist, the Packing List and the delivery, which are XML files outside the MXF file. "unit" is `test/cli/smpte_imf_unit.py`; "file" is `test/cli/test_smpte_conformance.cmake`.

| Clause | Subject | Checker | Test |
|---|---|---|---|
| 1 to 4 | Scope, references, XML, UUIDs | nothing to check in the MXF file | |
| 5.1.1 | ST 2067-5 | `2067-5` | unit, file |
| 5.1.2 | Shim parameters | used by the rules below and by ST 2067-5 | |
| 5.1.3 | Body partitions of 60 s, 6 s more or less, but the last one | `2067-2:5.1.3` | unit |
| 5.1.4 | The index partition follows the essence that it indexes | `2067-2:5.1.4` | unit |
| 5.1.5 | Package UID: first 16 bytes | `2067-2:5.1.5`. The test mode of bmx writes a counter there: not read | unit, file |
| 5.1.6 | Media type | outside the file | |
| 5.1.7 | Origin 0 in the top-level File Package | `2067-2:5.1.7` | unit |
| 5.1.8 | No Filler in the top-level File Package | `2067-2:5.1.8` | unit |
| 5.2.2, Annex F | Alternative Center Cuts is a Batch of ULs | `2067-2:F` | unit |
| 5.2.3, Annex G | The Active Area Rectangle is inside the Display Rectangle | `2067-2:G` | unit |
| 5.2.4 | Integrity check: algorithms, key ID, MIC, Plaintext Offset | `2067-2:5.2.4`; the MIC is computed with the key that the document publishes (`429-6`) | unit |
| 5.3.2 | 48 or 96 kHz, 24 bits, PCM | `2067-2:5.3.2.1` to `5.3.2.3` | unit |
| 5.3.3 | Wave Clip-Wrapped Element, packed samples | `2067-2:5.3.3` | unit |
| 5.3.4 | Wave Audio Essence Descriptor: Sample Rate, Channel Assignment | `2067-2:5.3.4.1`, `5.3.4.2` | unit, file |
| 5.3.5, Annex E | Reference Image Edit Rate and Reference Audio Alignment Level | `2067-2:5.3.5` (WARN), `2067-2:E` | unit |
| 5.3.6.1 | ST 377-4 | `377-4` | file |
| 5.3.6.2 | One label for each channel | `2067-2:5.3.6.2` | unit |
| 5.3.6.3, 5.3.6.4 | One Soundfield Group, which the channels refer to; one Group of Soundfield Groups at most | `2067-2:5.3.6.3`, `5.3.6.4` | unit |
| 5.3.6.5, Table 7 | MCA Tag Name, Audio Content Kind, Audio Element Kind, Title and Title Version | `2067-2:5.3.6.5`. Whether the sound has a primary spoken language is not in the file | unit |
| 5.3.6.6, Table 8 | Symbols and names of the ST 2067-8 labels | `2067-2:5.3.6.6` | unit |
| 5.4.1, 5.4.4, Annex H | Timed text: no Data Essence Coding, the RFC 5646 Language Tag List | `2067-2:5.4.1`, `2067-2:H` | unit |
| 5.4.2, 5.4.3, 5.4.5 to 5.4.7 | Timed text: ST 429-5, the IMSC 1.1 document, images and fonts | not read, and the report says so | |
| 5.5, 5.6 | ANC and CDP data: ST 436-1 and ST 334-1 | not read, and the report says so | |
| 6 to 8, Annexes A to D, I to K | Composition, packaging, delivery | outside the MXF file | |
