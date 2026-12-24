# Deferred review findings

One line per finding, its file first. The next change of that file fixes it and removes the line.

- `tools/smpte_check/mxf_klv.py`: `standard_of` has no `rdd60` entry, so the RDD 60 results are printed under "ST 377-1". Add `"rdd60": "RDD 60"` to the map.
- `tools/smpte_check/mxf_iab.py`: `rdd60:4.7` accepts the Encrypted Essence Container label in a plaintext file too. Accept it only when Encrypted Triplets hide the element keys (`hidden and is_encrypted_label(e)`).
