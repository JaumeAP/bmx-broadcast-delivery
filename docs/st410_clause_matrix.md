# SMPTE ST 410:2008 clause matrix (Generic Stream Partition)

Checker: `tools/smpte_check/mxf_st410.py`, always on, active when the file has a Generic Stream partition (Partition Pack key with byte 15 11h). The rules with "should" are reported as WARN. The report says "verified against SMPTE ST 410" when no rule fails, never "certified". Writers: `--embed-xml`, timed text resources and the ADM chunks of raw2bmx and bmxtranswrap. "unit" is `test/cli/smpte_st410_unit.py`.

What each payload is, its label, its wrapping and whether it may be repeated belong to its mapping document. ST 2131 is checked in [st2131_clause_matrix.md](st2131_clause_matrix.md).

| Clause | Subject | Checker | Test |
|---|---|---|---|
| 1 to 5 | Scope, references, introduction | nothing to check in a file | |
| 6.1, 6.2, 6.2.1 | A Generic Stream partition is a Body Partition | `410:6.2.1` | unit |
| 6.2.2 | Length of the Partition Pack | ST 377-1 checks | |
| 6.2.3 | HeaderByteCount, IndexByteCount and IndexSID 0, BodySID the Stream ID, no Index Table Segment | `410:6.2.3` | unit |
| 6.2.3, 6.7 | BodyOffset counts the bytes of the stream before the partition, without the Fill Item that follows the Partition Pack | `410:6.2.3` | unit |
| 6.3 | One KLV or more, of one stream | `410:6.3` | unit |
| 6.3.1 | A payload that is KLV data has no Partition Pack key | such a key starts a partition, so the partition and Random Index Pack checks find it | |
| 6.3.2, Tables 3 to 5 | Data Element key: marker bits, reserved bits, byte order, bit 2 of byte 13 only with bit 1, bytes 14 to 16 | `410:6.3.2` | unit |
| 6.3.3 | Length of 4 bytes, or 8 above 00FFFFFFh | `410:6.3.3` (WARN) | unit |
| 6.4 | KLV Fill may be used | accepted | unit |
| 6.5 | The partitions are in the Random Index Pack | ST 377-1 checks: the Random Index Pack lists every partition | |
| 6.6 item 1 | The Stream ID is of no Essence Container or Index Table | ST 377-1 6.2.1 checks | |
| 6.6 item 2 | A partition should have one stream | `410:6.6` (WARN) | unit |
| 6.6 item 3, 7.1 | The Header Metadata links each stream by its Stream ID | `410:7.1`: any UInt32 Item, or array of them, with the value, as the property depends on the mapping document. Which link has the ownership is not told apart | unit |
| 6.8 | Repartitioning | rule for applications; its result is checked by 6.2.3 | |
| 7 | Payload mapping documents | rules for documents | |
| 7.1.1, 7.3 | Essence payload, its label and Essence Container Data | ST 377-1 and ST 379-1 checks of labels and Essence Container Data | |
| 7.1.2, Table 6 | GenericPayloads of the Preface is a Batch of ULs | `410:7.1.2` | unit |
| 7.2 | Index of a stream | rule for mapping documents | |
| 7.4, Table 8 | Labels of GenericPayloads | `410:7.4` | unit |
| 8 | A repetition starts with BodyOffset 0 and has the same bytes; new data only at its end | `410:8`, `410:6.2.3` | unit |
