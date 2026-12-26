# SMPTE ST 377-1:2019 clause matrix

Complements [requirements-matrix.md](requirements-matrix.md), which is organised by delivery requirement. This page is organised by ST 377-1 clause heading.

Status codes:

- CHK: checked by `tools/smpte_check/mxf_smpte_check.py`.
- TST: exercised indirectly by `test/cli/test_smpte_conformance.cmake` on bmx output.
- PEND: not checked yet (none left in this page).
- INFO: informative, or no testable requirement.

Scope: section headings of ST 377-1:2019. Requirements inside a clause are not expanded. The status is the best status that applies to the clause. This page does not certify conformance; no official SMPTE validator is available.

## 5 Structure, versions

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5.2.1 | In-file version numbers | CHK | Minor 3, or 2 for 377M-2004 (WARN). Partition and Preface versions must match. |
| 5.3 | The MXF file | CHK | Header Partition first, Body Partitions, Footer Partition last, Random Index Pack at the end. |

## 6 File structure

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 6.1 | Overall data structure | CHK | One Header Partition, at most one Footer Partition; a Footer Partition is required in the Generalized Operational Patterns. |
| 6.2.1 | Partition rules overview | CHK | ThisPartition, PreviousPartition, FooterPartition; no Run-In in a Generalized Operational Pattern; one BodySID per partition; a Stream ID has one use (377M-2004: warning); the Index Table of a partition with essence is for that essence. |
| 6.2.3 | Partition status | CHK | Status 01h to 04h. A Body Partition key with byte 15 = 11h is an ST 410 Generic Stream Partition and is accepted. |
| 6.2.4 | Status of the file | CHK | Open header needs footer; closed header needs Header Metadata. |
| 6.2.5 to 6.2.7 | Header, body, footer partition | CHK | Fields of each kind; essence segments start on an Edit Unit boundary; no essence in the Footer Partition; FooterPartition is not 0 in a closed partition of a file that has one. |
| 6.2.8 | Multiplexed essence and index | INFO | Informative section. |
| 6.3.1 to 6.3.2 | KLV coding, dark components | INFO | Dark KLV is skipped by the parser; the only testable rule (9.1 position and HeaderByteCount) is checked there. |
| 6.3.3 | KLV Fill items | CHK | Skipped before HM and before index. |
| 6.3.4 to 6.3.7 | KLV lengths | CHK | Trailing bytes and the ends of the Header Metadata and of the Index Table. A BER length of 80h, or one that cannot be read, makes the file NotMXF. |
| 6.3.8 to 6.3.9 | Universal labels, recursion | INFO | Label and recursion rules hold by construction of the parser; the KLV Fill placement part is under 6.3.3. |
| 6.3.10 | Primer Pack, dark metadata | CHK | The Primer Pack is the first item (9.1). A dark set is kept, and it shall be reached from the Preface (9.5.1). |
| 6.4.1 | KLV Alignment Grid | CHK | The value is at most 1048576 and the same in all the partitions of an Essence Container; each partition ends on its grid. Recommendations, as warnings: the Preface, the Index Table Segments and the first Content Package are aligned, and all partitions use the grid. |
| 6.4.2 | Byte order | INFO | Big-endian parse; a non-matching byte order fails key matching and gives NotMXF. |
| 6.4.3 | Encoding constraints | INFO | No testable requirement beyond the length and Local Tag rules checked elsewhere. |
| 6.5 | Other revisions | INFO | |
| 6.6 | Run-in sequence | CHK | Run-in searched within the first 65536 bytes; the Header Partition label cannot be inside the run-in. |
| 6.7 | Minimum decoder | INFO | |
| 6.8 | Reference integrity | CHK | Every strong reference leads to a set of the right kind, and every set has one owner (9.3.2). |

## 7 Partitions

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 7.1 | Partition pack | CHK | Batch length, version, status, ThisPartition, Prev/Footer, KAG, OP, IndexSID/BodyOffset rules. |
| 7.2 | Header partition pack | CHK | PreviousPartition 0, HeaderByteCount non-zero. |
| 7.3 | Body partition pack | CHK | BodySID against essence presence. |
| 7.4 | Footer partition pack | CHK | Closed status, FooterPartition, BodyOffset 0, BodySID 0. |
| 7.5 | HM repetition in body and footer | CHK | The repetitions of closed partitions have the same sets and Items; the Instance UIDs, the strong references and the order of a Batch may change. An incomplete partition has a Best Effort Item with its Distinguished Value, and a complete one has none (6.2.3). |
| 7.5.2 | Generation UID | CHK | The Preface has at least one Identification. A Generation UID (0102h) references an Identification This Generation UID (3C09h); Identification Sets carry none. |

