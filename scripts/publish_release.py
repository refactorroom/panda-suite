"""Reconcile a retained T23 bundle against persistent, local rehearsal destinations."""

import argparse
from contextlib import closing, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import fcntl
import hashlib
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.catalog import ROOT, read_json
from scripts.release_parity import RECORD, VERSION, require, verify


REPOSITORY = "refactorroom/panda-suite"
LATEST = "npm/panda-suite/dist-tags/latest"
READ_LIMIT = 3
_UNSET = object()


class Incomplete(Exception):
    """No conclusive readback. Keep both the journal and any visible effects."""


_deadline = ContextVar("publication_deadline", default=None)


@contextmanager
def operation(seconds):
    end = time.monotonic() + seconds
    if _deadline.get() is not None:
        end = min(end, _deadline.get())
    token = _deadline.set(end)
    try:
        yield end
    finally:
        _deadline.reset(token)


def remaining(limit):
    end = _deadline.get()
    if end is None:
        return limit
    left = end - time.monotonic()
    if left <= 0:
        raise Incomplete("publication deadline")
    return min(limit, left)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def number(version):
    require(re.fullmatch(VERSION, version), "expected a stable release version")
    return tuple(map(int, version.split(".")))


@dataclass(frozen=True)
class Release:
    bundle: Path
    tag: str
    commit: str
    checksum: str

    @property
    def version(self):
        return self.tag[1:]

    def verify(self):
        record = verify(self.bundle, self.checksum)
        require((record["tag"], record["commit"]) == (self.tag, self.commit),
                "release identity mismatch")
        package = read_json(self.bundle / "package.json")
        require(package["name"] == "panda-suite" and package["version"] == self.version,
                "unexpected package identity")
        return record

    def destinations(self, record):
        """The immutable version, its staging tag, then versioned release assets."""
        prefix = f"releases/{self.tag}/"
        tarball = f"panda-suite-{self.version}.tgz"
        yield Object(f"npm/panda-suite/versions/{self.version}", self.bundle / tarball,
                     next(r["sha256"] for r in record["artifacts"] if r["name"] == tarball))
        yield Object.literal(f"npm/panda-suite/dist-tags/candidate-{self.version}",
                             self.version.encode())
        for row in record["artifacts"]:
            if row["name"] != tarball:
                yield Object(prefix + row["name"], self.bundle / row["name"], row["sha256"])
        yield Object(prefix + RECORD, self.bundle / RECORD, self.checksum)
        yield Object.literal(prefix + RECORD + ".sha256", f"{self.checksum}  {RECORD}\n".encode())


@dataclass(frozen=True)
class Object:
    key: str
    source: Path | bytes
    expected: str

    @classmethod
    def literal(cls, key, data):
        return cls(key, data, sha(data))

    def payload(self):
        data = self.source if isinstance(self.source, bytes) else self.source.read_bytes()
        require(sha(data) == self.expected, "local artifact changed")
        return data


class LocalStore:
    """A fake registry and asset host. Each write commits independently of its receipt."""

    def __init__(self, db):
        self.db = db
        db.execute("CREATE TABLE IF NOT EXISTS objects (key TEXT PRIMARY KEY, data BLOB NOT NULL)")

    def read(self, key):
        row = self.db.execute("SELECT data FROM objects WHERE key=?", (key,)).fetchone()
        return None if row is None else row[0]

    def put(self, key, data, previous):
        if previous is None:
            result = self.db.execute("INSERT OR IGNORE INTO objects VALUES (?,?)", (key, data))
        else:
            require(key == LATEST, "immutable destination")
            result = self.db.execute("UPDATE objects SET data=? WHERE key=? AND data=?",
                                     (data, key, previous))
        if result.rowcount != 1:
            raise Incomplete("destination changed during write")


@contextmanager
def locked(state, *, wait=True, guarded=False):
    # One trusted directory shared by every tag and every retry, including local runs.
    require(state.is_dir() and state.resolve() == state.absolute(), "unsafe rehearsal directory")
    for name in ("stable.lock", "journal.db", "destinations.db"):
        path = state / name
        require(not path.is_symlink() and (not path.exists() or
                (path.is_file() and path.stat().st_nlink == 1)), "unsafe rehearsal file")
    with (state / "stable.lock").open("a+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX if wait else fcntl.LOCK_EX | fcntl.LOCK_NB)
        with closing(sqlite3.connect(state / "journal.db", isolation_level=None)) as journal:
            if not guarded:
                yield journal
                return
            database = (state / "journal.db").stat()

            def check_lock():
                for name, original in (("stable.lock", os.fstat(lock.fileno())), ("journal.db", database)):
                    current = (state / name).lstat()
                    if current.st_nlink != 1 or not os.path.samestat(original, current):
                        raise Incomplete("publication lock or journal replaced")

            check_lock()
            yield journal, check_lock


class Journal:
    """Append observations. Old receipts never authorize a write or stand in for a read."""

    def __init__(self, db, release):
        self.db = db
        db.execute("""CREATE TABLE IF NOT EXISTS events (
            tag TEXT, commit_sha TEXT, record_sha256 TEXT, attempt INTEGER,
            destination TEXT, expected_sha256 TEXT, observed_sha256 TEXT,
            state TEXT, evidence TEXT)""")
        rows = db.execute("""SELECT commit_sha, record_sha256, MAX(attempt) FROM events
                             WHERE tag=? GROUP BY commit_sha, record_sha256""",
                          (release.tag,)).fetchall()
        identity = (release.commit, release.checksum)
        require(all(row[:2] == identity for row in rows), "conflicting release journal")
        self.run = (release.tag, *identity, rows[0][2] + 1 if rows else 1)
        self.record = Object(RECORD, release.bundle / RECORD, release.checksum)
        self.note(self.record, "started", "verified retained bundle", release.checksum)

    def note(self, item, state, evidence, observed=None):
        self.db.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?)",
                        (*self.run, item.key, item.expected, observed, state, evidence))


