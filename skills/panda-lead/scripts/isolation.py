"""Optional, read-only Git checks for one explicitly coordinated batch.

The owner serializes calls and Git mutations, supplies trusted worker identities,
child handles and current grants, and retains the ledger through retries. This
helper neither authenticates the caller nor executes worker-supplied commands.
Lost ledger or uncertain ownership means stop and retain the worktrees.
"""

import hashlib
import os
import subprocess
from pathlib import Path
from typing import NamedTuple


class Attempt(NamedTuple):
    unit: str
    attempt: int
    worker: str
    base: str
    branch: str
    tree: Path
    review: bool


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def git(tree, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(
        ["git", "--no-optional-locks", "--no-replace-objects", *args],
        cwd=tree, env=env, capture_output=True, timeout=15,
    )
    require(result.returncode == 0, "cannot verify Git state")
    return result.stdout


def rev(tree):
    return git(tree, "rev-parse", "--verify", "HEAD").decode().strip()


def visible_index(tree):
    flags = git(tree, "ls-files", "-v", "-z").split(b"\0")
    require(all(not f or f.startswith(b"H ") for f in flags), "unverified index flags")


def clean(tree):
    visible_index(tree)
    return not git(tree, "status", "--porcelain=v1", "--ignored", "--untracked-files=all",
                   "--ignore-submodules=none")


def identity(tree):
    require(tree.resolve(strict=True) == tree, "aliased worktree")
    top = git(tree, "rev-parse", "--show-toplevel").decode().rstrip("\n")
    require(Path(top) == tree, "wrong worktree root")
    admin = Path(git(tree, "rev-parse", "--absolute-git-dir").decode().rstrip("\n"))
    for marker in ("locked", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD",
                   "rebase-apply", "rebase-merge", "sequencer", "index.lock"):
        require(not (admin / marker).exists(), "busy worktree")
    return tree.stat().st_ino, admin, admin.stat().st_ino, git(tree, "symbolic-ref", "HEAD")


def pending(tree):
    """Only support tracked edits with no additional or ignored files."""
    visible_index(tree)
    # A gitlink's dirty marker cannot distinguish different nested edits.
    state = git(tree, "status", "--porcelain=v2", "-z", "--ignored", "--untracked-files=all",
                "--ignore-submodules=none", "--no-renames")
    for row in state.split(b"\0"):
        if row:
            require(row.startswith(b"1 ") and row.split(b" ", 3)[2] == b"N...",
                    "unverified files or nested changes")
    if not state:
        return None
    proof = hashlib.sha256(state)
    for side in ((), ("--cached",)):
        proof.update(git(tree, "diff", "--binary", "--no-ext-diff", "--no-textconv", *side))
    return proof.hexdigest()


def overlaps(left, right):
    a, b = left.casefold() + "/", right.casefold() + "/"
    return a.startswith(b) or b.startswith(a)


class Batch:
    """The caller creates a fresh worktree between reserve and start."""

    def __init__(self, owner, base, *, prior_workers=()):
        self.owner, self.base = owner, base
        self.origin = identity(owner)
        self.prior_workers = set(prior_workers)
        self.records = {}
        self._pinned()

    def _pinned(self):
        require(identity(self.owner) == self.origin and rev(self.owner) == self.base, "base moved")

    def reserve(self, unit, worker, tree, branch, *, authorized, review=False):
        require(authorized is True and type(review) is bool, "dispatch denied")
        require(all(isinstance(s, str) and s.strip() == s and s for s in (unit, worker, branch)),
                "missing identity")
        self._pinned()
        require(worker not in self.records and worker not in self.prior_workers,
                "worker already used")
        require(tree.is_absolute() and tree.resolve() == tree and not tree.exists()
                and not tree.is_symlink() and not tree.is_relative_to(self.owner), "unsafe destination")
        for row in git(self.owner, "worktree", "list", "--porcelain", "-z").split(b"\0"):
            if row.startswith(b"worktree "):
                path = Path(os.fsdecode(row[9:]))
                require(not tree.is_relative_to(path) and not path.is_relative_to(tree),
                        "registered worktree")
        require(git(self.owner, "check-ref-format", "--branch", branch) == (branch + "\n").encode(),
                "branch alias")
        refs = git(self.owner, "for-each-ref", "--format=%(refname)", "refs/heads")
        require(not any(overlaps("refs/heads/" + branch, os.fsdecode(ref))
                        for ref in refs.splitlines()), "branch occupied")
        number = 1
        for item in self.records.values():
            prior = item["assignment"]
            require(not overlaps(prior.branch, branch) and not overlaps(str(prior.tree), str(tree)),
                    "shared reservation")
            if prior.unit == unit:
                require(item["state"] in ("passed", "failed", "cancelled"), "unit in flight")
                child = item.get("process")
                require(child is None or child.poll() is not None, "prior process still running")
                number += 1
        job = Attempt(unit, number, worker, self.base, branch, tree, review)
        self.records[worker] = dict(assignment=job, state="reserved")
        return job

    def _record(self, job, *states):
        record = self.records.get(job.worker)
        require(record and record["assignment"] == job and record["state"] in states, "wrong attempt")
        return record

    def start(self, job, *, authorized):
        require(authorized is True, "dispatch denied")
        self._pinned()
        record = self._record(job, "reserved")
        stamp = identity(job.tree)
        require(stamp[3] == ("refs/heads/" + job.branch + "\n").encode(), "wrong branch")
        require(stamp[1] != self.origin[1], "shared Git administration")
        common = ("rev-parse", "--path-format=absolute", "--git-common-dir")
        require(git(job.tree, *common) == git(self.owner, *common), "foreign repository")
        require(rev(job.tree) == self.base and clean(job.tree), "wrong or dirty start")
        record.update(state="running", stamp=stamp)

    def track(self, job, process):
        """Bind a child handle supplied by the trusted launcher, never a bare PID."""
        record = self._record(job, "running")
        require(isinstance(process, subprocess.Popen) and process.poll() is None, "not live")
        require(not any(r.get("process") is process for r in self.records.values()), "shared child")
        require("process" not in record, "process already bound")
        record["process"] = process

    def pause(self, job, *, reason, necessary):
        record = self._record(job, "running")
        require(not job.review and necessary is True and isinstance(reason, str) and reason.strip(),
                "fresh worker required")
        self._pinned()
        require(identity(job.tree) == record["stamp"], "tree changed")
        edits = pending(job.tree)
        process = record.get("process")
        if process is not None:
            require(process.poll() is None, "not live")
        require(edits or process is not None, "no expensive live state")
        record.update(state="paused", reason=reason, edits=edits, head=rev(job.tree))

    def resume(self, job, *, authorized):
        require(authorized is True, "resume denied")
        self._pinned()
        record = self._record(job, "paused")
        require(identity(job.tree) == record["stamp"] and rev(job.tree) == record["head"]
                and pending(job.tree) == record["edits"], "stale work")
        process = record.get("process")
        require(process is None or process.poll() is None, "expired process")
        record["state"] = "running"

    def finish(self, job, result):
        record = self._record(job, "running", "paused", "reserved")
        require(record["state"] != "reserved" or result == "cancelled", "not started")
        require(result in ("passed", "failed", "cancelled"), "unknown result")
        if result == "passed":
            self._pinned()
            process = record.get("process")
            require(process is None or process.poll() is not None, "live process")
            require(record["state"] == "running" and identity(job.tree) == record["stamp"]
                    and clean(job.tree), "unverified delivery")
            head = rev(job.tree)
            git(job.tree, "merge-base", "--is-ancestor", self.base, head)
            require(not job.review or head == self.base, "reviewer changed revision")
            record["tip"] = head
        record["state"] = result
        return record.get("tip")

    def delivery(self, job):
        record = self._record(job, "passed")
        require(identity(job.tree) == record["stamp"] and rev(job.tree) == record["tip"]
                and clean(job.tree), "retain changed worktree")
        return record["tip"]

    def check_join(self, jobs):
        """Recheck the pin and return exact tips for an isolated integration trial."""
        self._pinned()
        require(jobs and len({j.unit for j in jobs}) == len(jobs), "ambiguous batch")
        return [self.delivery(job) for job in jobs]

    def check_cleanup(self, job, verified_revision, *, authorized, stopped):
        """Recheck immediately before separately authorized, non-forced removal."""
        require(authorized is True and stopped is True, "retain live or unauthorized tree")
        record = self._record(job, "passed")
        process = record.get("process")
        require(process is None or process.poll() is not None, "live process")
        require(identity(self.owner) == self.origin and rev(self.owner) == verified_revision,
                "stale integration proof")
        git(self.owner, "merge-base", "--is-ancestor", self.delivery(job), verified_revision)
