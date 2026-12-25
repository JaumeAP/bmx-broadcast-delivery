# Tests and code quality

What checks this repository has, when they run and how to run them by hand. Results and pending work are in
[CLAUDE.tests.md](../CLAUDE.tests.md).

## When each check runs

| Moment                           | Workflow          | Checks |
|----------------------------------|-------------------|--------|
| Commit                           | none              | |
| Push to a branch                 | none              | |
| Pull request, push to `main`     | `build_and_test`  | build and tests on six configurations |
| Pull request, push to `main`     | `codeql`, `shellcheck` | static analysis of the code, the workflows and the scripts |
| Pull request                     | `quality`         | format of the changed lines, coverage, `clang-tidy` on the changed lines |
| Every night                      | `fuzz`            | 30 minutes of libFuzzer on each of five targets: the MXF reader, the essence parsers, mxf2raw, bmxtranswrap and raw2bmx |
| By hand                          | `release`, `build_and_test`, `quality`, `fuzz` | |

`static` and `publish-image` run in `ebu/bmx` only.

## Configurations of `build_and_test`

| Job                     | What it adds |
|-------------------------|--------------|
| `ubuntu-sanitizers`     | GCC, AddressSanitizer, UndefinedBehaviorSanitizer, warnings as errors |
| `ubuntu-valgrind`       | the tests under Valgrind, which also finds reads of uninitialised memory |
| `ubuntu-clang`          | Clang, warnings as errors |
| `macos`                 | Apple Clang, shared libraries |
| `macos-xcode-universal` | Xcode, `arm64` and `x86_64` |
| `windows`               | MSVC |

The jobs run in parallel. Each one configures, builds, tests and installs.

## Run by hand

Build and test:

```bash
cmake -B out/build
cmake --build out/build -j4
ctest --test-dir out/build -j4
```

Sanitizers:

```bash
F="-fsanitize=address,undefined -fno-sanitize-recover=undefined -g -O1"
CFLAGS="$F" CXXFLAGS="$F" LDFLAGS=-fsanitize=address,undefined cmake -B out/asan
cmake --build out/asan -j4 && ctest --test-dir out/asan -j4
```

Format of the lines changed since `main`:

```bash
git clang-format --diff main
```

Fuzzing needs Clang: see [`.github/workflows/fuzz.yml`](../.github/workflows/fuzz.yml). `test/fuzz/make_seeds.sh` writes
the first inputs of a target.

## Not used

ThreadSanitizer (no threads found in the sources), MemorySanitizer (every library would have to be rebuilt) and
mutation testing (too slow for this test suite).
