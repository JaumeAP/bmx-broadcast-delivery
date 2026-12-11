#!/bin/bash
# Copyright © 2026 Jaume Puig.
#
# Idempotent session setup: adds the jaumeap marketplace, then installs build-rules and session-rules at user scope
# when they are not installed. Run at session start (.claude/settings.json). Prints one line and always exits 0.
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root" || exit 0
git config core.hooksPath tools/hooks 2>/dev/null
plugins=
if command -v claude >/dev/null 2>&1; then
    installed=$(cat "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/plugins/installed_plugins.json" 2>/dev/null)
    for plugin in build-rules session-rules; do
        case $installed in *"\"$plugin@jaumeap\""*) continue ;; esac
        claude plugin marketplace add JaumeAP/claude-plugins >/dev/null 2>&1
        claude plugin install "$plugin@jaumeap" --scope user >/dev/null 2>&1 || plugins="$plugins $plugin-not-installed"
    done
fi
echo "setup-plugins: ok${plugins:+,$plugins}"
exit 0
