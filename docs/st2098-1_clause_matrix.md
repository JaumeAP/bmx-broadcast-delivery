# SMPTE ST 2098-1:2018 clause matrix (Immersive Audio Metadata)

Checker: the ST 2098-2 checks ([st2098-2_clause_matrix.md](st2098-2_clause_matrix.md)). ST 2098-1 defines the metadata only, with no binary syntax of its own, so a file cannot show it apart from its bitstream: each clause is mapped to the rule that checks its form in ST 2098-2. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md).

| Clause | Subject | Status | Checker | Notes |
|---|---|---|---|---|
| 5.2 | Channel Identifier unique at any instant | CHK | `2098-2:10.3.5`, `2098-2:10.3.1` | Each IAFrame |
| 5.3 | Routing Destination unambiguous | CHK | `2098-2:10.3.5`, `2098-2:10.4.4` | ChannelID and DestinationChannelID |
| 5.4, 7.3 | Waveform Reference unambiguous | CHK | `2098-2:10.3.6`, `2098-2:10.7.1` | AudioDataID |
| 6.2 | Bed Identifier unique at any instant | CHK | `2098-2:10.3.1` | MetaID |
| 6.3 | Bed Channel List | CHK | `2098-2:10.3.5` | |
| 6.4 | Remap coefficients with Target Environments | CHK | `2098-2:10.4.2`, `2098-2:10.4.4`, `2098-2:10.4.5` | |
| 6.5, 7.11 | Conditional Bed and Object, Target Environments | CHK | `2098-2:5.3`, `2098-2:10.3.2`, `2098-2:10.5.1` | |
| 7.2 | Object Identifier unique, and static for the object lifetime | PART | `2098-2:10.3.1`, `2067-201:5.6.3.5` | Unique in each IAFrame. A file does not say where the lifetime of an object ends |
| 7.4, 7.5 | Object Position and Spread | CHK | `2098-2:5.4`, `2098-2:9.4` | |
| 7.6 | Object Gain | CHK | `2098-2:10.5.5` | |
| 7.7 | Object Lifetime | INFO | | The bitstream does not signal it |
| 7.8 | Object Audio Description | CHK | `2098-2:10.3.12`, `2098-2:10.3.13` | |
| 7.9 | Decorrelation | CHK | `2098-2:10.5.18` | |
| 7.10 | Snap Tolerance | CHK | `2098-2:9.4` | |
| 7.12, Table 1 | Zone control and Zone Gain, Zones 1 to 19 | CHK | `2098-2:10.5.13`, `2098-2:10.6.2` | |
| 8.1 | Group of Objects or Channels | INFO | | Method not defined by the standard |
| 9.1 to 9.4 | Coordinate system, frame of reference, cinema mapping | INFO | | How a renderer reads the positions |
