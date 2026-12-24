# MGA and IAB documents not checked or checked elsewhere: SMPTE ST 2067-203, ST 2067-201, RDD 60, ST 429-18, ST 429-19

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `mxf_smpte_check.py` has no checks for ST 2067-203 and ST 429-19. ST 2067-201, RDD 60 and ST 429-18 have their own matrices, linked from their sections below. The reasons for the documents without checks are:

- bmx does not write Metadata Guided Audio (MGA, ST 2127-1) essence from a raw input, so there is no positive sample to test a check against. bmx can only read MGA and rewrap it (`bmxtranswrap`), and the test suite has no MGA source file. Immersive Audio Bitstream (IAB) essence is written frame wrapped per RDD 60 only (`raw2bmx --iab`), not as an IMF or D-Cinema Track File.
- ST 2127-1 (MGA in MXF) and ST 2127-10 (S-ADM in MGA) are not in the standards library, and ST 2067-203 builds on both. ST 2067-2 is not in the library either.
- ST 429-19 constrains packaging, the CPL and audio samples, which the checker does not read.
- A check written only from the text, with no conforming file, could raise false errors on real files.

The general ST 377-1, ST 378 and ST 379-1 checks still run on MGA and IAB files. ST 377-4 checks run on the MCA labels that `mxf_mca.py` recognises (Table 2 set kinds). MGA and IAB Soundfield Group subclasses use other set kinds, so the ST 377-4 checks do not cover them.

## SMPTE ST 2067-203:2023 IMF Audio with Frame-based S-ADM Metadata Plug-in

Partial matrix, from the standard text only. No check is implemented for this document: MGA frame syntax (ST 2127-1), the MGA descriptor and label ULs (ST 2127-1 Table 13), ST 2127-10 and ST 2067-2 are not in the standards library, and no MGA sample exists in the repository. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md); `NOT` means no check.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 4.1 to 4.3 | MGA S-ADM Signal: one S-ADM Audio Metadata section with index 1, Identifier 0x02, no Identifier 0x01, homogeneous essence | NOT | Needs MGA frame parser (ST 2127-1). |
| 5.1 | Track File per ST 2067-2 5.1, S-ADM content per ST 2127-10 | NOT | ST 2067-2 and ST 2127-10 not in library. |
| 5.2 | Index Table present, Random Access flag set for every Edit Unit | NOT | Checker validates Index Table generically but not the RA flag. |
| 5.3, 5.4 | Single MGA S-ADM Signal in the Essence Container; clip wrapping | NOT | Needs MGA container parse. |
| 5.5.1, Table 1 | MGA Sound Essence Descriptor: AudioSampleRate 48000 or 96000, QuantizationBits 24, ChannelCount, Electro-Spatial Formulation 15 if present | NOT | Descriptor UL from ST 2127-1 not in library. Values checkable once identified. |
| 5.5.2, Table 2 | S-ADM Audio Metadata SubDescriptor, SADMProfileLevelULBatch (should) | NOT | ST 2127-10 UL not in library. |
| 5.6.1 | One MGA Soundfield Group Label per soundfield group; no AudioChannel, SoundfieldGroup or GroupOfSoundfieldGroups label | NOT | Forbidden label kinds are ST 377-4 kinds; candidate for a check via `mxf_mca.py` set kinds. Not implemented. |
| 5.6.2, Table 3 | MCATagSymbol `MGASf` (or `sg`-prefixed ST 377-42 value), MCATagName `MGA Soundfield` present, RFC5646SpokenLanguage rule, MCAChannelID absent | NOT | Dictionary ID from ST 2127-1 Table 13 not in library. |
| 6 | Composition, MGA S-ADM Virtual Track | INFO | CPL XML, outside the MXF file. |
| 7.2.2, Table 8 | Operational Mode A: one Label per ADM audioProgramme, MCATitle from audioProgrammeLabel, ADMAudioContentID and ADMAudioObjectID absent | NOT | Needs ADM XML parse (ST 2127-10). |
| 7.2.3 | Operational Mode A URI `http://www.smpte-ra.org/ns/2067-203/2022#Operational-Mode-A` | INFO | Declared in the CPL, outside the MXF file. |


## SMPTE ST 2067-201:2026 IMF Immersive Audio Bitstream Level 0 Plug-in

Superseded for structure and labels by [st2067-201_clause_matrix.md](st2067-201_clause_matrix.md) (`mxf_iab.py`). The rows below are only partly superseded: the bitstream is read down to Bed and Object metadata, audio samples and DLC payload are not decoded.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5.1 to 5.5 | IAB Track File: identification, single bitstream, single Sound Essence Track and Element | NOT | bmx writes no IMF IAB Track File. |
| 5.6 | Essence Container, bitstream and bitstream element constraints | NOT | Needs the IAB bitstream parser. |
| 5.7 | Index Table: Index Edit Rate, Stream Offset | NOT | ST 377-1 index checks run. |
| 5.8, 5.9, Table 6 | IAB Essence Descriptor and its constraints, Coding Label | NOT | |
| 5.10, 5.11 | IAB Soundfield labels and the descriptor object model | NOT | |
| 6 | Composition | NOT | CPL XML, outside the MXF file. |

## SMPTE RDD 60:2025 IAB in the MXF Generic Container

Superseded by [rdd60_clause_matrix.md](rdd60_clause_matrix.md) (`mxf_iab.py`, frame wrapping only).

## SMPTE ST 429-18:2023 D-Cinema Immersive Audio Track File

Superseded for structure and labels by [st429-18_clause_matrix.md](st429-18_clause_matrix.md) (`mxf_iab.py`). The rows below are only partly superseded: the bitstream is read down to Bed and Object metadata, audio samples and DLC payload are not decoded.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5 | Immersive Audio Data in the Generic Container: frame, clip and custom wrapping, element constraints | NOT | ST 379-1 checks run. |
| 6 | Data Element key, length, value | NOT | |
| 7 | Bitstream constraints: AudioData, bit depth, maximum frame size, UserData, UseCase and ChannelID codes | NOT | Needs the IAB bitstream parser. |
| 8 | Essence Container label | NOT | |
| 9, 10 | Immersive Audio Data Essence Descriptor, Primer version of the Data Essence Coding UL | NOT | |
| 11 | Immersive Audio Data Essence Coding label | NOT | |
| 12 | Immersive Audio Data Essence SubDescriptor items | NOT | |
| 13 | Packaging constraints | NOT | |

## SMPTE ST 429-19:2023 D-Cinema DCP Operational Constraints for Immersive Audio

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 5, 6 | DCP and Composition Playlist constraints | NOT | Packaging and CPL XML, outside the MXF file. |
| 7.1 | Sound Track Files: sync signal, channel layout, audio channel assignment | NOT | The sync signal is in the audio samples. |
| 7.2 | Immersive Audio Track Files | NOT | See ST 429-18. |
