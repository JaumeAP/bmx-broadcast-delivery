# SMPTE ST 379-1:2009 and ST 379-2:2010 clause matrix

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Status codes as there. Checker clause ids `379-1:x` and `379-2:x`, modules `mxf_essence.py` (element keys, track links) and `mxf_container.py` (Content Packages, wrapping, index) in `tools/smpte_check`. The ST 379-2 checks run on an Essence Container whose File Descriptor has a Container Constraints SubDescriptor (set kind 01.67h), which `--st379-2`, `--xavc-intra-cbg`, `--ard-zdf-xdf` and ProRes files carry. Positive tests: the bmx files of `test/cli/test_smpte_conformance.cmake`. Negative tests: `test/cli/smpte_gc_unit.py`, `test/cli/smpte_essence_unit.py` and mutants. No official validator exists; this page does not certify conformance.

The wrapping, frame or clip, comes from the Essence Container label. For a label that `mxf_container.py` does not know, the report says that the wrapping was not read, and the file is not "verified against" these documents. The same holds for encrypted essence.

## ST 379-1:2009

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5 | Contiguous sequence of Content Packages | CHK | Only KLV Fill between the elements (379-1:5); the same elements in each Content Package (10.6). |
| 5.1, 5.1.1 to 5.1.5 | Items | CHK | Up to 127 elements in an Item (379-1:5.1). |
| 5.3 | Content Package structure | CHK | One Item of each type, a contiguous group of Elements; a System Item comes first. A Content Package of several elements without a System Item, which the document does not recommend, is an INFO: most MXF files are like that and ST 379-2 allows it. |
| 5.4.1 | Frame wrapping | CHK | One Content Package holds one frame: a frame-wrapped container with one Content Package and more than one Edit Unit, longer than a second, is an error. |
| 5.4.2 | Clip wrapping | CHK | One Content Package. |
| 5.5, 5.5.1 | Default encoder behaviour | CHK | Recommendations 1 and 2, constant number and order of elements: 10.6. The others, on the duration of each element and its synchronisation, are for the encoder: the container does not carry them. The size of sound elements: 382:6.2. |
| 5.6, 5.6.1 | KLV coding and length field | CHK | 377-1 6.3 checks. |
| 6.1, 6.2.1 | System Item keys | CHK | Table 1 bytes 1 to 5 and 7, byte 6 a pack or a Local Set, first element 01h. |
| 6.2.2 | System Item values | CHK | The value follows the pack or Local Set coding of ST 336 that byte 6 of the key names. What the properties mean is in other documents (ST 385, ST 394, ST 405): for the SDTI-CP System Item, see RDD 9 and RDD 32. |
| 6.3 | System element to Track relationship | CHK | A Track may describe a System Item element; its Track Number is then bytes 13 to 16 of the key (379-1:7.3). |
| 7.1 | Essence element key | CHK | Table 2 bytes 1 to 7, Item Type, Count, Type and Number ranges, Element Number unique in the Item. WARN: the Count byte differs from the number of elements in the Item (it stays constant when elements are added); Element Numbers that do not go up by one. |
| 7.2 | Essence element value | INFO | Defined by mapping documents. |
| 7.3 | Element to Track relationship | CHK | Uniqueness, and both directions of the link. In a container with a Compound Item, only the direction from the element to the Track. |
| 8 | Essence Container label | CHK | Table 3 bytes 1 to 7, byte 13 02h (01h is forbidden), byte 14 in 01h to 7Fh. |

## ST 379-2:2010

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 7 | Container constraints signalling | CHK | The SubDescriptor is in the SubDescriptors of the top-most File Descriptor of an Essence Container. |
| 8.1 | Content Package duration | CHK | See 8.4.1 and 8.4.2. A clip of one picture shall be called frame-wrapped. |
| 8.2, 8.3 | Items, elements and KLV Fill | CHK | As ST 379-1 5.1 and 5.3; at most one KLV Fill after an element, and at the same places in each Content Package. bmx writes the KLV Fill of a variable size element also when its size is a multiple of the KAG. |
| 8.4.1 | Frame wrapping | CHK | The Essence Tracks have one Edit Rate, and there is a Content Package for each Edit Unit of the File Package Tracks, Origin included. More Content Packages than the Duration are allowed (roll-out). |
| 8.4.2 | Clip wrapping | CHK | One element. |
| 8.4.3 | Custom wrapping | INFO | Defined by mapping documents; the rules for the keys, the structure and the label are checked as for the others. |
| 8.4.4 | Index semantics | CHK | Frame wrapping: Stream Offsets lead to the key of the elements (377-1 11.2.3). Clip wrapping: they count from the first byte of the value, and stay in it. |
| 8.5 | Encoder rules | CHK | Rules 1 and 2: 10.6. Rule 3: the Essence Tracks have the same duration. Rules 4 to 7 are recommendations about essence that the container does not describe. |
| 8.5.1 | Multiple or missing elements | CHK | Identical keys in one Content Package are an error. Elements of size zero are allowed. |
| 8.5.2 | Adding or removing elements after recording starts | CHK | The constant structure of 8.3. |
| 9.2.1, 10.1 | Element keys | CHK | As ST 379-1 Tables 1 and 2, with byte 8 fixed at 01h. |
| 9.2.2 | System Element value | CHK | As ST 379-1 6.2.2. |
| 9.3, 10.3 | Track links | CHK | As ST 379-1 7.3. |
| 11 | Essence Container label | CHK | As ST 379-1 section 8. |
