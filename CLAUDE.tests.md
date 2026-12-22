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
