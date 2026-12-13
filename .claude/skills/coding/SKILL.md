---
name: coding
description: "Build, test, verify, review, vendor and publish rules for repositories in Swift, C, C++ and Objective-C (with their Python and shell parts), built locally on the Mac with the repository's own build system: Xcode project, Swift package, CMake, Make, Meson or Bazel. Use whenever a task builds, tests, audits, reviews or publishes such a repository, sets one up, converts its build system, or vendors code (submodule pins, the two-week age rule and the owner-account exception: section 5). Also covers C++ development practice for CMake projects (warnings, sanitizers, clang-format and clang-tidy, Catch2, mutation testing, install and export) and the owner's submodule and fork rules. Works with or without the ECC plugin."
---
<!-- Copyright © 2026 Jaume Puig. All rights reserved. See LICENSE. -->

# Build configuration rules

These rules are generic: they name no repository and no person.

## 0. Incremental always

This rule is mandatory and outranks every shortcut below, in every repository, for every build, test and check, always. It is never optional, never skipped to save effort, and never waived by the user's silence.

1. Build incrementally: one persistent build folder per configuration (Release, each sanitizer, the analyzer) under `$SCRATCH`, reused across runs and across steps. Never delete or clean it to be sure; a rerun rebuilds only what changed. Use ccache where it is installed. A clean build only when the user asks, or when a result cannot be trusted (a toolchain or configuration change), and then say why.
2. Test incrementally: run only the tests that depend on the changed files, with the build system's filter or the tests of the changed target; never the whole suite unless the user asks. Report which tests ran and which were skipped, and why.
3. Check incrementally: format, spelling, lint and the analyzer run on the changed files, or on the changed lines, never the whole tree.
4. Long jobs (mutation, sanitizers, evaluations) cache by a fingerprint of their inputs and reuse a result when nothing changed; an interrupted job resumes.
5. A script the repository ships (a gate, a test runner) must follow the same rule. One that rebuilds from scratch on every run is reported as a defect to fix; it is not worked around by deleting build folders.

### Same checks on every platform

1. The same list of checks runs on macOS (the Xcode build) and on the portable platform (CMake, with the compilers the repository pins), in the same order and with the same thresholds: format, spelling, lint, warnings as errors, tests, sanitizers, analyzer and mutation testing. A check that a platform cannot run is reported as skipped, with the reason; never as a pass.
2. Every repository must build in both environments: Xcode on macOS and CMake on the portable platform. A repository that lacks one of them gets it as its own change. On macOS only the Xcode build runs; the CMake build is not run there as well.
3. On macOS use everything Apple provides and optimize for it: arm64, LTO, the repository's optimization level, the hardware, audio and compilation frameworks (Accelerate, CoreAudio, AudioToolbox, Metal), Xcode's analyzer and sanitizers. Using them never replaces the other checks.
4. An optimization specific to one platform sits behind a compile-time switch with a portable fallback, and a test requires both paths to give the same result (bit-exact where the repository promises bit-exact output).

## 1. Scope, precedence and definitions

Precedence, the one statement of who wins:

1. The user's message.
2. The repository's rules file (`CLAUDE.md` or `AGENTS.md`), for its own values (versions, identities, warning set, frameworks, the areas it calls high-risk) and for any narrowing of choices (for example, Apple frameworks and build only). It always governs publication: when to commit, push and merge.
3. This skill, for the verification method: which checks run, in what order, and what counts as a failure.
4. The owner's user-level `CLAUDE.md` (outside this repository; absent from a fresh clone) holds the rules shared by every language, and this skill does not restate them: where tools are installed, thermos timing and effort, test scope, CI rules.

Adapt, never convert: the skill follows the build system, test framework and layout the repository already has. It never converts one to another (CMake to Xcode, GoogleTest to XCTest, or the reverse) unless the user asks; then section 10 governs.

Entry gate, run after detection (section 2) and only for a repository this skill covers that belongs to the user's own account: if its rules file does not name this skill, report it and propose the line. The edit is committed under the repository's publication rules. Read-only tasks and repositories of other owners are exempt: report only.

Definitions:

1. Scratchpad: the session scratch directory the harness gives, written `$SCRATCH` below. Shell variables do not persist between Bash calls: put the literal path in every call. Build folders, derived data, caches, analyzer output and scratch copies all live under it, one folder per repository and configuration, reused for the session. They are not cleaned or reset unless the user asks.
2. Apple build: an Xcode project or a Swift package.
3. C family files: `.c .cc .cpp .cxx .h .hh .hpp .hxx .m .mm`.
4. Documentation-only change: only `.md` files and `docs/`. Tooling-only change: only CI configuration and editor or agent configuration. Scripts, build files and formatter or linter configurations are code: they go through their column of section 3.
5. Step: a numbered entry of section 3.

