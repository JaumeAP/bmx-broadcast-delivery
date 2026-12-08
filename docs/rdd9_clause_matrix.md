# SMPTE RDD 9:2013 (Sony MPEG Long GOP MXF interoperability) clause matrix

RDD 9 is a Registered Disclosure Document, not a SMPTE Standard. A file does not declare that it follows it, so the checks run only with `mxf_smpte_check.py --rdd9`. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `rdd9:x`, module `tools/smpte_check/mxf_rdd9.py`. The ST 377-1, 378, 379-1, 381-1 and 382 checks also apply. Positive tests: bmx `-t rdd9` and `bmxtranswrap -t rdd9` output. Negative tests: mutants `rdd9_*`. No official validator exists; this page does not certify conformance.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 4 | File structure outline | INFO | |
| 5.1 | Frame wrappings | CHK | See B.1. |
| 5.2.1 to 5.2.4 | CP System Item per ST 385: System Metadata Pack 57 bytes, Continuity Count, GC label, LTC | PART | Presence of the CP System Item (B.1). Pack contents and Continuity Count not parsed. |
| 5.3 | MPEG Picture Element per ST 381-1 | CHK | Under ST 381-1. |
| 5.4 | AES3 Sound Element per ST 382 | CHK | Under ST 382. |
| 5.5 | Data Item per ST 436 | PART | Element count and size (B.1, B.8.4). ST 436 contents not checked. |
| 5.6 | Temporal reordering | INFO | |
| 6, Tables 4 and 5 | Essence Container labels | CHK | Partition and Preface labels are MPEG ES frame (02 04 60 01), AES3 frame (02 06 03 00), multiple wrappings or ANC frame. |
| 7, Table 6 | Picture Essence Coding label | PART | Under ST 381-1. |
| 8.1 | KLV Fill | INFO | |
| 8.2 | Partition and indexing styles | PART | B.6 segmentation. |
| 8.3 | Index tables for frame-wrapped MPEG and AES | PART | Under ST 377-1 11 and ST 381-1 A.2. |
| 8.4 | Random Index Pack | CHK | See B.7. |
| Annex A | UL list | INFO | |
| B.1 | KAG 512, OP1a, Generic Container, frame wrapped, item order, one CP System Item, 1 or 2 MPEG Picture Elements, 1 or more AES3 Sound Elements, 0 or 1 Data Element | CHK | From the first Content Package of every BodySID. |
| B.2 | FooterPartition in open and closed partitions | CHK | Under ST 377-1 7.1. |
| B.3, Table B.1 | Descriptor properties | CHK | Linked Track ID; Generic Picture and CDCI Items; MPEG Video Descriptor Table 7 Items (dynamic tags, through the Primer); Locked and Audio Ref Level; AES3 Channel Status Mode and Fixed Channel Status Data; Essence Container Data Index SID; Content Storage Essence Container Data. |
| B.4 | No Generation UID in the Identification Set | INFO | Wording is unclear ("is not be encoded"); not checked. |
| B.5 | One continuous Timecode Track in the Material Package and the File Package | CHK | One Timecode Component in the track's Sequence. |
| B.6, Table B.2 | Index segmentation (should) | CHK | WARN when an index partition other than the last differs from Table B.2 for its Edit Rate. |
| B.7 | Random Index Pack present | CHK | |
| B.8.1 | CP System Item | CHK | See B.1. |
| B.8.2 | Sequence and GOP headers per GOP, no Sequence End Code | INFO | Needs the MPEG-2 stream. |
| B.8.3 | Audio sample sequence (should) | INFO | |
| B.8.4 | ANC wrapping type, payload coding, Data Item size | PART | Size: the element KLV alone over 5632 bytes is an error (lower bound: the following Fill is not counted; the 2560-byte progressive limit is not separated). ST 436 fields not parsed. |
| Annex C | Example property values | INFO | |
