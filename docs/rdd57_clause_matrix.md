# SMPTE RDD 57:2021 clause matrix (IAB DCP Application Profile: ST 2098-2 bitstream constraints)

Checker: `tools/smpte_check/mxf_iab.py`, with the profile of `--cinema-profile` for the values the table holds (rates, sample rate, bit depth, KAG, Beds, Bed channels, MaxChannelCount, Version). RDD 57 applies to the IAB DCP inside a CPL, so the CPL items (sections 6 and 7) are outside the MXF file and not checked. The bitstream constraints (section 8) are checked only where a 201 rule or the profile holds the same value; RDD 57 values that differ from the 201 rules are not checked. The result is "no mismatch found", never a certificate. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). The text is `SMPTE_RDD57-2021.md` of the normativas repository.

| Clause | Subject | Status | Checker | Notes |
|---|---|---|---|---|
| 6.1 | Packaging per ST 429-19 and RDD 52 | NOT | | DCP packaging, outside the MXF file. |
| 6.2 | Bed soundfield group 7.1 DS or 9.1OH only | NOT | | Soundfield group is not decoded. |
| 7.1, 7.2, 7.3 | ContentTitleText "IAB", ExtensionMetadata IAB Profile, legacy content | INFO | | CPL, outside the MXF file. |
| 8.1.1 | Sample Rate 48 kHz | PART | `2067-201:5.9`, profile `sample_rate` | 201 allows 96 kHz; the profile holds 48000 only when `--cinema-profile` is set. |
| 8.1.2 | IAFrame Rate 24, 25, 30, 48, 50, 60 and FrameRate code 0x0 to 0x5 | PART | profile `rates` | Checked only with `--cinema-profile`. |
| 8.1.3 | Maximum 10 bed channels | PART | profile `bed_channels`, `max_channel_count` | Profile holds the value; MaxChannelCount is the descriptor value, not the bitstream count. |
| 8.1.4 | Maximum 118 objects | NOT | | Object count per frame not compared with 118. |
| 8.1.5 | MaxRendered 128 or less | NOT | | Not checked against the IAFrame field. |
| 8.1.6 | One bed per frame | PART | profile `max_beds` | Checked only with `--cinema-profile`. |
| B1 | BedDefinition SubElementCount 0 | NOT | | Not checked. |
| B2 | Bed channels only from the listed set | NOT | | Channel IDs are parsed, the set is not checked. |
| B3 | ChannelGainPrefix 0, no ChannelGain | NOT | | Not checked. |
| B4 | ConditionalBed 0, or 1 with UseCase 0xFF | PART | `2067-201:5.6.3.4` | Same rule as 201. |
| B5 | No BedRemap | PART | `2067-201:5.6.3.3` | Same rule as 201. |
| B6 | No channel decorrelation (ChannelDecorInfoExists 0, no ChannelDecorCoef) | NOT | | Not checked. |
| B7 | No simultaneous beds | PART | `2098-2:10.3.1` | Only one BedDefinition per MetaID in a frame. |
| O1 | ObjectDefinition MetaID at most 118; SubElementCount 0 | NOT | | Not checked. |
| O2 | ObjectSnapTolerance absent or 0 | NOT | | Not checked. |
| O3 | No ObjectZoneDefinition 19 | NOT | | Not checked. |
| O4 | ZoneGainPrefix sets of Section 8.5 | NOT | | Not checked. |
| O5 | ObjectGainPrefix 0, no ObjectGain | NOT | | Not checked. |
| O6 | ObjectSpreadMode 0x02, no ObjectSpreadX/Y/Z | NOT | | Not checked. |
| O7 | At most 118 simultaneous objects | NOT | | Not checked. |
| O8 | ObjectDecorCoefPrefix 0 or 1, no ObjectDecorCoef | NOT | | Not checked. |
| O9 | ConditionalObject 0, or 1 with ObjectUseCase 0xFF | PART | `2067-201:5.6.3.4` | Same rule as 201. |
| IM1 | No element, data or value not defined in ST 2098-2 | NOT | | Unknown elements are rejected by the parser (`2098-2:8.1`) only where the structure breaks. |
| IM2 | No AuthoringToolInfo element | NOT | | Not checked. |
| IM3 | No UserData element | NOT | | Not checked. |
| IM4 | AudioDataID at most 0xFFFF | NOT | | Not checked. |
| IM5 | MetaID at most 0xFFFF | NOT | | Not checked. |
| 8.5, Table 4 | ZoneGainPrefix settings by zone, sets 1a to 6 | NOT | | Not checked. |

Result: no RDD 57 rule is reported by `mxf_iab.py` itself. Rules marked PART run only in the stated mode.
