"""Interrupt every effect against actual T23 bundles and persistent fake destinations."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
import fcntl
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch

from scripts.publish_release import (
    LATEST, READ_LIMIT, Incomplete, LocalStore, Release, publish, sha,
)
from scripts.release_parity import build

if __package__:
    from .test_release_parity import inputs
else:
    from test_release_parity import inputs


def fixture(work, version):
    work.mkdir()
    src = work / "src"
    tag = "v" + version
    approval = inputs(src, work, version)
    checksum = build(src, tag, work, work, approval)
    return Release(work / tag, tag, approval["decision"]["commit"], checksum)


class Publication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = Path(tmp.name).resolve()
        cls.release = fixture(cls.root / "release", "2.3.0")
        cls.newer = fixture(cls.root / "newer", "2.10.0")
        cls.expected = {item.key: item.payload()
                        for item in cls.release.destinations(cls.release.verify())}
        cls.expected[LATEST] = b"2.3.0"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name).resolve()
        self.writes = []
        self.fault = lambda when, key: None
        self.authorize = lambda: None
        test = self

        class Transport(LocalStore):
            def read(self, key):
                test.fault("read", key)
                return super().read(key)

            def put(self, key, data, previous):
                test.fault("before", key)
                super().put(key, data, previous)
                test.writes.append(key)
                test.fault("after", key)

        self.transport = Transport

    def execute(self, state=None, release=None):
        return publish(release or self.release, state or self.state, self.authorize, self.transport)

    def events(self, state=None):
        with closing(sqlite3.connect((state or self.state) / "journal.db")) as db:
            db.row_factory = sqlite3.Row
            return db.execute("SELECT * FROM events ORDER BY rowid").fetchall()

    def objects(self, state=None):
        with closing(sqlite3.connect((state or self.state) / "destinations.db")) as db:
            return dict(db.execute("SELECT key, data FROM objects"))

    def test_before_and_after_every_remote_effect(self):
        keys = list(self.expected)
        self.assertEqual(len(keys), 20)
        self.assertIn("npm/panda-suite/dist-tags/candidate-2.3.0", keys)
        self.assertIn("releases/v2.3.0/release.json.sha256", keys)
        for i, key in enumerate(keys):
            for phase in ("before", "after"):
                with self.subTest(key=key, phase=phase):
                    state = self.state / f"{i}-{phase}"
                    state.mkdir()
                    self.writes.clear()

                    def cancel(when, dest):
                        if (when, dest) == (phase, key):
                            raise KeyboardInterrupt()

                    self.fault = cancel
                    with self.assertRaises(KeyboardInterrupt):
                        self.execute(state)
                    self.assertEqual(self.writes, keys[:i + (phase == "after")])
                    self.assertEqual(self.events(state)[-1]["state"], "incomplete")
                    self.fault = lambda *_: None
                    self.assertEqual(self.execute(state), 2)
                    self.assertEqual(self.writes, keys)
                    self.assertEqual(self.objects(state), self.expected)
                    rows = self.events(state)
                    self.assertEqual(rows[-1]["state"], "complete")
                    self.assertEqual({r["attempt"] for r in rows}, {1, 2})
                    for row in rows:
                        self.assertEqual(row["record_sha256"], self.release.checksum)
                        self.assertEqual(row["commit_sha"], self.release.commit)
                        self.assertTrue(row["evidence"])
                        if row["state"] == "matched":
                            self.assertEqual(row["expected_sha256"], row["observed_sha256"])

    def test_lost_acknowledgment_and_delayed_visibility(self):
        delays = {}

        def lose(phase, key):
            if phase == "after":
                delays[key] = 2
                raise TimeoutError()
            if phase == "read" and delays.get(key):
                delays[key] -= 1
                raise ConnectionError()

        self.fault = lose
        with patch("scripts.publish_release.time.sleep") as wait:
            self.execute()
        self.assertEqual(wait.call_count, 2 * len(self.expected))
        self.assertEqual(self.writes, list(self.expected))
        self.assertEqual(self.objects(), self.expected)
        self.assertEqual(self.events()[-1]["state"], "complete")

    def test_unknown_never_grants_a_write(self):
        first = next(iter(self.expected))

        def unknown(phase, key):
            if phase == "read" and key == first:
                raise TimeoutError()

        self.fault = unknown
        with self.assertRaises(Incomplete):
            self.execute()
        self.assertEqual(self.writes, [])
        self.assertEqual(sum(e["state"] == "unknown" for e in self.events()), READ_LIMIT)

    def test_failed_consumer_read_requires_replay_without_writes(self):
        first = next(iter(self.expected))

        def outage(phase, key):
            if LATEST in self.writes and phase == "read" and key == first:
                raise ConnectionError()

        self.fault = outage
        with self.assertRaisesRegex(Incomplete, "consumer"):
            self.execute()
        self.assertEqual(self.objects()[LATEST], b"2.3.0")
        self.assertEqual(self.events()[-1]["state"], "incomplete")
        self.fault = lambda *_: None
        self.execute()
        self.assertEqual(self.writes, list(self.expected))
        self.assertEqual(self.events()[-1]["state"], "complete")

    def test_collision_during_staging_blocks_promotion_and_stale_receipt(self):
        first = next(iter(self.expected))

        def collide(phase, key):
            if phase == "after" and key.endswith(".sha256"):
                with closing(sqlite3.connect(self.state / "destinations.db",
                                            isolation_level=None)) as db:
                    db.execute("UPDATE objects SET data=? WHERE key=?", (b"changed", first))

        self.fault = collide
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "conflicting destination"):
                self.execute()
        self.assertNotIn(LATEST, self.objects())
        self.assertEqual(self.writes, list(self.expected)[:-1])
        conflicts = [e for e in self.events() if e["state"] == "conflict"]
        self.assertEqual([e["observed_sha256"] for e in conflicts], [sha(b"changed")] * 2)

    def test_moved_tag_and_missing_or_changed_bundle_cannot_resume(self):
        copy = self.state / "retained"
        shutil.copytree(self.release.bundle, copy)
        local = replace(self.release, bundle=copy)

        def moved():
            if self.writes:
                raise ValueError("tag moved")

        self.authorize = moved
        with self.assertRaisesRegex(ValueError, "tag moved"):
            self.execute(release=local)
        self.assertNotIn(LATEST, self.objects())
        self.authorize = lambda: None
        before = list(self.writes)
        (copy / "LICENSE").unlink()
        with self.assertRaises(ValueError):
            self.execute(release=local)
        with self.assertRaisesRegex(ValueError, "identity"):
            self.execute(release=replace(self.release, commit="b" * 40))
        with self.assertRaisesRegex(ValueError, "digest"):
            self.execute(release=replace(self.release, checksum="c" * 64))
        self.assertEqual(self.writes, before)

    def test_concurrent_tags_and_stale_retry(self):
        entered = threading.Event()
        competing = threading.Event()
        release_first = threading.Event()

        def overlap(when, key):
            if when == "before" and not entered.is_set():
                entered.set()
                if not release_first.wait(10):
                    raise TimeoutError()

        self.fault = overlap

        def second():
            competing.set()
            self.execute(release=self.newer)

        with ThreadPoolExecutor(max_workers=2) as pool:
            older = pool.submit(self.execute)
            self.assertTrue(entered.wait(10))
            newer = pool.submit(second)
            self.assertTrue(competing.wait(10))
            try:
                with (self.state / "stable.lock").open("rb") as lock:
                    with self.assertRaises(BlockingIOError):
                        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                self.assertFalse(newer.done())
                self.assertEqual(self.writes, [])
            finally:
                release_first.set()
            older.result()
            newer.result()
        self.assertEqual(self.objects()[LATEST], b"2.10.0")
        self.assertEqual(self.writes.count(LATEST), 2)
        self.assertEqual(self.writes[:20], list(self.expected))
        before = self.objects()
        with self.assertRaisesRegex(ValueError, "conflicting destination"):
            self.execute()
        self.assertEqual(self.objects(), before)

    def test_promoted_retry_may_only_read_even_if_an_asset_disappears(self):
        self.execute()
        key = next(iter(self.expected))
        with closing(sqlite3.connect(self.state / "destinations.db", isolation_level=None)) as db:
            db.execute("DELETE FROM objects WHERE key=?", (key,))
        with self.assertRaises(Incomplete):
            self.execute()
        self.assertEqual(self.writes, list(self.expected))
        self.assertNotIn(key, self.objects())
        self.assertEqual(self.events()[-1]["state"], "incomplete")

    def test_channel_compare_and_swap_rejects_a_racing_newer_promotion(self):
        def change_channel(phase, key):
            if phase == "before" and key == LATEST:
                with closing(sqlite3.connect(self.state / "destinations.db",
                                            isolation_level=None)) as db:
                    db.execute("INSERT INTO objects VALUES (?,?)", (LATEST, b"2.10.0"))

        self.fault = change_channel
        with self.assertRaises(Incomplete):
            self.execute()
        self.assertEqual(self.objects()[LATEST], b"2.10.0")
        self.assertNotIn(LATEST, self.writes)

    def test_retry_is_bound_to_the_original_record_even_when_a_new_build_verifies(self):
        self.execute()
        src = self.state / "different"
        src.mkdir()
        other = fixture(src / "rebuild", "2.3.0")
        # Use different approved metadata even if the fixture Git timestamp matched.
        package = other.bundle / "release.json"
        package.write_text(json.dumps(other.verify(), separators=(",", ":")))
        other = replace(other, checksum=sha(package.read_bytes()))
        other.verify()
        with self.assertRaisesRegex(ValueError, "conflicting release journal"):
            self.execute(release=other)
        self.assertEqual(self.writes, list(self.expected))

    def test_untrusted_input_never_opens_the_store(self):
        def deny():
            raise ValueError("untrusted")
        self.authorize = deny
        with self.assertRaisesRegex(ValueError, "untrusted"):
            self.execute()
        self.assertFalse(list(self.state.iterdir()))
