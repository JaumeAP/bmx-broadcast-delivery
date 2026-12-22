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

### InstanceUID item shorter than a UUID

- Found by the fuzz target `test/fuzz/fuzz_mxf_reader.cpp`: a heap buffer over-read in `mxf_read_and_return_set`.
- File: `deps/libMXF/mxf/mxf_header_metadata.c`: reading fails when the InstanceUID item is not 16 bytes long.
- Input that reproduced it: `test/fuzz/regressions/short_instance_uid.mxf`.

### Array item header larger than the item

- Found by the same fuzz target: a heap buffer over-read while following an array of references.
- File: `deps/libMXF/mxf/mxf_header_metadata.c`: the array functions fail when element count times element length
  exceeds the item length.
- Input that reproduced it: `test/fuzz/regressions/array_count_beyond_item.mxf`.

## Integrity of the copied files

The record covers the 512 files tracked under `deps/libMXF` and `deps/libMXFpp`. The aggregate SHA256 is the SHA256 of the sorted-by-`git ls-files` list of `<sha256>  <path>` lines:

```
git ls-files -z deps/libMXF deps/libMXFpp | xargs -0 shasum -a 256 | shasum -a 256
```

Expected: `94afe7791af77b51d44baf77297d8b64e31c2267f1f621750dff7dc56d6b9434`

The copies include the whole upstream trees (tests, examples, docs, MSVC projects), not only the parts the bmx build uses. Trimming them is a separate change and is not part of this record.

## Update procedure

1. Pick an upstream commit at least two weeks old.
2. Replace the files under `deps/libMXF` and `deps/libMXFpp` with that commit's tree.
3. Reapply the patches listed under "Local patches", or drop an entry when upstream now does the same.
4. Update the commit and licence hashes in this file, and recompute the aggregate SHA256 with the command above.
5. Build and test the affected targets, then open a pull request.

## Submodules

None under `deps/`. `.gitmodules` records only `test/frame337`.
