# SMPTE RDD 60:2025 clause matrix (IAB in the MXF Generic Container)

Checker: `tools/smpte_check/mxf_iab.py`, always on, active when a partition lists the Frame-Wrapped IAB Essence Container label of Table 2 or the IAB Essence Descriptor carries it. The ST 2067-201 (IMF, clip-wrapped) rules do not run on such a file. The file may hold other essence beside the IAB track (`raw2bmx --iab` with picture and PCM inputs), so only the elements under the Table 1 key are read as IAB. The bitstream is read down to Bed and Object metadata; the audio samples and the DLC payload are not decoded. Generic layers run too. The result is "no mismatch found", never a certificate. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md).

Writer: `raw2bmx -t op1a --iab <file>` (`src/mxf_op1a/OP1AIABTrack.cpp`) writes the frame-wrapped form. Clip wrapping is written only with `-t imf`, as SMPTE ST 2067-201 ([st2067-201_clause_matrix.md](st2067-201_clause_matrix.md)); custom wrapping is not supported.

| Clause | Subject | Status | Checker | Test or note |
|---|---|---|---|---|
| 4.1 | General mapping of IAB essence into the MXF Generic Container | INFO | | |
| 4.2 | Frame wrapping | PART | `rdd60:4.5.3` | One IAFrame per element is checked; the Edit Unit duration against the IAFrame FrameRate is not. |
| 4.3, 4.4 | Clip and custom wrapping | NOT | | Not written by bmx. A clip-wrapped file with the ST 2067-201 label runs the ST 2067-201 rules. |
| 4.5.1, Table 1 | Frame-Wrapped IAB Sound Element key `060E2B34.01020101.0D010301.16kk10nn` | CHK | `rdd60:4.5.1` | unit, `bmx_cli_raw2bmx_iab`. Encrypted files: the keys are hidden, so the rule is not raised. |
| 4.5.2 | Length BER-encoded per ST 336 | PART | ST 377-1 generic | KLV walk of the generic layer. |
| 4.5.3 | Value is one IAFrame per ST 2098-2 | CHK | `rdd60:4.5.3`, `2098-2:8.1`, `2098-2:10.2.1`, `10.2.2`, `10.2.3`, `10.2.4`, `2098-2:9.7` | unit |
| 4.6 | All IAFrames share FrameRate, BitDepth and SampleRate | CHK | `rdd60:4.6` | unit |
| 4.7, Table 2 | Frame-Wrapped IAB Essence Container label `060E2B34.0401010D.0D010301.021D0102` | CHK | `rdd60:4.7`, `rdd60:4.8` | unit. Encrypted files: the encrypted container label is also accepted here (open, see docs/deferred-findings.md). |
| 4.8, Table 3 | One IAB Essence Descriptor; Essence Container label as 4.7; Sound Essence Coding as 4.9 | CHK | `rdd60:4.8`, `rdd60:4.9` | unit. Encrypted files with hidden keys: the descriptor count is not compared with the tracks. |
| 4.9, Table 4 | Immersive Audio Coding label `060E2B34.04010105.0E090604.00000000` (ST 429-18) | CHK | `rdd60:4.9` | unit |
| Bibliography | Informative | INFO | | |

Negative cases are built in memory by `test/cli/smpte_iab_unit.py`. `test/cli/test_raw2bmx_iab.cmake` writes files with `raw2bmx --iab` from the synthetic bitstream of `test/cli/create_test_iab.py`, passes them to the checker and compares the extracted essence byte for byte with the input.

## Reading of 4.8 for several IAB tracks

`raw2bmx` accepts more than one `--iab` input and writes one IAB track, element key and descriptor for each. The checker reads "one IAB Essence Descriptor" as one for each IAB track (distinct element key), and applies 4.6 to each track on its own. This is this project's reading, not a statement of RDD 60.

## Not checked

- The descriptor Sample Rate, Audio Sampling Rate, Quantization Bits and Channel Count against the IAFrame values. The writer refuses an IAFrame whose FrameRate differs from the edit rate or whose SampleRate or BitDepth differ from the descriptor; the checker has no such rule for RDD 60 files.
- The ST 2067-201 constraints on the bitstream (24 bits only, no AudioDataDLC, no BedRemap, Always Use): RDD 60 does not state them.
- No file from another RDD 60 implementation has been read or written against. The only inputs are synthetic.