## 8 Operational patterns

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 8.2 | Generic UL for OPs | CHK | Operational Pattern label: bytes 1-7 and 9-12 of Table 9 checked on the header partition. |
| 8.3 | Generalized OPs | CHK | Bytes 13 to 15 (Tables 10 and 11): Item and Package Complexity against the Packages and Source Clips, marker bit, bit 1 against Essence Container Data, bit 2 against the interleaving, bit 3 against the count of Essence Tracks. A file that says "non-stream" and could be streamed is only a warning, and only in OP1a. The OP is the same in the partitions and in the Preface. |
| 8.4 | Specialized OPs | TST | OP1a, OP1a partial, RDD 9, D-10, AS-11, AS-02 via bmx tests. |
| 8.5 | Package hierarchy in OPs | CHK | Primary Package resolved (6.8); any Package kind is allowed. The per-OP package rules are under 8.3 and 9.5. |

## 9 Header metadata

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 9.1 | HM KLV sequence | CHK | Primer Pack first. |
| 9.2 | Primer Pack | CHK | Batch length, item length 18, unique tags, 0000h not used, every 2-byte tag of header metadata listed. |
| 9.2.1 | Contents of the Primer | CHK | Every 2-byte Local Tag used in header metadata sets must be in the Primer. |
| 9.2.2 | Local Tag values | CHK | 0000h error; 0001h to 0022h listed in Annex H (info); unlisted 0023h to 00FFh and other unlisted static tags error. |
| 9.3 | HM set coding | CHK | Local Set keys, 2-byte Local Tags, a 4-byte BER length (recommendation), one owner per set. |
| 9.3.3 | Uniqueness of Instance UID | CHK | Instance UID (3C0A) unique across header sets. |
| 9.4 | Structural metadata semantics | CHK | Origin of the Essence Tracks, Essence Container Data against the Stream IDs of the file (9.4.3), and the semantics of Annexes B and E. |
| 9.5 | Packages, tracks, BodySID/IndexSID | CHK | Order and reachability of the sets (9.5.1); Material Package (9.5.3); Top-Level File Package: Descriptor, a File Descriptor per Essence Track, the same Edit Rate, Origin and duration, duration against the essence and the Index Table (9.5.4, 9.5.5); lower-level Source Packages (9.5.6); Source Clips inside the Track they reference (9.5.7). |
| 9.6 | Structural keys and labels | CHK | Coding, registry version and value of the keys of Tables 16 to 19; no abstract group is in the file. |
| 9.7 | Application metadata plug-ins | CHK | Schemes in the Preface, Instance IDs and the links of the sets to their Plug-In, Object Class. The content of a scheme is defined by its application. |
| 9.8 | Descriptive metadata plug-ins | CHK | Schemes in the Preface, Plug-In IDs of the DM Segments, Frameworks and objects. The content of a scheme is defined by its own document. |
| 9.9 | Start timecode | INFO | Recommendation. Start Timecode depends on timecode in essence System Elements; not decoded. |

## 10 Essence containers

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 10.2 | Technical requirements for essence containers | INFO | Technical requirements are in the Essence Container specifications (ST 379-1 and the mappings). |
| 10.5 | Descriptors | CHK | File and Physical Descriptors, Locators outside the File Descriptors of a Multiple Descriptor (10.5.3), SubDescriptors (10.5.4). |
| 10.6 | Interleaved essence containers | CHK | Every Essence Element grouping has the same KLV Packets in the same order as the first, per BodySID (ST 379-1 count rule). |

## 11 Index tables

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 11.1 | Interleaving, indexing | CHK | One IndexSID per Essence Container; lengths and counts of the entries; Slice Offsets increase; the Stream Offset, Slice Offsets and Element Deltas of frame-wrapped essence lead to the start of an element; every Edit Unit of a complete table has an entry. |
| 11.2 | Index table specification | CHK | IndexByteCount against segment presence. Key version, required Items, fixed Item lengths, IndexSID against partition, array sizes, same BodySID, Slice Count, Delta Entry Array and Edit Rate within an IndexSID, non-overlapping segments in a partition. |
| 11.2.2 | Index Table Segment key | CHK | Byte 14 = 10h via prefix, byte 15 = 01h. Byte 6 53h or 13h: BER lengths only when an Item is above 65535 bytes. |
| 11.2.3 | Index Table Segment items | CHK | Required items, fixed lengths, Index Entry and Delta Entry Array sizes. |
| 11.3 | Partial and sparse index | CHK | Allowed; the Items that such a table shall omit are errors (11.2.3). |
| 11.5 | External essence indexing | INFO | External essence indexing (BodySID 0): bmx writes none; cannot be tested. |
| 11.6 | Index lookup | INFO | |

