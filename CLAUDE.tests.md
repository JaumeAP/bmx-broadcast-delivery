# Test log

One line per test run, newest last. Add a line when a run finishes. Record only results that were seen.

| Date       | Where          | Build                          | Result                        |
|------------|----------------|--------------------------------|-------------------------------|
| 2026-12-22 | local, Linux   | GCC 13, Release                | 180/180 passed                |
| 2026-12-22 | local, Linux   | Clang 18, Release              | 180/180 passed                |
| 2026-12-22 | local, Linux   | GCC 13, Release, LTO           | 180/180 passed                |
| 2026-12-22 | GitHub Actions | run 51116095179                | valgrind failed: `bmx_rdd9_mxf_ancvbi`, parallel tests shared files; fixed with `RESOURCE_LOCK` |
| 2026-12-22 | local, Linux   | GCC 13, with `RESOURCE_LOCK`   | 180/180 passed                |
| 2026-12-22 | GitHub Actions | run 51122417764, six jobs      | all passed                    |
| 2026-12-22 | GitHub Actions | `main` `d743ea7`               | all checks passed             |
| 2026-12-22 | local, Linux   | GCC 13, ASan + UBSan, EBU R128 | 181/181 passed, no reports    |
| 2026-12-22 | local, Linux   | GCC 13, coverage, EBU R128     | 181/181 passed; lines 74.0%, functions 83.3%, branches 57.9% of `src/`, `apps/`, `include/` |

# Work log

What was done in this repository, newest last.

| Date       | Change |
|------------|--------|
| 2026-12-22 | CI: added `ubuntu-clang`, `macos`, `macos-xcode-universal` and `ubuntu-sanitizers` (ASan, UBSan, warnings as errors); removed `ubuntu`, which the sanitizers job covers; parallel build and tests |
| 2026-12-22 | CMake: `Release` by default; link time optimisation in the release builds |
| 2026-12-22 | `bmxloudness` uses Apple's Accelerate framework on macOS |
| 2026-12-22 | Fixed: Clang 21 warning in `RDD6Metadata.cpp`, uriparser fallback path, parallel tests sharing files |
| 2026-12-22 | Fork links and image licence label; `deps/VENDOR.md` submodule note |
| 2026-12-22 | Format study of the parent's code started (no `.clang-format` upstream) |
| 2026-12-22 | Format study: `tools/format_study/parent.clang-format` fits 88.6% of the parent's lines; not applied |

# Pending

In order. Remove a line when it is done and add it to the work log.

1. Merge the working branch into `main` once CI is green.
2. CI: check the format of changed lines only, with `.clang-format`; reformat nothing.
3. Fuzzing of the MXF reader with libFuzzer.
4. CI: `clang-tidy` and a coverage report.
5. Make the release scripts clone this fork instead of `ebu/bmx`; confirm the origin of `deps/`.
6. Owner: empty the texts of the old pull requests from their own computer.

Not planned: mutation testing, TSan, MSan.