## 2. Build system and toolchain

Detection, at the repository root only (submodules and `third_party/` are not scanned), first match wins:

1. The repository's rules or README name the build commands: use those.
2. `.xcodeproj` or `.xcworkspace`: Xcode project, built and tested with `xcodebuild`, even when it contains Swift code.
3. `Package.swift`: Swift package, `swift build` and `swift test`.
4. `CMakeLists.txt`: CMake.
5. `meson.build`: Meson.
6. `BUILD` or `MODULE.bazel`: Bazel.
7. `Makefile` alone: Make.
8. `pyproject.toml` alone: a Python repository; the `audit` skill governs it.

When the root has more than one build system and the rules or README do not say which builds what, ask the user. Build files of a system the repository does not use are not added; the ones it uses are not removed. Commands for CMake, Make, Meson and Bazel are in `references/build-systems.md`.

Toolchain, every build system:

1. The latest Xcode toolchain installed (`xcode-select -p`), unless the user or the repository asks for another; its version goes in every build report.
2. C family code compiles with Apple clang and the platform SDK through `xcrun`, unless the repository's rules name another compiler.
3. Release builds target every architecture the product claims, set explicitly per configuration.
4. Product code uses only what the repository's rules allow; without such rules, the platform's compiler, linker and frameworks, no third-party compiler, codec or runtime, and no package manager for shipped code.

Flag values (how to set them per build system: `references/build-systems.md`):

1. Swift: optimized in Release, unoptimized in Debug.
2. C family: the same standard and warning set for product and tests, `-O2` in Release and at least `-O1` in test builds; warnings `-Wall -Wextra -Wshadow -Wconversion -Wsign-conversion -Werror` unless the repository's rules set another. `_LIBCPP_HARDENING_MODE` set explicitly to a mode the toolchain's `__configuration/hardening.h` defines (`_LIBCPP_HARDENING_MODE_EXTENSIVE` or `_LIBCPP_HARDENING_MODE_DEBUG`); the mode goes in the build report.
3. Warnings are errors in every language that has the flag (`SWIFT_TREAT_WARNINGS_AS_ERRORS=YES`, `GCC_TREAT_WARNINGS_AS_ERRORS=YES`, `-Werror`).
4. Existing code that does not build with this set yet: report the warnings, build with the set the repository has, and fix them only in a change the user asks for.
5. A warning in a vendored file is silenced only in the wrapper that includes it, never in the vendored source.

Apple build specifics:

1. The Swift language mode, the SDK and the deployment floor are set once, in the shared settings. Newer frameworks are weak-linked and used behind availability checks. A C++ part declares its own deployment target only if the repository's rules say so.
2. Clang modules on for C and C++ interop: `CLANG_ENABLE_MODULES=YES`.
3. A project generator (XcodeGen, Tuist) is used only when the repository already uses it.
4. Component rules (static and dynamic framework variants, aggregate target, no application target) apply when the repository's rules adopt them: `references/apple-products.md`.

## 3. Per-change pipeline

The one definition of every check. Run the steps in order; a failure in steps 1 to 7 stops the run, and a failed check is never sent to review. Documentation-only changes run step 2 only; tooling-only changes run step 2 and the steps of any script or build file they touch. Scope: the changed files on every change; the whole repository only in the release gate (section 4) or on the user's request.

Forks first (2026-12-08, explicit user request). Before any build or test of a repository that is a fork of someone else's (GitHub reports `fork: true` with a parent, through the `github` connector, or the clone has an `upstream` remote), bring the fork up to its origin, the repository it was forked from, and only then compile. `git fetch upstream` (add `upstream` from the parent's URL when it is missing; an `upstream` that points elsewhere: report it and stop). Then move the fork's default branch to `upstream/<default branch>` by fast-forward only: `git merge --ff-only` when that branch is checked out and the tree is clean, otherwise `git fetch upstream <default>:<default>`; push it to `origin` with a plain push. Never force, never rebase, never merge over the fork's own commits. A default branch that cannot fast-forward (the fork has commits of its own), a dirty tree on the default branch, or a failed push: nothing is changed, it is reported first in the build report, and the build runs on what is there. The report says which upstream commit the fork was brought to.

