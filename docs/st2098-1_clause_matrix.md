# SMPTE ST 2098-1:2018 clause matrix (Immersive Audio Metadata)

Checker: `tools/smpte_check/mxf_iab.py`, which parses the IAB bitstream that carries this metadata model (ST 2098-2). ST 2098-1 defines the abstract metadata only, with no binary syntax of its own, so each clause is mapped to the rule that checks its bitstream form. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `PART` means only the listed rule is checked. The result is "no mismatch found", never a certificate. The standard text is `SMPTE_ST2098-1-2018.md` of the normativas repository.

| Clause | Subject | Status | Checker | Notes |
|---|---|---|---|---|
| 5.2 | Channel Identifier unique at any instant | PART | `2098-2:10.3.1` | Unique within one IAFrame only; uniqueness across frames not checked. |
| 5.3 | Routing Destination unambiguous | NOT | | Not decoded. |
| 5.4, 7.3 | Waveform Reference unambiguous, Object sample offset | NOT | | Not decoded. |
| 6.2 | Bed Identifier unique at any instant | PART | `2098-2:10.3.1` | As 5.2. |
| 6.3 | Bed Channel List | PART | `2067-201:5.6.3.2` | Bed MetaIDs must match across IAFrames; channel list content not checked. |
| 6.4 | Remap coefficients with Target Environments | PART | `2067-201:5.6.3.3` | BedRemap forbidden in IAB Track File; coefficients not decoded. |
| 6.5 | Conditional Bed, Target Environments for 5.1 and 7.1DS | PART | `2067-201:5.6.3.4` | Only UseCase 0xFF is checked; Target Environments not checked. |
| 7.2 | Object Identifier unique and static for the object lifetime | PART | `2098-2:10.3.1`, `2067-201:5.6.3.5` | Unique within one IAFrame; static across frames checked only for ConditionalObject, UseCase and AudioDescription. |
| 7.4, 7.5 | Object Position and Spread in the coordinate system of Section 9 | NOT | | Pan blocks are parsed, values not checked. |
| 7.6 | Object Gain allows 0 dB | NOT | | Not checked. |
| 7.7 | Object Lifetime intervals | NOT | | Not decoded. |
| 7.8 | Object Audio Description, types dialog, music, effects | PART | `2067-201:5.6.3.5` | Consistency across frames only; the type set is not checked. |
| 7.9 | Decorrelation range | NOT | | Not checked. |
| 7.10 | Snap Tolerance | NOT | | Not checked. |
| 7.11 | Conditional Object and its Target Environments | PART | `2067-201:5.6.3.4`, `2067-201:5.6.3.5` | UseCase 0xFF only; Target Environments not checked. |
| 7.12.1, 7.12.2, Table 1 | Zone control and Zone Gain, Zones 1 to 19 | NOT | | Not decoded. |
| 8.1 | Group of Objects or Channels | INFO | | Method not defined by the standard. |
| 9.1 to 9.4 | Coordinate system, frame of reference, cinema mapping | INFO | | Informative for the checker; no coordinate check. |

Result on the sample: no finding from `mxf_iab.py` attributable to this matrix. Rules listed as PART are exercised by the tests in `test/cli/smpte_iab_unit.py`.
