# SMPTE ST 377-1:2019 clause matrix

Complements [requirements-matrix.md](requirements-matrix.md), which is organised by delivery requirement. This page is organised by ST 377-1 clause heading.

Status codes:

- CHK: checked by `tools/smpte_check/mxf_smpte_check.py`.
- PART: partly checked; other requirements of the clause are not checked.
- TST: exercised indirectly by `test/cli/test_smpte_conformance.cmake` on bmx output.
- PEND: not checked yet.
- INFO: informative, or no testable requirement.

Scope: section headings of ST 377-1:2019. Requirements inside a clause are not expanded. The status is the best status that applies to the clause. This page does not certify conformance; no official SMPTE validator is available.

## 5 Structure, versions

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5.2.1 | In-file version numbers | CHK | Minor 3, or 2 for 377M-2004 (WARN). Partition and Preface versions must match. |
| 5.3 | The MXF file | PART | Header, body, footer order checked. |

## 6 File structure

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 6.1 | Overall data structure | PART | Header, body, footer present and ordered. |
| 6.2.1 | Partition rules overview | PART | ThisPartition, PreviousPartition, FooterPartition checked. |
| 6.2.3 | Partition status | CHK | Status 01h to 04h. |
| 6.2.4 | Status of the file | CHK | Open header needs footer; closed header needs Header Metadata. |
| 6.2.5 to 6.2.7 | Header, body, footer partition | PART | Per-kind fields checked; essence and BodySID rules partly. |
| 6.2.8 | Multiplexed essence and index | INFO | Informative section. |
| 6.3.1 to 6.3.2 | KLV coding, dark components | PEND | |
| 6.3.3 | KLV Fill items | CHK | Skipped before HM and before index. |
| 6.3.4 to 6.3.7 | KLV lengths | PART | Trailing bytes and HM/index run boundaries checked. BER length 80h (unspecified) not accepted; unparsable BER makes the file NotMXF. |
| 6.3.8 to 6.3.9 | Universal labels, recursion | PEND | |
| 6.3.10 | Primer Pack, dark metadata | PART | Primer must be first HM item (9.1). |
| 6.4.1 | KLV Alignment Grid | PART | KAG value at most 1048576 only. KLV alignment not checked. |
| 6.4.2 | Byte order | INFO | Big-endian parse; a non-matching byte order fails key matching and gives NotMXF. |
| 6.4.3 | Encoding constraints | PEND | |
| 6.5 | Other revisions | INFO | |
| 6.6 | Run-in sequence | CHK | Run-in searched within the first 65536 bytes; the Header Partition label cannot be inside the run-in. |
| 6.7 | Minimum decoder | INFO | |
| 6.8 | Reference integrity | PART | Content Storage Packages and Preface Content Storage references checked against header Instance UIDs. Other references not checked. |

## 7 Partitions

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 7.1 | Partition pack | CHK | Batch length, version, status, ThisPartition, Prev/Footer, KAG, OP, IndexSID/BodyOffset rules. |
| 7.2 | Header partition pack | CHK | PreviousPartition 0, HeaderByteCount non-zero. |
| 7.3 | Body partition pack | CHK | BodySID against essence presence. |
| 7.4 | Footer partition pack | CHK | Closed status, FooterPartition, BodyOffset 0, BodySID 0. |
| 7.5 | HM repetition in body and footer | PART | Footer needs HM when header is open. |
| 7.5.2 | Generation UID | PEND | |

## 8 Operational patterns

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 8.2 | Generic UL for OPs | CHK | Operational Pattern label: bytes 1-7 and 9-12 of Table 9 checked on the header partition. |
| 8.3 | Generalized OPs | PART | OP in partition equals OP in Preface. Label value not validated. |
| 8.4 | Specialized OPs | TST | OP1a, OP1a partial, RDD 9, D-10, AS-11, AS-02 via bmx tests. |
| 8.5 | Package hierarchy in OPs | PEND | Per-OP package hierarchy (item and package complexity) not checked. |

