"""Read-only comparison immediately before a separately authorized commit."""

import os
import re
import subprocess


PATCH = ("--binary", "--full-index", "--no-color", "--no-ext-diff", "--no-textconv",
         "--no-renames", "--no-relative", "--ignore-submodules=none")


def verify_index(root, *, base, reviewed, tree):
    """Require the inspected parent, complete reviewed patch bytes and staged tree.

    The caller supplies immutable pins from inspection, never from this recheck.
    Use a repository with an existing HEAD. Propagate Git errors and stop on drift.
    """
    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
            cwd=root, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))

    if not isinstance(reviewed, bytes) or not reviewed:
        raise ValueError("empty reviewed patch")
    if not all(isinstance(oid, str) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", oid)
               for oid in (base, tree)):
        raise ValueError("expected full object IDs")
    if git("cat-file", "-t", tree) != b"tree\n" or git("ls-files", "--unmerged", "-z"):
        raise ValueError("invalid or unresolved index")
    if git("diff", "--cached", *PATCH, base, "--") != reviewed:
        raise ValueError("staged patch differs from review")
    if git("diff", "--cached", *PATCH, tree, "--"):
        raise ValueError("staged tree changed")
    if git("rev-parse", "--verify", "HEAD").strip().decode() != base:
        raise ValueError("commit parent changed")
