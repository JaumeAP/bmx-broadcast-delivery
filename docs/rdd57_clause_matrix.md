# SMPTE RDD 57:2021 clause matrix (IAB DCP Application Profile: ST 2098-2 bitstream constraints)

Checker: `tools/smpte_check/mxf_rdd57.py` for the bitstream, with `mxf_smpte_check.py --rdd57 FILE.mxf`, and `dcp_iab.py` for the Composition Playlist. `dcp_iab_check.py --rdd57 CPL.xml` runs both. The profile is on request, since an ST 429-18 file can follow other profiles.

Status codes: `YES` checked; `NOT` not checked. The result is "no mismatch found, checked in part", never a certificate.

| Clause | Subject | Status | Rule | Notes |
|---|---|---|---|---|
| 6.1 | Packaging per ST 429-19 | YES | `429-19:*` | [st429-19_clause_matrix.md](st429-19_clause_matrix.md), with its limits. With `dcp_iab_check.py` |
| 6.1 | Packaging per RDD 52 | NOT | | The rules of that document for the whole package are not checked. The report says so |
| 6.2 | A 7.1 DS or 9.1 OH soundfield group for the Bed, and no other | YES | `rdd57:6.2`, `rdd57:B2` | A bitstream without a Bed is an error; so is a channel outside the two groups |
| 7.1 | Audio Type "IAB" in ContentTitleText | YES | `rdd57:7.1` | Warning when the metadata gives the profile and the name does not |
| 7.2 | ExtensionMetadata with IAB Profile SMPTE-ST-2098-2:2019-P1 | YES | `rdd57:7.2` | Warning when the name has IAB and the metadata does not give the profile |
| 7.3 | Legacy content | YES | `rdd57:7.3` | Neither of the two: reported as legacy content |
| 8.1.1 | Sample rate 48 kHz | YES | `rdd57:8.1.1` | |
| 8.1.2 | IAFrame rate 24, 25, 30, 48, 50 or 60 | YES | `rdd57:8.1.2` | |
| 8.1.3 | At most 10 Bed channels | YES | `rdd57:8.1.3` | |
| 8.1.4, O7 | At most 118 objects | YES | `rdd57:8.1.4` | |
| 8.1.5 | MaxRendered at most 128 | YES | `rdd57:8.1.5` | |
| 8.1.6, B7 | One Bed in each frame | YES | `rdd57:8.1.6` | |
| B1 | SubElementCount of the BedDefinition 0 | YES | `rdd57:B1` | |
| B2 | ChannelID of the listed set | YES | `rdd57:B2` | |
| B3 | ChannelGainPrefix 0 | YES | `rdd57:B3` | |
| B4 | ConditionalBed 0, or BedUseCase 0xFF | YES | `rdd57:B4` | |
| B5 | No BedRemap | YES | `rdd57:B5` | |
| B6 | No channel decorrelation | YES | `rdd57:B6` | |
| O1 | MetaID at most 118, SubElementCount 0 | YES | `rdd57:O1` | |
| O2 | No ObjectSnapTolerance | YES | `rdd57:O2` | |
| O3 | No ObjectZoneDefinition19 | YES | `rdd57:O3` | |
| O4, 8.5 Table 4 | ZoneGainPrefix one of the sets of Table 4 | YES | `rdd57:O4` | |
| O5 | ObjectGainPrefix 0 | YES | `rdd57:O5` | |
| O6 | ObjectSpreadMode 2 | YES | `rdd57:O6` | |
| O8 | ObjectDecorCoefPrefix 0 or 1 | YES | `rdd57:O8` | |
| O9 | ConditionalObject 0, or ObjectUseCase 0xFF | YES | `rdd57:O9` | |
| IM1 | No element that ST 2098-2 does not define | YES | `rdd57:IM1` | |
| IM2 | No AuthoringToolInfo | YES | `rdd57:IM2` | |
| IM3 | No UserData | YES | `rdd57:IM3` | |
| IM4 | AudioDataID at most 0xFFFF | YES | `rdd57:IM4` | |
| IM5 | MetaID at most 0xFFFF | YES | `rdd57:IM5` | |

## Tests

`test/cli/smpte_rdd57_unit.py` gives each item a bitstream that follows it and one that breaks it. `test/cli/smpte_dcp_iab_unit.py` does the same for section 7. The bitstreams are built by the tests.
