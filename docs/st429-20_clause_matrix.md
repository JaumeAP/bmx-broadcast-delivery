# SMPTE ST 429-20:2023 clause matrix (D-Cinema Packaging, MXF Constraints)

Constraints on ST 377-1:2019 for D-Cinema MXF files. Checker: `tools/smpte_check/mxf_st429_20.py`, together with the ST 429-3 checks: on request (`--dcinema`) and for every ST 429-18 file. The rules with "should" are reported as WARN. The report says "verified against SMPTE ST 429-20" when no rule fails; it is not a certificate.

| Clause | Subject | Checker | Test |
|---|---|---|---|
| 1 to 4 | Scope, references; all ST 377-1 requirements apply | ST 377-1 checks | [st377-1_clause_matrix.md](st377-1_clause_matrix.md) |
| 5.1 | Partition Pack Minor Version equals 2 | `429-20:5.1` | unit |
| 5.2.1 | Preface Version equals 258 | `429-20:5.2.1` | unit |
| 5.2.2 | Application Schemes Batch and Is RIP Present should not be present | `429-20:5.2.2` | unit |
| 5.3 | The Primer Pack should have ULs only, no UUID | `429-20:5.3` | unit |
| 5.4 | Index Table Segments with 2-byte lengths; Single Index Location, Single Essence Location and Forward Index Direction should not be present | `429-20:5.4` | unit |
| 5.5 | No Filler set | `429-20:5.5` | unit |
| 5.6 | Application Metadata Plug-Ins and the identifiers of the DM plug-ins should not be present | `429-20:5.6` | unit |
| 5.7 | Package Marker Objects should not be present | `429-20:5.7` | unit |
| 5.8 | Object Class and Application Plug-In Batch should not be present | `429-20:5.8` | unit |
| 5.9 | IndexSID and BodySID should differ; equal values are accepted | `429-20:5.9` | unit |
| 5.10 | Meaning of ProductVersion | nothing to check in a file | |
| 5.11 | Preceding and Following Index Table, Singular Partition Usage and Is Sparse should not be present | `429-20:5.11` | unit |
| 5.12 | Default values of the Track Name | nothing to check in a file: they apply when the Item is absent | |
| 5.13 | Coding Equations and Color Primaries should not be present | `429-20:5.13` | unit |
| 5.14 | Best Effort Items that may be absent | The ST 377-1 finding for a missing Video Line Map becomes INFO. A missing Duration of a DM Track does not arise: ST 429-3 10 allows Static Tracks only | unit |
| 6 | Byte 8 of the Operational Pattern label should be 02h | `429-20:6` | unit |
| 7 | Clarifications | informative | |

Tests: `test/cli/smpte_st429_20_unit.py`. Files that asdcplib 2.13.3 writes with SMPTE labels have no finding.