## 12 Random Index Pack

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 12.1 | RIP key | CHK | Key match. |
| 12.2 | RIP value | CHK | Last KLV, length, entry count equal to partitions, offsets match. |
| 12.3 | RIP usage | INFO | |

## Annex A Root metadata

| Clause | Subject | Status | Notes |
|---|---|---|---|
| A.1 | Interchange object | INFO | Instance UID uniqueness and Generation UID are checked under 9.3.3 and 7.5.2. |
| A.2 | Preface | CHK | Version 3B05, ObjectModelVersion 3B07 = 1, OP 3B09, EssenceContainers 3B0A, DMSchemes 3B0B. Avid (Preface 1.1) is an exception, see standards_layers.md. |
| A.3 | Identification | CHK | Identification required Items: Company Name, Product Name, Version String, Product UID, Modification Date. |
| A.4 | Content storage | CHK | Content Storage Packages (1901h) required; references checked (6.8). |
| A.5 | Essence container data | CHK | Essence Container Data Linked Package UID (2701h) and BodySID (3F07h) required. |

## Annex B to F Generic package, plug-ins, descriptors

| Clause | Subject | Status | Notes |
|---|---|---|---|
| B.1 to B.34 | Generic package, tracks, components, DM | CHK | Packages, Tracks (Timeline, Event, Static), Sequence, Source Clip, Timecode Component, Filler, DM Segment, DM Source Clip and Package Marker: Items, types, references, Data Definition of the components, sum of the Durations, Track Numbers of the Timecode Tracks, Rounded Timecode Base. A Track Number of a Material Package that is not 0 is a warning (B.6, "should"). |
| C, D | Application and DM plug-in sets | CHK | Required Items and references, see 9.7 and 9.8. |
| E | Packages used in MXF | CHK | Kinds of Package and Descriptor, required Items, Essence Container Data links. A Package of another kind is refused (E.1 to E.5). |
| F | Descriptors used in MXF | CHK | Items of the File, Multiple, Picture, Sound and Data Descriptors and of the Locators: lengths, required and Best Effort Items, Linked Track ID, Sample Rate, Container Duration. |

## Annex G Picture essence descriptor properties

| Clause | Subject | Status | Notes |
|---|---|---|---|
| G.1 to G.2.40 | Picture descriptor properties | CHK | Every enumeration and range, sampled and display rectangles, Video Line Map, Active Format Descriptor, Component Depth, Subsampling, Color Siting, Pixel Layout and Palette, coding labels, and the uncompressed layouts. That a value describes the picture is checked by the documents of each coding. |

## Annex H Static local tags

| Clause | Subject | Status | Notes |
|---|---|---|---|
| H | Static local tag assignments | CHK | Primer static tags (below 8000h) must be in Table H.1 with the same UL (9.2.2). Table in `annex_h_static_tags.tsv`. |

## Summary

- CHK: 52 rows.
- TST: 1 rows.
- INFO: 13 rows.
- PEND: 0 rows.
- Every check has a negative test: `test/cli/smpte_base_unit.py` builds a small file from the text of the document and breaks one rule at a time, next to the other unit tests of `test/cli`.
- Left to other documents (INFO): the content of the schemes of the plug-ins (9.7, 9.8, Annexes C and D), 10.2 (essence mapping documents) and 11.5 (index of external essence, which is in another file).
- The deviations of `-t avid` files are errors here, on purpose. The files of `-t d10` and the Avid files follow SMPTE 377M-2004.
- A file written with `--regtest` has counters in place of its identifiers. The report says that the identifiers were not read.

Sets of an extension or private key (Header Metadata Local Sets whose key is not byte 13 = 01h, for example the Dolby Atmos
descriptor of ST 429-18 written by asdcplib) are kept as kind `KIND_EXTENSION`: their own Items are not checked, and their Instance UID
resolves the references that point to them (9.5.4). Before, a Top-Level File Package whose Descriptor was such a set gave a false
"no resolving Descriptor". No bmx writer makes such a set, so no byte-patch mutant covers this.
