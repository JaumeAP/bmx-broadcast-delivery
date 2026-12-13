# SMPTE ST 379-1:2009 and ST 379-2:2010 clause matrix

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Status codes as there. Checker clause ids `379-1:x` and `379-2:x`. ST 379-2 constraints apply only when a Container Constraints SubDescriptor (set kind 01.67h) is present; bmx does not write one, so they have a synthetic negative test only. No official validator exists; this page does not certify conformance.

## ST 379-1:2009

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5, 5.1 | Generic container, Content Packages | CHK | Grouping structure from the first Content Package (10.6). |
| 5.3 | Content Package structure | PART | An Item is a contiguous group of Elements; a System Item comes first; first System Element has Element Identifier 01h (379-1:5.3, 6.2.1). Single-element Content Packages without System Item: not checked. |
| 5.4.1, 5.4.2 | Frame and clip mapping | INFO | Wrapping depends on the mapping document and Essence Container label. |
| 5.5 | Default encoder behaviour | CHK | Constant number and order of elements: 10.6. Equal element duration: not checked. |
| 5.6, 5.6.1 | KLV coding and length field | PART | 377-1 6.3 checks. Length-size rules of mappings: ST 382 only. |
| 6.1, 6.2 | System Item | PART | Key prefix against Table 1 and the first element. System scheme contents are not checked. |
| 6.3 | Element to Track relationship | CHK | Track Number of File Package Essence Tracks equals bytes 13 to 16 of the element key (379-1:7.3). |
| 7.1 | Essence element key | CHK | Table 2 bytes 1 to 7, Item Type, Count, Type and Number ranges; WARN when the Count byte differs from the number of elements in the Item. |
| 7.2 | Essence element value | INFO | Defined by mapping documents. |
| 7.3 | Element to Track relationship | CHK | Uniqueness, and both directions of the link. Compound Items excluded. |
| 8 | Essence Container label | CHK | Byte 13 shall be 02h (01h is forbidden), byte 14 in 01h to 7Fh (379-1:8). |

## ST 379-2:2010

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 7 | Container constraints signalling | PART | Presence of the SubDescriptor (set kind 67h) switches the 379-2 checks on (INFO). The reference from the top-most File Descriptor is not checked. |
| 8.1 to 8.3 | Content Package definition and structure | PART | Shared with 379-1 above. |
| 8.4.1 to 8.4.3 | Wrapping types | PEND | Needs the mapping documents to tell frame, clip and custom wrapping apart. |
| 8.4.4 | Index semantics | PEND | Stream offsets against essence keys not checked (see 377-1 11.1). |
| 8.5, 8.5.1 | Encoder rules, multiple or missing elements | PART | Identical keys in one Content Package are an error when signalled (379-2:8.5.1). Zero-size placeholder elements are allowed and not flagged. |
| 8.5.2 | Adding or removing elements after recording starts | INFO | |
| 9.2, 9.3 | System Element keys and track link | PART | As 379-1. Uniqueness over the container: duplicates under 8.5.1. |
| 10.1, 10.3 | Essence element key and track link | PART | As 379-1 7.1 and 7.3. |
| 11 | Essence Container label | CHK | As 379-1 section 8. |
