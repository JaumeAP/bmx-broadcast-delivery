<!-- Copyright © 2026 Jaume Puig. All rights reserved. See LICENSE. -->
# Submodule and vendoring rules

- A submodule is a URL plus a commit. The commit is the pin; record it in the repository's documentation when it is a reference oracle.
- Third-party submodules point to the owner's public fork under `PeopleFactory`, not to the upstream project, so the code survives if upstream disappears. Update the fork with "Sync fork" on GitHub, then move the pin.
- Keep each fork identical to upstream (no extra commits). Procedure files belong in the superproject, not in the fork.
- Fetch shallow (`shallow = true`, one commit deep). Fresh clone: the repository's own fetch script, or `git submodule update --init --depth 1`.
- Before moving a pin: confirm the new commit exists on the fork's remote, diff the files the build reads between the old and the new pin, and run the repository's full build and checks. Move the pin without checking the submodule out with `git update-index --cacheinfo 160000,<sha>,<path>`.
- Never edit files inside a submodule from the superproject. A fix goes upstream or into the owner's repository that is the submodule, then the pin moves.
- Vendored single files (for example a table extracted at build time) record the upstream commit and blob id in a `VENDOR.md`, and the build verifies the blob id.
- A pin must stay reachable from a branch of its repository. Do not delete the branch that holds a pinned commit.
