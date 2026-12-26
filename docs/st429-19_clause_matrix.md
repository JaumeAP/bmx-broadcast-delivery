# SMPTE ST 429-19:2023 clause matrix (D-Cinema Packaging, DCP Operational Constraints for Immersive Audio)

Checker: `tools/smpte_check/dcp_iab_check.py CPL.xml [FOLDER]`. It reads the Composition Playlist, finds its Track Files in the folder by the UUID of their File Package, and applies the rules of `dcp_iab.py`. `mxf_smpte_check.py` checks the Immersive Audio Track Files, and `mxf_st430_12.py` the synchronization signal of SMPTE ST 430-12:2023.

Status codes: `YES` checked; `PART` only the listed part is checked; `NOT` not checked. The result is "no mismatch found, checked in part", never a certificate.

| Clause | Subject | Status | Rule | Notes |
|---|---|---|---|---|
| 5 | Packaging per ST 429-2 | NOT | | The rules of that document for the whole package (Asset Map, Packing List, pictures, subtitles) are not checked. The report says so. A Track File that is not in the folder is a warning, `429-19:5` |
| 6.1 | A composition with one or more Immersive Audio assets | YES | `429-19:6.1` | Without any, an error: the document does not apply |
| 6.2 | A MainSound asset in every reel with an Immersive Audio asset | YES | `429-19:6.2` | |
| 6.3 | One AuxData element in each reel | YES | `429-19:6.3` | None is a warning (should), more than one an error |
| 6.3 | The CPL element of ST 429-18 | YES | `429-18:14.3`, `429-18:14.4` | DataType; EditRate and IntrinsicDuration against the Track File |
| 6.3 | MainSound in every reel, with the same number of channels | YES | `429-19:6.3` | |
| 6.4 | MainSoundConfiguration has FSKSync for channel 14 | YES | `429-19:6.4` | When the metadata of ST 429-16 is there |
| 6.4 | UL, symbol and name of the label of the signal | YES | `429-19:6.4` | In the Track File and in the MCA sub descriptors of the CPL, against ST 430-12 Tables 6 and 7 |
| 7.1.1 | Synchronization signal of ST 430-12 in channel 14 | YES | `429-19:7.1.1`, `430-12:*` | Every sample is read. Not in encrypted sound: the report says so |
| 7.1.2 | No essence of the immersive programme in the Sound Track File | PART | `429-19:7.1.2` | The names of the channels are checked: one of a soundfield is a warning. The samples do not show whether a channel belongs to the immersive programme |
| 7.1.3 | ChannelAssignment label of Configuration 4 | YES | `429-19:7.1.3` | |
| 7.2 | Immersive Audio Track Files per ST 429-18 | YES | `429-19:7.2` | All the rules of [st429-18_clause_matrix.md](st429-18_clause_matrix.md) and [st2098-2_clause_matrix.md](st2098-2_clause_matrix.md) |

## SMPTE ST 430-12:2023, the signal in channel 14

| Clause | Subject | Rule |
|---|---|---|
| 5 | Samples of the symbols of Figure 2, at 48 and 96 kHz, and the polarity from one symbol to the next | `430-12:5` |
| 6.2.2 | EditRate code | `430-12:6.2.2` |
| 6.2.3 | UUIDSubIndex | `430-12:6.2.3` |
| 6.2.5, 7.2.2 | EditUnitIndex, 0 in the first Edit Unit | `430-12:6.2.5`, `430-12:7.2.2` |
| 6.2.6 | CRC | `430-12:6.2.6` |
| 6.2.7, 6.2.8 | Reserved bits and RemBits | `430-12:6.2.7`, `430-12:6.2.8` |
| 7.2.1 | A packet starts with each Edit Unit, and the packets follow each other | `430-12:7.2.1` |
| 8 | UUID of the Track File | `430-12:8` |

## Tests

`test/cli/smpte_dcp_iab_unit.py` gives each rule a composition that follows it and one that breaks it. The signal is built from the figure and tables of ST 430-12 for its nine rates, two sampling rates and 16 and 24 bits. One Sound Track File is written by raw2bmx with the signal in channel 14 and read whole. The Immersive Audio Track File is replaced by its header sets. No package made by another program was available, so none has been compared.
