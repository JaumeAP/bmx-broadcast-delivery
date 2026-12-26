# SMPTE ST 2131:2026 (RIFF Chunks and ADM metadata in MXF) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `2131:x`, module `tools/smpte_check/mxf_adm.py`. The checks apply when the Header Metadata holds a set registered under `0d010101.010181xx` (Tables 2 to 15) or a Generic Stream Partition carries the RIFF Chunk Data Element. The checker gives these sets the set kind 81xxh (byte 16 of the key). Positive tests: bmx Wave+ADM output (`test/wave_adm` cases 1, 2, 3, 5, 6 and 10, and `smpte_adm.mxf` in `test/cli/test_smpte_conformance.cmake`). Negative tests: mutants `adm_*`. No official validator exists; this page does not certify conformance.

"Top-Level File Package" is taken to be a Source Package that references an Essence Descriptor. The checker does not follow Material Package Source Clips to decide which File Packages are top level.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 6.1 | One Generic Stream, one RIFFChunkDefinitionSubDescriptor, one or more RIFFChunkReferencesSubDescriptor per RIFF Chunk | CHK | A RIFF Chunk Generic Stream without a definition, and a definition referenced by no references set, are errors. Which chunks an application maps (should) is not checked. |
| 6.2 | Generic Stream per ST 410 | CHK | `mxf_st410.py`, [st410_clause_matrix.md](st410_clause_matrix.md). |
| 6.2 | Payload is `ckData` only | INFO | Not decidable from the file. |
| 6.2 | Not indexed | CHK | No Index Table Segment with the stream's BodySID, and IndexSID 0 in its Partition Pack. |
| 6.2 | One Data Element in one Generic Stream Partition, no repetitions | CHK | Exactly one partition per Stream ID; no further KLVs after the Data Element. |
| 6.2 | No KLV Fill between the Partition Pack and the Data Element | CHK | |
| 6.2 | Data Element key `0d010509.01000000` | CHK | A partition whose first KLV is another key is taken as another kind of Generic Stream; a definition pointing to it is an error. |
| 6.2 | Generic Stream Partitions physically adjacent (should) | CHK | WARN. |
| 6.3, Tables 2 and 3 | RIFFChunkDefinitionSubDescriptor Items | CHK | Stream ID UInt32 and Chunk ID 4 ISO 7-bit characters required; UUID 16 bytes, SHA-1 20 bytes. |
| 6.3 | Referenced by the File Descriptor the Top-Level File Package references directly | CHK | The Multiple Descriptor when there is one. |
| 6.3 | Stream ID confers ownership (one definition per stream) | CHK | A second definition for one Stream ID in a File Package is an error. |
| 6.3 | RIFFChunkUUID unique within a Top-Level File Package | CHK | Equality of `ckID` and data across files is not checked. |
| 6.3 | RIFFChunkHashSHA1 is the SHA-1 of `ckData` | CHK | Computed over the Generic Stream Payload. |
| 6.4, Tables 4 and 5 | RIFFChunkReferencesSubDescriptor Items | CHK | UInt32 array required, no duplicates. |
| 6.4 | Referenced by a Sound Track File Descriptor, zero or one per descriptor | CHK | Sound descriptors: Generic Sound, AES3, Wave. |
| 6.4 | Each Stream ID identifies a definition in the same Top-Level File Package | CHK | |
| 6.4 | References all applicable RIFF Chunks | INFO | Not decidable from the file. |
| 7.2 | `<BW64>`, `<ds64>`, `<JUNK>`, `<chna>` not mapped | CHK | |
| 7.2 | ITU-R BS.2088 Rules for XML Chunks | CHK | `mxf_bs2088.py`, edition BS.2088-2 (11/2025), for the chunks of each RIFFChunkReferencesSubDescriptor. S-ADM is a `frame` element of ITU-R BS.2125, ADM is an `audioFormatExtended` element outside it. Negative tests: `test/cli/smpte_bs2088_unit.py`. |
| 7.2, BS.2088 5 to 7 | Structure of `<axml>`, `<bxml>` and `<sxml>` | CHK | XML 1.0, more than one fragment allowed; `fmtType` 0000h or 0001h, gzip data; the SubXMLChunk table and the alignment points of `<sxml>`. A chunk that expands to more than 256 MiB is not read (WARN). |
| 7.2, BS.2088 9 rule 1 | One instance of each XML chunk | CHK | |
| 7.2, BS.2088 9 rule 2 | ADM metadata in `<axml>` or `<bxml>`, not both | CHK | Rule 2b asks for `<chna>`, which ST 2131 7.2 excludes. |
| 7.2, BS.2088 9 rule 3 | S-ADM metadata only in `<sxml>` | CHK | |
| 7.2, BS.2088 9 rule 4 | ADM and S-ADM metadata do not reference each other | CHK | An ID that one uses, does not define, and the other defines. |
| 7.2, BS.2088 9 rule 5b | Other metadata does not repeat the ADM metadata (should) | CHK | WARN: ADM elements outside `audioFormatExtended`. Whether other elements say the same cannot be decided from the file. |
| 7.2, BS.2088 9 rule 5c | ADM and S-ADM metadata that other metadata references is present | CHK | Values that are an ADM ID; the common definitions of ITU-R BS.2076 need no definition in the file. |
| 7.2 | No `audioMXFLookUp` element | CHK | Searched in the text of `<axml>`, `<bxml>` and `<sxml>`, decompressed. |
| 7.3 | Timeline interpretation | INFO | Informative behaviour. |
| 8.2, Tables 6 and 7 | ADM_CHNASubDescriptor Items | CHK | NumLocalChannels and NumADMAudioTrackUIDs UInt16, mappings array of strong references with at least one entry, each entry an ADMChannelMapping. |
| 8.2 | Referenced by a Sound Track File Descriptor, zero or one per descriptor | CHK | |
| 8.3, Tables 8 and 9 | ADMChannelMapping Items, non-null | CHK | LocalChannelID UInt32, from 1 to the descriptor's Channel Count. |
| 8.3 | ADMAudioTrackUID unique and formatted as the chna UID | CHK | `ATU_` and 8 hex digits. |
| 8.3 | ADMAudioTrackChannelFormatID formatted as trackRef | CHK | `AT_xxxxxxxx_xx`, or `AC_xxxxxxxx_00`. |
| 8.3 | ADMAudioPackFormatID formatted as packRef, absent when not required | CHK | `AP_xxxxxxxx`; an empty value is an error. |
| 8.4 | Consequences of 8.2 and 8.3 | CHK | NumLocalChannels > 0, equal to the distinct LocalChannelIDs, not above Channel Count; NumADMAudioTrackUIDs equal to the array size and not below NumLocalChannels. |
| 9.1 | Zero or one ADMAudioMetadataSubDescriptor per RIFF Chunk | CHK | |
| 9.2, Tables 10 and 11 | ADMAudioMetadataSubDescriptor Items | CHK | Stream ID link 1 UInt32 required, matching a definition; referenced by the same File Descriptor as that definition. |
| 9.2 | Describes ADM metadata accurately | INFO | ADM XML not interpreted. |
| 9.2, 9.3 | ADMProfileLevelULBatch entries are labels | CHK | Batch of 16-byte ULs; a UL outside the Table 12 node is a WARN (9.3 says should). |
| 10.2 | ADM Soundfield Groups present when the framework is used | CHK | Checked when Channel Assignment carries the Table 21 label (10.6). |
| 10.2 | Each RIFF Chunk with ADM metadata referenced by an ADM Soundfield Group | CHK | Applied to chunks with an ADMAudioMetadataSubDescriptor, in File Packages that have ADM Soundfield Groups. |
| 10.2 | Chunk of an ADM Soundfield Group has an ADMAudioMetadataSubDescriptor | CHK | |
| 10.2 | ST 377-41 vocabulary (should) | CHK | WARN, `mxf_st377_41.py`: values of MCA Content, Use Class, Content Subtype, Partition Kind and Number and the language attributes, and the pairs of Content and Use Class. |
| 10.3, Tables 15 and 16 | ADMSoundfieldGroupLabelSubDescriptor | CHK | Stream ID link 2 matches a definition in the same File Package. ST 377-4 Soundfield Group checks of `mxf_mca.py` apply, except that no Audio Channel label is needed. |
| 10.3 | Referenced by the Multiple Descriptor or by a Sound Track descriptor that references the chunk | CHK | |
| 10.3, Table 17 | Label population options a, b, c | INFO | Option c allows any scheme. |
| 10.4, Tables 18 and 19 | ADMSoundfield label: Tag Symbol and Tag Name `ADM` | CHK | |
| 10.5, Table 20 | Group of Soundfield Groups labels (should) | CHK | WARN: a label of the Group of Soundfield Groups class, a symbol that starts with `gg` and a name. |
| 10.6, Table 21 | Framework label | CHK | See 10.2. |
| 10.7 | Application guidance | INFO | Informative. |
| 11.2 | Standard ADM Constraints | CHK | Optional configuration: the checker reports (INFO) for each Sound Track whether it has them, or the first one that it lacks: one ADM_CHNASubDescriptor, one `<axml>` and no `<bxml>` or `<sxml>`, ST 429-17 XML and one `audioFormatExtended`. |
| Annexes A to C | Guidance | INFO | Informative. |

Scope note: ST 2131 applies only to a file with RIFF Chunk or ADM sets. A file with Generic Streams and no such set (the
IAB mapping of ST 2067-201) is left alone; the mutant `adm_sets_removed` checks that no 2131 ERROR comes out of it.
