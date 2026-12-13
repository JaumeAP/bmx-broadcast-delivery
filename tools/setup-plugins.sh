#!/bin/bash
# Copyright © 2026 Jaume Puig.
#
# Idempotent session setup: points git at tools/hooks. Run at session start (.claude/settings.json).
# Prints one line and always exits 0.
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root" || exit 0
git config core.hooksPath tools/hooks 2>/dev/null
echo "setup-plugins: ok"
exit 0
