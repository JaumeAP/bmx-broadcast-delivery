<!-- Copyright © 2026 Jaume Puig. All rights reserved. See LICENSE. -->
# Apple build: components and product audit

For Xcode projects (and, where it applies, Swift packages) whose rules adopt these components. A repository with another layout keeps it.

## Components

1. A product that ships as a framework is built in one static and one dynamic variant from the same sources. Dynamic variants have their own module names and install names under `@rpath`. Command-line tools link only the static variants.
2. No application target. User interfaces live inside a command-line tool.
3. One aggregate target builds every shipped product; each product also has its own scheme.
4. Vendored third-party tools are git submodules pinned to a commit (`SKILL.md` section 5); the aggregate target does not build them.

## Product audit (release gate, `SKILL.md` section 4)

On the built products:

1. Every architecture the product declares is present (`lipo -archs`).
2. Mach-O types: a static library is an `ar` archive, a dynamic framework is `MH_DYLIB`, a command-line tool is `MH_EXECUTE` (`otool -hv`).
3. Install names under `@rpath` for dynamic variants (`otool -D`), and no absolute path to a build folder in any load command (`otool -L`).
4. Deployment floor as the shared settings set it (`vtool -show-build`, or `LC_BUILD_VERSION` in `otool -l`).
5. Frameworks newer than the floor are weak-linked (`LC_LOAD_WEAK_DYLIB` in `otool -l`).
6. No dependency outside the platform's system libraries and the ones the repository declares.
