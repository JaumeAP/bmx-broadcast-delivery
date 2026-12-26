# SMPTE ST 2067-204:2026 (IMF Audio with ADM Metadata Plug-in) clause matrix

Status codes as in [st377-1_clause_matrix.md](st377-1_clause_matrix.md). Checker clause ids `2067-204:x`, module `tools/smpte_check/mxf_imf_adm.py`. A Track File does not say that it is an ADM Audio Track File (the Composition does), so the checks run only with `mxf_smpte_check.py --imf-adm`. The ST 2131 checks ([st2131_clause_matrix.md](st2131_clause_matrix.md)) run in any case. Positive test: `smpte_imf_adm.mxf` in `test/cli/test_smpte_conformance.cmake`, written by `raw2bmx -t imf --audio-layout adm` with `test/cli/smpte_imf_adm_mca.txt`. Negative tests: mutants `imfadm_*`. No official validator exists; this page does not certify conformance.

The ST 2067-2 subclauses that 5.1 cites are checked by `mxf_imf.py` ([st2067-2_clause_matrix.md](st2067-2_clause_matrix.md)). The report says "checked in part": ST 2131, which 5.2 requires, cites rules of ITU-R BS.2088 that are not checked. The Composition (Clause 6) is XML outside the MXF file and is out of scope. Operational Mode A, the only mode the standard defines, is assumed for 7.2.2.

| Clause | Subject | Status | Notes |
|---|---|---|---|
| 2 | Conformance | INFO | |
| 5.1 | ST 2067-2 5.1, 5.3.2 to 5.3.5 | CHK | One Essence Track: no Multiple Descriptor and one Wave Audio Essence Descriptor. The rest in `mxf_imf.py`; the Channel Assignment and the labels of ST 2067-2 are replaced by 5.1 and 5.4. |
| 5.1 | Channel Assignment is the AudioLabelingFrameworkADMContent label | CHK | |
| 5.2 | Complies with ST 2131 | CHK | `mxf_adm.py`. |
| 5.2 | Standard ADM Constraints (ST 2131 11.2) | CHK | One ADM_CHNASubDescriptor and one RIFFChunkReferencesSubDescriptor on the Sound Track; one `<axml>`, no `<bxml>` or `<sxml>`; `<axml>` well-formed XML with one audioFormatExtended. The document follows ST 429-17: prolog, UTF-8, no DOCTYPE or CDATA; its recommendations are WARN. |
| 5.2 | `<axml>` definition accompanied by an ADMAudioMetadataSubDescriptor | CHK | |
| 5.3, Table 1 | ADMProfileLevelULBatch (should) | CHK | WARN. |
| 5.4.1 | Audio Labeling Framework for ADM-described Content used | CHK | One or more ADM Soundfield Groups. |
| 5.4.1 | One ADM Soundfield Group per soundfield group of the ADM metadata | PART | Checked as one per audioProgramme (7.2.2). |
| 5.4.1 | No Audio Channel, Soundfield Group or Group of Soundfield Groups labels | CHK | |
| 5.4.2, Table 2 | MCA Tag Symbol present and populated per ST 2131 | CHK | ST 2131 10.4 check in `mxf_adm.py`. |
| 5.4.2, Table 2 | RFC 5646 Spoken Language present if and only if a primary spoken language | PART | WARN; the audioProgrammeLanguage attribute is taken as that language. |
| 5.4.2, Table 2 | MCA Content, MCA Use Class, MCA Title, MCA Title Version (should) | CHK | WARN. |
| 5.4.2, Table 2 | MCA Channel ID absent | CHK | |
| 5.5 | Example file | INFO | Not in the library. |
| 6 | Composition, ADM Audio Virtual Track | NOT | CPL XML, outside the MXF file. |
| 7.2.1 | Operational Mode A | INFO | Assumed. |
| 7.2.2 | At least one audioProgramme | CHK | |
| 7.2.2 | All audio samples for the ADM entities present | CHK | Every audioTrackUID that an audioObject refers to, but the silent one (`ATU_00000000`), has a channel in the ADM_CHNASubDescriptor. |
| 7.2.2 | Exactly one ADM Soundfield Group per audioProgramme | CHK | Each group names an audioProgramme of the `<axml>`; each audioProgramme has one group. |
| 7.2.2, Table 7 | MCA Title is the first audioProgrammeLabel, else (should) the audioProgrammeName | CHK | WARN for the audioProgrammeName case. |
| 7.2.2, Table 7 | ADMAudioProgrammeID present, ADMAudioContentID and ADMAudioObjectID absent | CHK | |
| 7.2.3 | Operational Mode URI | NOT | In the CPL. |
| Annexes A, B | Examples, additional elements | INFO | |
