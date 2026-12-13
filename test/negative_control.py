#!/usr/bin/env python3
# Copyright © 2026 Jaume Puig. All rights reserved.
"""Negative control: proves that the tests of a source file can fail (item 4 of TEST_DESIGN.md).

    negative_control.py FILE OLD NEW --command CMD [--expect REGEX] [--repo DIR]

FILE is a tracked file of the repository whose working copy equals HEAD (an untracked or ignored file, or one with
uncommitted changes, is refused: the control would not test what the user has). OLD is one exact whole line of it (it must
occur exactly once), NEW replaces that line: a deliberate fault. The fault goes into a temporary git worktree of HEAD, never
into the user's working tree: the script runs CMD there (from the worktree root) and requires the run to FAIL with exit 1.
--expect is a regular expression that must appear in the output, so a build error is not taken for a failing test; without
it any exit 1 counts. SIGINT, SIGTERM and SIGHUP kill the running command first; the worktree is removed in every case.

Pass (exit 0) means the tests caught the fault. Exit 1: the tests still pass (they cannot see the fault), the run did not
fail with exit 1, the output does not match --expect, the run was interrupted or the fault could not be applied.
Standalone copy of the build-rules negative_control.py: the --only mode (build_test.py) is not kept.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile

SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)
TIMEOUT = 1800  # seconds


class Interrupted(Exception):
    def __init__(self, number):
        super().__init__(f"interrupted by signal {number}")
        self.number = number


def git(repo, *args):
    """Runs git in repo. Returns (exit code, stdout)."""
    done = subprocess.run(["git", "-C", repo, *args], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                          check=False)
    return done.returncode, done.stdout


def apply_fault(text, old, new):
    """Replaces the one line equal to `old` by `new`. Raises ValueError unless it occurs exactly once."""
    lines = text.split("\n")
    hits = [index for index, line in enumerate(lines) if line == old]
    if len(hits) != 1:
        raise ValueError(f"the line to replace occurs {len(hits)} times in the file, it must occur exactly once")
    if old == new:
        raise ValueError("the replacement equals the original line: no fault")
    lines[hits[0]] = new
    return "\n".join(lines)


def run_child(command, cwd, holder):
    """Runs the command in its own process group, so a signal can kill the whole build. Returns (code, output)."""
    child = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             errors="replace", stdin=subprocess.DEVNULL, start_new_session=True)
    holder.append(child)
    try:
        output = child.communicate(timeout=TIMEOUT)[0]
    except subprocess.TimeoutExpired:
        kill_child(holder)
        return 124, child.communicate()[0]
    return child.returncode, output


def kill_child(holder):
    for child in holder:
        if child.poll() is None:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except OSError:
                child.kill()
            child.wait()


def negative_control(repo, relative, old, new, command, expect=None):
    """Returns (ok, message). The user's tree is never written."""
    if git(repo, "ls-files", "--error-unmatch", "--", relative)[0] != 0:
        return False, f"{relative} is not tracked by git (untracked or ignored): a negative control needs a tracked file"
    if git(repo, "diff", "--quiet", "HEAD", "--", relative)[0] != 0:
        return False, f"{relative} has uncommitted changes: commit or stash them first"
    sha = git(repo, "rev-parse", "HEAD")[1].strip()
    parent = tempfile.mkdtemp(prefix="negative-control-")
    tree = os.path.join(parent, "tree")
    holder, interrupted, code, output = [], None, 0, ""

    def on_signal(number, _frame):
        kill_child(holder)
        raise Interrupted(number)

    previous = {number: signal.signal(number, on_signal) for number in SIGNALS}
    try:
        if git(repo, "worktree", "add", "--detach", tree, sha)[0] != 0:
            return False, "could not create the temporary worktree"
        path = os.path.join(tree, relative)
        with open(path, "rb") as handle:
            faulty = apply_fault(handle.read().decode("utf-8"), old, new)
        with open(path, "wb") as handle:
            handle.write(faulty.encode("utf-8"))
        code, output = run_child(command, tree, holder)
    except Interrupted as error:
        interrupted = error
    finally:
        signal.pthread_sigmask(signal.SIG_BLOCK, SIGNALS)
        try:
            kill_child(holder)
            git(repo, "worktree", "remove", "--force", tree)
            shutil.rmtree(parent, ignore_errors=True)
            git(repo, "worktree", "prune")
        finally:
            for number, handler in previous.items():
                signal.signal(number, handler)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, SIGNALS)  # a pending signal now takes its original action
    if interrupted:
        return False, f"{interrupted}; the temporary worktree is removed"
    if code == 0:
        return False, "the tests PASS with the fault: they cannot see it"
    if code != 1:  # 1 is a test failure; 2, 64, 124, 127 and a signal death (negative) are a run that did not test
        return False, f"the run exited {code}, not with a test failure (exit 1): not proven to be a test failure"
    if expect and not re.search(expect, output):
        return False, f"the run failed, but its output does not match {expect!r}: not proven to be a test failure"
    return True, "the tests caught the fault (the run failed as required); your working tree was not touched"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Apply a deliberate fault, require the tests to fail, discard the worktree.")
    parser.add_argument("file")
    parser.add_argument("old")
    parser.add_argument("new")
    parser.add_argument("--command", required=True, help="the build-and-run command, as one string")
    parser.add_argument("--expect", default=None)
    parser.add_argument("--repo", default=".")
    args = parser.parse_args(argv)
    repo = os.path.abspath(args.repo)
    relative = os.path.relpath(os.path.abspath(os.path.join(repo, args.file)), repo)
    try:
        ok, message = negative_control(repo, relative, args.old, args.new, shlex.split(args.command), args.expect)
    except ValueError as error:
        ok, message = False, str(error)
    print(f"negative_control: {message}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