## 9 Header metadata

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 9.1 | HM KLV sequence | CHK | Primer Pack first. |
| 9.2 | Primer Pack | CHK | Batch length, item length 18, unique tags, 0000h not used, every 2-byte tag of header metadata listed. |
| 9.2.1 | Contents of the Primer | CHK | Every 2-byte Local Tag used in header metadata sets must be in the Primer. |
| 9.2.2 | Local Tag values | CHK | 0000h error; 0001h to 0022h listed in Annex H (info); unlisted 0023h to 00FFh and other unlisted static tags error. |
| 9.3 | HM set coding | PART | Local Set keys and 2-byte tags parsed; set Items per Annex A/B not checked. |
| 9.3.3 | Uniqueness of Instance UID | CHK | Instance UID (3C0A) unique across header sets. |
| 9.4 | Structural metadata semantics | PEND | |
| 9.5 | Packages, tracks, BodySID/IndexSID | PART | Package and track structure checked as Annex B. BodySID and IndexSID against Essence Container Data and index not cross-checked. |
| 9.6 | Structural keys and labels | PEND | |
| 9.7 | Application metadata plug-ins | PEND | |
| 9.8 | Descriptive metadata plug-ins | PEND | |
| 9.9 | Start timecode | INFO | Recommendation. Start Timecode depends on timecode in essence System Elements; not decoded. |

## 10 Essence containers

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 10.2 | Technical requirements for essence containers | PEND | |
| 10.5 | Descriptors | PEND | |
| 10.6 | Interleaved essence containers | PEND | |

## 11 Index tables

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 11.1 | Interleaving, indexing | PART | Index Entry length against Slice Count and PosTable Count; Entry count equals Index Duration when Edit Unit Byte Count is 0; Delta Entry slice numbers within Slice Count. Stream offsets against essence keys not checked. |
| 11.2 | Index table specification | CHK | IndexByteCount against segment presence. Key version, required Items, fixed Item lengths, IndexSID against partition, array sizes, same BodySID, Slice Count, Delta Entry Array and Edit Rate within an IndexSID, non-overlapping segments in a partition. |
| 11.2.2 | Index Table Segment key | CHK | Byte 14 = 10h via prefix, byte 15 = 01h. |
| 11.2.3 | Index Table Segment items | CHK | Required items, fixed lengths, Index Entry and Delta Entry Array sizes. |
| 11.3 | Partial and sparse index | INFO | Partial and sparse tables are allowed; only a note about PosTableIndex -1, which is not checked. |
| 11.5 | External essence indexing | PEND | External essence indexing (BodySID 0) not checked; bmx writes none. |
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
| A.1 | Interchange object | PEND | |
| A.2 | Preface | CHK | Version 3B05, ObjectModelVersion 3B07 = 1, OP 3B09, EssenceContainers 3B0A, DMSchemes 3B0B. Avid (Preface 1.1) is an exception, see standards_layers.md. |
| A.3 | Identification | CHK | Identification required Items: Company Name, Product Name, Version String, Product UID, Modification Date. |
| A.4 | Content storage | CHK | Content Storage Packages (1901h) required; references checked (6.8). |
| A.5 | Essence container data | CHK | Essence Container Data Linked Package UID (2701h) and BodySID (3F07h) required. |

## Annex B to F Generic package, plug-ins, descriptors

| Clause | Subject | Status | Notes |
|---|---|---|---|
| B.1 to B.34 | Generic package, tracks, components, DM | PART | Package, Track, Sequence, Source Clip, Timecode Component and Filler: fixed Item lengths, required Items, resolving references, unique Package UID and Track IDs, Source Clip target Track. Event/Static tracks, DM sets, locators and Comment Markers not checked. |
| C, D | Application and DM plug-in sets | PEND | |
| E | Packages used in MXF | PART | Content Storage Packages must reference Material or Source Packages (E.1, E.2). Preface Primary Package resolved when present (any Package kind; AS-02 uses a Source Package). |
| F | Descriptors used in MXF | PART | Fixed Item lengths for F.2, F.4.1 to F.4.3 and F.5 properties; File Descriptor Sample Rate and Essence Container required; Multiple Descriptor references resolve. Linked Track ID, Codec UL values and best-effort Items not checked. |

## Annex G Picture essence descriptor properties

| Clause | Subject | Status | Notes |
|---|---|---|---|
| G.1 to G.2.40 | Picture descriptor properties | PART | Frame Layout range, Sampled within Stored, non-negative Sampled offsets, Display within Sampled, F2 offsets 0 or -1, Field Dominance, zero denominators, FULL_FRAME Video Line Map. Picture Essence Coding ULs, component depth, subsampling, RGBA layout not checked. |

## Annex H Static local tags

| Clause | Subject | Status | Notes |
|---|---|---|---|
| H | Static local tag assignments | CHK | Primer static tags (below 8000h) must be in Table H.1 with the same UL (9.2.2). Table in `annex_h_static_tags.tsv`. |

## Summary

- CHK: 25 rows.
- PART: 17 rows.
- TST: 1 rows.
- INFO: 8 rows.
- PEND: 15 rows.
- Open: Annex C and D, 8.5, 9.4, 9.6 to 9.8, 10.x, 11.5, 6.3.1 to 6.3.2, 6.3.8 to 6.3.9, 7.5.2.
