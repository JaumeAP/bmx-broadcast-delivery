# Vendored code

This file records the third-party code copied into `deps/`.

## libMXF

- Path: `deps/libMXF`
- Upstream: libMXF, developed in the Ingex Project (http://ingex.sourceforge.net/) per `deps/libMXF/README.md`. Upstream git URL: `https://github.com/bbc/libMXF.git` (the relative URL `../libMXF.git` in `.gitmodules` before commit `ebbc70fc`, resolved against `bbc/bmx`).
- Last pinned upstream commit before vendoring: `8df9ccca93256476386064154fe4f4d4df9f4b0d` (2023-08-16, "Add mxfVideoLineMap type and item getter/setter"), recorded as the gitlink in `ebbc70fc^`.
- Upstream HEAD checked on 2026-12-04: `03b2dd7af273b6112837b1cbd3c7c6663499131a` (2023-11-22, "Add Archived message").
- The vendored tree matches neither pin. Against `8df9ccca` it differs in 31 files (+757/-132 lines); against `03b2dd7a` it differs in 31 files (+757/-136 lines). The copy therefore is not an exact upstream snapshot; see "Origin of the vendored trees".
- Import commit: `ebbc70fc` ("Move libMXF and libMXF projects into bmx", Philip de Nier, 2023-08-24).
- Licence: `deps/libMXF/COPYING`, SHA256 `2df685fb22b125f467a2b3de987efdb412b15a6abd873e3d0f82cc79bb0b189b`.

## libMXFpp

- Path: `deps/libMXFpp`
- Upstream: libMXF++, developed in the Ingex Project per `deps/libMXFpp/README.md`. Upstream git URL: `https://github.com/bbc/libMXFpp.git` (the relative URL `../libMXFpp.git` in `.gitmodules` before commit `ebbc70fc`).
- Last pinned upstream commit before vendoring: `382fa9dfca22eea5ea0a012640f4d13eebe77500` (2023-08-22, "Update libMXF dep commit"), recorded as the gitlink in `ebbc70fc^`.
- Upstream HEAD checked on 2026-12-04: `a32e2dbfeb7b515c37b59d0fda217089a81c2804` (2023-11-22, "Add Archived message").
- The vendored tree matches neither pin. Against `382fa9df` it differs in 72 files (+3481/-72 lines); against `a32e2dbf` it differs in 72 files (+3481/-76 lines). Same explanation as libMXF.
- Import commit: `ebbc70fc`, same as libMXF.
- Licence: `deps/libMXFpp/COPYING`, SHA256 `2df685fb22b125f467a2b3de987efdb412b15a6abd873e3d0f82cc79bb0b189b`.

## Origin of the vendored trees

Confirmed on 2026-12-22: apart from the local patches below, `deps/libMXF` and `deps/libMXFpp` are identical to the
trees in `ebu/bmx` `ee0191d6`. They differ from the upstream pins above because `ebu/bmx` changed them after the
import, in its own repository. Update them from `ebu/bmx`, not from the `bbc` repositories.

## Local patches

This fork changes the vendored code on top of the tree in `ebu/bmx` (https://github.com/ebu/bmx, the maintained successor of the archived `bbc/bmx`). `ebu/bmx` `main` at `ee0191d687bbd2f2388184a75fe003d862411a10` (2026-11-25) carries the same `deps/` tree without these patches. An update that replaces the files under `deps/` drops them: reapply them afterwards.

To list them: `git diff ee0191d687bbd2f2388184a75fe003d862411a10 HEAD -- deps/libMXF deps/libMXFpp`.

### Empty Index Entry Array in a CBE index table segment

- Commit: `184d7e61` ("Add raw2bmx --xavc-intra-cbg for XAVC Intra CBG in OP-1A (#22)").
- Purpose: SMPTE RDD 32 7.4.2 asks the CBE index table segment of an XAVC Intra CBG file for SliceCount, PosTableCount and an empty Index Entry Array. For a segment without index entries, libMXF wrote at most SliceCount (`forceWriteSliceCount`), never PosTableCount or an empty Index Entry Array.
- Files (+24 lines, no line removed):
  - `deps/libMXF/mxf/mxf_index_table.h`: new member `int forceWriteEmptyIndexEntryArray` in `MXFIndexTableSegment`.
  - `deps/libMXF/mxf/mxf_index_table.c`, `mxf_write_index_table_segment`: when the member is set and the segment has no index entries, adds 22 bytes to the segment length and writes SliceCount (`0x3f08`), PosTableCount (`0x3f0e`) and an Index Entry Array (`0x3f0a`) with NIE = 0 and entry length = 0.
  - `deps/libMXFpp/libMXF++/IndexTable.h` and `IndexTable.cpp`: setter `IndexTableSegment::forceWriteEmptyIndexEntryArray(bool)`.
- Caller: `src/mxf_op1a/OP1AIndexTable.cpp:412` sets it on a CBE segment when `--xavc-intra-cbg` is given. Without that option the member stays 0 and the output is unchanged.

### IAB Essence Descriptor, container label and element key (SMPTE RDD 60)

- Commit: the squash commit of the pull request "Add raw2bmx --iab: frame-wrapped IAB in OP-1A (SMPTE RDD 60)".
- Purpose: libMXF and libMXF++ had no definition of the IAB Essence Descriptor (set key `060E2B34.02530101.0D010101.01017B00`), of the Frame-Wrapped IAB Essence Container label (RDD 60 Table 2) or of the IAB Sound Element key (RDD 60 Table 1). Ported from Dolby's bmx fork (`DolbyLaboratories/repo-muxer`, `main`); the four new files are byte-for-byte copies and keep Dolby's copyright header.
- Files (+29 lines in existing files, no line removed, 4 new files):
  - `deps/libMXF/mxf/mxf_labels_and_keys.h`: `MXF_IAB_EC_L`, `MXF_EC_L(IABFrameWrapped)`, `MXF_IAB_EE_K`, `MXF_IAB_TRACK_NUM`, `MXF_IAB_FRAME_WRAPPED_EE_TYPE`.
  - `deps/libMXF/mxf/mxf_baseline_data_model.h`: set definition `IABDescriptor`, a subclass of `GenericSoundEssenceDescriptor` with no items of its own.
  - `deps/libMXFpp/libMXF++/metadata/IABDescriptor.h` and `.cpp`, `metadata/base/IABDescriptorBase.h` and `.cpp`: new class `IABDescriptor`.
  - `deps/libMXFpp/libMXF++/metadata/Metadata.h`, `metadata/CMakeLists.txt`, `metadata/base/CMakeLists.txt`, `HeaderMetadata.cpp`: the class is included, built and registered.
- Caller: `src/mxf_helper/IABMXFDescriptorHelper.cpp` and `src/mxf_op1a/OP1AIABTrack.cpp`. Files without IAB essence are unchanged.

### IMF IAB Track File: labels, element type, Soundfield label and ConformsToSpecifications (SMPTE ST 2067-201)

- Commit: the squash commit of the pull request "Add raw2bmx -t imf --iab: IMF IAB Track File (SMPTE ST 2067-201)".
- Purpose: libMXF and libMXF++ had no definition of the clip-wrapped IAB Essence Container label and element type, of the IAB Soundfield Label SubDescriptor (set key `060E2B34.02530101.0D010101.01017C00`) or of the Preface item ConformsToSpecifications (`060E2B34.0101010E.01020210.02040000`), and did not know the wrapping of the two IAB container labels.
- Files (+54/-2 lines in existing files, the two lines are comments; 4 new files):
  - `deps/libMXF/mxf/mxf_labels_and_keys.h`: `MXF_EC_L(IABClipWrapped)`, `MXF_IAB_CLIP_WRAPPED_EE_TYPE`.
  - `deps/libMXF/mxf/mxf_baseline_data_model.h`: item `ConformsToSpecifications` of the Preface, set definition `IABSoundfieldLabelSubDescriptor`, a subclass of `MCALabelSubDescriptor` with no items of its own.
  - `deps/libMXF/mxf/mxf_utils.c`, `mxf_get_essence_wrapping_type`: clip or frame wrapping from byte 16 of an IAB container label.
  - `deps/libMXFpp/libMXF++/metadata/base/PrefaceBase.h` and `.cpp`: accessors of ConformsToSpecifications.
  - `deps/libMXFpp/libMXF++/metadata/IABSoundfieldLabelSubDescriptor.h` and `.cpp`, `metadata/base/IABSoundfieldLabelSubDescriptorBase.h` and `.cpp`: new class, adapted from `GroupOfSoundfieldGroupsLabelSubDescriptor`, whose copyright header it keeps.
  - `deps/libMXFpp/libMXF++/metadata/Metadata.h`, `metadata/CMakeLists.txt`, `metadata/base/CMakeLists.txt`, `HeaderMetadata.cpp`: the class is included, built and registered.
- Caller: `src/mxf_op1a/OP1AIABTrack.cpp`, `src/mxf_op1a/OP1AFile.cpp` and `src/mxf_helper/IABMXFDescriptorHelper.cpp`. Files without IAB essence are unchanged.

### IAB Channel SubDescriptor and IAB Max Object Count (SMPTE ST 2067-201)

- Commit: the squash commit of the pull request "Fix what real IAB files from Dolby and asdcplib showed".
- Purpose: libMXF had no definition of the IAB Channel SubDescriptor (set key `060E2B34.02530101.0D010101.01018115`), so its references were reported as broken, nor of the IAB Essence Descriptor item IAB Max Object Count (`060E2B34.0101010E.0402030C.05000000`). The keys and types are those of asdcplib 2.13.3 (`src/MDD.cpp`).
- Files (4 new files, no line removed):
  - `deps/libMXF/mxf/mxf_baseline_data_model.h`: the set, its four items and the descriptor item.
  - `deps/libMXFpp/libMXF++/metadata/IABChannelSubDescriptor.h` and `.cpp`, `metadata/base/IABChannelSubDescriptorBase.h` and `.cpp`: new class, adapted from `IABSoundfieldLabelSubDescriptor`, whose copyright header it keeps.
  - `deps/libMXFpp/libMXF++/metadata/Metadata.h`, `metadata/CMakeLists.txt`, `metadata/base/CMakeLists.txt`, `HeaderMetadata.cpp`: the class is included, built and registered.
- Caller: none in bmx yet; the reader resolves the references. No file that bmx writes changes.

### InstanceUID item shorter than a UUID

- Found by the fuzz target `test/fuzz/fuzz_mxf_reader.cpp`: a heap buffer over-read in `mxf_read_and_return_set`.
- File: `deps/libMXF/mxf/mxf_header_metadata.c`: reading fails when the InstanceUID item is not 16 bytes long.
- Input that reproduced it: `test/fuzz/regressions/short_instance_uid.mxf`.

### Array item header larger than the item

- Found by the same fuzz target: a heap buffer over-read while following an array of references.
- File: `deps/libMXF/mxf/mxf_header_metadata.c`: the array functions fail when element count times element length
  exceeds the item length.
- Input that reproduced it: `test/fuzz/regressions/array_count_beyond_item.mxf`.

### Partitions that lead forward

- Found by the fuzz target `test/fuzz/fuzz_app.cpp`: a file whose partition packs give a wrong own offset made the
  backwards walk repeat without end, and memory use grew until the system stopped the program.
- File: `deps/libMXFpp/libMXF++/File.cpp`: the walk stops when the previous partition is not before the one just read.
- Test: `bmx_cli_malformed_mxf`.

### Index table segment lost at a read error

- Found by the fuzz target `test/fuzz/fuzz_mxf_reader.cpp`: a memory leak when a segment has a wrong length or a wrong
  delta entry array.
- Files: `deps/libMXF/mxf/mxf_index_table.c` and `mxf_avid.c`: these checks go to the clean-up that the other checks use.
- Input that reproduced it: `test/fuzz/regressions/index_delta_entries_leak.mxf`.

## Integrity of the copied files

The record covers the 524 files tracked under `deps/libMXF` and `deps/libMXFpp`. The aggregate SHA256 is the SHA256 of the sorted-by-`git ls-files` list of `<sha256>  <path>` lines:

```
git ls-files -z deps/libMXF deps/libMXFpp | xargs -0 shasum -a 256 | shasum -a 256
```

Expected: `ac976b697c064dbe9dd34194c07cfb2dbc3ac749fc10d62a154d858a3786713e`

The copies include the whole upstream trees (tests, examples, docs, MSVC projects), not only the parts the bmx build uses. Trimming them is a separate change and is not part of this record.

## Update procedure

1. Pick an upstream commit at least two weeks old.
2. Replace the files under `deps/libMXF` and `deps/libMXFpp` with that commit's tree.
3. Reapply the patches listed under "Local patches", or drop an entry when upstream now does the same.
4. Update the commit and licence hashes in this file, and recompute the aggregate SHA256 with the command above.
5. Build and test the affected targets, then open a pull request.

## Submodules

None under `deps/`. `.gitmodules` records only `test/frame337`.