1. Format: the tool of the table below, as a dry run with warnings as errors, with the repository's configuration file. No configuration file: report the step as not configured (not as failed) and propose one that matches the current style, in its own change; never reformat to a style the repository does not have. Drift that predates the change in a touched file: report it and fix it in its own change.
2. Spelling: `codespell` with `.codespellrc`, on the changed sources and docs.
3. Lint: the tool of the table below.
4. Build: Release build of the changed targets (it replaces any plain debug build), with the flags of section 2.
5. Tests: the tests that depend on the changed files, filtered. A run that executes 0 tests fails (ctest `--no-tests=error`; for `swift test` and `xcodebuild`, check that the executed count is above 0). The report says which tests ran and why the rest were skipped; the whole suite runs only on the user's request.
6. Sanitizers: C family, ASan and UBSan with every report fatal (`-fno-sanitize-recover=all`), in their own build folder. Swift, ASan; ThreadSanitizer in a separate run, in its own folder, when the change touches concurrency (it cannot be combined with ASan). Command-line tools run on the reference inputs the repository's rules locate; none located: the tool runs are reported as not implemented.
7. Static analysis: the clang analyzer on the changed C family sources, with a command that exits non-zero on a diagnostic (table below), output under `$SCRATCH`. Any diagnostic fails; a reviewed exception is suppressed inline, at the site, with its reason.
8. Extra analyzers, optional, reported but not blocking: `clang-tidy -p <build folder> --checks='-*,bugprone-*,cert-*,performance-*,misc-*'` on the changed C family sources (in the release gate, the whole repository plus `modernize-*,readability-*`). A missing analyzer is reported as skipped, never as a pass.
9. Thermo-nuclear reviews, timing and effort as the owner's user-level `CLAUDE.md` states, when it is present. Both agents get the full diff and the full contents of the touched files; the user may ask for only one. ECC reviews (section 9) add to them and never replace them. Thermos not installed: reported as not available, never as a pass.
10. Fix every confirmed finding, then run steps 1 to 7 again on the touched files. An unconfirmed finding is reported as unconfirmed, never as a pass.
11. Commit, push and pull request, under the repository's publication rules and section 6.

Tools by language. Python: a Python part runs the `audit` skill's steps on the changed `.py` files in place of steps 1, 3, 5, 7 and 8 (a Python repository follows the `audit` skill alone).

| Step | C family | Swift | Shell (`.sh`, `.bash`, `.zsh`) |
|------|------|------|------|
| 1 Format | `xcrun clang-format --dry-run --Werror` (`.clang-format`) | `xcrun swift-format lint --strict` (`.swift-format`), `.swift` and `Package.swift` | `shfmt -d`, optional (note a) |
| 3 Lint | - (clang-tidy is step 8) | covered by step 1; `swiftlint` optional | `shellcheck` for sh and bash; `zsh -n` for zsh (syntax only) |
| 5 Tests | the build system's runner, filtered | same | note b |
| 6 Sanitizers | ASan + UBSan | ASan; TSan separate | - |
| 7 Analyzer | clang analyzer | - (compiler diagnostics as errors) | - (shellcheck is the analyzer) |
| 8 Extra | clang-tidy | - | - |

Notes: (a) reported as skipped when absent. (b) each changed script runs on its reference inputs in `$SCRATCH`, with its dry-run flag first when it has one; `bats` only when the repository pins it. A script that writes outside `$SCRATCH`, or to production, runs only on the user's request.

Commands for Apple builds (`<S>` the scheme, `<re>` the test filter; other build systems: `references/build-systems.md`):

| Step | Xcode project | Swift package |
|------|------|------|
| 4 Build | `xcodebuild build -scheme <S> -configuration Release -destination 'platform=macOS,arch=arm64' -derivedDataPath "$SCRATCH/derived"` | `swift build -c release --scratch-path "$SCRATCH/spm" --cache-path "$SCRATCH/spm-cache" --config-path "$SCRATCH/spm-config" --security-path "$SCRATCH/spm-security"` |
| 5 Tests | `xcodebuild test -scheme <S> -configuration Debug -destination 'platform=macOS,arch=arm64' -derivedDataPath "$SCRATCH/derived-test" -only-testing <Target>/<Class>` | `swift test --scratch-path "$SCRATCH/spm-tests" --filter '<re>'` (same cache, config and security paths) |
| 6 Sanitizers | the step 5 command with `-enableAddressSanitizer YES -enableUndefinedBehaviorSanitizer YES OTHER_CFLAGS='$(inherited) -fno-sanitize-recover=all'` and `-derivedDataPath "$SCRATCH/derived-san"`; TSan: `-enableThreadSanitizer YES`, `"$SCRATCH/derived-tsan"` | `swift test --sanitize=address --sanitize=undefined -Xcc -fno-sanitize-recover=all -Xcxx -fno-sanitize-recover=all --scratch-path "$SCRATCH/spm-san" --filter '<re>'`; TSan: `--sanitize=thread`, `"$SCRATCH/spm-tsan"` |
| 7 Analyzer | `xcodebuild analyze -scheme <S> -destination 'platform=macOS,arch=arm64' -derivedDataPath "$SCRATCH/derived"`; it exits 0 and prints `** ANALYZE SUCCEEDED **` even with a diagnostic (checked on 2026-12-08), so any analyzer `warning:` line in the log fails the step | per changed C family source: `xcrun clang++ --analyze -Xclang -analyzer-werror <the target's flags> -o "$SCRATCH/analyze/<name>.plist" <file>` |

