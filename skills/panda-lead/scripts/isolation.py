"""Optional, read-only Git checks for one explicitly coordinated batch.

The owner serializes calls and Git mutations, supplies trusted worker identities,
child handles and current grants, and retains the ledger through retries. This
helper does not authenticate the caller. It ignores worker-set file monitors, grafts
and mode settings, but Git still applies content filters configured in the repository.
Lost ledger or uncertain ownership means stop and retain the worktrees.

A grant is a mapping with access, owns_paths, read_paths and excluded_paths,
already limited by the host and parent. Keep it outside worker control.

Scope rules, also for a manual check:

1. Before taking a tip and again at join, list every changed path with
   `git diff-tree -r -z --raw --no-abbrev --no-renames --ignore-submodules=none "$BASE" "$TIP"`
   and compare it with the attempt's current grant. Later grants only remove access.
2. A path must equal an owned path or sit below one. Reading is not owning.
   To protect part of an owned directory, exclude it. Listing it as readable does not.
   An excluded or revoked path, a nested repository (mode 160000) or names that
   differ only by case or Unicode form in the base or tip withhold the whole tip,
   even if tests pass.
3. Keep a withheld branch, tree, owner, reason and listing. Retry under a fresh ID.
4. Credit joint members together, on one combined revision that contains every
   latest tip and no withheld work, stays inside their grants and has passing checks
   and an independent review of that revision. Its reviewer has no attempt in this
   batch. Losing one member withdraws the credit of all. Declare units
   planned as joint before dispatch, since a member can fail before any join. Units
   declared or joined together lose earlier separate credit and can only be credited
   together. Start a new batch to regroup them.
5. If a conflict needs another file, stop before editing it. Get a separate grant,
   then renew the listing, checks and review. A review cannot widen a grant.

Without this helper record base, tip, grant, listing, result and observer for each
attempt and for the combination, or withhold integration. A net diff cannot show
transient writes or effects outside Git.
"""

import hashlib
import os
import re
import subprocess
import unicodedata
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


class Grant(NamedTuple):
    access: str
    owns_paths: tuple
    read_paths: tuple
    excluded_paths: tuple


