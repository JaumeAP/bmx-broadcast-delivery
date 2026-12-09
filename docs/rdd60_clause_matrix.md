# SMPTE RDD 60:2025 clause matrix (IAB in the MXF Generic Container)

Checker: `tools/smpte_check/mxf_iab.py`, which applies the ST 2067-201 (IMF) rules to IAB Track Files. RDD 60 defines a different mapping: frame-wrapped or custom-wrapped IAB essence in the MXF Generic Container, not the IMF clip-wrapped form. The checker has no RDD 60 branch. A file that follows RDD 60 frame wrapping is reported with errors `2067-201:5.5` and `2067-201:5.9` that RDD 60 does not require. The result is "no mismatch found", never a certificate. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). The text is `SMPTE_RDD60-2025.md` of the normativas repository.

| Clause | Subject | Status | Checker | Notes |
|---|---|---|---|---|
| 4.1 | General mapping of IAB essence into the MXF Generic Container | INFO | | |
| 4.2, 4.3, 4.4 | Frame, clip and custom wrapping | NOT | | Only clip wrapping is checked, under ST 2067-201 rules. |
| 4.5.1, Table 1 | Frame-Wrapped IAB Sound Element key `060E2B34.01020101.0D010301.16kk10nn` | NOT | | Checker expects the 201 key `16cc0Dnn` (Table 2). Frame-wrapped files get `2067-201:5.5`. |
| 4.5.2 | Length BER-encoded per ST 336 | NOT | | Not checked by the IAB rules. |
| 4.5.3 | Value is one IAFrame per ST 2098-2 | PART | `2098-2:8.1`, `2098-2:10.2.1`, `10.2.2`, `10.2.4` | Same parser as ST 2067-201; applies to both wrappings. |
| 4.6 | All IAFrames share FrameRate, BitDepth and SampleRate | PART | `2067-201:5.6.1` | Checked for the 201 frame set. |
| 4.7, Table 2 | Frame-Wrapped IAB Essence Container label `060E2B34.0401010D.0D010301.021D0102` | NOT | | Checker accepts only `021D0101` (201 Table 5); a RDD 60 frame-wrapped label gets `2067-201:5.9`. |
| 4.8, Table 3 | One IAB Essence Descriptor; Essence Container label as 4.7; Sound Essence Coding as 4.9 | PART | `2067-201:5.9` | Count checked; label and coding checked against the 201 values, so RDD 60 values fail. |
| 4.9, Table 4 | Immersive Audio Coding label `060E2B34.04010105.0E090604.00000000` (ST 429-18) | NOT | | Checker accepts the 201 Table 6 coding value only. |
| Bibliography | Informative | INFO | | |

## Open point

The checker has no RDD 60 profile, so a RDD 60 frame-wrapped file is an error by construction. Fix options: add a RDD 60 mode (frame-wrapped key, label `021D0102`, coding per 4.9) or document it as out of scope. Not changed in this commit.
