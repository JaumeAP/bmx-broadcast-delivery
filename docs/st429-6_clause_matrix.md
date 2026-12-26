# SMPTE ST 429-6:2023 clause matrix (track file encryption)

Checker: `tools/smpte_check/mxf_st429_6.py`, always on, active when a file holds Encrypted Triplets
(key `060e2b34.0204.0101.0d010301.027e0100`) or a Cryptographic Context.

Three rules need the key of the file: the Check Value, the Padding and the MIC. `mxf_smpte_check.py --keys FILE` takes a text
file with a line for each key: Cryptographic Key ID, key and, when it is not the one that Annex B derives, the MIC key, in
hexadecimal. The checker decrypts only the first and the last block of each Triplet (`mxf_aes.py`), never the whole essence. Without
the key the last line of the report says that these three were not read. With it, a file with no finding is "verified against
SMPTE ST 429-6"; it is not a certificate.

| Clause | Requirement | Checker | Test |
|---|---|---|---|
| 6, 12.1 | Encrypted Essence Container Label in the Preface and the Partition Packs, in place of the one of the source; the File Descriptor keeps the plaintext label. The clip and frame labels match the number of Triplets of a track | `429-6:6` | unit |
| 7.1, 7.2, 12.2, 12.3 | Cryptographic Framework Label in the Preface DM Schemes; a Framework for each Context, with its Context SR; dynamic Local Tags | `429-6:7.1` | unit |
| 7.4 | The Context SR references a Cryptographic Context | `429-6:7.4` | unit |
| 8.1, 8.2, 8.4, 8.8, 12.4 | The Cryptographic Context has its five Items, each 16 bytes, with dynamic Local Tags | `429-6:8.1` | unit |
| 8.5 | The Source Essence Container Label is the one of a File Descriptor | `429-6:8.5` | unit |
| 8.6, 8.7, 12.6, 12.7 | Cipher is zero or AES-CBC 128, MIC is zero or HMAC-SHA1, and the Triplets agree with a zero | `429-6:8.6`, `429-6:8.7` | unit |
| 9.1, 9.3 | Encrypted Triplet Items with BER lengths (Table 9) | `429-6:9.1` | unit |
| 9.2, 12.5 | Encrypted Triplet Key | `429-6:9.2` | unit |
| 9.4 | Context Link resolves to a Cryptographic Context (by InstanceID, 9.4, or Context ID, 8.4: both accepted, writers use the Context ID) | `429-6:9.4` | unit |
| 9.5 | Plaintext Offset not above Source Length | `429-6:9.5` | unit |
| 9.6 | Source Key is the key of a KLV Triplet | `429-6:9.6` | unit |
| 9.7, 9.8, 11.3.4 | Size of the Encrypted Source Value from the Source Length and the Plaintext Offset, with 1 to 16 bytes of Padding. A value with no encrypted portion may leave the Padding out, as 11.3.4 reads it | `429-6:9.8` | unit |
| 9.8 | The Initialization Vectors are not a predictable sequence (all equal, or a constant step); one that is repeated is a WARN | `429-6:9.8` | unit |
| 9.8, Table 11 | Check Value, and Padding of N bytes of value N (RFC 2898), with the key | `429-6:9.8` | unit |
| 9.9 | TrackFile ID present if and only if the MIC is, the same in the whole track | `429-6:9.9` | unit |
| 9.10 | Sequence Number present if and only if the MIC is, one more for each Triplet; should start at 1 (WARN) | `429-6:9.10` | unit |
| 9.11, Annex B | MIC, HMAC-SHA1 from the Initialization Vector to the length of the MIC, with the key | `429-6:9.11` | unit |
| 10.1 | One Cryptographic Context for each essence track | `429-6:10.1` | unit |
| 10.2 | The Framework is in a Static DM Track of the File Package with one DM Segment; Track IDs when there are several Contexts | `429-6:10.2` | unit |
| 10.3 | Each Index Entry points to an Encrypted Triplet: the offsets are checked by ST 377-1 `11.2.3`, and a track has no plaintext elements | `429-6:10.3` | unit |

Not findings, because a file does not show them: whether an application is new and should not use the label `020b0100` (6), and the
Reference Decryption Processing Model (11), which is for players.

The Source Key of a Triplet whose key is a Generic Container element is fed to the ST 379-1 7.1 and 7.3 checks in place of the
Triplet key; any other Source Key (ST 429-18 data) is not.

Tests: `test/cli/smpte_st429_6_unit.py` builds Triplets and sets by hand, because bmx writes no encrypted file. Its encrypted values
come from OpenSSL. On 2026-12-26 the checker was also run by hand on JPEG 2000 and PCM files that asdcplib 2.13.3 encrypted, with and
without MIC and with a clear header: the Check Value and the MIC of every Triplet match, and the one finding is the Padding, which
asdcplib fills with 00h, 01h, 02h and so on, where 9.8 asks for N bytes of value N.
