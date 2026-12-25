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
| 2026-12-22 | GitHub Actions | run 51131923972, seven jobs     | all passed                    |
| 2026-12-22 | GitHub Actions | run 51133425832, six jobs      | all passed                    |
| 2026-12-22 | local, Linux   | libFuzzer, MXF reader          | two heap over-reads and one leak found and fixed; then 145651 runs in 7 minutes, clean |
| 2026-12-22 | local, Linux   | GCC 13, with the fixes         | 180/180 passed                |
| 2026-12-22 | GitHub Actions | `main`, `quality` run 51145868177 | passed                    |
| 2026-12-22 | GitHub Actions | `main`, `fuzz` run 51145873741 | failed: leak when the `EssenceReader` constructor throws |
| 2026-12-22 | local, Linux   | libFuzzer, with the leak fixed | 176698 runs in 8 minutes, clean |
| 2026-12-22 | local, Linux   | GCC 13, with the `EssenceReader` fix | 180/180 passed |
| 2026-12-22 | GitHub Actions | `main`, `04acd3a` | build and ShellCheck passed |
| 2026-12-22 | GitHub Actions | `main` `79ead99`: build, CodeQL, ShellCheck, `fuzz` | all passed |
| 2026-12-25 | local, macOS   | Apple clang, Release, `feature/iab-imf-writer`, tests of the touched code (IAB, SMPTE, MCA, OP-1A) | 36/36 passed |
| 2026-12-25 | local, macOS   | Apple clang, Debug, `feature/iab-imf-writer`, tests of the touched code (IAB, SMPTE, MCA) | 9/9 passed |
| 2026-12-25 | local, macOS   | Apple clang, Release, `feature/iab-imf-writer` with the review fixes, whole suite | 181/181 passed |
| 2026-12-25 | local, macOS   | Apple clang, Debug, `feature/iab-imf-writer` with the review fixes (IAB, MCA, SMPTE) | 4/4 passed |
| 2026-12-25 | local, macOS   | Apple clang, Release and Debug, `feature/iab-imf-writer` with the second review fixes (IAB, MCA, SMPTE) | 4/4 passed in each, 273 IAB checker cases passed |
| 2026-12-25 | local, macOS   | Apple clang, Release, `feature/iab-imf-writer` with the third review fixes (IAB, SMPTE) | 2/2 passed, 273 IAB checker cases passed |
| 2026-12-25 | GitHub Actions | `d9782e6`, `feature/iab-imf-writer`: build run 51734098116 (six jobs), `quality` run 51734098054, CodeQL, ShellCheck | build jobs, CodeQL, ShellCheck and `format` passed; `coverage_and_tidy` failed: `clang-tidy`, reserved identifier `__STDC_FORMAT_MACROS` in `IMFIABConstraints.cpp` |
| 2026-12-25 | local, Linux   | GCC, Debug, EBU R128, `feature/iab-imf-writer` without the macro | 181 of 182 passed; `bmx_aes3_non_audio_op1a_continuity_wrap` stopped by the time limit, no result; `clang-tidy` on the changed lines clean |
| 2026-12-25 | local, Linux   | GCC 13, Release, single IAB element rule | 168 of 169 passed, 281 IAB checker cases passed; `bmx_aes3_non_audio_op1a_continuity_wrap` stopped after 10 minutes, no result; the new cases failed before the fix |
| 2026-12-25 | GitHub Actions | `8ad3723`, `feature/iab-imf-writer`: six build jobs, `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | GitHub Actions | `db1f217`, pull request 118: build run 51738704567 (six jobs), `quality` run 51738704563, CodeQL, ShellCheck | all passed |
| 2026-12-25 | GitHub Actions | `fdea00f`, pull request 118: build run 51741588865 (six jobs), `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | GitHub Actions | `main` `cc2e3c8`: build run 51741644763 (six jobs), CodeQL, ShellCheck | all passed |
| 2026-12-25 | local, Linux   | GCC 13, Release, group reader fix | 169/169 passed (the Dolby E carrier tests are not in this build); `bmx_aes3_non_audio_bmxtranswrap` failed before the fix; 1763 bmxtranswrap conversions of valid files, single, in sequence and in group, identical before and after |
| 2026-12-25 | local, Linux   | GCC 13, Debug, ASan, group reader fix | bmxtranswrap and mxf2raw `--group` at 25 fps and 30 Hz: exit status 1, no report; both had a use after free before the fix |
| 2026-12-25 | local, Linux   | GCC 13, Release, `d9782e6` | 168 of 169 passed; `bmx_cli_smpte_conformance` failed: it needs MXF files that other tests write, and ran before them |
| 2026-12-25 | local, Linux   | GCC 13, Release, `d9782e6`, by hand: 16 IAB files of Netflix Photon `054c696` (Dolby Atmos Conversion Tool, asdcplib), read with bmx and asdcplib 2.13.3 `678127d` | same bytes from the 3 unaltered files; differences in the 13 altered ones, fixed in the next line |
| 2026-12-25 | local, Linux   | GCC 13, Release, fixes for the files of other products | 169/169 passed, 289 IAB checker cases passed; same 16 files: no bytes lost, the checker reports all 12 invalid ones |
| 2026-12-25 | local, Linux   | GCC 13, Release, IAB Channel Count 0 | 167/167 passed; `bmx_aes3_non_audio_op1a_continuity_wrap` and `bmx_aes3_non_audio_delivery_ard_partitions` left to CI (AES3 only, not touched) |
| 2026-12-25 | GitHub Actions | `68b9751`, pull request 119: `quality` | `coverage_and_tidy` failed: `clang-tidy`, null pointer path in `IABMXFDescriptorHelper::IsSupported`; `format`, ShellCheck, CodeQL and the Linux builds passed |
| 2026-12-25 | local, Linux   | GCC 13, Release, order of the tests in `IsSupported` changed | 12/12 IAB, unit and conformance tests passed; `clang-tidy` on the changed lines gave the CI warning before and none after |
| 2026-12-25 | local, Linux   | GCC 13, Release, File Package text warning for IAB files only | 167/167 passed (the two slow AES3 tests left to CI); the new PCM case failed with the code before: the file did not open |
| 2026-12-25 | local, Linux   | GCC 13, Release, first index offset for IAB only | 167/167 passed (the two slow AES3 tests left to CI); 131 files without IAB written by `0beca9d` and by pull request 119 are identical; same results from the 16 IAB files of other products |
| 2026-12-25 | local, Linux   | GCC, Release, `891350c` binaries with the tests of `0beca9d` | 168/169 passed; `bmx_cli_raw2bmx_iab` fails as intended, it expects the Channel Count of before; about 8,700 damaged or truncated files without IAB read the same with both versions |
| 2026-12-25 | GitHub Actions | `891350c`, pull request 119: valgrind job | 253 of 254 passed; `bmx_cli_raw2bmx_iab` failed: the new damaged index case expected exit status 1, but a Debug build aborts at the assertion |
| 2026-12-25 | local, Linux   | GCC 13, Release and Debug, damaged index case for both builds | `bmx_cli_raw2bmx_iab` passed in both, and failed in both with the reader code of pull request 117 |
| 2026-12-25 | GitHub Actions | `339ee6d`, pull request 118: six build jobs, `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | GitHub Actions | `3494df8`, pull request 119: Linux, valgrind, sanitizers, Windows, `quality`, CodeQL, ShellCheck | all passed; the two macOS jobs were replaced by the next push |
| 2026-12-25 | local, Linux   | GCC 13, Release, Bed channel count in OP-1A, 0 in IMF | 167/167 passed (the two slow AES3 tests left to CI); the Dolby IAB gives Channel Count 10 in OP-1A and 0 in IMF |
| 2026-12-25 | local, Linux   | GCC 13, Release, clean clone without `expat` and `uriparser` installed, built from source by CMake | 181/181 passed |
| 2026-12-25 | local, Linux   | GCC 13, Debug, warnings as errors, clean clone with the installed `expat` and `uriparser` | 181/181 passed |
| 2026-12-25 | GitHub Actions | pull request 120, first version: six build jobs, `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | local, Linux   | GCC 13, Release, pull requests 119, 120 and 122 with the sequence and external essence fixes | 181/181 passed, Dolby E carrier tests included |
| 2026-12-25 | local, Linux   | GCC 13, Debug, ASan, UBSan, warnings as errors, EBU R128, same code | 181/181 passed; `bmx_aes3_non_audio_op1a_continuity_wrap` not run |
| 2026-12-25 | local, Linux   | GCC 13, Release, sequence and external essence fixes | 1763 bmxtranswrap conversions of valid files identical before and after |
| 2026-12-25 | local, Linux   | GCC 13, Release, the same code with the timed text sequence fix | 181/181 passed, Dolby E carrier tests included; 1932 bmxtranswrap conversions identical before and after the fix |
| 2026-12-25 | local, Linux   | GCC 13, Debug, ASan, UBSan, warnings as errors, EBU R128, same code | 181/181 passed; `bmx_aes3_non_audio_op1a_continuity_wrap` not run |
| 2026-12-25 | GitHub Actions | `82cb4cc`, pull request 119: six build jobs, `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | GitHub Actions | `e6e3a6b`, pull request 120: six build jobs, `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | GitHub Actions | `34a563d`, pull request 122: six build jobs, `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | local, Linux   | GCC 13, Release, EBU R128, RTVE profile checks | 183/183 passed, `bmx_cli_rtve_delivery` included; `bmx_aes3_non_audio_op1a_continuity_wrap` in 430 s; by hand: HD and UHD masters with real Dolby E of the `dolby-e` encoder pass `--profile` |
| 2026-12-25 | GitHub Actions | `5c45fe2`, pull request 123: six build jobs, `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | local, Linux   | GCC 13, Release, EBU R128, `821d687` with the README table of standards | 183/183 passed, Dolby E carrier tests included |
| 2026-12-25 | GitHub Actions | `8b141f0`, pull request 125: six build jobs, `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | local, Linux   | GCC 13, Release, fixes for malformed files | 183/183 passed |
| 2026-12-25 | local, Linux   | GCC 13, ASan, UBSan, fixes for malformed files | 183/183 passed, no reports |
| 2026-12-25 | local, Linux   | GCC 13, Release, `main` and the fixes compared | 1069 raw2bmx, bmxtranswrap and mxf2raw commands on valid files: same exit status and identical media files; only build times and source line numbers in messages differ |
| 2026-12-25 | local, Linux   | libFuzzer, ASan, UBSan, five targets, with the fixes | 361,000 runs in 7 minutes, clean; the inputs that failed before pass |
| 2026-12-25 | GitHub Actions | `8984b81`, pull request 126: six build jobs (Linux, macOS, Windows), `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | local, Linux   | GCC 13, Release, EBU R128, AS-11 X1, XDF, Active Format Descriptor and `ds64` changes, MediaInfo 26.12 and ffprobe on `PATH` | 185/185 passed; MediaInfo reports the 8 and 16 track `ard-xdf` files as compliant with ARD_ZDF_XDF-01 |
| 2026-12-25 | local, Linux   | GCC 13, Debug, ASan, UBSan, warnings as errors, EBU R128, same code | 184/184 passed, no reports; `bmx_aes3_non_audio_op1a_continuity_wrap` not run |
| 2026-12-25 | local, Linux   | same code, by hand: MediaInfo 26.12 on an 8-track `ard-hdf` file with PCM and Dolby E marks, from an MPEG-2 422P@HL stream encoded with FFmpeg | compliant with ARD_ZDF_HDF-01a |
| 2026-12-25 | GitHub Actions | `aa4c431`, pull request 127: six build jobs, `quality`, CodeQL, ShellCheck | all passed |
| 2026-12-25 | local, Linux   | GCC 13, Release, EBU R128, the other RTVE deliveries | 185/185 passed, `bmx_aes3_non_audio_op1a_continuity_wrap` in 437 s; generated essence only |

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
| 2026-12-22 | Fuzz target and nightly `fuzz` workflow; fixed two heap over-reads in libMXF and a leak in `PictureMXFDescriptorHelper` |
| 2026-12-22 | `quality` workflow: format of changed lines, coverage, `clang-tidy` |
| 2026-12-22 | Release scripts clone this fork; added `docs/quality.md`, `docs/format.md`, `tools/format_study/study.py` |
| 2026-12-22 | Confirmed the origin of `deps/`; `clang-tidy` fails on changed lines |
| 2026-12-22 | Fixed the leak in the `EssenceReader` constructor |
| 2026-12-25 | `raw2bmx -t imf --iab`: clip-wrapped IAB in an IMF Track File (SMPTE ST 2067-201), its reader, checker rules, MCA label and tests |
| 2026-12-25 | IMF IAB review fixes: clear error without an index table, trailing bytes and empty input refused, index coverage rule, MCA label tables in `AppMCALabels.cpp` |
| 2026-12-25 | IMF IAB second review fixes: the checker reports a missing or incomplete index table (SMPTE ST 2067-5 5.1.1), stricter index tests, line lengths |
| 2026-12-25 | IMF IAB third review fixes: the checker functions require the index segments, message for an unreadable index, ST 2067-2 notes in the clause matrices |
| 2026-12-25 | Four checker findings of the last IMF IAB review recorded in `docs/deferred-findings.md`; ST 2127-1 and ST 2127-10 notes corrected in `docs/mga_iab_clause_matrix.md` |
| 2026-12-25 | `IMFIABConstraints.cpp`: removed `__STDC_FORMAT_MACROS`, which C++11 and later do not need and `clang-tidy` reports as a reserved identifier |
| 2026-12-25 | IMF IAB checker: `2067-201:5.5` reports more than one Generic Container element, and a missing index table is reported whatever their number |
| 2026-12-25 | Group reader: `--group` with incompatible edit rates no longer crashes after the error message; the test checks the exit status |
| 2026-12-25 | Sequence reader: a refused sequence no longer crashes; file reader: the external readers get the new file index before the old one is freed; tests in `bmx_cli_bmxtranswrap_options` |
| 2026-12-25 | IAB from other products: recognised by its descriptor, warning for text objects of the File Package, IAB Channel SubDescriptor in the data model, checker rules for the Track and Index Edit Rates; `bmx_cli_smpte_conformance` runs after the tests whose files it reads |
| 2026-12-25 | raw2bmx writes Channel Count 0 in the IAB Essence Descriptor, as Dolby and asdcplib do, and not the channels of the first Bed |
| 2026-12-25 | `IABMXFDescriptorHelper::IsSupported` compares the label before the descriptor kind, for `clang-tidy` |
| 2026-12-25 | MXF reader: the File Package Static Tracks are read in IAB files only, and a broken one gives a warning; the previous commits refused such a file, with or without IAB |
| 2026-12-25 | MXF reader: the first index offset and the missing index table error of pull request 117 apply to IAB only; a file without IAB and with a damaged first index entry is not read from the wrong place |
| 2026-12-25 | raw2bmx writes the channels of the first Bed as Channel Count again in OP-1A, as Dolby's repo-muxer does; IMF files keep 0 |
| 2026-12-25 | CMake configures a clean clone by itself: `expat` and `uriparser` from source when missing, and the `test/frame337` submodule (`BMX_DOWNLOAD_MISSING`) |
| 2026-12-25 | bmxtranswrap: timed text in a sequence of input files is kept when it is in one segment, and left out with a warning when it is in several; it crashed before |
| 2026-12-25 | Removed `tools/hooks` and `tools/setup-hooks.sh` |
| 2026-12-25 | `mxf_smpte_check.py --profile`: accepts the 544 line stored height and reads the Dolby E word length from the channel status; checks the MPEG-2 bit rate and the Dolby E tracks, marks and alignment; test `bmx_cli_rtve_delivery`; `rtve-ad` documented as section 24 (signed video) |
| 2026-12-25 | RTVE notes: Dolby E at half the video rate with 50, 59.94 and 60 video, and true peak -1 dBTP, recorded as professional practice backed by SMPTE RDD 33, RDD 19 and EBU R 128 |
| 2026-12-25 | README: table of the standards and delivery specifications, with edition, coverage, status and what is not covered |
| 2026-12-25 | Malformed files: endless references, crashes and memory leaks of the readers, applications and essence parsers fixed; rational, position and timecode arithmetic safe for zero and very slow rates; test `bmx_cli_malformed_mxf` |
| 2026-12-25 | SMPTE checker: the findings of `docs/deferred-findings.md` fixed, and malformed ConformsToSpecifications and Random Index Pack reported |
| 2026-12-25 | Nightly `fuzz` with five targets instead of one, 30 minutes each, with seeds from `test/fuzz/make_seeds.sh`; undefined behaviour stops it |
| 2026-12-25 | Delivery script: profile `as11-x1` (AMWA AS-11 X1, UHD); `ard-xdf` with 8 or 16 tracks and BT.709; `ard-hdf` with the Active Format Descriptor, found missing by MediaInfo; `--afd 0` accepted |
| 2026-12-25 | MediaInfo 26.12 as a second verifier of the ARD ZDF files in the tests of the delivery script, when it is installed |
| 2026-12-25 | Wave reader: `ds64` chunks with a table of chunk sizes or reserved bytes accepted |
| 2026-12-25 | Delivery script and checker: RTVE signed video, promos, commercial master, 5.1.4 WAVE and audio description WAVE; XAVC Long GOP 200 with `-G`; `rtve-ad` is now the audio description and `rtve-signed` the signed video; the checker reads the XAVC coding and WAVE files |

# Pending

In order. Remove a line when it is done and add it to the work log.

1. Clean up the 312 `clang-tidy` reports of the existing code (the workflow fails only on changed lines).
2. Owner: empty the texts of the old pull requests from their own computer.
3. IAB: test with a cinema file (ST 429-18, unencrypted) from another product; the IMF files of Dolby and asdcplib are done.
4. `cc-audit` scan of the `IABDescriptor` files vendored from Dolby's fork (pull request 116).

Proposals, not started, one pull request per format: S-ADM, ISXD, HEVC.

Not planned: mutation testing, TSan, MSan.