`-destination` adds `arch=x86_64` when the product claims it; the iOS Simulator only when the repository ships an iOS target. Caches that tools write into the repository are redirected: `PYTHONPYCACHEPREFIX`, `RUFF_CACHE_DIR` and `MYPY_CACHE_DIR` under `$SCRATCH`, `pytest -o cache_dir="$SCRATCH/pytest-cache"`. A cache that cannot be redirected (`.hypothesis`) must be git-ignored; say so when it is not.

## 4. Local verification and release gate

1. Code for Apple platforms builds, tests, is analyzed and audited locally on the Mac. No hosted job builds or tests it, and none stands in for a local run. A repository's existing CI, for any platform, is left as it is and not relied on; CI rules are in the global `CLAUDE.md`.
2. Nothing is written into the repository or the home folder, except the user-local tools the global `CLAUDE.md` allows.
3. A build, a test pass or a self round-trip is not a certification or an interoperability claim; say so when reporting.

Release gate, before a release:

1. Release build of every product.
2. Steps 1 to 8 of section 3 on the whole repository, the whole test suite included.
3. Repository audit on the git index, not the working tree. It fails on: tracked material from the list of section 6; owned source files without the owner's copyright and licence lines; credential patterns (private keys, access tokens); files above the size limit the repository's rules set (none set: list the ten largest and ask); a licence file missing the texts the repository declares; test, UI-test or application targets in the index when the repository's rules keep them local; vendored files whose SHA-256 differs from the record of section 5.
4. Product audit: `references/apple-products.md` for Apple builds; for others, every declared architecture present and no dependency beyond the system libraries and the ones the repository declares.
5. Converters or tools with reference outputs: run each input, validate the output against its schema, and compare with the reference after removing volatile attributes (generated IDs, timestamps).

## 5. Vendored dependencies

