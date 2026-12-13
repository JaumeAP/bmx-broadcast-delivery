<!-- Copyright © 2026 Jaume Puig. All rights reserved. See LICENSE. -->
# Build systems other than Apple's

Commands for steps 4 to 8 of `SKILL.md` section 3 when the repository builds with CMake, Make, Meson or Bazel. `$SCRATCH` is the literal scratchpad path; put it in every Bash call. A missing build tool is reported with its install path and version.

## CMake

Compiler lines, on every configure (unless the repository's rules name another compiler):

```
-DCMAKE_C_COMPILER="$(xcrun -f clang)" -DCMAKE_CXX_COMPILER="$(xcrun -f clang++)" -DCMAKE_OSX_SYSROOT="$(xcrun --show-sdk-path)"
```

The generator is the one the repository uses or documents (its `CMakePresets.json` presets when it has them); otherwise CMake's default. Options and flags go on the configure line or through presets and cache variables; `CMakeLists.txt` is not edited to add them unless the user asks. Architectures: `-DCMAKE_OSX_ARCHITECTURES="arm64"` (plus `x86_64` when the product claims it). Warnings as errors: `-DCMAKE_COMPILE_WARNING_AS_ERROR=ON` (CMake 3.24 and later).

Single-config generators (Makefiles, Ninja) use `-DCMAKE_BUILD_TYPE`; multi-config generators (Xcode, Ninja Multi-Config) ignore it and need `--config` on the build and `-C` on `ctest`. The commands below carry both, which is harmless for either kind.

| Step | Command |
|------|------|
| Configure (Release) | `cmake -S . -B "$SCRATCH/cmake-release" -DCMAKE_BUILD_TYPE=Release -DCMAKE_EXPORT_COMPILE_COMMANDS=ON <compiler lines> <the repository's options>` |
| 4 Build | `cmake --build "$SCRATCH/cmake-release" --config Release --target <changed targets>` |
| 5 Tests | `ctest --test-dir "$SCRATCH/cmake-release" -C Release -R '<re>' --no-tests=error --output-on-failure` |
| 6 Sanitizers, configure | `cmake -S . -B "$SCRATCH/cmake-san" -DCMAKE_BUILD_TYPE=RelWithDebInfo -DCMAKE_EXPORT_COMPILE_COMMANDS=ON <compiler lines> <the repository's options> -DCMAKE_C_FLAGS="<the repository's C flags> -fsanitize=address,undefined -fno-sanitize-recover=all" -DCMAKE_CXX_FLAGS="<the repository's C++ flags> -fsanitize=address,undefined -fno-sanitize-recover=all" -DCMAKE_EXE_LINKER_FLAGS="-fsanitize=address,undefined" -DCMAKE_SHARED_LINKER_FLAGS="-fsanitize=address,undefined"` |
| 6 Sanitizers, run | `cmake --build "$SCRATCH/cmake-san" --config RelWithDebInfo --target <changed targets>`, then `ctest --test-dir "$SCRATCH/cmake-san" -C RelWithDebInfo -R '<re>' --no-tests=error --output-on-failure` |
| 7 Analyzer | per changed C family source, with its flags from `"$SCRATCH/cmake-release/compile_commands.json"`: `xcrun clang++ --analyze -Xclang -analyzer-werror <flags> -o "$SCRATCH/analyze/<name>.plist" <file>`; or `clang-tidy -p "$SCRATCH/cmake-release" --checks='-*,clang-analyzer-*' --warnings-as-errors='*' <files>` |
| 8 Extra | `clang-tidy -p "$SCRATCH/cmake-release" --checks='-*,bugprone-*,cert-*,performance-*,misc-*' <files>` |

`<the repository's C flags>` and `<the repository's C++ flags>` carry the warning and hardening flags of `SKILL.md` section 2 that the repository passes on its configure line, so the sanitizer build keeps them: `CMAKE_<LANG>_FLAGS` given on the command line replaces the cached value.

## Make

Use the repository's documented targets. Outputs go under `$SCRATCH` where the Makefile supports it (`make O="$SCRATCH/make"` or `BUILD_DIR="$SCRATCH/make"`); otherwise build in a scratch copy of the repository (`$SCRATCH/copy-<repo>`), never in the working tree. Flags go through the variables the Makefile reads (`CFLAGS`, `CXXFLAGS`, `LDFLAGS`), with `CC="$(xcrun -f clang)" CXX="$(xcrun -f clang++)"`. Tests: the repository's test target with its filter variable, if any; with no filter support, run the target and say so. Analyzer: generate `compile_commands.json` with the repository's tool if it has one; otherwise analyze each changed file with the flags `make -n` prints.

## Meson

| Step | Command |
|------|------|
| Configure | `CC="$(xcrun -f clang)" CXX="$(xcrun -f clang++)" meson setup "$SCRATCH/meson" --buildtype=release <the repository's options>` |
| 4 Build | `meson compile -C "$SCRATCH/meson" <changed targets>` |
| 5 Tests | `meson test -C "$SCRATCH/meson" <test names>`; 0 tests run is a failure |
| 6 Sanitizers | `meson setup "$SCRATCH/meson-san" -Db_sanitize=address,undefined -Dc_args=-fno-sanitize-recover=all -Dcpp_args=-fno-sanitize-recover=all <the repository's options>`, then compile and test as above in that folder |
| 7 Analyzer | with `"$SCRATCH/meson/compile_commands.json"`, as in the CMake row |

Checked against Meson 1.12.1 (user-local, `~/.local/bin/meson`): `setup --buildtype` and `-D option=value`, `compile -C`, `test -C` exist as written.

## Bazel

Outputs under `$SCRATCH`: `bazel --output_base="$SCRATCH/bazel-out" build --symlink_prefix="$SCRATCH/bazel-" <targets>`; tests `bazel --output_base="$SCRATCH/bazel-out" test --symlink_prefix="$SCRATCH/bazel-" <test targets>`. Sanitizers through the repository's configs (`--config=asan`) when it defines them, otherwise `--copt=-fsanitize=address,undefined --copt=-fno-sanitize-recover=all --linkopt=-fsanitize=address,undefined`. Without `--symlink_prefix`, Bazel writes `bazel-*` links into the workspace. Bazel was not installed when this was written; check the flags before the first use.
