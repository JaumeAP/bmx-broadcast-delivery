# SMPTE RDD 32:2017 (XAVC MXF Mapping and Operating Points) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `rdd32:x`, modules `mxf_rdd32.py` and `mxf_xavc.py` in `tools/smpte_check`. RDD 32 is a Registered Disclosure Document and a file does not declare that it follows it, so the checks run only with `mxf_smpte_check.py --rdd32`. The ST 381-3 AVC and ST 382 AES3 checks run in any case. Positive test: `smpte_xavc.mxf` in `test/cli/test_smpte_conformance.cmake`, written by `raw2bmx -t op1a --kag-size-512 --system-item --aes-3 --xavc-intra-cbg 559104`. Negative tests: `test/cli/smpte_xavc_unit.py`, `test/cli/smpte_rdd_unit.py` and mutants `rdd32_*`. No official validator exists; this page does not certify conformance.

`--xavc-intra-cbg` makes bmx write the ST 379-2 Container Constraints Sub Descriptor that B.3 lists, and the Table B.1 properties: Image Alignment Offset and Image End Offset 0, Reversed Byte Order false, the reference levels and Color Range of the component depth, Locked true, Audio Ref Level 0, and the ST 382 Default Uncompressed Sound Coding for PCM sound. The conformance test checks that the XAVC sample is verified with `--rdd32` and has no other RDD 32 WARN than the CDCI descriptor. It also writes the values of Annex D: Sampled Height equal to the Display Height, the Video Line Map and Signal Standard of Table D.3, the RP 2027 label of Table 2 when the size is the one of Table C.2 for the raster and the frame rate, and the Sub Descriptor flags of Table D.4. The descriptor stays a CDCI Picture Essence Descriptor in HD Intra, where B.3 uses the MPEG Video Descriptor (a WARN). For Long GOP, bmx writes a general AVC file, not the values of Tables D.5 and D.6.

