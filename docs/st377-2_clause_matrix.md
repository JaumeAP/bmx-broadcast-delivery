# SMPTE ST 377-2:2019 clause matrix (MXF KLV-Encoded Extension Syntax, KXS)

No check for the extension syntax in `tools/smpte_check/`. ST 377-2 defines how new classes, definitions, mixins and the Extensions Header are added to an MXF file. The checker reads every Local Set outside the structural metadata registry as an extension set (`KIND_EXTENSION` in `mxf_klv.py`) and does not interpret its content. Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). `NOT` means no check, `PART` means only the listed rule is checked, `INFO` means informative. The result is "no mismatch found", never a certificate. The text is `st377-2-2019.md` of the normativas repository.

| Clause | Subject | Status | Checker | Notes |
|---|---|---|---|---|
| 5.1 | Extension mechanisms | NOT | | Not interpreted. |
| 5.2 | Dictionary definitions added to the file | NOT | | Definitions are not decoded. |
| 5.3 | Wrapping of properties | NOT | | Not checked. |
| 5.4 | Derivation of new classes and objects | NOT | | Not checked. |
| 5.5, 5.6 | Mixin objects, shared mixin objects | NOT | | Not checked. |
| 6.1 to 6.4 | Dictionary, Definition Object, DataDefinition, ContainerDefinition classes and their KLV encoding | NOT | | Not checked. |
| 7.1 to 7.3 | MetaDefinition objects and their KLV encoding | NOT | | Not checked. |
| 8.1 | Extensions Header usage | NOT | | Not checked. |
| 8.2 | Root class | NOT | | Not checked. |
| 8.3 | ExtensionScheme class | NOT | | Not checked. |
| 4 to 8 generic | Local Sets with an unregistered key | PART | `mxf_structure.py` (`KIND_EXTENSION`) | Recognised and kept as extension sets; not rejected. Content is not validated. |

Result: no ST 377-2 rule is reported by `mxf_smpte_check.py`.
