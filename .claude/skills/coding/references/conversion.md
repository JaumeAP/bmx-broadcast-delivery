<!-- Copyright © 2026 Jaume Puig. All rights reserved. See LICENSE. -->
# Converting a repository to another build system

Only when the user asks, naming the source and the target (for example CMake to Apple build, Swift package to Xcode project, or the reverse). Never as a side effect of another task.

1. Branch and scope: the conversion is its own branch and pull request; no other change rides with it. Commits follow the repository's publication rules.
2. Baseline first, with the current system: the release build, the sanitizers and the whole test suite. The whole suite needs the user's explicit request: ask once, through the menu, before running it. Record the counts (`SKILL.md` section 7) and the list of built products.
3. Inventory what the current build files carry: targets and products, sources per target, include paths, defines, compiler flags and warnings, the hardening mode, architectures and deployment floor, linked libraries and frameworks, generated files, install rules, test registration, options and presets. Each item is carried over, or listed as dropped with its reason; nothing is dropped silently.
4. Write the target system's files: `Package.swift` or the Xcode project for an Apple build, `CMakeLists.txt` (and `CMakePresets.json` when the repository uses presets) for CMake, carrying the values of `SKILL.md` section 2. A project generator is introduced only if the user asks.
5. Tests: the framework stays unless the user asks to convert it too. If converted (GoogleTest to XCTest, for example), migrate one file at a time, keep every case, and require the same counts.
6. Verify before removing anything: both systems side by side, in separate scratch build folders. The new one must build the same products and pass the same tests with the same counts, sanitizers included. Any difference is fixed, or accepted by the user by name.
7. Remove the old system's files only after step 6 passes, listing them and with the user's confirmation for each deletion.
8. Update everything that names the old system: the repository's `CLAUDE.md` or `AGENTS.md`, the README, scripts, `.gitignore`, CI for other platforms (left untriggered), and the setup that feeds the analyzers (`compile_commands.json` for clang-tidy).
9. Then the per-change pipeline of `SKILL.md` section 3 on the whole change, before the commit; the thermos reviews take the effort the owner's user-level `CLAUDE.md` gives a change across the whole repository.