class OutOfScope(ValueError):
    """The delivered change itself is not covered, so this attempt cannot pass."""


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def git(tree, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0",
               GIT_GRAFT_FILE=os.devnull)
    # Workers share the repository's settings. These could hide edits or run a command.
    settings = ["-c", "core.fsmonitor=false"]
    if os.name != "nt":
        settings += ["-c", "core.fileMode=true"]
    result = subprocess.run(
        ["git", "--no-optional-locks", "--no-replace-objects", *settings, *args],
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


def fold(path):
    folded = unicodedata.normalize("NFD", path).casefold()
    return unicodedata.normalize("NFC", folded)


def overlaps(left, right):
    a, b = fold(left) + "/", fold(right) + "/"
    return a.startswith(b) or b.startswith(a)


def within(path, roots):
    return any(path == root or path.startswith(root + "/") for root in roots)


def snapshot(grant):
    """Copy a coordinator grant into an immutable value, or refuse it."""
    require(isinstance(grant, dict) and set(grant) == set(Grant._fields), "unverified grant")
    require(grant["access"] in ("read-only", "write"), "unverified grant")
    for field in Grant._fields[1:]:
        paths = grant[field]
        require(isinstance(paths, list) and all(isinstance(p, str) for p in paths), "unverified grant")
        for path in paths:
            require(path.isprintable() and path == path.strip()
                    and path == unicodedata.normalize("NFC", path)
                    and not any(c in path for c in "\\:*?[]")
                    and all(part not in ("", ".", "..") for part in path.split("/")),
                    "ambiguous grant path")
        require(len({fold(p) for p in paths}) == len(paths), "ambiguous grant path")
    require(grant["access"] == "write" or not grant["owns_paths"], "read-only grant owns paths")
    return Grant(grant["access"], *(tuple(grant[f]) for f in Grant._fields[1:]))


def narrows(new, old):
    """A later grant may only remove access. Restoring or adding any is a new grant."""
    return ((new.access == old.access or new.access == "read-only")
            and all(within(p, old.owns_paths) for p in new.owns_paths)
            and all(within(p, old.read_paths + old.owns_paths) for p in new.read_paths)
            and all(within(p, new.excluded_paths) for p in old.excluded_paths))


def permits(grant, path):
    # Match ownership exactly. Match exclusions in either direction and across
    # spellings, since replacing a parent or changing case can reach the same file.
    return within(path, grant.owns_paths) and not any(
        overlaps(path, excluded) for excluded in grant.excluded_paths)


def changes(tree, base, tip):
    """Map each path in the net change to its modes and blobs, without following links."""
    fields = git(tree, "diff-tree", "-r", "-z", "--raw", "--no-abbrev", "--no-renames",
                 "--ignore-submodules=none", base, tip).split(b"\0")
    require(fields.pop() == b"" and len(fields) % 2 == 0, "cannot verify Git state")
    return {os.fsdecode(path): meta.decode("ascii")
            for meta, path in zip(fields[::2], fields[1::2])}


def ambiguous(tree, tip, paths):
    """Find changed paths whose spelling collides with another path in that revision."""
    def prefixes(path):
        parts = path.split("/")
        return ["/".join(parts[:i]) for i in range(1, len(parts) + 1)]

    spellings = {}
    for path in git(tree, "ls-tree", "-r", "-z", "--name-only", tip).split(b"\0"):
        for prefix in prefixes(os.fsdecode(path)):
            spellings.setdefault(fold(prefix), set()).add(prefix)
    return [p for p in paths if any(len(spellings.get(fold(x), ())) > 1 for x in prefixes(p))]


def check_scope(tree, base, tip, grants):
    """Refuse the whole change unless every path is covered by one of the grants."""
    delta = changes(tree, base, tip)
    for reason, paths in (
        ("unverified nested repository", [p for p, meta in delta.items()
                                          if "160000" in meta[1:].split()[:2]]),
        ("ambiguous path", {*ambiguous(tree, base, delta), *ambiguous(tree, tip, delta)}),
        ("outside grant", [p for p in delta if not any(permits(g, p) for g in grants)]),
    ):
        if paths:
            raise OutOfScope(reason, sorted(paths))
    return delta


class Batch:
    """The caller creates a fresh worktree between reserve and start."""

    def __init__(self, owner, base, *, prior_workers=()):
        self.owner, self.base = owner, base
        self.origin = identity(owner)
        self.prior_workers = set(prior_workers)
        self.records = {}
        self.joined = set()
        self._pinned()

    def _pinned(self):
        require(identity(self.owner) == self.origin and rev(self.owner) == self.base, "base moved")

    def reserve(self, unit, worker, tree, branch, *, authorized, review=False, grant=None):
        """Without a grant the attempt can run and be cancelled, but never delivered."""
        require(authorized is True and type(review) is bool, "dispatch denied")
        require(all(isinstance(s, str) and s.strip() == s and s for s in (unit, worker, branch)),
                "missing identity")
        grant = None if grant is None else snapshot(grant)
        require(not review or grant is None or grant.access == "read-only", "review must be read-only")
        self._pinned()
        require(fold(worker) not in {fold(w) for w in (*self.records, *self.prior_workers)},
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
        number, replaced = 1, []
        for item in self.records.values():
            prior = item["assignment"]
            require(not overlaps(prior.branch, branch) and not overlaps(str(prior.tree), str(tree)),
                    "shared reservation")
            if prior.unit == unit:
                require(item["state"] in ("passed", "failed", "cancelled", "withheld"),
                        "unit in flight")
                child = item.get("process")
                require(child is None or child.poll() is not None, "prior process still running")
                number += 1
                replaced.append(prior)
        job = Attempt(unit, number, worker, self.base, branch, tree, review)
        self.records[worker] = dict(assignment=job, state="reserved", grant=grant)
        self._withdraw(replaced)
        return job

    def _withdraw(self, jobs):
        """Drop every credit that rests on the same combinations as these attempts."""
        lost = {self.records.get(job.worker, {}).get("integrated") for job in jobs} - {None}
        for record in self.records.values():
            if record.get("integrated") in lost:
                del record["integrated"]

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

    def _narrow(self, record, current):
        """Keep a revocation before any other check can fail and lose it."""
        require(record["grant"] is not None and current is not None, "missing grant")
        current = snapshot(current)
        require(narrows(current, record["grant"]), "altered grant")
        if not narrows(record["grant"], current):
            # The credited combination may touch a revoked path this tip does not.
            self._withdraw([record["assignment"]])
        record["grant"] = current

    def _scope(self, job, record, tip, current):
        """Apply the current grant, then compare the exact change to what remains."""
        self._narrow(record, current)
        try:
            check_scope(self.owner, self.base, tip, [record["grant"]])
        except OutOfScope as error:
            reason, paths = error.args
            record.pop("tip", None)
            self._withdraw([job])
            record.update(state="withheld", withheld=dict(
                reason=reason, paths=paths, owner=job.worker, tree=job.tree, branch=job.branch,
                base=self.base, tip=tip, changes=changes(self.owner, self.base, tip)))
            raise

    def finish(self, job, result, *, current_grant=None):
        record = self._record(job, "running", "paused", "reserved")
        require(record["state"] != "reserved" or result == "cancelled", "not started")
        require(result in ("passed", "failed", "cancelled"), "unknown result")
        if result == "passed":
            self._narrow(record, current_grant)
            self._pinned()
            process = record.get("process")
            require(process is None or process.poll() is not None, "live process")
            require(record["state"] == "running" and identity(job.tree) == record["stamp"]
                    and clean(job.tree), "unverified delivery")
            head = rev(job.tree)
            git(job.tree, "merge-base", "--is-ancestor", self.base, head)
            require(not job.review or head == self.base, "reviewer changed revision")
            self._scope(job, record, head, current_grant)
            record["tip"] = head
        record["state"] = result
        return record.get("tip")

    def _retained(self, job):
        record = self._record(job, "passed")
        try:
            require(identity(job.tree) == record["stamp"] and rev(job.tree) == record["tip"]
                    and clean(job.tree), "retain changed worktree")
        except (ValueError, OSError, subprocess.SubprocessError):
            self._withdraw([job])
            raise
        return record["tip"]

    def _current(self, jobs):
        """Return exact tips only while the base and every member are unchanged.

        Record every lost credit first, so one failure cannot hide another.
        """
        try:
            self._pinned()
        except (ValueError, OSError, subprocess.SubprocessError):
            self._withdraw(jobs)
            raise
        tips, refused = [], None
        for job in jobs:
            try:
                tips.append(self._retained(job))
            except (ValueError, OSError, subprocess.SubprocessError) as error:
                refused = refused or error
        for job in jobs:
            require(not self._superseded(job), "superseded attempt")
        if refused:
            raise refused
        return tips

    def delivery(self, job, *, current_grant=None):
        record = self._record(job, "passed")
        self._scope(job, record, record["tip"], current_grant)
        return self._current([job])[0]

    def declare_joint(self, units):
        """Name units that only count together, before any of them can fail."""
        require(isinstance(units, (list, tuple)) and len(units) > 1
                and all(isinstance(u, str) and u.strip() == u and u for u in units)
                and len(set(units)) == len(units), "ambiguous batch")
        group = frozenset(units)
        if not any(group <= known for known in self.joined):
            self.joined.add(group)
            self._withdraw([r["assignment"] for r in self.records.values()
                            if r["assignment"].unit in group])

    def _members(self, jobs):
        require(isinstance(jobs, (list, tuple)) and jobs
                and all(isinstance(j, Attempt) and self.records.get(j.worker, {}).get("assignment") == j
                        for j in jobs), "wrong attempt")
        require(len({j.unit for j in jobs}) == len(jobs), "ambiguous batch")
        return frozenset(j.unit for j in jobs)

    def _join(self, jobs):
        units = [j.unit for j in jobs if not j.review]
        if len(units) > 1:
            self.declare_joint(units)

    def _lost(self, job):
        """A member that can no longer deliver and has no newer attempt."""
        return (not job.review and self.records[job.worker]["state"] in ("withheld", "failed", "cancelled")
                and not self._superseded(job))

    def _superseded(self, job):
        return any(r["assignment"].unit == job.unit and r["assignment"].attempt > job.attempt
                   for r in self.records.values())

    def _regrant(self, jobs, grants):
        """Record every revocation first, so no other failure can lose one."""
        grants = grants if isinstance(grants, dict) else {}
        refused = None
        for job in jobs:
            try:
                record = self._record(job, "passed")
                self._scope(job, record, record["tip"], grants.get(job))
            except ValueError as error:
                refused = refused or error
        if refused:
            # A call without every grant is a mistake, not a failed joint batch,
            # unless one of its members is already lost.
            if (all(grants.get(job) is not None for job in jobs)
                    or any(self._lost(job) for job in jobs)):
                self._withdraw(jobs)
                self._join(jobs)
            raise refused

    def check_join(self, jobs, *, current_grants=None):
        """Recheck the pin and scope, then return exact tips for an isolated integration trial.

        Map each attempt to its current grant. One refusal returns no tips.
        """
        self._members(jobs)
        self._regrant(jobs, current_grants)
        self._join(jobs)
        return self._current(jobs)

    def check_combined(self, jobs, revision, *, grants, receipts, extra_grant=None):
        """Credit every member only for one exact, authorized and verified combination.

        The caller integrates the tips elsewhere and supplies receipts observed on
        that revision: checks {revision, result, reference} and an independent review
        {revision, reviewer, verdict, reference}. Paths outside the members' grants
        need a separate write grant. Neither receipt can supply it.
        """
        units = self._members(jobs)
        self._regrant(jobs, grants)
        require(not any(job.review for job in jobs), "review is not a delivery")
        require(all(units >= group or not units & group for group in self.joined), "incomplete batch")
        require(isinstance(revision, str) and re.fullmatch("[0-9a-f]{40}|[0-9a-f]{64}", revision)
                and git(self.owner, "rev-parse", "--verify", revision + "^{commit}").decode().strip()
                == revision, "inexact revision")
        self._withdraw(jobs)
        tips = self.check_join(jobs, current_grants=grants)
        for tip in tips:
            git(self.owner, "merge-base", "--is-ancestor", tip, revision)
        history = git(self.owner, "rev-list", revision, "^" + self.base).decode().split()
        require(not any(r["withheld"]["tip"] in history for r in self.records.values()
                        if "withheld" in r), "contains withheld work")
        allowed = [self.records[job.worker]["grant"] for job in jobs]
        if extra_grant is not None:
            extra = snapshot(extra_grant)
            require(extra.access == "write", "unverified grant")
            allowed.append(extra)
        delta = check_scope(self.owner, self.base, revision, allowed)
        for tip in tips:
            require(changes(self.owner, self.base, tip).keys() <= delta.keys(), "incomplete combination")
        self._receipts(revision, receipts)
        for job in jobs:
            self.records[job.worker]["integrated"] = revision
        return delta

    def _receipts(self, revision, receipts):
        require(isinstance(receipts, dict), "missing receipts")
        for name, field, value in (("checks", "result", "passed"), ("review", "verdict", "PASS")):
            item = receipts.get(name)
            require(isinstance(item, dict) and item.get("revision") == revision
                    and item.get(field) == value and isinstance(item.get("reference"), str)
                    and item["reference"].strip(), "unverified " + name)
        reviewer = receipts["review"].get("reviewer")
        require(isinstance(reviewer, str) and reviewer.strip() == reviewer and reviewer
                and fold(reviewer) not in {fold(w) for w in (*self.records, *self.prior_workers)},
                "reviewer is not independent")

    def check_cleanup(self, job, verified_revision, *, authorized, stopped):
        """Recheck immediately before separately authorized, non-forced removal."""
        require(authorized is True and stopped is True, "retain live or unauthorized tree")
        record = self._record(job, "passed")
        process = record.get("process")
        require(process is None or process.poll() is not None, "live process")
        require(identity(self.owner) == self.origin and rev(self.owner) == verified_revision,
                "stale integration proof")
        git(self.owner, "merge-base", "--is-ancestor", self._retained(job), verified_revision)
