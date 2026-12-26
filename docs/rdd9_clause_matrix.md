# SMPTE RDD 9:2013 (Sony MPEG Long GOP MXF interoperability) clause matrix

RDD 9 is a Registered Disclosure Document, not a SMPTE Standard. A file does not declare that it follows it, so the checks run only with `mxf_smpte_check.py --rdd9`. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `rdd9:x`, modules `tools/smpte_check/mxf_rdd9.py`, `mxf_mpeg2.py` (video stream), `mxf_sdticp.py` (System Item, ANC) and `mxf_packages.py` (Content Packages). The ST 377-1, 378, 379-1, 381-1 and 382 checks also apply. Positive tests: bmx `-t rdd9` and `bmxtranswrap -t rdd9` output. Negative tests: mutants `rdd9_*`, `test/cli/smpte_rdd_unit.py` and `test/cli/smpte_mpeg2_unit.py`. No official validator exists; this page does not certify conformance.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 4 | File structure outline | INFO | |
| 5.1 | Frame wrappings | CHK | See B.1. |
| 5.2.1 to 5.2.4 | CP System Item per ST 385: System Metadata Pack 57 bytes, Continuity Count, GC label, LTC, Metadata Sets | CHK | Every System Item of the file. Bitmap, Content Package rate against the Edit Rate, Continuity Count, label against the Multiple Descriptor, blank creation date (WARN), LTC digits and filler, Metadata Block Count and sizes, UMID block. |
| 5.3, 5.3.3, Table 1 | MPEG Picture Element per ST 381-1; GOP of at most 15 frames (12 for 720 lines), at most two B pictures between P or I pictures | CHK | Read from the stream. |
| 5.4, 5.4.1, Table 3 | AES3 Sound Element per ST 382; 2, 4 or 8 elements numbered from 0 | CHK | WARN for another number of elements. |
| 5.5 | Data Item per ST 436-1 | CHK | Element key, and the ANC Packets of every element: wrapping type, sample coding, sample count, Data Count, array length. The camera metadata of RDD 18 inside the packets is not read. |
| 5.6 | Temporal reordering | INFO | |
| 6, Tables 4 and 5 | Essence Container labels | CHK | Partition and Preface labels are MPEG ES frame (02 04 60 01), AES3 frame (02 06 03 00), multiple wrappings or ANC frame. |
| 7, Table 6 | Picture Essence Coding label; no Sound Essence Coding | CHK | WARN for a Sound Essence Coding. |
| 8.1 | KLV Alignment Grid and KLV Fill | CHK | First element of each Item on the grid of its Partition; 4-byte Fill lengths; WARN for more Fill than needed or a Partition that does not start at a multiple of 512. |
| 8.2 | Partition and indexing styles | CHK | B.6 segmentation. |
| 8.3.3, 8.3.4 | Index tables for frame-wrapped MPEG and AES | CHK | Slice Count 1, one Delta Entry for each element, Pos Table Index and Slice; every Stream, Slice, Temporal and Key Frame Offset and the flags against the file and the stream (ST 377-1 11.2.3, ST 381-1 A.2); backward prediction bits of B pictures that start a closed GOP. |
| 8.4 | Random Index Pack | CHK | See B.7. |
| Annex A | UL list | INFO | |
| B.1 | KAG 512, OP1a, Generic Container, frame wrapped, item order, one CP System Item, 1 or 2 MPEG Picture Elements, 1 or more AES3 Sound Elements, 0 or 1 Data Element | CHK | From the first Content Package of every BodySID. |
| B.2 | FooterPartition in open and closed partitions | CHK | Under ST 377-1 7.1. |
| B.3, Table B.1 | Descriptor properties | CHK | Linked Track ID; Generic Picture and CDCI Items; MPEG Video Descriptor Table 7 Items (dynamic tags, through the Primer); Locked and Audio Ref Level; AES3 Channel Status Mode and Fixed Channel Status Data; Essence Container Data Index SID; Content Storage Essence Container Data. |
| B.4 | No Generation UID in the Identification Set | CHK | WARN: the wording is unclear ("is not be encoded"). |
| B.5 | One continuous Timecode Track in the Material Package and the File Package | CHK | One Timecode Component in the track's Sequence. |
| B.6, Table B.2 | Index segmentation (should) | CHK | WARN when an index partition other than the last differs from Table B.2 for its Edit Rate. |
| B.7 | Random Index Pack present | CHK | |
| B.8.1 | CP System Item | CHK | See B.1. |
| B.8.2 | Sequence and GOP headers per GOP, no Sequence End Code | CHK | |
| B.8.3 | Audio sample sequence (should) | CHK | WARN when the Content Packages follow the five-frame sequence from none of its places. Whether the sound starts with its picture cannot be read from a file. |
| B.8.4 | ANC wrapping type, payload coding, Data Item size | CHK | 5632 bytes with the Fill, 2560 for 50 and 59.94 progressive. |
| Annex C | Property values of the descriptors | CHK | Rasters, line maps, operating points, bit rates, colour, sound and ANC values. WARN for Channel Status values and for SingleSequence FALSE with identical sequence headers: other values are valid in ST 382 and ST 381-1. bmx writes that FALSE. |