def observe(store, item, journal, phase, *, allow_missing=False, previous=None):
    """Only an authoritative absence before a write permits create-if-absent."""
    for attempt in range(READ_LIMIT):
        try:
            data = store.read(item.key)
        except (TimeoutError, ConnectionError):
            journal.note(item, "unknown", phase)
        else:
            if data is not None:
                actual = sha(data)
                if actual == item.expected:
                    journal.note(item, "matched", phase, actual)
                    return data
                if item.key == LATEST and allow_missing:
                    if (re.fullmatch(VERSION.encode(), data)
                            and number(data.decode()) < number(item.source.decode())):
                        journal.note(item, "older", phase, actual)
                        return data
                if item.key == LATEST and data == previous:
                    journal.note(item, "pending", phase, actual)
                else:
                    journal.note(item, "conflict", phase, actual)
                    raise ValueError(f"conflicting destination {item.key}")
            else:
                journal.note(item, "missing", phase)
                if allow_missing:
                    return None
        if attempt + 1 < READ_LIMIT:
            time.sleep(remaining(0.05 * (attempt + 1)))
    raise Incomplete(f"unconfirmed {item.key} during {phase}")


def reconcile(store, item, journal, phase, *, expected_previous=_UNSET):
    old = observe(store, item, journal, phase, allow_missing=True)
    if expected_previous is not _UNSET and old != expected_previous:
        raise Incomplete("destination changed since admission")
    if old is not None and sha(old) == item.expected:
        return
    data = item.payload()
    journal.note(item, "writing", phase, sha(old) if old is not None else None)
    try:
        store.put(item.key, data, old)
    except (TimeoutError, ConnectionError):
        journal.note(item, "unknown", "write acknowledgment lost")
    observe(store, item, journal, "write readback", previous=old)


def publish(release, state, authorize, store_type=LocalStore):
    """Local rehearsal only. The stable pointer is the last destination mutation."""
    authorize()
    latest = Object.literal(LATEST, release.version.encode())
    objects = state / "destinations.db"
    with locked(state) as db:
        record = release.verify()
        items = list(release.destinations(record))
        authorize()
        journal = Journal(db, release)
        try:
            with closing(sqlite3.connect(objects, isolation_level=None)) as conn:
                store = store_type(conn)
                current = observe(store, latest, journal, "admission", allow_missing=True)
                if current != latest.source:
                    for item in items:
                        reconcile(store, item, journal, "stage")
                    for item in items:
                        observe(store, item, journal, "pre-promotion")
                    release.verify()
                    authorize()
                    reconcile(store, latest, journal, "promote")
            # Resolve the consumer channel from a fresh connection, even on retries.
            uri = objects.absolute().as_uri() + "?mode=ro"
            with closing(sqlite3.connect(uri, uri=True, isolation_level=None)) as conn:
                consumer = store_type(conn)
                observe(consumer, latest, journal, "consumer")
                for item in items:
                    observe(consumer, item, journal, "consumer")
                observe(consumer, latest, journal, "consumer final")
            authorize()
            release.verify()
        except BaseException as exc:
            journal.note(journal.record, "incomplete", type(exc).__name__)
            raise
        journal.note(journal.record, "complete", "local consumer verified", release.checksum)
        return journal.run[-1]


def source_refs(tag):
    """Observe public Git refs without a credential or a checkout mutation."""
    ref = "refs/tags/" + tag
    result = subprocess.check_output(
        ["git", "ls-remote", f"https://github.com/{REPOSITORY}.git",
         "refs/heads/main", ref, ref + "^{}"],
        text=True, timeout=remaining(30), env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
    )
    refs = {}
    for line in result.splitlines():
        oid, name = line.split("\t")
        require(name not in refs, "ambiguous Git ref")
        refs[name] = oid
    require(ref in refs, "missing release tag")
    return refs.get(ref + "^{}", refs[ref]), refs.get("refs/heads/main")


def approved(inputs, tag, commit, checksum):
    require(re.fullmatch("v" + VERSION, tag) and re.fullmatch("[a-f0-9]{40}", commit)
            and re.fullmatch("[a-f0-9]{64}", checksum), "invalid release coordinates")
    policy = inputs / "approved" / (tag + ".json")
    require(policy.resolve() == policy.absolute(), "unsafe policy path")
    approval = read_json(policy)
    require(type(approval["schema_version"]) is int and approval == dict(
        schema_version=1, repository=REPOSITORY, channel="latest", tag=tag,
        commit=commit, record_sha256=checksum,
    ), "release policy does not authorize this identity")
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=remaining(30)).strip()
    require(head == commit and source_refs(tag) == (commit, commit),
            "tag, trusted main or source commit changed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check", "rehearse"))
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--checksum", required=True)
    parser.add_argument("--state", type=Path)
    args = parser.parse_args()

    def authorize():
        approved(args.inputs, args.tag, args.commit, args.checksum)

    release = Release(args.inputs / "bundles" / args.tag, args.tag, args.commit, args.checksum)
    if args.command == "check":
        authorize()
        release.verify()
        print(release.checksum)
    else:
        require(args.state is not None, "missing persistent rehearsal state")
        attempt = publish(release, args.state, authorize)
        print(f"Local rehearsal complete for {args.tag}, attempt {attempt}. No live writes.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, Incomplete,
            subprocess.SubprocessError) as error:
        raise SystemExit(f"Publication incomplete: {error}") from error
