#!/bin/bash
# Copyright © 2026 Jaume Puig.
#
# Idempotent session setup: points git at tools/hooks. Run at session start (.claude/settings.json).
# Prints one line (the error goes to stderr) and always exits 0.
root=$(cd "$(dirname "$0")/.." && pwd)
cd "${root}" || exit 0
if git config core.hooksPath tools/hooks; then
    echo "setup-hooks: ok"
else
    echo "setup-hooks: could not set core.hooksPath" >&2
fi
exit 0
