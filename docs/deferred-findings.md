# Deferred review findings

One line per finding, its file first. The next change of that file fixes it and removes the line.

- `tools/smpte_check/mxf_klv.py`: `standard_of` has no `rdd60` and no `2067-5` entry, so those results are printed under "ST 377-1". Add `"rdd60": "RDD 60"` and `"2067-5": "ST 2067-5"` to the map.
- `tools/smpte_check/mxf_iab.py`: `rdd60:4.7` accepts the Encrypted Essence Container label in a plaintext file too. Accept it only when Encrypted Triplets hide the element keys (`hidden and is_encrypted_label(e)`).
- `tools/smpte_check/mxf_iab.py`: Medium. An IMF IAB file with more than one Sound Element passes, even without an index table, because `_imf_index_rule` runs only for a single element. Report `2067-201:5.5` when there is more than one, and check for a missing index whatever the count.
- `tools/smpte_check/mxf_iab.py`: `_imf_index_rule` counts index segments of another BodySID, and a negative Index Start Position marks frames from the end of the list. Use only the segments with the BodySID of the essence, and report a negative position.
- `tools/smpte_check/mxf_iab.py`: `_imf_index_rule` calls an index table with an Edit Unit Byte Count and no Index Entries incomplete (`2067-5:5.1.1`), although it covers every IAFrame. Compute its offsets per ST 377-1 11.1.9, or report the missing Index Entries under `2067-201:5.7.2`.
