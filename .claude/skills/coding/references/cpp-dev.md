<!-- Copyright © 2026 Jaume Puig. All rights reserved. See LICENSE. -->
# C++ development

## Build

- CMake: the version pinned in `tools/versions.txt` (3.23 is the minimum for `FILE_SET HEADERS`). C++26. `CMAKE_CXX_EXTENSIONS OFF`.
- Build type defaults to Release when none is given.
- Warnings: `-Wall -Wextra -Wshadow -Wconversion -Wsign-conversion` (MSVC: `/W4`). Keep them at zero: cast explicitly (`cond ? 1u : 0u` into an unsigned sum).
- Expose options: a `WERROR` option (off by default, on in checks), `SANITIZE` (ASan+UBSan, `-fno-sanitize-recover=all`), `COVERAGE` (`--coverage -O0`), `CCACHE` (use ccache as `CMAKE_CXX_COMPILER_LAUNCHER` when found, on by default).
- Reuse build folders. Re-running the build rebuilds only what changed.
- Compilers: run the same check with each compiler (`g++`, `clang++`); skip a missing one with exit code 2, never report it as a pass.
- Clang's sanitizer runtime may be missing; fall back to GCC for `SANITIZE`.

## Tests

- Catch2 selfchecks: one executable per module, each test case one ctest test. Wrap Catch2 behind a small header and one runner file; vendor Catch2 with its version and hash recorded.
- A bug fix needs a test that fails without the fix. Verify it by running the test on the old code.
- Use exhaustive or boundary tests where the input space is small (for example all 24-bit values).

## Mutation testing

- Mutate operators, constants and statements of one source file at a time; compile and run only the tests that link that file.
- A mutant that survives is either a missing test or an equivalent mutant. List equivalents with a reason of substance, never as a bypass. After source changes, line numbers move: remap entries with difflib over the unchanged lines, then recheck survivors.
- Cache results by a fingerprint of all inputs; reuse a result only when the fingerprint is unchanged.
- Run long jobs in the background; read the result once.

## Standard packages

Install from the OS package manager. Versions: pin them in the repo's versions file.

| Tool | Use | Ubuntu/Debian | macOS (Homebrew or Xcode) |
|---|---|---|---|
| CMake (pinned in `tools/versions.txt`, 3.23 minimum) | build, ctest, install, package export | `cmake` (or pip `cmake`) | `brew install cmake` |
| Ninja (optional) | faster generator | `ninja-build` | `brew install ninja` |
| g++ | compiler, GCC sanitizers | `g++` | Apple clang (in Xcode CLT) |
| clang++ | compiler, analyzer | `clang` | Apple clang |
| clang-format | formatting | `clang-format` | `brew install clang-format` or `xcrun clang-format` |
| clang-tidy | linting | `clang-tidy` | `brew install llvm` |
| ccache | compiler cache | `ccache` | `brew install ccache` |
| gcovr | coverage report | `gcovr` (pip) | `brew install gcovr` |
| Python 3 | scripts | `python3` | `brew install python` |
| gh | GitHub CLI (REST) | `gh` | `brew install gh` |

Test framework: Catch2, single header, vendored with its version and SHA-256 recorded in the repo.

Sanitizers: `-fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all` (GCC and Clang; Clang needs its runtime installed).

Coverage: `--coverage -O0`, then `gcovr --root <src> <build>`.

Clang-tidy config template (`.clang-tidy`):

```
Checks: >
  -*,
  bugprone-*,
  -bugprone-easily-swappable-parameters,
  -bugprone-narrowing-conversions,
  -bugprone-implicit-widening-of-multiplication-result,
  performance-*,
  -performance-enum-size,
  -performance-avoid-endl,
  clang-analyzer-*,
  cert-err33-c,
  cert-err34-c,
  misc-unused-using-decls,
  misc-unused-alias-decls
WarningsAsErrors: 'clang-analyzer-*,bugprone-*'
```

Clang-format: a `.clang-format` at the root, one style for the whole repo. Exclude vendored files.

## Lint, format, analysis

- `.clang-format` for format; check with `clang-format --dry-run --Werror`; fix with `clang-format -i`.
- `.clang-tidy`: bugprone, performance, clang-analyzer, cert-err33/34-c; warnings-as-errors only for analyzer and bugprone. Run with `CMAKE_EXPORT_COMPILE_COMMANDS=ON`, then `clang-tidy -p <build> <files>`.
- Enum size, implicit widening in test arithmetic and float loop counters: fix the loop with an integer counter.

## Review, cheapest first

Each layer runs before the next. Stop when a layer fails; fix, then rerun.

1. Diff-scoped lint: clang-tidy and clang-format on the lines the diff adds, not the whole tree. A script does it; no model, no tokens. Scanning the whole tree gives hundreds of findings in old code and buries the new ones.
2. Build with warnings as errors, then ctest. Catches regressions wherever tests exist.
3. Mutation testing on the modules where a wrong result is costly. Survivors show weak tests without any model.
4. Model review last, on the diff hunks only (changed functions plus a few lines of context, not whole files), one reviewer, lowest effort that fits. Logic and design judgment need a model; nothing above replaces it. Less diff and more tests means less model spend.

Skip a layer only when the diff cannot reach it: docs-only and pure renames need no model review.

## Checks and output

- One check script per repo, one status line on success. On failure print the last 30 lines of the log. Full output goes to a log file in a scratch directory. Never stream build output into the conversation.
- Version-pin non-OS tools (CMake, Python, formatter) in a versions file; the check fails when they differ.
- The same check must give the same result in an ephemeral container and on a local machine: pin the tool versions, use only what the repo ships, never depend on a path outside the repo. Tools that exist only on one platform (Apple clang, Xcode) are the only allowed difference, and the check must say when it skipped them.

## Install and export

- `install(TARGETS ... EXPORT ...)`, headers with `target_sources(... FILE_SET HEADERS ...)`, `install(EXPORT ... NAMESPACE ...)`, `CMakePackageConfigHelpers` for `<Name>Config.cmake` and version file.
- Consumers: `find_package(<Name> <ver> REQUIRED)`, link `<Name>::<target>`, `-DCMAKE_PREFIX_PATH=<prefix>`. Only the linked chain is built in the consumer.
- Verify: install to a prefix; build an outside project against it; build a fresh clone with `env -i` and the minimal `PATH`.

## Commits, branches, merges

- Work on a branch named for the topic. Commit and push when ready and checked.
- Small changes to the default branch: fast-forward (`git merge --ff-only`). Larger changes or risky areas: pull request, after the checks.
- Squash merge via REST when the environment refuses GraphQL-based tools: `gh api -X PUT repos/<owner>/<repo>/pulls/<n>/merge -f merge_method=squash`.
- Never force-push. If a push is rejected after a squash merge: merge the remote branch into the local one, then push.
- Commit messages: a subject in the imperative, a body with the why. No AI attribution lines.

## Pull requests

- Create with `gh api repos/<owner>/<repo>/pulls` (REST). Body: summary and test plan; follow the repo's PR template if it has one.
- Do not create a PR unless asked. After creating one: give the link and stop.
