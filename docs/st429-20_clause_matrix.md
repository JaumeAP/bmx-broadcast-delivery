# SMPTE ST 429-20:2023 clause matrix (D-Cinema Packaging, MXF Constraints)

Constraints on ST 377-1:2019 for D-Cinema MXF files. The checker applies ST 377-1 to every file and has no D-Cinema mode, so no ST 429-20 constraint is checked as such. Rows marked PART are ST 377-1 checks that happen to cover the same item; they do not enforce the ST 429-20 value. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check, `PART` means only the listed rule is checked, `INFO` means informative. The result is "no mismatch found", never a certificate. The text is `st429-20-2023.md` of the normativas repository.

| Clause | Subject | Status | Checker | Notes |
|---|---|---|---|---|
| 1 to 4 | Scope, references, general (all ST 377-1 requirements apply) | INFO | | |
| 5.1 | Partition Pack Minor Version equals 2 | NOT | `5.2.1` (accepts 2 with WARN, and 3) | The checker accepts Minor Version 3 without a D-Cinema flag. |
| 5.2.1 | Preface Version item equals 258 | NOT | | Not checked. |
| 5.2.2 | Application Schemes Batch, Is RIP Present should not be present | NOT | | Not checked. |
| 5.3 | UL values in the Primer Pack | NOT | | Not checked. |
| 5.4 | Index Table Segment lengths 2-byte; Single Index Location, Single Essence Location, Forward Index Direction should not be present | NOT | | Not checked. |
| 5.5 | Filler sets shall not be present | NOT | `B.11` (structure only) | Filler set is parsed, its presence is not an error here. |
| 5.6 | Metadata plug-ins and DM plug-in items should not be present | NOT | | Not checked. |
| 5.7 | Package Marker Objects should not be present | NOT | | Not checked. |
| 5.8 | Interchange Object: Object Class, ApplicationPlug-In Batch should not be present | NOT | | Not checked. |
| 5.9 | IndexSID and BodySID: decoders shall accept identical values | PART | `8.3`, Index and body SID rules of ST 377-1 | Identical values are accepted by the checker only where ST 377-1 allows them. |
| 5.10 | ProductVersion semantics | INFO | | Semantics per 3.1. |
| 5.11 | Essence Container Data: Preceding, Following Index Table, Singular Partition Usage, Is Sparse should not be present | NOT | | Not checked. |
| 5.12 | Track Name default values | NOT | | Not checked. |
| 5.13 | Generic Picture Essence Descriptor: Coding Equations and Color Primaries should not be present | NOT | | Not checked. |
| 5.14 | Best Effort properties may be absent | INFO | | Permissive. |
| 6 | Operational Pattern identification UL, byte 8 equals 02h | NOT | `8.2` (range only) | The checker checks the generic OP label range, not byte 8 = 02h. |
| 7 | Clarifications (array syntax, set order, Linked Package UID, track names) | INFO | | Informative. |

Result: no ST 429-20 rule is reported by `mxf_smpte_check.py`. The D-Cinema mode that would apply these rules is not implemented.
