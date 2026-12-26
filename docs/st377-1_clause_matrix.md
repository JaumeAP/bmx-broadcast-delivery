# SMPTE ST 377-1:2019 clause matrix

Complements [requirements-matrix.md](requirements-matrix.md), which is organised by delivery requirement. This page is organised by ST 377-1 clause heading.

Status codes:

- CHK: checked by `tools/smpte_check/mxf_smpte_check.py`.
- PART: partly checked; other requirements of the clause are not checked.
- TST: exercised indirectly by `test/cli/test_smpte_conformance.cmake` on bmx output.
- PEND: not checked yet (none left in this page).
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
| 6.2.3 | Partition status | CHK | Status 01h to 04h. A Body Partition key with byte 15 = 11h is an ST 410 Generic Stream Partition and is accepted. |
| 6.2.4 | Status of the file | CHK | Open header needs footer; closed header needs Header Metadata. |
| 6.2.5 to 6.2.7 | Header, body, footer partition | PART | Per-kind fields checked; essence and BodySID rules partly. |
| 6.2.8 | Multiplexed essence and index | INFO | Informative section. |
| 6.3.1 to 6.3.2 | KLV coding, dark components | INFO | Dark KLV is skipped by the parser; the only testable rule (9.1 position and HeaderByteCount) is checked there. |
| 6.3.3 | KLV Fill items | CHK | Skipped before HM and before index. |
| 6.3.4 to 6.3.7 | KLV lengths | PART | Trailing bytes and HM/index run boundaries checked. BER length 80h (unspecified) not accepted; unparsable BER makes the file NotMXF. |
| 6.3.8 to 6.3.9 | Universal labels, recursion | INFO | Label and recursion rules hold by construction of the parser; the KLV Fill placement part is under 6.3.3. |
| 6.3.10 | Primer Pack, dark metadata | PART | Primer must be first HM item (9.1). |
| 6.4.1 | KLV Alignment Grid | PART | KAG value at most 1048576 only. KLV alignment not checked. |
| 6.4.2 | Byte order | INFO | Big-endian parse; a non-matching byte order fails key matching and gives NotMXF. |
| 6.4.3 | Encoding constraints | INFO | No testable requirement beyond the length and Local Tag rules checked elsewhere. |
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
| 7.5.2 | Generation UID | CHK | Generation UID (0102h) must reference an Identification This Generation UID (3C09h, now required); Identification Sets carry none. Rules for the omission of the Generation UID on updated repetitions not checked (bmx writes none). |

## 8 Operational patterns

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 8.2 | Generic UL for OPs | CHK | Operational Pattern label: bytes 1-7 and 9-12 of Table 9 checked on the header partition. |
| 8.3 | Generalized OPs | PART | OP bytes 13 to 15 per Tables 10 and 11: Item and Package Complexity against the Material Package count, Top-Level File Packages and Source Clips per track, qualifier bit 0 marker, bit 1 against Essence Container Data, bit 3 against Essence Track count. Bit 2 (stream file) not checked. OP in partition equals OP in Preface. |
| 8.4 | Specialized OPs | TST | OP1a, OP1a partial, RDD 9, D-10, AS-11, AS-02 via bmx tests. |
| 8.5 | Package hierarchy in OPs | CHK | Primary Package resolved (6.8); any Package kind is allowed. The per-OP package rules are under 8.3 and 9.5. |

