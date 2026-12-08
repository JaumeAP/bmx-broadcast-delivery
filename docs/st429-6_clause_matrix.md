# SMPTE ST 429-6:2023 clause matrix (track file encryption)

Checker: `tools/smpte_check/mxf_st429_6.py`, always on, active only when a file holds Encrypted Triplets
(key `060e2b34.0204.0101.0d010301.027e0100`). It reads structure only: no decryption, no MIC check, no key. No official validator
exists for this standard, so a result is "no mismatch found", never a certificate. The standard text is in the normativas repository
(`ST429-6_2023`) and in `mxf/docs/specs/` of Cinema-MXF.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 6, 12.1 | Encrypted Essence Container Label in the Preface and the Partition Packs; the File Descriptor keeps the plaintext label | `429-6:6` | unit |
| 8.1 | Cryptographic Context Set carries Context ID, Source Essence Container Label, Cipher, MIC, Key ID, each 16 bytes | `429-6:8.1` | not covered |
| 8.6, 8.7 | Cipher is zero or AES-CBC 128, MIC is zero or HMAC-SHA1 | `429-6:8.6`, `429-6:8.7` | not covered |
| 9.1 | Encrypted Triplet items with BER lengths (Table 9) | `429-6:9.1` | unit |
| 9.4 | Context Link resolves to a Cryptographic Context (by InstanceID, 9.4, or Context ID, 8.4: both accepted, writers use the Context ID) | `429-6:9.4` | unit |
| 9.5 | Plaintext Offset not above Source Length | `429-6:9.5` | unit |
| 10.1 | One Cryptographic Context per essence track | `429-6:10.1` | unit |
| 9.6, 9.7, 9.8, 9.11, 11 | Source Key content, Source Length against the plaintext, decryption, MIC | not checked | |
| 10.2, 10.3, 7 | Cryptographic Framework DM Track and Index Tables of an encrypted file | not checked | |

The Source Key of a Triplet whose key is a Generic Container element is fed to the ST 379-1 7.1 and 7.3 checks in place of the
Triplet key; any other Source Key (ST 429-18 data) is not.

Tests: `test/cli/smpte_st429_6_unit.py` builds Triplets and sets by hand, because bmx writes no encrypted file. The Cinema-MXF
fixture `iab_encrypted.mxf` (asdcplib, test key) gives no ST 429-6 finding. It still fails `390:8.1`, as every asdcplib DCP file does.