1. Each vendored third-party tool is a git submodule pinned to a commit or tag. Its record (`VENDOR.md` or the repository's equivalent) holds: upstream URL, pinned commit or tag, branch, licence, and the SHA-256 of every vendored file. Licence files are recorded by git blob id.
2. Adopt an upstream commit only when it is at least two weeks old. Exception: an upstream owned by the repository owner's own account is not third-party code; the rule does not apply to it, and its pin is used as it stands.
3. Before each build or test of a repository with submodules, check every pin against its upstream: `git submodule status` and `.gitmodules` for the pins, `git ls-remote` or the GitHub connector for the newest upstream commit or release. A pin behind upstream is reported; it is not updated inside a build task.
4. A pin is updated in its own branch, with a pull request left open for the owner's confirmation. This is an exception to the global rule that merges a pull request right after it opens. Never edit a pinned tree on the default branch, and do not change vendored code in a branch that serves another task.
5. Pins change only through the submodule update, never through a resolution command in a build branch: `swift package update`, `swift package reset` and `swift package resolve` that move `Package.resolved`, CMake `FetchContent` updates and lockfile upgrades are not run for a build or test.

## 6. Publication

1. Author and committer identity, commit message format, attribution trailers and licence header text: as the repository's own rules state; not copied between repositories.
2. Visibility unchanged. Never force-push, never rewrite history.
3. Work on a branch. Stage an explicit allowlist of paths, check the owner identity and the staged paths, commit, push, and open the pull request, when the repository's rules allow it. Merge when its checks pass; with no checks, merge and report that no checks ran, unless the repository's rules say otherwise. Failing checks or conflicts: do not merge, report.
4. Never published or tracked (the one list; the audit of section 4 enforces it): research archives and evidence, private test vectors, reference binaries, media, investigation results and outputs, third-party standards documents, archives, build folders and keys.

## 7. Test design

1. Framework: the one the repository already uses (XCTest, GoogleTest, Catch2, doctest, a CTest-registered executable, pytest, bats), run by the build system's runner. No other framework is introduced unless the user asks. A repository with no tests gets XCTest for an Apple build; for any other build system, ask the user.
2. Apple builds whose rules keep tests local: the test targets are local verification sources, and the published project contains none.
3. Self-check programs (an executable with its own check macro and a `main()`): in a repository whose standard is XCTest, their results are reported as not implemented under XCTest, never as a pass. They are migrated only when the user asks: one file at a time, every case kept, the bundle run on the same reference inputs; the old program is deleted only after the bundle passes with the same counts, and with the user's confirmation. In a repository whose tests are such executables, they are the standard.
4. Every test must be able to fail: each comparison has a negative control, two deliberately different inputs that must not match.
5. Mutation check, on the user's request or for code the repository's rules mark critical, outside the commit path: one fault at a time in a scratch copy, rebuild only the mutated file, and require the block's test to fail. A surviving mutant is reported as a gap in the tests.
6. Oracle comparisons: against an independent implementation or the vendor's reference files, volatile fields (IDs, timestamps, random values) removed first; every expected difference listed by name; any other difference fails.
7. A check that is not implemented is reported as not implemented, with its reason: not a pass, and not a failure unless the repository says so.
8. A selector that matches nothing is an error, not an empty run (section 3, step 5).
9. Every run reports the counts of passed, failed, expected failures, skipped and not implemented.
10. Performance, when the repository keeps a baseline file: measured with the platform's sampling profiler, platform and configuration stated with every number; the baseline is updated only when the user asks.

## 8. Tool installation

Where a missing tool goes (user-local under `~/.local` or the scratchpad) is ruled by the global `CLAUDE.md`; the `audit` skill adds the Python details. A missing tool is reported with its install path and version.

Pinned versions are the standard. A repository's `tools/versions.txt` (or `Scripts/versions.txt`) is the single source: a tool whose version differs is installed at the exact pinned version, user-locally, never replaced by a newer one, and the pin is never lowered or edited to match the host. Where the repository ships `tools/install-pinned.sh`, run `eval "$(tools/install-pinned.sh)"` (cmake and clang-format from PyPI in a venv, python3 from uv when it offers that exact version; `--check` only reports). If a pinned version cannot be installed on the host, the gate is not passed: report the check as not verified and leave it to the Mac. A gate run with other versions is a trial and is never reported as the gate.

Swift on a Linux host (cloud session) is installed, not skipped, when a repository's checks are Swift scripts (`Scripts/CI/*.swift`, `swift` missing): download the toolchain tarball for the host from `download.swift.org` (for example `swift-6.1.2-release/ubuntu2404/swift-6.1.2-RELEASE/swift-6.1.2-RELEASE-ubuntu24.04.tar.gz`; match the distribution and architecture of `/etc/os-release` and `uname -m`) into the scratchpad, extract it there, delete the tarball and run the scripts with `<dir>/usr/bin/swift <script>`. If the proxy answers 403 for `download.swift.org`, propose that host through the environment tools (a personal environment, only that host) and do not try another host. The Linux toolchain runs only the Foundation-only scripts: Xcode builds and `CheckProducts.swift` stay on the Mac, and the report says which checks ran.

## 9. ECC plugin (optional)

Nothing here needs ECC. Check for it in the session's agent and skill lists (names starting with `ecc:`). Not installed: the commands of section 3 do the same work; report "ECC not installed" once, which is neither a skipped check nor a failure. Installed: every rule of this skill binds its agents, which follow the repository's build system (CMake steps and `ctest` only for a CMake repository) and never move it to another.

| Where | ECC agent or skill | Without ECC |
|------|------|------|
| Step 4 fails (build error) | `ecc:cpp-build-resolver` (C family, CMake), `ecc:swift-build-resolver` (Swift, Xcode, SwiftPM) | fix by hand |
| Writing tests for step 5 | `ecc:cpp-testing`, `ecc:cpp-test`, `ecc:tdd-workflow` | by hand |
| Step 9, extra review | `ecc:swift-reviewer`, `ecc:cpp-reviewer`, `ecc:python-reviewer`, `ecc:security-reviewer` | thermos alone |
| Release gate | `ecc:verification-loop`, `ecc:quality-gate` | section 4 |

Any build fixer, ECC or not, makes minimal changes and stops after three attempts at the same error; its output goes through section 3 before any commit.

## 10. Converting the build system

Only when the user asks, naming the source and the target. The procedure is in `references/conversion.md`.

## Related references

- C++ development practice for CMake projects (build options, sanitizers, tests, mutation testing, install and export, standard packages): `references/cpp-dev.md`. Its evals are in `evals/cpp-dev/`.
- Submodules and vendored code under the owner's forks (pins, fetching, moving a pin, backups): `references/submodules.md`; it complements section 5.