## 9 Header metadata

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 9.1 | HM KLV sequence | CHK | Primer Pack first. |
| 9.2 | Primer Pack | CHK | Batch length, item length 18, unique tags, 0000h not used, every 2-byte tag of header metadata listed. |
| 9.2.1 | Contents of the Primer | CHK | Every 2-byte Local Tag used in header metadata sets must be in the Primer. |
| 9.2.2 | Local Tag values | CHK | 0000h error; 0001h to 0022h listed in Annex H (info); unlisted 0023h to 00FFh and other unlisted static tags error. |
| 9.3 | HM set coding | PART | Local Set keys and 2-byte tags parsed; set Items per Annex A/B not checked. |
| 9.3.3 | Uniqueness of Instance UID | CHK | Instance UID (3C0A) unique across header sets. |
| 9.4 | Structural metadata semantics | PART | Semantics checked per Annex B and E (Package, Track, Sequence, Source Clip, ECD). Essence Container to File Package relation (9.4.3) through Essence Container Data (E.5). |
| 9.5 | Packages, tracks, BodySID/IndexSID | PART | Annex B structure plus 9.5.3 (Material Package: no Descriptor, at most one Timecode Track with one Timecode Component, Origin 0), 9.5.4 and 9.5.5 (Top-Level File Package: Descriptor, same Edit Rate, Origin and duration of Essence Tracks, Timecode Components) and 9.5.7 (a Material Package exists). BodySID and IndexSID against Essence Container Data not cross-checked. |
| 9.6 | Structural keys and labels | INFO | Set keys are matched by kind and covered by Annex B, E and F checks; no separate requirement. |
| 9.7 | Application metadata plug-ins | INFO | Application metadata plug-ins are defined by application specifications, which bmx output does not use beyond AS-11 and AS-10 (their own layers). |
| 9.8 | Descriptive metadata plug-ins | INFO | Descriptive metadata plug-ins: DM schemes are defined by their own documents; not checked here. |
| 9.9 | Start timecode | INFO | Recommendation. Start Timecode depends on timecode in essence System Elements; not decoded. |

## 10 Essence containers

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 10.2 | Technical requirements for essence containers | INFO | Technical requirements are in the Essence Container specifications (ST 379-1 and the mappings). |
| 10.5 | Descriptors | PART | 10.5.1: File Package Descriptor present and a File Descriptor (E.3). Physical Package descriptors (10.5.2) not checked. |
| 10.6 | Interleaved essence containers | CHK | Every Essence Element grouping has the same KLV Packets in the same order as the first, per BodySID (ST 379-1 count rule). |

## 11 Index tables

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 11.1 | Interleaving, indexing | PART | Index Entry length against Slice Count and PosTable Count; Entry count equals Index Duration when Edit Unit Byte Count is 0; Delta Entry slice numbers within Slice Count. The Stream Offset, Slice Offsets and Element Deltas of frame-wrapped essence lead to the start of an element. |
| 11.2 | Index table specification | CHK | IndexByteCount against segment presence. Key version, required Items, fixed Item lengths, IndexSID against partition, array sizes, same BodySID, Slice Count, Delta Entry Array and Edit Rate within an IndexSID, non-overlapping segments in a partition. |
| 11.2.2 | Index Table Segment key | CHK | Byte 14 = 10h via prefix, byte 15 = 01h. |
| 11.2.3 | Index Table Segment items | CHK | Required items, fixed lengths, Index Entry and Delta Entry Array sizes. |
| 11.3 | Partial and sparse index | INFO | Partial and sparse tables are allowed; only a note about PosTableIndex -1, which is not checked. |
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
| B.1 to B.34 | Generic package, tracks, components, DM | PART | Package, Track, Sequence, Source Clip, Timecode Component and Filler: fixed Item lengths, required Items, resolving references, unique Package UID and Track IDs, Source Clip target Track. Event/Static tracks, DM sets, locators and Comment Markers not checked. |
| C, D | Application and DM plug-in sets | INFO | Application and DM plug-in sets: see 9.7 and 9.8. |
| E | Packages used in MXF | PART | E.1 to E.5: Content Storage Packages are Material or Source Packages; Material Package has no Descriptor; Top-Level File Package has a File Descriptor; Essence Container Data links a Top-Level File Package; Material Package Source Clips reference Source Packages. Physical Packages (E.4) not checked. |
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

- CHK: 28 rows.
- PART: 19 rows.
- TST: 1 rows.
- INFO: 18 rows.
- PEND: 0 rows.
- Not checked by design (INFO): 9.7, 9.8, Annex C and D (plug-ins, defined by other documents), 10.2 (essence mapping documents), 11.5 (bmx writes no external index).
- Partial: bit 2 of the OP qualifier, Physical Packages (E.4, 10.5.2), Generation UID omission rules, BodySID and IndexSID cross-check with Essence Container Data.

Sets of an extension or private key (Header Metadata Local Sets whose key is not byte 13 = 01h, for example the Dolby Atmos
descriptor of ST 429-18 written by asdcplib) are kept as kind `KIND_EXTENSION`: they are not checked, but their Instance UID
resolves the references that point to them (9.5.4). Before, a Top-Level File Package whose Descriptor was such a set gave a false
"no resolving Descriptor". No bmx writer makes such a set, so no byte-patch mutant covers this.