The checker was compared with files that bmx wrote from x264 streams (Class 100, 200 and 300 Intra CBG, Intra VBR, HD and 4K Long GOP). No file of a Sony product was available.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 4 | File structure outline | INFO | Figures. |
| 5.1, 5.2 | Frame wrapping, item order System, Picture, Sound, Data | CHK | Order of the first Content Package (see B.1). |
| 5.3.1 | System Item: System Metadata Pack and Package Metadata Set | CHK | Both keys in the Content Package. The Picture Metadata Set named in 5.3.1 is not required. |
| 5.3.2 | System Item complies with ST 385 | CHK | Content Package rate against the Edit Rate, Metadata Block Count and sizes. |
| 5.3.3 | System Metadata Pack key, 57-byte length | CHK | Every pack in the file. |
| 5.3.3 | System Metadata Bitmap 5Ch or 5Eh (should) | CHK | WARN; 5Eh when a Data Item is present. |
| 5.3.3 | Continuity Count increases monotonically | CHK | Wraps from FFFFh to 0. |
| 5.3.3 | Essence Container label equals the Multiple Descriptor's | CHK | |
| 5.3.3 | Package Creation Date blank (should), LTC in User Date per ST 331 | CHK | WARN for the date; digits and filler of the LTC. |
| 5.3.4 | Package Metadata Set key, Body UMID (should) | CHK | Key, Metadata Blocks, UMID of 32 or 64 bytes; WARN when the UMID is not the first block. |
| 5.4.1 | Intra: IDR pictures; interlaced Long GOP: field coding, a complementary field pair in each element; ST 381-3 | CHK | `mxf_avc.py` reads the NAL units, the parameter sets and the start of each slice header. The slice data is not decoded. |
| 5.4.2 | Picture Element key ends 15.01.05.00 | CHK | |
| 5.4.3, 5.5.3 | 4-byte BER length fields | CHK | WARN (the text describes, it does not use shall). |
| 5.5.2 | AES3 Sound Element numbers from 0, count in byte 14 | CHK | |
| 5.5.4, B.8.3 | Little endian two's complement samples, void bits 0 | INFO | The samples do not show their byte order. With the 24 bits of Table D.8 there are no void bits; other sizes are an error of D.8. |
| 5.6.1 | ANC Element key 17.01.02.01 | CHK | |
| 5.6.2 | Acquisition Metadata | INFO | Optional. |
| 6.1, 6.2, Tables 2 to 5 | Picture Essence Coding labels | CHK | The label against the picture size, class, frame rate and scan (HD Intra) and against profile_idc (Long GOP). |
| 6.1 to 6.3 | Essence Container labels | CHK | AVC byte stream frame wrapped, AES3 frame wrapped, ANC frame wrapped, multiple wrappings. |
| 6.3, Table 6 | Sound Essence Coding | CHK | When present. |
| 7.1, Table 7 | Header Partition closed complete or open incomplete, version 1.3, KAG 512, OP1a label `0d010201.01010900` | CHK | |
| 7.1 | Essence Container batch holds every descriptor label (should) | CHK | ST 378 check, ERROR there. |
| 7.1 | No Run-In | CHK | |
| 7.1 | Header and Index Byte Count include the trailing Fill | INFO | Checked as ST 377-1 KLV boundaries. |
| 7.1 | IndexSID 1, BodySID 2 (should); 0 when absent | CHK | WARN. |
| 7.2 | KLV Fill key | CHK | ST 377-1 checks. |
| 7.3.1.1 | CBE: essence in the Header Partition, Index Table in the Header Partition | CHK | No Body Partition; one CBE segment in the Header Partition. |
| 7.3.1.2, 7.3.2.2 | On-the-fly generation layouts | CHK | With an open Header Partition: a closed complete Footer Partition (ERROR); Footer Partition 0 in the header and the UMID instance method Fh in the header and 3h in the footer (WARN, the text describes). |
| 7.3.1.3, 7.3.2.1 | VBE layouts | CHK | Single Essence Location: index table in the header. Multiple: one segment in each Body Partition but the first; a repeated table in the footer is allowed. Segmentation per B.6 (WARN). |
| 7.4.1 | Index Table Segment key byte 6 53h | CHK | |
| 7.4.1 | Optional properties before the arrays (should) | CHK | WARN. |
| 7.4.2 | CBE: Start Position and Duration 0, Slice Count 0, empty Index Entry Array, Header Index Byte Count 512 | CHK | |
| 7.4.2 | VBE: Slice Count 1, Delta Entry slices 0 for System and Picture, 1 for Sound and Data; Index Entries with only the required properties and the Slice Offset (should) | CHK | Edit Unit Byte Count 0 defines VBE here. WARN for a Pos Table. |
| B.1 | KAG 512, OP1a, Generic Container, frame wrapping | CHK | |
| B.1 | One CP System Item, one Picture Element, two or more AES3 Sound Elements, zero or one ANC Element | CHK | |
| B.2 | FooterPartition values | CHK | ST 377-1 7.1. |
| B.3 | CDCI or MPEG Video descriptor, Container Constraints Sub Descriptor, AVC Sub Descriptor, AES3 descriptors | CHK | A Wave descriptor is an error. MPEG Video Descriptor for the HD Intra coding labels is a WARN. |
| B.3, Table B.1 | Properties that should be present | CHK | WARN. The Sub Descriptor properties have dynamic tags: AVC Decoding Delay is required by ST 381-3, the others are compared when present and the bit rates are asked for (Table D.4 and D.6 notes). |
| B.4 | No Generation UID in the Identification Set | CHK | |
| B.5 | One continuous Timecode Track in the Material and File Packages | CHK | Shared with RDD 9. |
| B.6, Table B.2 | Index segmentation (should) | CHK | WARN; 59.94p allows 2400h or 2600h. |
| B.7 | Random Index Pack present | CHK | |
| B.8.3 | Five-frame sequence of samples (preferable) | CHK | WARN; any starting point. |
| B.8.4 | Data Item, with its Fill, at most 11776 bytes, a multiple of 512, constant | CHK | |
| B.8.4 | ANC packets: VANC wrapping, 8-bit luma samples (typical), Payload Byte Array padded to 4 bytes | CHK | ST 436-1 structure of each packet; WARN for the typical settings. |
| C.1.1, Tables C.1 to C.4 | Intra operating points: coded frame size for each picture size, class and frame rate; CBG for HD | CHK | Counted as C.1.1 says: slice data and padding, without the other NAL units. The class of an HD file is the one of its label. In a VBR file, whose class is not written in the file, the largest size of the table is the limit. |
| C.1.2, C.1.3, Tables C.5 to C.8 | Intra profiles and levels | CHK | From the sequence parameter sets, with the frame rate notes of Table C.8. |
| C.2.1, Tables C.9 to C.11 | Long GOP operating points and bit rates | CHK | From the HRD parameters: ERROR above the maximum, WARN for a rate that is not predefined. The report says it when the stream has no HRD parameters. |
| C.2.2, C.2.3, Tables C.12 to C.15 | Long GOP profiles and levels | CHK | |
| Tables D.1, D.2 | Instance of an MPEG Video Descriptor, colour items (informative) | INFO | Table D.1 shows the MPEG ES label; Table 2 and Annex A give the AVC byte stream one, which the checker asks for. |
| Tables D.3, D.5 | Picture descriptor values | CHK | The items that are present, against the table and the stream. |
| Tables D.4, D.6, D.7 | MPEG-4 AVC Video Sub Descriptor values | CHK | Against the table and the stream (profile, level, constraint flags, reference frames, GOP size, B pictures, HRD bit rate). The place of the parameter sets is an ERROR; a constancy flag that differs from the table is a WARN. The "old implementation" flags of Table D.4 are accepted. |
| Tables D.8, D.9 | AES3 Audio and ANC Data Descriptor values | CHK | WARN for other Channel Status values. |
