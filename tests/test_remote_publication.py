"""Offline HTTP exchanges. No network, deployment credentials or hosted claims."""

import base64
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sqlite3
import tempfile
from threading import Event
import unittest
from unittest.mock import patch

import yaml

from scripts import publish_remote as remote
from scripts.publish_release import Incomplete, REPOSITORY
from scripts.catalog import ROOT

if __package__:
    from .test_publication import fixture
else:
    from test_publication import fixture


class Services:
    """Serve npm and GitHub shapes from separate writer and consumer sessions."""

    def __init__(self, release):
        self.release = release
        self.registry = {"name": "panda-suite", "dist-tags": {"latest": "2.2.0"},
                         "versions": {"2.2.0": {"name": "panda-suite", "version": "2.2.0"}}}
        self.tarball = None
        self.assets = {}
        self.inventory = []
        self.writes = []
        self.sessions = []
        self.hook = lambda *args: None
        self.generation = None
        self.fence = True
        self.prerelease = False

    def connect(self, role, generation):
        self.sessions.append(role)

        def request(service, method, path, body, expected, timeout):
            self.hook("request", role, method, path)
            assert 0 < timeout <= 30
            assert method == "GET" or role == "writer"
            if method != "GET":
                self.hook("before", len(self.writes))
                if self.generation is not None and generation != self.generation:
                    raise PermissionError("expired generation at delivery")
                if not self.fence:
                    raise PermissionError()
                self.mutate(service, method, path, body, expected)
                self.writes.append((method, path))
                self.hook("after", len(self.writes) - 1)
                return b""
            if service == "npm":
                if path == "/panda-suite":
                    return json.dumps(self.registry).encode()
                assert path == "/panda-suite/-/panda-suite-2.4.0.tgz"
                return self.tarball
            assert service == "api" and path.startswith("/repos/" + REPOSITORY + "/releases/")
            if path.endswith("/tags/v2.4.0"):
                return json.dumps(dict(id=1, tag_name=self.release.tag, draft=False,
                                       prerelease=self.prerelease)).encode()
            if "/assets?" in path:
                return json.dumps(self.inventory).encode()
            return self.assets[int(path.rsplit("/", 1)[1])]

        return request

    def mutate(self, service, method, path, body, expected):
        tags = self.registry["dist-tags"]
        if service == "npm":
            assert method == "PUT"
            data = json.loads(body)
            if path == "/panda-suite":
                if (expected is not None or set(data["versions"]) & self.registry["versions"].keys()
                        or set(data["dist-tags"]) & tags.keys()):
                    raise PermissionError()
                self.registry["versions"].update(data["versions"])
                tags.update(data["dist-tags"])
                self.tarball = base64.b64decode(data["_attachments"]["panda-suite-2.4.0.tgz"]["data"])
            else:
                name = path.split("/")[-1]
                assert path == "/-/package/panda-suite/dist-tags/" + name
                if tags.get(name) != expected:
                    raise PermissionError()
                tags[name] = data
        else:
            assert service == "uploads" and method == "POST" and expected is None
            prefix = "/repos/" + REPOSITORY + "/releases/1/assets?name="
            assert path.startswith(prefix)
            name = path[len(prefix):]
            assert name not in {i["name"] for i in self.inventory}
            asset_id = len(self.assets) + 1
            self.inventory.append(dict(id=asset_id, name=name, state="uploaded", size=len(body)))
            self.assets[asset_id] = body


class RemotePublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.release = fixture(Path(tmp.name).resolve() / "candidate", "2.4.0")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name).resolve()
        self.api = Services(self.release)
        self.attempt = 0
        self.authorize = lambda: getattr(self, "generation", self.attempt)

    def execute(self):
        self.attempt += 1
        return remote.publish(self.release, self.state, self.authorize, self.api.connect, run=f"12.{self.attempt}")

    def test_latest_last_and_no_write_repeat(self):
        self.execute()
        effects = self.api.writes.copy()
        self.assertEqual(len(effects), 19)  # npm creates the version and its candidate together
        self.assertTrue(effects[-1][1].endswith("/latest"))
        self.assertEqual(self.api.registry["dist-tags"]["candidate-2.4.0"], "2.4.0")
        self.assertEqual(self.api.tarball, (self.release.bundle / "panda-suite-2.4.0.tgz").read_bytes())
        with sqlite3.connect(self.state / "journal.db") as db:
            self.assertEqual(db.execute("SELECT COUNT(DISTINCT destination) FROM events "
                                        "WHERE state='matched' AND evidence='pre-promotion'").fetchone(), (19,))
        self.execute()
        self.assertEqual(effects, self.api.writes)
        self.assertEqual(self.api.sessions, ["writer", "consumer", "consumer", "writer", "consumer"])

    def test_names_round_trip_and_are_canonical(self):
        names = [r["name"] for r in self.release.verify()["artifacts"]]
        encoded = [remote.asset_name(n) for n in names]
        self.assertEqual([remote.asset_path(n) for n in encoded], names)
        self.assertEqual(len(set(encoded)), len(names))
        for bad in ("../x", "/x", "x//y", "x/../y", "z\\a"):
            with self.assertRaises(ValueError):
                remote.asset_name(bad)
        for bad in ("panda-path-ABCD", ".bad", "trailing.", "panda-path-41"):
            with self.assertRaises(ValueError):
                remote.asset_path(bad)

    def test_faults_on_both_sides_of_every_write(self):
        for side in ("before", "after"):
            for error in (KeyboardInterrupt, TimeoutError):
                for index in range(19):
                    with self.subTest(side=side, error=error, index=index):
                        self.api = Services(self.release)
                        def fault(when, *args):
                            if when == side and args[0] == index:
                                raise error()

                        self.api.hook = fault
                        with patch("scripts.publish_release.time.sleep"):
                            if error is TimeoutError and side == "after":
                                self.execute()
                            else:
                                with self.assertRaises((KeyboardInterrupt, Incomplete)):
                                    self.execute()
                        self.api.hook = lambda *args: None
                        self.execute()
                        self.assertEqual(len(self.api.writes), len(set(self.api.writes)))
                        self.assertEqual(len(self.api.writes), 19)
                        self.assertTrue(self.api.writes[-1][1].endswith("/latest"))

    def test_missing_candidate_stops_even_with_a_permissive_writer(self):
        self.execute()
        tags = self.api.registry["dist-tags"]
        tags["latest"] = "2.2.0"
        del tags["candidate-2.4.0"]
        self.api.writes.clear()
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "incomplete registry pair"):
                self.execute()
            self.assertEqual(self.api.writes, [])
            self.assertEqual(tags, {"latest": "2.2.0"})

        # Adverse control. This fixture would accept the forbidden repair.
        # Only the fixture restores the pair, outside the publication attempt.
        path = remote.TAGS + "candidate-2.4.0"
        self.api.connect("writer", self.attempt)("npm", "PUT", path, b'"2.4.0"', None, 1)
        self.assertEqual(self.api.writes, [("PUT", path)])
        self.assertEqual(tags["candidate-2.4.0"], "2.4.0")
        self.api.writes.clear()
        self.execute()
        self.assertEqual(self.api.writes, [("PUT", remote.TAGS + "latest")])

    def test_no_promotion_after_conflict(self):
        self.execute()
        self.api.registry["dist-tags"]["latest"] = "2.2.0"
        self.api.writes.clear()
        row = self.api.inventory[0]
        original = row.copy()
        for field, value in [("name", "unexpected"), ("size", 0), ("id", -1), ("state", "starter")]:
            row[field] = value
            with self.assertRaises(ValueError):
                self.execute()
            row.update(original)
        self.api.inventory.append(row)
        with self.assertRaises(ValueError):
            self.execute()
        self.api.inventory.pop()
        self.api.assets[row["id"]] = b"0" * row["size"]
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.execute()
        self.assertEqual(self.api.writes, [])

    def test_corrupt_metadata_or_receipt_after_promotion(self):
        self.execute()
        self.api.writes.clear()
        meta = self.api.registry["versions"]["2.4.0"]
        for obj, key in [(meta, "version"), (meta["dist"], "tarball"), (meta["dist"], "integrity")]:
            old = obj[key]
            obj[key] = "substitution"
            with self.assertRaises(ValueError):
                self.execute()
            obj[key] = old
        self.api.inventory.pop()
        with patch("scripts.publish_release.time.sleep"), self.assertRaises(Incomplete):
            self.execute()
        self.assertEqual(self.api.writes, [])

    def test_failed_consumer_retries_read_only(self):
        def fault(when, *args):
            if when == "request" and args[0] == "consumer" and len(self.api.writes) == 19:
                raise ConnectionError("private detail")

        self.api.hook = fault
        with patch("scripts.publish_release.time.sleep"), self.assertRaises(Incomplete):
            self.execute()
        with sqlite3.connect(self.state / "journal.db") as db:
            rows = db.execute("SELECT * FROM events ORDER BY rowid").fetchall()
            self.assertEqual(rows[-1][-2], "incomplete")
            self.assertNotIn("private detail", str(rows))
        before = list(self.api.writes)
        self.api.hook = lambda *args: None
        self.execute()
        self.assertEqual(self.api.writes, before)
        self.assertEqual(self.api.sessions.count("consumer"), 3)

    def test_lost_fence_on_promotion_and_moved_channel(self):
        def fault(when, *args):
            if when == "before" and args[0] == 18:
                self.api.fence = False

        self.api.hook = fault
        with self.assertRaises(PermissionError):
            self.execute()
        self.assertEqual(self.api.registry["dist-tags"]["latest"], "2.2.0")
        self.api.fence = True
        self.api.registry["dist-tags"]["latest"] = "2.10.0"
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.execute()
        self.assertEqual(len(self.api.writes), 18)

    def test_lock_and_revoked_permission_prevent_writes(self):
        with remote.locked(self.state), self.assertRaises(BlockingIOError):
            self.execute()
        self.assertEqual(self.api.sessions, [])

        def authorize():
            if self.api.writes:
                raise PermissionError()
            return self.attempt

        self.authorize = authorize
        with self.assertRaises(PermissionError):
            self.execute()
        self.assertEqual(len(self.api.writes), 1)
        self.api.sessions.clear()
        with self.assertRaises(PermissionError):
            self.execute()
        self.assertEqual(self.api.sessions, [])

    def test_authoritative_reads_are_bounded(self):
        calls = []

        def fault(when, *args):
            if when == "request":
                calls.append(args)
                raise TimeoutError()

        self.api.hook = fault
        with patch("scripts.publish_release.time.sleep"), self.assertRaises(Incomplete):
            self.execute()
        self.assertEqual(len(calls), 3)
        with patch.object(remote.time, "monotonic", side_effect=[0, 601]), self.assertRaises(Incomplete):
            self.execute()
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.api.writes, [])

    def test_delayed_delivery_and_previous_stable_value(self):
        def delay(when, *args):
            if when == "after" and args[0] == 18:
                raise TimeoutError()
            if when == "request" and len(self.api.writes) == 19 and not pending[0]:
                pending[0] = True
                raise ConnectionError()

        pending = [False]
        self.api.hook = delay
        with patch("scripts.publish_release.time.sleep"):
            self.execute()
        self.assertTrue(pending[0])
        self.assertEqual(len(self.api.writes), 19)

    def test_dispatch_rejects_unauthorized_identity(self):
        r = self.release
        env = dict(GITHUB_REPOSITORY=REPOSITORY, GITHUB_EVENT_NAME="workflow_dispatch",
                   GITHUB_REF="refs/tags/" + r.tag, GITHUB_REF_PROTECTED="true",
                   GITHUB_REF_TYPE="tag", GITHUB_REF_NAME=r.tag, PANDA_ADMITTED_SHA256=r.checksum,
                   GITHUB_SHA=r.commit, PANDA_PUBLISH_ENABLED="true",
                   PANDA_RELEASE_COMMIT=r.commit, PANDA_RELEASE_TAG=r.tag,
                   PANDA_RELEASE_SHA256=r.checksum)
        with patch.object(remote, "approved") as approve:
            remote.admit(r, self.state, env)
            approve.assert_called_once_with(self.state, r.tag, r.commit, r.checksum)
            for field, bad in (("GITHUB_REPOSITORY", "fork/panda-suite"),
                               ("GITHUB_EVENT_NAME", "pull_request"),
                               ("GITHUB_REF", "refs/heads/main"), ("GITHUB_REF_PROTECTED", "false"),
                               ("GITHUB_REF_TYPE", "branch"), ("GITHUB_REF_NAME", "v2.4.1"),
                               ("PANDA_ADMITTED_SHA256", "0"*64), ("PANDA_PUBLISH_ENABLED", ""), ("PANDA_RELEASE_TAG", "v2.4.1"),
                               ("PANDA_RELEASE_COMMIT", "0"*40), ("PANDA_RELEASE_SHA256", "0"*64)):
                with self.subTest(field=field), self.assertRaises(ValueError):
                    remote.admit(r, self.state, dict(env, **{field: bad}))

    def test_explicit_workflow_is_separate_and_has_no_credentials(self):
        def workflow(name):
            return yaml.load((ROOT / f".github/workflows/{name}.yml").read_text(), Loader=yaml.BaseLoader)
        for spec in (workflow("release"), workflow("publish")):
            self.assertEqual(spec["permissions"], {})
            self.assertNotIn("secrets.", str(spec))
            self.assertNotIn("pull_request", spec["on"])
        self.assertEqual(set(spec["on"]), {"workflow_dispatch"})
        gate = spec["jobs"]["admit"]
        for condition in ("vars.PANDA_PUBLISH_ENABLED == 'true'", "github.ref_protected",
                          "github.ref_type == 'tag'", "github.repository == 'refactorroom/panda-suite'",
                          "github.sha == vars.PANDA_RELEASE_COMMIT"):
            self.assertIn(condition, gate["if"])
        writer = spec["jobs"]["publish"]
        self.assertEqual(writer["needs"], "admit")
        self.assertEqual(gate["outputs"]["checksum"], "$" + "{{ steps.admitted.outputs.checksum }}")
        self.assertEqual(gate["steps"][-1]["id"], "admitted")
        self.assertEqual(writer["steps"][-1]["env"]["PANDA_ADMITTED_SHA256"],
                         "$" + "{{ needs.admit.outputs.checksum }}")
        self.assertEqual(writer["environment"], "panda-release-production")
        self.assertEqual(writer["concurrency"]["cancel-in-progress"], "false")
        self.assertNotIn("publish_remote", str(gate))
        self.assertIn("publish_remote", str(writer))

    def test_transport_fails_closed_before_and_after_mutation(self):
        r = self.release
        headers = {"X-Panda-Guard": "exclusive-v2", "X-Panda-Record": r.checksum,
                   "X-Panda-Run": "12.1", "X-Panda-Generation": "43"}
        with patch.object(remote, "LocalConnection") as connection:
            conn = connection.return_value
            response = conn.getresponse.return_value
            response.getheader.side_effect = headers.get
            response.status = 200
            response.read.return_value = b"ok"
            writer = remote.relay(r, "writer", "12.1", 43)
            consumer = remote.relay(r, "consumer", "12.1", 43)
            args = ("npm", "PUT", remote.TAGS+"latest", b'"2.4.0"', "2.2.0", 2)
            self.assertEqual(writer(*args), b"ok")
            connection.assert_called_once_with("writer", timeout=2)
            sent = conn.request.call_args.args[-1]
            self.assertEqual(sent["X-Panda-Previous"], "2.2.0")
            self.assertEqual(sent["X-Panda-Record"], r.checksum)
            self.assertEqual(sent["X-Panda-Generation"], "43")
            self.assertEqual(sent["X-Panda-Run"], "12.1")
            with self.assertRaises(ValueError):
                consumer(*args)
            self.assertEqual(connection.call_count, 1)
            read = ("npm", "GET", "/panda-suite", b"", None, 2)
            for status in (301, 401, 403, 404, 409, 412):
                response.status = status
                with self.assertRaises(PermissionError):
                    writer(*read)
            response.status = 503
            with self.assertRaises(ConnectionError):
                writer(*read)
            response.status = 200
            headers["Link"] = '<next>; rel="next"'
            with self.assertRaises(Incomplete):
                writer(*read)
            headers.pop("Link")
            for field in ("X-Panda-Guard", "X-Panda-Generation", "X-Panda-Run"):
                original = headers[field]
                headers[field] = "stale"
                with self.assertRaises(Incomplete):
                    writer(*read)
                headers[field] = original
            del headers["X-Panda-Guard"]
            with self.assertRaises(Incomplete):
                consumer(*read)
            self.assertEqual(conn.close.call_count, connection.call_count)

    def test_authority_binds_live_source_and_exclusion(self):
        r = self.release
        doc = dict(generation=43, run="12.1", environment="panda-release-production",
                   repository=REPOSITORY, channel="latest", tag=r.tag, main=r.commit,
                   peeled=r.commit, record_sha256=r.checksum, protected_main=True,
                   protected_tag=True, exclusive=True, policy_active=True)
        with patch.object(remote, "relay") as relay:
            request = relay.return_value
            request.return_value = json.dumps(doc).encode()
            self.assertEqual(remote.authority(r, "12.1"), 43)
            relay.assert_called_once_with(r, "admission", "12.1")
            for key in doc:
                request.return_value = json.dumps(dict(doc, **{key: False})).encode()
                with self.assertRaises(ValueError):
                    remote.authority(r, "12.1")

    def test_wrong_release_or_corrupt_source_never_stages(self):
        from dataclasses import replace

        with self.assertRaises(ValueError):
            remote.publish(replace(self.release, checksum="0"*64), self.state,
                           self.authorize, self.api.connect, run="12.1")
        self.assertFalse(self.api.sessions)
        self.api.release = replace(self.release, tag="v2.4.1")
        with self.assertRaisesRegex(ValueError, "wrong GitHub release"):
            self.execute()
        self.assertEqual(self.api.writes, [])

    def test_late_corruption_blocks_earlier_missing_repairs(self):
        self.execute()
        self.api.registry = {"name": "panda-suite", "versions": {}, "dist-tags": {"latest": "2.2.0"}}
        self.api.tarball = None
        self.api.writes.clear()
        self.api.inventory.pop(0)
        last = self.api.inventory[-1]
        self.api.assets[last["id"]] = b"x" * last["size"]
        with self.assertRaisesRegex(ValueError, "conflicting"):
            self.execute()
        self.assertEqual(self.api.writes, [])

    def test_stable_requires_both_views_to_be_complete(self):
        self.execute()
        effects = self.api.writes.copy()
        original = self.api.connect

        def connect(role, generation):
            request = original(role, generation)

            def view(service, method, path, *args):
                data = request(service, method, path, *args)
                if role == "writer" and "/assets?" in path:
                    return json.dumps(self.api.inventory[:-1]).encode()
                return data

            return view

        self.api.connect = connect
        with patch("scripts.publish_release.time.sleep"), self.assertRaises(Incomplete):
            self.execute()
        self.assertEqual(self.api.writes, effects)

    def test_crash_before_combined_write_leaves_both_intents(self):
        def stop(phase, *args):
            if phase == "before":
                raise KeyboardInterrupt()

        self.api.hook = stop
        with self.assertRaises(KeyboardInterrupt):
            self.execute()
        with sqlite3.connect(self.state / "journal.db") as db:
            intents = db.execute("SELECT destination FROM events WHERE state='writing' ORDER BY rowid")
            self.assertEqual([row[0] for row in intents],
                             ["npm/panda-suite/versions/2.4.0", "npm/panda-suite/dist-tags/candidate-2.4.0"])
            row = db.execute("SELECT repository, channel, next_action FROM publication_attempts").fetchone()
            self.assertEqual(row, (REPOSITORY, "latest", "reauthorize and reobserve"))

    def test_partial_combined_create_never_triggers_candidate_repair(self):
        def lose_candidate(phase, *args):
            if phase == "after" and args == (0,):
                del self.api.registry["dist-tags"]["candidate-2.4.0"]
                raise TimeoutError()

        self.api.hook = lose_candidate
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, "incomplete registry pair"):
                self.execute()
            self.assertEqual(self.api.writes, [("PUT", "/panda-suite")])
            self.assertEqual(self.api.registry["dist-tags"], {"latest": "2.2.0"})
            self.assertFalse(self.api.assets)

    def test_store_refuses_direct_candidate_writes(self):
        items = list(self.release.destinations(self.release.verify()))
        store = remote.Store(self.release, items, self.api.connect("writer", 1),
                             self.authorize, remote.time.monotonic() + 30)
        with self.assertRaisesRegex(ValueError, "standalone candidate"):
            store.put(store.candidate.key, store.candidate.payload(), None)
        self.assertEqual(self.api.writes, [])

    def test_in_flight_newer_promotion_rejects_stale_compare_and_set(self):
        def compete(phase, *args):
            if phase == "before" and args[0] == 18:
                self.api.registry["dist-tags"]["latest"] = "2.10.0"

        self.api.hook = compete
        with self.assertRaises(PermissionError):
            self.execute()
        self.assertEqual(self.api.registry["dist-tags"]["latest"], "2.10.0")
        self.assertEqual(len(self.api.writes), 18)

    def test_replaced_download_cannot_pass_final_listing(self):
        self.execute()
        before = self.api.writes.copy()
        for role in ("writer", "consumer"):
            def replace(when, *args):
                if when == "request" and args[0] == role and args[2].endswith("/assets/2"):
                    first = self.api.inventory[0]
                    self.api.assets[100] = b"x" * first["size"]
                    first["id"] = 100

            self.api.hook = replace
            with self.subTest(role=role), self.assertRaisesRegex(ValueError, "asset changed"):
                self.execute()
            self.api.inventory[0]["id"] = 1
            self.assertEqual(self.api.writes, before)

    def test_unexpected_channel_change_even_to_an_older_version_stops_promotion(self):
        def race(when, *args):
            if when == "after" and args[0] == 17:
                self.api.registry["dist-tags"]["latest"] = "2.2.1"

        self.api.hook = race
        with self.assertRaises(Incomplete):
            self.execute()
        self.assertEqual(len(self.api.writes), 18)
        self.assertEqual(self.api.registry["dist-tags"]["latest"], "2.2.1")

    def test_stable_tag_cannot_target_a_prerelease(self):
        self.api.prerelease = True
        with self.assertRaisesRegex(ValueError, "wrong GitHub release"):
            self.execute()
        self.assertFalse(self.api.writes)

    def test_journal_never_splits_combined_intent_or_completion(self):
        items = list(self.release.destinations(self.release.verify()))
        with sqlite3.connect(":memory:", isolation_level=None) as db:
            journal = remote.PublicationJournal(db, self.release, items, "12.1", 1)
            db.executescript("""
                CREATE TRIGGER block_candidate BEFORE INSERT ON events
                WHEN NEW.state='writing' AND NEW.destination LIKE '%/candidate-%'
                BEGIN SELECT RAISE(ABORT, 'interrupted intent'); END;
                CREATE TRIGGER block_complete BEFORE UPDATE ON publication_attempts
                BEGIN SELECT RAISE(ABORT, 'interrupted completion'); END;
            """)
            for item, state in [(items[0], "writing"), (journal.record, "complete")]:
                with self.subTest(state=state):
                    with self.assertRaises(sqlite3.IntegrityError):
                        journal.note(item, state, "test")
                    self.assertFalse(db.execute("SELECT 1 FROM events WHERE state=?", (state,)).fetchall())
            self.assertEqual(db.execute("SELECT next_action FROM publication_attempts").fetchone(),
                             ("reauthorize and reobserve",))

    def test_replaced_state_lock_stops_before_next_mutation(self):
        def replace(when, *args):
            if when == "after" and args[0] == 0:
                lock = self.state / "stable.lock"
                lock.rename(self.state / "prior.lock")
                lock.touch()

        self.api.hook = replace
        with self.assertRaisesRegex(Incomplete, "lock"):
            self.execute()
        self.assertEqual(len(self.api.writes), 1)

    def test_generation_change_stops_stale_writer(self):
        def switch(phase, *args):
            if phase == "after" and args[0] == 0:
                self.generation = 91

        self.api.hook = switch
        with self.assertRaisesRegex(Incomplete, "generation"):
            self.execute()
        self.assertEqual(len(self.api.writes), 1)

    def test_writer_cannot_reuse_a_fence_on_resume(self):
        self.generation = 100
        self.execute()
        self.api.sessions.clear()
        for stale in (100, 99, True, None):
            self.generation = stale
            with self.subTest(stale=stale), self.assertRaisesRegex(ValueError, "generation"):
                self.execute()
        self.assertFalse(self.api.sessions)

    def test_same_dispatch_cannot_acquire_a_second_generation(self):
        self.execute()
        self.api.sessions.clear()
        self.attempt = 0
        self.generation = 2
        with self.assertRaisesRegex(ValueError, "replayed"):
            self.execute()
        self.assertFalse(self.api.sessions)
        with sqlite3.connect(self.state / "journal.db") as db:
            self.assertEqual(db.execute("SELECT * FROM publication_fences").fetchall(),
                             [(1, "12.1", self.release.tag, 1)])

    def test_late_promotion_from_another_runner_is_fenced_at_delivery(self):
        paused, resume = Event(), Event()
        self.api.generation = 1
        other = self.state / "other"
        other.mkdir()

        def delay(phase, *args):
            if phase == "before" and args[0] == 18:
                paused.set()
                if not resume.wait(15):
                    raise TimeoutError()

        self.api.hook = delay
        with ThreadPoolExecutor(max_workers=1) as pool:
            stale = pool.submit(self.execute)
            try:
                self.assertTrue(paused.wait(15))
                self.api.generation = 2
                self.api.hook = lambda *args: None
                remote.publish(self.release, other, lambda: 2, self.api.connect, run="13.1")
            finally:
                resume.set()
            with self.assertRaisesRegex(PermissionError, "expired generation at delivery"):
                stale.result(timeout=15)
        self.assertEqual(len(self.api.writes), 19)
        self.assertEqual(self.api.writes[-1][1], remote.TAGS + "latest")
        with sqlite3.connect(self.state / "journal.db") as db:
            self.assertEqual(db.execute("SELECT state FROM events ORDER BY rowid DESC LIMIT 1").fetchone(),
                             ("incomplete",))

    def test_final_registry_view_cannot_lose_verified_destinations(self):
        self.execute()
        before = self.api.writes.copy()
        for role in ("consumer", "writer"):
            for change in ("candidate", "version", "integrity"):
                with self.subTest(role=role, change=change):
                    doc = self.api.registry
                    doc["dist-tags"]["latest"] = "2.4.0" if role == "consumer" else "2.2.0"
                    saved = json.dumps(doc)
                    reads = 0

                    def alter(phase, *args):
                        nonlocal reads
                        if phase != "request" or args != (role, "GET", "/panda-suite"):
                            return
                        reads += 1
                        # Last registry observation on the consumer or just before promotion.
                        if reads == (4 if role == "consumer" else 8):
                            if change == "candidate":
                                del doc["dist-tags"]["candidate-2.4.0"]
                            elif change == "version":
                                del doc["versions"]["2.4.0"]
                            else:
                                doc["versions"]["2.4.0"]["dist"]["integrity"] = "substituted"

                    self.api.hook = alter
                    try:
                        with self.assertRaisesRegex(ValueError, "registry"):
                            self.execute()
                        self.assertEqual(before, self.api.writes)
                    finally:
                        self.api.registry = json.loads(saved)
                        self.api.writes[:] = before

    def test_consumer_cannot_ignore_a_transient_contradictory_channel(self):
        self.execute()
        before = self.api.writes.copy()
        original = self.api.connect

        contradict = True

        def connect(role, generation):
            request = original(role, generation)
            reads = 0

            def view(service, method, path, *args):
                nonlocal reads
                data = request(service, method, path, *args)
                if role == "consumer" and path == "/panda-suite":
                    reads += 1
                    doc = json.loads(data)
                    doc["dist-tags"]["beta"] = f"test-{reads}"
                    if contradict and reads == 2:
                        doc["dist-tags"]["latest"] = "2.10.0"
                    return json.dumps(doc).encode()
                return data

            return view

        self.api.connect = connect
        with self.assertRaises(Incomplete):
            self.execute()
        self.assertEqual(self.api.writes, before)
        contradict = False
        self.execute()
        self.assertEqual(self.api.writes, before)
    def test_each_consumer_destination_has_distinct_evidence(self):
        from unittest.mock import Mock
        items = list(self.release.destinations(self.release.verify()))
        values = {item.key: item.payload() for item in items}
        store = remote.Store(self.release, items, None, None, 0)
        for i, item in enumerate(items):
            with self.subTest(destination=item.key):
                for missing in (None, b"substitution"):
                    store.read = (values | {item.key: missing}).get
                    with patch("scripts.publish_release.time.sleep"), self.assertRaises(
                            Incomplete if missing is None else ValueError):
                        remote.readback(store, self.release, items, Mock(), "staged consumer")
                duplicate = list(items)
                duplicate[i] = items[i-1]
                with self.assertRaisesRegex(ValueError, "duplicate"):
                    remote.readback(store, self.release, duplicate, Mock(), "staged consumer")

    def test_staged_reader_must_agree_with_writer(self):
        original = self.api.connect
        for bad in ("metadata", "asset", "release", "candidate", "version", "inventory"):
            def connect(role, generation):
                request = original(role, generation)
                seen = set()

                def read(service, method, path, *args):
                    data = request(service, method, path, *args)
                    if role == "consumer":
                        first = path not in seen
                        seen.add(path)
                        if first and bad == "inventory" and "/assets?" in path:
                            return json.dumps(json.loads(data)[:-1]).encode()
                        if first and bad in ("version", "candidate") and path == "/panda-suite":
                            doc = json.loads(data)
                            if bad == "candidate":
                                del doc["dist-tags"]["candidate-2.4.0"]
                            else:
                                del doc["versions"]["2.4.0"]
                            return json.dumps(doc).encode()
                        if bad == "metadata" and path == "/panda-suite":
                            doc = json.loads(data)
                            del doc["versions"]["2.4.0"]["bin"]
                            return json.dumps(doc).encode()
                        if bad == "asset" and path.endswith("/assets/1"):
                            return b"x"*len(data)
                        if bad == "release" and "/tags/" in path:
                            return json.dumps(dict(json.loads(data), id=99)).encode()
                    return data
                return read

            self.api.connect = connect
            with self.subTest(bad=bad), self.assertRaises((Incomplete, ValueError)):
                self.execute()
            self.assertEqual(self.api.registry["dist-tags"]["latest"], "2.2.0")
            self.assertEqual(len(self.api.writes), 18)

    def test_executable_metadata_must_survive_even_on_repeat(self):
        self.execute()
        before = list(self.api.writes)
        meta = self.api.registry["versions"]["2.4.0"]
        good = meta.pop("bin")
        self.assertEqual(good, {"panda-suite": "bin/panda-suite.js"})
        for wrong in (None, {}, [], "bin/panda-suite.js", {"panda-suite": "other.js"},
                      dict(good, extra="bin/panda-suite.js")):
            if wrong is not None:
                meta["bin"] = wrong
            with self.assertRaisesRegex(ValueError, "executable"):
                self.execute()
            self.assertEqual(self.api.writes, before)
        meta["bin"] = good
        self.execute()
        self.assertEqual(self.api.writes, before)

    def test_late_cleanup_cannot_convert_refusal_to_retry(self):
        for status, failure in ((403, PermissionError), (200, Incomplete)):
            with patch.object(remote, "LocalConnection") as connection:
                clock = [0.0]
                conn = connection.return_value
                response = conn.getresponse.return_value
                response.status = status
                response.getheader.return_value = None
                conn.close.side_effect = lambda: clock.append(31)
                request = remote.relay(self.release, "writer", "1.1", 1)
                with patch.object(remote.time, "monotonic", side_effect=lambda: clock[-1]):
                    with self.assertRaises(failure):
                        request("npm", "GET", "/panda-suite", b"", None, 30)
                conn.request.assert_called_once()

    def test_first_admission_consumes_the_same_budget(self):
        clock = [0]
        def probe():
            clock[0] = 58
            with remote.operation(600):
                self.assertEqual(remote.remaining(600), 542)
        with patch.object(remote.time, "monotonic", side_effect=lambda: clock[0]), \
                patch.object(remote, "dispatch", side_effect=probe):
            remote.main()
        self.assertEqual(remote.remaining(600), 600)

    def test_expiry_after_delivery_stops_until_fresh_read(self):
        clock = [0.0]
        def delayed(when, *args):
            if when == "after":
                clock[0] = 601

        self.api.hook = delayed
        with patch.object(remote.time, "monotonic", side_effect=lambda: clock[0]):
            with self.assertRaisesRegex(Incomplete, "deadline"):
                self.execute()
        self.assertEqual(len(self.api.writes), 1)
        with sqlite3.connect(self.state / "journal.db") as db:
            self.assertEqual(db.execute("SELECT state FROM events ORDER BY rowid DESC LIMIT 1")
                             .fetchone(), ("incomplete",))
        self.api.hook = lambda *args: None
        self.execute()
        self.assertEqual(sum(path == "/panda-suite" for _, path in self.api.writes), 1)

    def test_elapsed_budget_cancels_inflight_transport(self):
        import subprocess
        import sys
        # Independent watchdog for the entire probe including lock reacquisition.
        for phase in ("progress", "headers", "body", "send", "admission", "fast"):
            with self.subTest(phase=phase):
                folder = self.state / phase
                folder.mkdir()
                result = subprocess.run([sys.executable, "-c", DEADLINE_PROBE, str(folder), phase],
                                        cwd=ROOT, timeout=5, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("released", result.stdout)
                print(result.stdout.strip())


DEADLINE_PROBE = r"""
from pathlib import Path
import socket, subprocess, sys, threading, time
from types import SimpleNamespace
from scripts import publish_remote as remote
from scripts.publish_release import locked, Incomplete

root = Path(sys.argv[1])
release = SimpleNamespace(commit="a"*40, tag="v2.4.0", checksum="b"*64)
headers = ("HTTP/1.1 200 OK\r\nConnection: close\r\nContent-Length: 60\r\n"
           "X-Panda-Guard: exclusive-v2\r\nX-Panda-Run: 1.1\r\nX-Panda-Generation: 1\r\n"
           "X-Panda-Record: " + release.checksum + "\r\n\r\n").encode()

def trial(phase):
    client, peer = socket.socketpair()
    calls = []
    def serve():
        with peer:
            try:
                if phase == "send":
                    time.sleep(.5)
                    return
                peer.recv(8192)
                if phase != "headers":
                    peer.sendall(headers)
                if phase == "fast":
                    peer.sendall(b"x"*60)
                    return
                if phase == "progress":
                    for _ in range(60):
                        peer.sendall(b"x")
                        time.sleep(.035)
                else:
                    while peer.recv(8192):
                        pass
            except OSError:
                pass
    class Transport(remote.LocalConnection):
        def connect(self):
            calls.append(self.host)
            self.sock = client
            self.sock.settimeout(self.timeout)
    remote.LocalConnection = Transport
    worker = threading.Thread(target=serve, daemon=True)
    worker.start()
    start = time.monotonic()
    remote.BUDGET = .2
    release.bundle, release.version = root, "2.4.0"
    release.verify = lambda: {}
    release.destinations = lambda _: [remote.Object.literal(f"test/key/{i}", b"x") for i in range(19)]
    try:
        if phase in ("send", "fast"):
            with locked(root, wait=False), remote.operation(.2):
                write = phase == "send"
                data = remote.relay(release, "writer", "1.1", 1)(
                    "npm", "PUT" if write else "GET", "/panda-suite",
                    b"x"*4000000 if write else b"", None, 10)
                assert phase == "fast" and data == b"x"*60
        else:
            remote.publish(release, root,
                           lambda: remote.authority(release, "1.1") if phase == "admission" else 1,
                           lambda role, gen: remote.relay(release, role, "1.1", gen), run="1.1")
            raise AssertionError("late success")
    except Incomplete as error:
        assert phase != "fast" and str(error) == "publication deadline"
    elapsed = time.monotonic()-start
    if phase != "fast":
        assert .18 <= elapsed < 1.2, elapsed
    if phase in ("progress", "headers", "body"):
        import sqlite3
        with sqlite3.connect(root/"journal.db") as db:
            assert list(db.execute("SELECT state FROM events ORDER BY rowid")) == [
                ("started",), ("incomplete",)]
    subprocess.run([sys.executable, "-c", "import fcntl,sys; f=open(sys.argv[1]); "
                    "fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)", str(root / "stable.lock")],
                   check=True, timeout=1)
    assert time.monotonic()-start < 1.2
    worker.join(.8)
    assert not worker.is_alive() and len(calls) == 1 and client.fileno() == -1
    assert not any(isinstance(t, threading.Timer) for t in threading.enumerate())
    print(phase, round(elapsed, 3), calls, "released")
trial(sys.argv[2])
"""
