# SMPTE ST 377-4:2021 (MXF Multichannel Audio Labeling) clause matrix

Complements [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Status codes as there. Checker clause ids `377-4:x`, module `tools/smpte_check/mxf_mca.py`. The checks apply when the Header Metadata holds MCALabelSubDescriptor sets (Set Kind 01.6Ah to 01.6Dh). Items use dynamic Local Tags; the checker finds them through the Primer Pack, ignoring the UL registry version byte. Positive test: `--track-mca-labels any test/mca/properties.txt`. Negative tests: mutants `mca_*`, `test/cli/smpte_mca_unit.py`. No official validator exists; this page does not certify conformance.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5.1.1.1 | Audio Channel label: one channel, optional link to one Soundfield Group | CHK | SoundfieldGroupLinkID resolves to a Soundfield Group MCA Link ID (6.4.1). Two labels with one MCA Channel ID in one Essence Descriptor: WARN, the clause binds a label to one channel but does not forbid two labels on one channel. ERROR when the two labels link to different Soundfield Groups. |
| 5.1.1.2 | Precedence of Audio Channel Items | INFO | Decoder rule. |
| 5.1.2.1 | Soundfield Group referenced by one or more Audio Channel labels; GSG link | CHK | Unreferenced Soundfield Group is an error; GroupOfSoundfieldGroupsLinkID entries resolve (6.5.1). |
| 5.1.2.2, 5.1.3.2 | Precedence | INFO | Decoder rules. |
| 5.1.3.1 | Group of Soundfield Groups referenced by one or more Soundfield Groups | CHK | |
| 5.2 | MCA Label Dictionary ID semantics | INFO | Values are defined by the application (ST 2067-8, ST 428-12 and others); not checked against a dictionary. |
| 5.3 | Extension | INFO | Unknown Items are allowed. |
| 6.1 | Object model; labels of one File Package stay in it | CHK | Each label is referenced by an Essence Descriptor SubDescriptors; links resolve inside the same Source Package (through the Multiple Descriptor too). The abstract class 01.6Ah is refused. |
| 6.2, Tables 1 and 2 | Set keys | CHK | Byte 15 identifies the class; the other bytes are compared with Table 1. Byte 6 may also be 13h, the BER length form that Table 1 describes. |
| 6.3, Table 3 | Required Items | CHK | MCA Label Dictionary ID, MCA Link ID (16 bytes each), MCA Tag Symbol. |
| 6.3.2 | MCA Link ID identifies one channel or group | CHK | Labels that share an ID shall be of one class and have the same MCA Channel ID and Essence Descriptor (Audio Channel) or MCA Label Dictionary ID (groups). Repeated labels of one group are accepted. |
| 6.3.3 | MCA Tag Symbol: 2 to 8 alphanumeric characters, starts with a letter | CHK | UTF-16BE, trailing zeros ignored. |
| 6.3.5 | MCA Channel ID | CHK | UInt32, numbered from 1 (ST 377-1 Amendment 1, B.23). |
| 6.3.6 | RFC 5646 Spoken Language is an RFC 5646 tag | CHK | Well-formed (RFC 5646 2.2.9); the subtags are not looked up in the IANA registry. |
| 6.3.6 | No Spoken Language without Dialog | INFO | Content property, not measurable. |
| 6.3.12 | Partition Number present if and only if Partition Kind | CHK | |
| 6.3.15, 6.3.16 | MCA Content and MCA Use Class present together | CHK | |
| 6.3.18 | Content Differentiator only if necessary | INFO | |
| 6.3.19 | Spoken Language Attribute needs RFC 5646 Spoken Language | CHK | |
| 6.3.20 | Additional Spoken Languages need RFC 5646 Spoken Language | CHK | Each entry is a well-formed tag, as 6.3.6. |
| 6.3.21 | Additional Language Attributes need Additional Spoken Languages, one entry each | CHK | Entries split on white space. |
| 6.4 to 6.6, Tables 4 to 6 | Subclass Items | CHK | See 6.4.1, 6.5.1 above. |
| 7 | Textual representation | INFO | |
| Annexes A to C | Examples, class hierarchy, application use | INFO | |
