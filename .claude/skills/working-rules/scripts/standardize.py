#!/usr/bin/env python3
# Copyright © 2026 Jaume Puig.
"""Brings a repository to the owner's standard setup, idempotently. Never commits.

  standardize.py [--check] [--copy] [--skip links,settings,gitignore,hooks,plugins] [<repository root>]

links      .claude/skills and .claude/agents link to Vendor/Processors-and-Matters (skipped in that repository itself).
           With --copy, the skills coding and working-rules are copied from the repository this script belongs to
           instead (without evals), and refreshed when they differ; no submodule is needed
settings   .claude/settings.json: the thermos marketplace and plugin, and the SessionStart setup hook
gitignore  .gitignore lets .claude/skills, .claude/agents and .claude/settings.json through
plugins    the thermos plugin is installed (claude plugin list); if not, the marketplace is added and the plugin
           installed with --scope project. Without the claude CLI, or if the install fails, it is a conflict
hooks      a commit-msg hook (message and author) in the hooks folder, and core.hooksPath pointing at it

--check only reports what would change (exit 1 when something would). A real file or folder where a link belongs
is reported as a conflict and never replaced.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

SUBMODULE = "Vendor/Processors-and-Matters"
SKILLS = ["coding", "working-rules", "thermos", "thermo-nuclear-review", "thermo-nuclear-code-quality-review"]
AGENTS = ["thermo-nuclear-code-quality-review-subagent.md", "thermo-nuclear-review-subagent.md"]
MARKETPLACE = {"thermos-claude-plugin": {"source": {"source": "github", "repo": "LayZeeDK/thermos-claude-plugin"}}}
PLUGIN = {"thermos@thermos-claude-plugin": True}
SCRIPT_ROOT = Path(__file__).resolve().parents[4]
ASSETS = Path(__file__).resolve().parent.parent / "assets"
COPIED = ["coding", "working-rules"]
changes, conflicts = [], []


def note(text):
    changes.append(text)


def link(root, check, directory, names, source):
    for name in names:
        target = os.path.relpath(root / SUBMODULE / source / name, root / directory)
        path = root / directory / name
        if path.is_symlink() and os.readlink(path) == target:
            continue
        if path.exists() or path.is_symlink():
            if not path.is_symlink():
                conflicts.append(f"{directory}/{name} is a real file or folder, not replaced")
                continue
            if not check:
                path.unlink()
        note(f"link {directory}/{name}")
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.symlink_to(target)


def tree(path):
    return {str(f.relative_to(path)): f.read_bytes() for f in sorted(path.rglob("*"))
            if f.is_file() and "evals" not in f.relative_to(path).parts and "__pycache__" not in f.parts}


def copy(root, check):
    for name in COPIED:
        src = SCRIPT_ROOT / ".claude/skills" / name
        dst = root / ".claude/skills" / name
        if dst.is_symlink():
            conflicts.append(f".claude/skills/{name} is a link, not replaced by a copy")
            continue
        if dst.is_dir() and tree(src) == tree(dst):
            continue
        note(f"copy .claude/skills/{name}")
        if not check:
            if dst.is_dir():
                shutil.rmtree(dst)
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("evals", "__pycache__"))


def settings(root, check):
    path = root / ".claude" / "settings.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    before = json.dumps(data, sort_keys=True)
    data.setdefault("extraKnownMarketplaces", {}).update(MARKETPLACE)
    data.setdefault("enabledPlugins", {}).update(PLUGIN)
    for setup in ("Scripts/setup-hooks.sh", "tools/setup.sh"):
        if (root / setup).exists():
            command = f'"$CLAUDE_PROJECT_DIR"/{setup}'
            groups = data.setdefault("hooks", {}).setdefault("SessionStart", [])
            if not any(h.get("command") == command for g in groups for h in g.get("hooks", [])):
                groups.append({"hooks": [{"type": "command", "command": command}]})
            break
    if json.dumps(data, sort_keys=True) != before:
        note("update .claude/settings.json")
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, indent=2) + "\n")


def gitignore(root, check):
    path = root / ".gitignore"
    lines = path.read_text().splitlines() if path.exists() else []
    if "/.claude/" not in lines and "/.claude/*" not in lines:
        wanted = ["/.claude/settings.local.json"]
        new = lines + [w for w in wanted if w not in lines]
    else:
        block = ["/.claude/*", "!/.claude/skills/", "!/.claude/agents/", "!/.claude/settings.json"]
        new = []
        for line in lines:
            if line in ("/.claude/", "/.claude/*"):
                new += [b for b in block if b not in new]
            elif line not in block:
                new.append(line)
    if new != lines:
        note("update .gitignore")
        if not check:
            path.write_text("\n".join(new) + "\n")


def hooks(root, check):
    folder = next((f for f in ("Scripts/hooks", "tools/hooks") if (root / f).is_dir()), None)
    if folder is None:
        folder = "Scripts/hooks" if (root / "Scripts").is_dir() else "tools/hooks"
    path = root / folder / "commit-msg"
    if not path.exists():
        note(f"add {folder}/commit-msg")
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ASSETS / "commit-msg", path)
            path.chmod(0o755)
    current = subprocess.run(["git", "-C", str(root), "config", "--get", "core.hooksPath"], capture_output=True, text=True).stdout.strip()
    if current != folder:
        note(f"git config core.hooksPath {folder}")
        if not check:
            subprocess.run(["git", "-C", str(root), "config", "core.hooksPath", folder], check=True)


def plugins(root, check):
    name = next(iter(PLUGIN))
    if shutil.which("claude") is None:
        conflicts.append(f"claude CLI not found: install {name} by hand")
        return
    listed = subprocess.run(["claude", "plugin", "list", "--json"], cwd=root, capture_output=True, text=True)
    try:
        installed = {p.get("id") for p in json.loads(listed.stdout)}
    except ValueError:
        installed = set()
    if name in installed:
        return
    note(f"install plugin {name} (scope project)")
    if check:
        return
    repo = MARKETPLACE["thermos-claude-plugin"]["source"]["repo"]
    for command in (["marketplace", "add", repo], ["install", name, "--scope", "project"]):
        result = subprocess.run(["claude", "plugin", *command], cwd=root, capture_output=True, text=True)
        if result.returncode != 0 and command[0] == "install":
            changes.pop()
            conflicts.append(f"plugin install failed: {(result.stderr or result.stdout).strip()[:200]}")
            return


def main(argv):
    check = "--check" in argv
    copying = "--copy" in argv
    skip = set()
    rest = []
    it = iter(argv)
    for a in it:
        if a == "--skip":
            skip = set(next(it, "").split(","))
        elif a not in ("--check", "--copy"):
            rest.append(a)
    root = Path(rest[0] if rest else ".").resolve()
    if not (root / ".git").exists():
        print(f"{root} is not a git repository", file=sys.stderr)
        return 2
    own = root == SCRIPT_ROOT
    if "links" not in skip and not own:
        if copying:
            copy(root, check)
        elif not (root / SUBMODULE / ".claude/skills").is_dir():
            conflicts.append(f"{SUBMODULE} is not checked out: skills not linked")
        else:
            link(root, check, ".claude/skills", SKILLS, ".claude/skills")
            link(root, check, ".claude/agents", AGENTS, ".claude/agents")
    if "settings" not in skip:
        settings(root, check)
    if "gitignore" not in skip:
        gitignore(root, check)
    if "hooks" not in skip:
        hooks(root, check)
    if "plugins" not in skip:
        plugins(root, check)
    for line in changes:
        print(("would " if check else "done: ") + line)
    for line in conflicts:
        print("conflict: " + line)
    if not changes and not conflicts:
        print("already standard")
    return 1 if (check and changes) or conflicts else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
