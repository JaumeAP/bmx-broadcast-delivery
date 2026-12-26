# SMPTE RDD 32:2017 (XAVC MXF Mapping and Operating Points) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `rdd32:x`, module `tools/smpte_check/mxf_rdd32.py`. RDD 32 is a Registered Disclosure Document and a file does not declare that it follows it, so the checks run only with `mxf_smpte_check.py --rdd32`. The ST 381-3 AVC and ST 382 AES3 checks run in any case. Positive test: `smpte_xavc.mxf` in `test/cli/test_smpte_conformance.cmake`, written by `raw2bmx -t op1a --kag-size-512 --system-item --aes-3 --xavc-intra-cbg 943104`. Negative tests: mutants `rdd32_*`. No official validator exists; this page does not certify conformance.

`--xavc-intra-cbg` makes bmx write the ST 379-2 Container Constraints Sub Descriptor that B.3 lists, and the Table B.1 properties: Image Alignment Offset and Image End Offset 0, Reversed Byte Order false, the reference levels and Color Range of the component depth, Locked true, Audio Ref Level 0, and the ST 382 Default Uncompressed Sound Coding for PCM sound. The conformance test checks that the XAVC sample passes with `--rdd32` and has no RDD 32 WARN.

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
| 5.4.1 | Picture complies with ST 381-3; field pairs in interlaced Long GOP | PART | `mxf_mpeg.py` ST 381-3 checks; bitstream not parsed. |
| 5.4.2 | Picture Element key ends 15.01.05.00 | CHK | |
| 5.4.3, 5.5.3 | 4-byte BER length fields | CHK | WARN (the text describes, it does not use shall). |
| 5.5.2 | AES3 Sound Element numbers from 0, count in byte 14 | CHK | |
| 5.5.4, B.8.3 | AES3 sample coding, little endian, void bits 0 | NOT | Needs the audio samples. |
| 5.6.1 | ANC Element key 17.01.02.01 | CHK | |
| 5.6.2 | Acquisition Metadata | INFO | Optional. |
| 6.1, 6.2, Tables 2 to 5 | Picture Essence Coding labels | CHK | Any label of the tables; the raster and frame rate are not matched to the table row. |
| 6.1 to 6.3 | Essence Container labels | CHK | AVC byte stream frame wrapped, AES3 frame wrapped, ANC frame wrapped, multiple wrappings. |
| 6.3, Table 6 | Sound Essence Coding | CHK | When present. |
| 7.1, Table 7 | Version 1.3, KAG 512, OP1a label `0d010201.01010900` | CHK | |
| 7.1 | Essence Container batch holds every descriptor label (should) | CHK | ST 378 check, ERROR there. |
| 7.1 | No Run-In | CHK | |
| 7.1 | Header and Index Byte Count include the trailing Fill | INFO | Checked as ST 377-1 KLV boundaries. |
| 7.1 | IndexSID 1, BodySID 2 (should); 0 when absent | CHK | WARN. |
| 7.2 | KLV Fill key | CHK | ST 377-1 checks. |
| 7.3.1.1 | CBE: essence in the Header Partition, Index Table in the Header Partition | CHK | No Body Partition; one CBE segment in the Header Partition. |
| 7.3.1.2, 7.3.2.2 | On-the-fly generation layouts | NOT | |
| 7.3.1.3, 7.3.2.1 | VBE layouts | PART | Segmentation per B.6 (WARN). The Multiple Essence Location rule (one segment per Body Partition but the first) is not checked. |
| 7.4.1 | Index Table Segment key byte 6 53h | CHK | |
| 7.4.1 | Optional properties before the arrays (should) | NOT | |
| 7.4.2 | CBE: Start Position and Duration 0, Slice Count 0, empty Index Entry Array, Header Index Byte Count 512 | CHK | |
| 7.4.2 | VBE: Slice Count 1, Delta Entry slices 0 for System and Picture, 1 for Sound and Data | CHK | Edit Unit Byte Count 0 defines VBE here. |
| B.1 | KAG 512, OP1a, Generic Container, frame wrapping | CHK | |
| B.1 | One CP System Item, one Picture Element, two or more AES3 Sound Elements, zero or one ANC Element | CHK | |
| B.2 | FooterPartition values | CHK | ST 377-1 7.1. |
| B.3 | CDCI or MPEG Video descriptor, Container Constraints Sub Descriptor, AVC Sub Descriptor, AES3 descriptors | CHK | A Wave descriptor is an error. MPEG Video Descriptor for the HD Intra coding labels is a WARN. |
| B.3, Table B.1 | Properties that should be present | PART | WARN; the AVC Sub Descriptor properties (dynamic tags) are left to `mxf_mpeg.py`. |
| B.4 | No Generation UID in the Identification Set | CHK | |
| B.5 | One continuous Timecode Track in the Material and File Packages | CHK | Shared with RDD 9. |
| B.6, Table B.2 | Index segmentation (should) | CHK | WARN; 59.94p allows 2400h or 2600h. |
| B.7 | Random Index Pack present | CHK | |
| B.8.4 | Data Item at most 11776 bytes, constant | PART | The element KLV is measured; the Fill after it is not. |
| C.1.1, Tables C.2 and C.3 | Intra CBG coded frame sizes | CHK | The pictures of a CBE file have one of the ten sizes, counted as C.1.1 says: slice data and padding, without the other NAL units. |
| C, Tables C.1 and C.4 to C.15 | Profiles, levels, VBR and Long GOP operating points | NOT | Needs the AVC bitstream. |
| Annex D | Descriptor property values | NOT | |
