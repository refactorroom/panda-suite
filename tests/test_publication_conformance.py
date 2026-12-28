"""Offline service contract. No production transport, mounts or credentials.

To check a separately provisioned isolated implementation, subclass
ContractCases and unittest.TestCase with a replacement fixture factory.
Only the fixture provisions grants, injects faults and observes provider
state. Client requests always use the three private sockets.
"""

import base64
from contextlib import closing, ExitStack
import hashlib
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import re
import socket
from socketserver import UnixStreamServer
import sqlite3
import subprocess
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch

from scripts import publish_remote as remote
from scripts.catalog import ROOT, unique
from scripts.publish_release import LATEST, REPOSITORY, sha

if __package__:
    from .test_publication import fixture
else:
    from test_publication import fixture


ROLES = ("admission", "writer", "consumer")
MAX_GENERATION = 2**63 - 1
PACKAGE = "/panda-suite"
STABLE = remote.TAGS + "latest"
CANARY = b"private-fixture-diagnostic"
WRITE_OK = (200, 201, 204)


def environment(root):
    return dict(PATH=os.environ["PATH"], HOME=str(root), TMPDIR=str(root),
                GIT_ALLOW_PROTOCOL="file", GIT_CONFIG_GLOBAL=os.devnull,
                GIT_CONFIG_NOSYSTEM="1", npm_config_offline="true",
                npm_config_update_notifier="false")


class PrivateConnection(HTTPConnection):
    def connect(self):
        if self.host not in ROLES:
            raise PermissionError("unknown fixture socket")
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(str(self.root / (self.host + ".sock")))


def bindings(release, run):
    return dict(Repository=REPOSITORY, Tag=release.tag, Commit=release.commit,
                Record=release.checksum, Channel="latest", Run=run)


def npm_document(release):
    name = f"panda-suite-{release.version}.tgz"
    data = (release.bundle / name).read_bytes()
    meta = json.loads((release.bundle / "package.json").read_bytes())
    meta["dist"] = dict(tarball="https://registry.npmjs.org/panda-suite/-/" + name,
                        integrity="sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode())
    return {"name": "panda-suite", "_id": "panda-suite", "versions": {release.version: meta},
            "dist-tags": {"candidate-" + release.version: release.version},
            "_attachments": {name: {"length": len(data), "content_type": "application/octet-stream",
                                    "data": base64.b64encode(data).decode()}}}


class CheckedServer(UnixStreamServer):
    def handle_error(self, request, client_address):
        self.service.errors.append(type(sys.exception()).__name__)


class Handler(BaseHTTPRequestHandler):
    # Send short replies together. The client can close after the status and headers.
    wbufsize = 8192

    def log_message(self, *args):
        pass

    def exchange(self):
        service = self.server.service
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            reply = service.exchange(
                self.server.role, self.command, self.path, self.headers, body)
            if reply is None:  # Simulated disconnect without an HTTP response.
                self.close_connection = True
                return
            status, headers, data = reply
        except PermissionError:
            status, headers, data = 403, {}, CANARY
        except Exception as error:
            service.errors.append(type(error).__name__)
            status, headers, data = 500, {}, b""
        self.send_response(status)
        # Correlate even a refusal to the requester, never to a replacement grant.
        runs = self.headers.get_all("X-Panda-Run", [])
        if len(runs) == 1 and re.fullmatch(r"[1-9][0-9]*\.[1-9][0-9]*", runs[0]):
            self.send_header("X-Panda-Run", runs[0])
        self.send_header("Content-Length", str(len(data)))
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        if data:
            self.wfile.write(data)

    do_GET = do_PUT = do_POST = exchange


def require(condition):
    if not condition:
        raise PermissionError("fixture refused request")


def remote_version(version):
    return tuple(map(int, version.split(".")))


class SocketFixture:
    """Synthetic provider. SQLite holds the actual objects, independently of the client journal."""

    def __init__(self, root, release):
        self.root, self.release = root, release
        self.db = root / "provider.db"
        items = list(release.destinations(release.verify()))
        self.expected = {item.key: item.payload() for item in items}
        self.version, self.candidate, *assets = self.expected
        self.release_id = 1
        self.main = self.release.commit
        self.names = {remote.asset_name(k.split("/", 2)[2]): k for k in assets}
        self.asset_ids = range(1, len(self.names) + 1)
        self.document = npm_document(release)
        self.generation = 0
        self.runs = set()
        self.errors, self.requests = [], []
        self.fault = None
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("CREATE TABLE objects (key TEXT PRIMARY KEY, data BLOB)")
            db.execute("INSERT INTO objects VALUES (?,?)", (LATEST, b"2.2.0"))
            db.execute("CREATE TABLE effects (key TEXT)")

    def start(self, stack):
        for role in ROLES:
            server = stack.enter_context(CheckedServer(str(self.root / (role + ".sock")), Handler))
            server.service, server.role = self, role
            thread = Thread(target=server.serve_forever, args=(0.01,), daemon=True)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)

    def grant(self, run):
        require(re.fullmatch(r"[1-9][0-9]*\.[1-9][0-9]*", run))
        require(run not in self.runs and self.generation < MAX_GENERATION)
        self.runs.add(run)
        self.run, self.active = run, True
        self.generation += 1
        self.previous = self.observe()[0].get(LATEST, b"absent").decode()

    def observe(self):
        with closing(sqlite3.connect(self.db)) as db:
            return (dict(db.execute("SELECT * FROM objects")),
                    [k for k, in db.execute("SELECT key FROM effects ORDER BY rowid")])

    def alter(self, key, data):
        """Out-of-band drift. Deliberately bypass the writer's effect log."""
        with closing(sqlite3.connect(self.db)) as db, db:
            if data is None:
                db.execute("DELETE FROM objects WHERE key=?", (key,))
            else:
                db.execute("INSERT OR REPLACE INTO objects VALUES (?,?)", (key, data))

    def exchange(self, role, method, path, headers, body):
        self.requests.append((role, method, path))
        upstream = headers["X-Panda-Upstream"]
        require(self.fault != "wrong principal")
        required = bindings(self.release, self.run)
        if role != "admission":
            required["Generation"] = str(self.generation)
        require(self.active and all(headers.get_all("X-Panda-" + k) == [v]
                                    for k, v in required.items()))
        require(len(headers.get_all("X-Panda-Upstream", [])) == 1)
        response = {"X-Panda-Record": required["Record"], "X-Panda-Guard": "exclusive-v2"}
        previous = headers.get_all("X-Panda-Previous", [])
        require(len(previous) == int(method != "GET"))
        if role == "admission":
            require((upstream, method, path) == ("control", "GET", "/authority"))
            r = self.release
            data = dict(run=self.run, generation=self.generation, environment="panda-release-production",
                        repository=REPOSITORY, channel="latest", tag=r.tag, main=r.commit, peeled=r.commit,
                        record_sha256=r.checksum, protected_main=True, protected_tag=True,
                        exclusive=True, policy_active=True)
            return 200, response, remote.encode(data)

        response["X-Panda-Generation"] = str(self.generation)
        if method != "GET":
            require(role == "writer")
            # Inject drift after admission, before the conditional write.
            if self.fault == "revoke":
                self.active = False
            if self.fault == "supersede":
                self.grant("99.1")
            if path == STABLE:
                if self.fault == "moved main":
                    self.main = "0" * 40
                if self.fault == "changed release":
                    self.release_id += 1
                if self.fault == "changed executable":
                    self.document["versions"][self.release.version]["bin"] = {}
                if self.fault == "late revocation":
                    self.active = False
                if self.fault == "late fence":
                    self.generation += 1
            if path == STABLE and self.fault == "missing candidate":
                self.alter(self.candidate, None)
            if path == STABLE and self.fault == "missing asset":
                self.alter(next(reversed(self.expected)), None)
            if path == STABLE and self.fault == "newer stable":
                self.alter(LATEST, b"2.10.0")
            if path == PACKAGE and self.fault in ("disconnect before", "lost before"):
                disconnect = self.fault == "disconnect before"
                self.fault = "unavailable"
                return None if disconnect else (503, {}, CANARY)
            self.write(upstream, method, path, body, previous[0], required)
            if path == PACKAGE and self.fault == "deny readback":
                self.fault = "masked denial"
            if path == PACKAGE and self.fault == "disconnect after":
                self.fault = "unavailable"
                return None
            if self.fault == "lost reply":
                self.fault = "unavailable"
                return 503, {}, CANARY
            return 200, response, b""
        if self.fault == "unavailable":
            return 503, {}, CANARY
        if role == "consumer" and self.fault == "late consumer" and LATEST in self.observe()[1]:
            return 404, {}, CANARY
        if self.fault == "masked denial" or (self.fault == "consumer" and role == "consumer"):
            return 404, {}, CANARY
        data = self.read(upstream, path)
        if self.fault == "partial":
            return 206, response, data
        if self.fault == "paginated" and "per_page" in path:
            response["Link"] = '</next>; rel="next"'
        return 200, response, data

    def read(self, upstream, path):
        r = self.release
        with closing(sqlite3.connect(self.db)) as db:
            if (upstream, path) == ("npm", PACKAGE):
                keys = {k for k, in db.execute("SELECT key FROM objects")}
                versions = {"2.2.0": {"name": "panda-suite", "version": "2.2.0"}}
                if self.version in keys:
                    versions.update(self.document["versions"])
                tags = {k.split("/")[-1]: v.decode() for k, v in db.execute(
                    "SELECT * FROM objects WHERE key IN (?,?)", (LATEST, self.candidate))}
                return remote.encode({"name": "panda-suite", "dist-tags": tags, "versions": versions})
            if upstream == "npm":
                require(path == f"/panda-suite/-/panda-suite-{r.version}.tgz")
                return db.execute("SELECT data FROM objects WHERE key=?", (self.version,)).fetchone()[0]
            require(upstream == "api")
            if path == f"{remote.RELEASES}/tags/{r.tag}":
                return remote.encode(dict(id=self.release_id, tag_name=r.tag, draft=False, prerelease=False))
            if path == f"{remote.RELEASES}/{self.release_id}/assets?per_page=100":
                sizes = dict(db.execute("SELECT key,length(data) FROM objects"))
                return remote.encode([dict(id=i, name=n, size=sizes[k], state="uploaded")
                                      for i, (n, k) in enumerate(self.names.items(), 1) if k in sizes])
            for i, key in enumerate(self.names.values(), 1):
                if path == f"{remote.RELEASES}/assets/{i}":
                    return db.execute("SELECT data FROM objects WHERE key=?", (key,)).fetchone()[0]
        raise PermissionError()

    def write(self, upstream, method, path, body, previous, admitted):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            require(self.main == self.release.commit and self.release_id == 1)
            require(self.active and admitted["Run"] == self.run
                    and admitted["Generation"] == str(self.generation))
            if (upstream, method, path) == ("npm", "PUT", STABLE):
                state = dict(db.execute("SELECT * FROM objects"))
                old = state.pop(LATEST, b"absent").decode()
                require(old == previous == self.previous and body == remote.encode(self.release.version))
                require(old == "absent" or remote_version(old) < remote_version(self.release.version))
                require(self.document == npm_document(self.release))
                self.check_staging(state)
                key = LATEST
                db.execute("INSERT OR REPLACE INTO objects VALUES (?,?)", (key, self.release.version.encode()))
            else:
                require(previous == "absent")
                if (upstream, method, path) == ("npm", "PUT", PACKAGE):
                    try:
                        document = json.loads(body, object_pairs_hook=unique)
                    except ValueError:
                        raise PermissionError() from None
                    require(json.dumps(document, sort_keys=True) == json.dumps(self.document, sort_keys=True))
                    key = self.version
                    keys = (key, self.candidate)
                else:
                    prefix = f"{remote.RELEASES}/{self.release_id}/assets?name="
                    require((upstream, method) == ("uploads", "POST") and path.startswith(prefix))
                    key = self.names.get(path[len(prefix):])
                    require(key and body == self.expected[key])
                    # A client can race a lost tag or bypass the initial observation.
                    pair = dict(db.execute("SELECT key, data FROM objects WHERE key IN (?, ?)",
                                           (self.version, self.candidate)))
                    require(not pair or pair == {k: self.expected[k] for k in (self.version, self.candidate)})
                    keys = (key,)
                for name in keys:
                    require(not db.execute("SELECT 1 FROM objects WHERE key=?", (name,)).fetchone())
                    db.execute("INSERT INTO objects VALUES (?,?)", (name, self.expected[name]))
            db.execute("INSERT INTO effects VALUES (?)", (key,))

    def check_staging(self, state):
        require(state == self.expected)


def run_client():
    """Fresh child. Exercise publish, authority and relay with only the socket address changed."""
    root = Path.cwd().resolve()
    sockets = {str(root / (role + ".sock")) for role in ROLES}

    def confine(event, args):
        if event == "socket.connect" and (args[0].family != socket.AF_UNIX or args[1] not in sockets):
            raise RuntimeError("unconfined connection")

    sys.addaudithook(confine)
    PrivateConnection.root = root
    remote.LocalConnection = PrivateConnection
    bundle, tag, commit, digest = sys.argv[3:]
    release = remote.Release(Path(bundle), tag, commit, digest)
    run = os.environ["GITHUB_RUN_ID"] + "." + os.environ["GITHUB_RUN_ATTEMPT"]
    print(os.getpid())
    try:
        remote.publish(release, root / "state", lambda: remote.authority(release, run),
                       lambda role, gen: remote.relay(release, role, run, gen), run=run)
    except (PermissionError, remote.Incomplete, ValueError) as error:
        raise SystemExit(type(error).__name__) from None


class ContractCases:
    """Create factory(root, release) and start(stack) with fresh private sockets.

    grant(run) provisions a new authenticated attempt. observe() returns a
    snapshot of destination bytes and ordered physical writes. alter(key,
    data) simulates external drift. Set fault to inject the named event.
    Supply release_id and the independently observed asset_ids. Record
    (role, method, path) requests and unexpected errors separately.
    """

    factory = SocketFixture

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        with patch.dict(os.environ, environment(root), clear=True):
            cls.release = fixture(root / "candidate", "2.3.0")
        cls.expected = {item.key: item.payload()
                        for item in cls.release.destinations(cls.release.verify())}
        cls.version, cls.candidate, *cls.assets = cls.expected
        cls.create = remote.encode(npm_document(cls.release))
        cls.promote = remote.encode(cls.release.version)

    def setUp(self):
        stack = self.enterContext(ExitStack())
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/tmp"))).resolve()
        self.assertEqual(self.root.stat().st_mode & 0o077, 0)
        self.service = self.factory(self.root, self.release)
        stack.callback(self.assertFalse, self.service.errors)
        self.service.start(stack)
        self.service.grant("10.1")
        self.run_id = "10.1"
        self.generation = self.authority()
        self.pids = set()
        self.assertEqual(len(self.expected), 19)

    def send(self, role="writer", upstream="npm", method="PUT", path=PACKAGE,
             body=None, previous="absent", **changes):
        fields = bindings(self.release, self.run_id) | {"Upstream": upstream}
        if role != "admission":
            fields["Generation"] = str(self.generation)
        if previous is not None:
            fields["Previous"] = previous
        headers = {"X-Panda-" + k: v for k, v in (fields | changes).items() if v is not None}
        headers["Cache-Control"] = "no-cache"
        headers["Content-Type"] = "application/octet-stream" if upstream == "uploads" else "application/json"
        headers["Accept"] = "application/octet-stream" if "/releases/assets/" in path else "application/json"
        with closing(PrivateConnection(role, timeout=5)) as connection:
            connection.root = self.root
            connection.request(method, path, self.create if body is None else body, headers)
            response = connection.getresponse()
            data = response.read()
            self.assertFalse(self.service.errors)
            run = headers.get("X-Panda-Run")
            expected = run if run and re.fullmatch(r"[1-9][0-9]*\.[1-9][0-9]*", run) else None
            self.assertEqual(response.getheader("X-Panda-Run"), expected)
            if response.status in WRITE_OK:
                self.assertEqual(response.getheader("X-Panda-Guard"), "exclusive-v2")
                self.assertEqual(response.getheader("X-Panda-Record"), self.release.checksum)
                if role != "admission":
                    self.assertEqual(response.getheader("X-Panda-Generation"), str(self.generation))
            return response.status, data

    def refused(self, **request):
        before = self.service.observe()
        status, _ = self.send(**request)
        self.assertTrue(self.service.observe() == before, "refused request changed provider state")
        self.assertIn(status, (400, 401, 403, 409, 412))

    def authority(self):
        status, data = self.send("admission", "control", "GET", "/authority", b"", None)
        self.assertEqual(status, 200)
        result = json.loads(data, object_pairs_hook=unique)
        generation = result.pop("generation")
        self.assertIs(type(generation), int)
        self.assertTrue(1 <= generation <= MAX_GENERATION)
        r = self.release
        expected = dict(repository=REPOSITORY, tag=r.tag, channel="latest",
                        main=r.commit, peeled=r.commit, record_sha256=r.checksum,
                        environment="panda-release-production", run=self.run_id,
                        protected_main=True, protected_tag=True, exclusive=True, policy_active=True)
        self.assertEqual(json.dumps(result, sort_keys=True), json.dumps(expected, sort_keys=True))
        return generation

    def stage(self):
        self.assertIn(self.send()[0], WRITE_OK)
        for key in self.assets:
            name = remote.asset_name(key.split("/", 2)[2])
            status, _ = self.send(upstream="uploads", method="POST",
                                  path=f"{remote.RELEASES}/{self.service.release_id}/assets?name={name}",
                                  body=self.expected[key])
            self.assertIn(status, WRITE_OK)
        self.assertTrue(self.service.observe() ==
                        (self.expected | {LATEST: b"2.2.0"}, [self.version, *self.assets]))

    def test_grants_are_bound_and_monotonic(self):
        for run in ("10.1", "10.2", "11.1"):
            if run != self.run_id:
                self.service.grant(run)
                self.run_id = run
            previous = self.generation
            self.generation = self.authority()
            if run != "10.1":
                self.assertGreater(self.generation, previous)
            self.assertEqual(self.authority(), self.generation)
        self.refused(Run="10.2")
        self.refused(Generation=str(previous))
        self.refused(Run="10.2", Generation=str(previous))
        self.refused(role="consumer", method="GET", body=b"", previous=None,
                     Run="10.2", Generation=str(previous))
        self.refused(role="consumer", method="GET", body=b"", previous=None,
                     Generation=str(previous))
        self.assertIn(self.send()[0], WRITE_OK)

    def test_error_responses_preserve_attempt_identity(self):
        self.refused(Run="10.2")
        self.refused(Run=None)
        self.refused(Run="malformed")
        for fault, expected in (("masked denial", 404), ("unavailable", 503)):
            self.service.fault = fault
            status, _ = self.send(method="GET", body=b"", previous=None)
            self.assertEqual(status, expected)

    def test_identity_role_and_upstream_denials(self):
        for field in ("Repository", "Tag", "Commit", "Record", "Channel", "Run"):
            for invalid in (None, "wrong"):
                with self.subTest(field=field, invalid=invalid):
                    self.refused(**{field: invalid})
                    self.refused(role="admission", upstream="control", method="GET",
                                 path="/authority", previous=None, body=b"", **{field: invalid})
        self.service.fault = "wrong principal"
        self.refused()
        self.refused(role="consumer", method="GET", body=b"", previous=None)
        self.refused(role="admission", upstream="control", method="GET",
                     path="/authority", previous=None, body=b"")
        self.service.fault = None
        for generation in (None, "0", "-1", "1.0", "01", str(MAX_GENERATION + 1)):
            with self.subTest(generation=generation):
                self.refused(Generation=generation)
        for request in (dict(role="admission"), dict(role="consumer"),
                        dict(role="consumer", upstream="control", path="/authority",
                             method="GET", body=b"", previous=None),
                        dict(upstream="control"), dict(upstream="api"), dict(upstream="uploads"),
                        dict(path="/different-package"), dict(path=remote.TAGS + "arbitrary"),
                        dict(previous=None), dict(previous="2.2.0")):
            with self.subTest(request=request):
                self.refused(**request)
        self.refused(role="consumer", method="GET", body=b"", previous=None, Generation="0")
        self.refused(role="writer", upstream="api", method="GET", path="/other",
                     body=b"", previous=None)
        self.refused(role="writer", upstream="uploads", method="POST",
                     path=f"{remote.RELEASES}/{self.service.release_id}/assets?name=unapproved",
                     body=b"unexpected")

    def test_revocation_and_replacement_at_delivery(self):
        for fault in ("revoke", "supersede"):
            with self.subTest(fault=fault):
                if fault == "supersede":
                    self.service.grant("10.2")
                    self.run_id = "10.2"
                self.service.fault = None
                self.generation = self.authority()
                self.service.fault = fault
                self.refused()

    def test_npm_pair_is_conditional_and_atomic(self):
        for field in ("_attachments", "versions", "dist-tags"):
            with self.subTest(field=field):
                doc = json.loads(self.create)
                del doc[field]
                self.refused(body=remote.encode(doc))
        doc = json.loads(self.create)
        attachment, = doc["_attachments"].values()
        attachment["data"] = "invalid"
        self.refused(body=remote.encode(doc))
        for key in (self.candidate, self.version):
            self.service.alter(key, b"occupied")
            self.refused()
            self.service.alter(key, None)
        self.assertIn(self.send()[0], WRITE_OK)
        self.assertTrue(self.service.observe() == (
            {LATEST: b"2.2.0", self.version: self.expected[self.version],
             self.candidate: self.expected[self.candidate]}, [self.version]))
        self.refused()

    def test_partial_pair_blocks_direct_writes(self):
        asset = self.assets[0]
        name = remote.asset_name(asset.split("/", 2)[2])
        upload = f"{remote.RELEASES}/{self.service.release_id}/assets?name={name}"
        tag = remote.TAGS + "candidate-" + self.release.version
        for key in (self.version, self.candidate):
            with self.subTest(present=key):
                self.service.alter(key, self.expected[key])
                self.refused()
                self.refused(path=tag, body=self.promote)
                self.refused(path=STABLE, body=self.promote, previous="2.2.0")
                self.refused(upstream="uploads", method="POST", path=upload, body=self.expected[asset])
                self.service.alter(key, None)

    def test_asset_creation_requires_approved_bytes_and_absence(self):
        key = self.assets[0]
        name = remote.asset_name(key.split("/", 2)[2])
        request = dict(method="POST", upstream="uploads",
                       path=f"{remote.RELEASES}/{self.service.release_id}/assets?name={name}", body=self.expected[key])
        self.refused(**(request | {"previous": "2.2.0"}))
        self.refused(**(request | {"body": b"wrong artifact"}))
        self.refused(**(request | {"upstream": "api"}))
        self.refused(role="consumer", **request)
        self.assertIn(self.send(**request)[0], WRITE_OK)
        self.refused(**request)

    def test_delivery_rechecks_release_and_authority(self):
        self.stage()
        for fault in ("moved main", "changed release", "changed executable",
                      "late revocation", "late fence"):
            with self.subTest(fault=fault):
                self.service.fault = fault
                self.refused(path=STABLE, body=self.promote, previous="2.2.0")
                self.service.main = self.release.commit
                self.service.release_id = 1
                self.service.document = npm_document(self.release)
                self.service.active = True
                self.service.generation = self.generation

    def test_promotion_requires_current_previous_and_every_staged_byte(self):
        self.stage()
        request = dict(path=STABLE, body=self.promote, previous="2.2.0")
        for previous in (None, "absent", "2.1.0"):
            self.refused(**(request | {"previous": previous}))
        for key, data in self.expected.items():
            for change in (None, bytes([data[0] ^ 1]) + data[1:]):
                with self.subTest(destination=key, missing=change is None):
                    self.service.alter(key, change)
                    self.refused(**request)
                    self.service.alter(key, data)
        self.refused(**(request | {"body": remote.encode("2.4.0")}))
        self.refused(role="consumer", **request)
        self.service.alter(LATEST, b"2.1.0")
        self.refused(**request)
        self.refused(**(request | {"previous": "2.1.0"}))
        self.service.alter(LATEST, b"2.2.0")
        self.assertIn(self.send(**request)[0], WRITE_OK)
        self.assertTrue(self.service.observe() ==
                        (self.expected | {LATEST: b"2.3.0"}, [self.version, *self.assets, LATEST]))

    def test_fresh_grant_cannot_demote_newer_stable(self):
        self.stage()
        self.service.alter(LATEST, b"2.10.0")
        self.service.grant("10.2")
        self.run_id = "10.2"
        self.generation = self.authority()
        self.refused(path=STABLE, body=self.promote, previous="2.10.0")

    def job(self, attempt, failure=None):
        run = f"10.{attempt}"
        if attempt > 1:
            self.service.grant(run)
            self.run_id = run
            previous = self.generation
            self.generation = self.authority()
            self.assertGreater(self.generation, previous)
        state = self.root / "state"
        state.mkdir(exist_ok=True)
        r = self.release
        start = len(self.service.requests)
        result = subprocess.run([
            sys.executable, "-I", "-B", "-c",
            "import sys; sys.path[:0] = sys.argv[1:3]; "
            "from test_publication_conformance import run_client; run_client()",
            str(ROOT), str(ROOT / "tests"), str(r.bundle), r.tag, r.commit, r.checksum,
        ], cwd=self.root, capture_output=True, timeout=60,
            env=dict(environment(self.root), GITHUB_RUN_ID="10", GITHUB_RUN_ATTEMPT=str(attempt)))
        self.assertFalse(self.service.errors)
        self.assertFalse(CANARY in result.stdout + result.stderr, "private response in client output")
        self.assertEqual(result.returncode, 1 if failure else 0, result.stderr)
        self.assertEqual(result.stderr.strip(), (failure or "").encode())
        pid = int(result.stdout)
        self.assertNotEqual(pid, os.getpid())
        self.assertNotIn(pid, self.pids)
        self.pids.add(pid)
        traffic = self.service.requests[start:]
        self.assertEqual(traffic[0], ("admission", "GET", "/authority"))
        with closing(sqlite3.connect((state / "journal.db").as_uri() + "?mode=ro", uri=True)) as db:
            db.row_factory = sqlite3.Row
            self.assertFalse(any(CANARY.decode() in row for row in db.iterdump()),
                             "private response in journal")
            fence, = db.execute("SELECT * FROM publication_fences WHERE attempt=?", (attempt,))
            self.assertEqual(tuple(fence), (self.generation, run, r.tag, attempt))
            receipt, = db.execute("SELECT * FROM publication_attempts WHERE attempt=?", (attempt,))
            action = "reauthorize and reobserve" if failure else "retain evidence"
            self.assertEqual(tuple(receipt), (r.tag, r.commit, r.checksum, attempt,
                                              REPOSITORY, "latest", action))
            rows = list(db.execute("SELECT * FROM events WHERE attempt=? ORDER BY rowid", (attempt,)))
        terminal = "incomplete" if failure else "complete"
        self.assertEqual([e["state"] for e in rows if e["state"] in ("incomplete", "complete")],
                         [terminal])
        self.assertEqual(rows[0]["state"], "started")
        self.assertEqual(rows[-1]["state"], terminal)
        self.assertEqual(rows[-1]["destination"], "release.json")
        self.assertEqual(rows[-1]["evidence"], failure or "remote consumer verified")
        self.assertEqual(rows[-1]["observed_sha256"], None if failure else r.checksum)
        for e in rows:
            self.assertEqual(tuple(e)[:4], (r.tag, r.commit, r.checksum, attempt))
        if not failure:
            self.check_matches(rows, "consumer")
            consumer = [path for role, method, path in traffic
                        if role == "consumer" and method == "GET"]
            ids = set(self.service.asset_ids)
            self.assertEqual(len(ids), 17)
            for i in ids:
                self.assertIn(f"{remote.RELEASES}/assets/{i}", consumer)
            self.assertIn(f"/panda-suite/-/panda-suite-{r.version}.tgz", consumer)
            self.assertEqual(rows[-2]["state"], "matched")
            self.assertEqual(rows[-2]["destination"], LATEST)
            self.assertEqual(rows[-2]["evidence"], "consumer final")
            self.assertEqual(rows[-2]["observed_sha256"], sha(self.expected[self.candidate]))
        return rows, traffic

    def check_matches(self, rows, phase):
        matches = {e["destination"]: e["observed_sha256"] for e in rows
                   if e["evidence"] == phase and e["state"] == "matched"
                   and e["expected_sha256"] == e["observed_sha256"]}
        expected = {key: sha(data) for key, data in self.expected.items()}
        if phase == "consumer":
            expected[LATEST] = sha(self.release.version.encode())
        self.assertEqual(len([e for e in rows if e["evidence"] == phase and e["state"] == "matched"]),
                         len(expected))
        self.assertEqual(matches, expected)

    def check_before_promotion(self, rows):
        promotion, = [i for i, row in enumerate(rows)
                      if row["destination"] == LATEST and row["state"] == "writing"]
        self.check_matches(rows[:promotion], "pre-promotion")
        self.check_matches(rows[:promotion], "staged consumer")

    def test_ambiguous_reads_never_authorize_creation(self):
        for attempt, fault in enumerate(("masked denial", "partial", "paginated"), 1):
            with self.subTest(fault=fault):
                before = self.service.observe()
                self.service.fault = fault
                failure = "Incomplete" if fault == "paginated" else "PermissionError"
                rows, traffic = self.job(attempt, failure)
                self.assertTrue(before == self.service.observe())
                self.assertFalse(any(e["state"] == "writing" for e in rows))
                self.assertTrue(all(method == "GET" for _, method, _ in traffic))
                self.assertTrue(any(role == "writer" for role, _, _ in traffic))

    def check_hold(self, attempt):
        before = self.service.observe()
        rows, traffic = self.job(attempt, "ValueError")
        self.assertTrue(self.service.observe() == before, "provider mutated an unresolved pair")
        self.assertTrue(any(role == "writer" and path == PACKAGE for role, _, path in traffic))
        self.assertEqual([p for _, method, p in traffic if method != "GET"], [])
        self.assertFalse(any(e["state"] == "writing" for e in rows))

    def test_version_without_candidate_cannot_be_repaired(self):
        self.service.alter(self.version, self.expected[self.version])
        for attempt in (1, 2):
            self.check_hold(attempt)

    def test_candidate_without_version_cannot_be_repaired(self):
        self.service.alter(self.candidate, self.expected[self.candidate])
        for attempt in (1, 2):
            self.check_hold(attempt)

    def test_conflicting_pair_blocks_assets_and_stable(self):
        for attempt, key in enumerate((self.candidate, self.version), 1):
            with self.subTest(conflict=key):
                for name in (self.candidate, self.version):
                    self.service.alter(name, b"2.1.0" if name == key else self.expected[name])
                self.check_hold(attempt)

    def test_exact_pair_skips_npm_creation(self):
        for name in (self.version, self.candidate):
            self.service.alter(name, self.expected[name])
        rows, traffic = self.job(1)
        self.check_before_promotion(rows)
        self.assertEqual([p for _, method, p in traffic if method == "PUT"], [STABLE])
        self.assertEqual(self.service.observe()[1], [*self.assets, LATEST])
        self.assertTrue(self.service.observe()[0] == self.expected | {LATEST: self.release.version.encode()})

    def test_missing_candidate_at_guarded_delivery_stays_blocked(self):
        self.service.fault = "missing candidate"
        rows, traffic = self.job(1, "PermissionError")
        self.check_before_promotion(rows)
        self.assertEqual(traffic[-1], ("writer", "PUT", STABLE))
        partial = dict(self.expected)
        del partial[self.candidate]
        self.assertTrue(self.service.observe() ==
                        (partial | {LATEST: b"2.2.0"}, [self.version, *self.assets]))
        self.service.fault = None
        self.check_hold(2)
        # Fixture setup only. A new grant alone cannot restore a partial pair.
        self.service.alter(self.candidate, self.expected[self.candidate])
        self.service.fault = "late consumer"
        resumed, retry = self.job(3, "PermissionError")
        self.check_before_promotion(resumed)
        self.assertEqual([p for _, method, p in retry if method != "GET"], [STABLE])
        self.assertEqual(retry[-1], ("consumer", "GET", PACKAGE))
        self.service.fault = None
        self.check_repeat(4)

    def test_partial_pair_never_moves_matching_or_newer_stable(self):
        self.service.alter(self.version, self.expected[self.version])
        self.service.alter(LATEST, self.release.version.encode())
        self.check_hold(1)
        self.service.alter(LATEST, b"2.10.0")
        self.check_hold(2)

    def check_pair_fault(self, fault, committed, error):
        self.service.fault = fault
        rows, traffic = self.job(1, error)
        self.assertEqual([p for _, method, p in traffic if method != "GET"], [PACKAGE])
        self.assertEqual([e["destination"] for e in rows if e["state"] == "writing"],
                         [self.version, self.candidate])
        pair = {k: self.expected[k] for k in (self.version, self.candidate)} if committed else {}
        self.assertTrue(self.service.observe() ==
                        (pair | {LATEST: b"2.2.0"}, [self.version] if committed else []))
        self.service.fault = None
        resumed, retry = self.job(2)
        first = next(i for i, (_, method, _) in enumerate(retry) if method != "GET")
        self.assertIn(("writer", "GET", PACKAGE), retry[:first])
        observed = [(e["destination"], e["state"]) for e in resumed
                    if e["evidence"] == "preflight"]
        self.assertEqual(observed, [(k, "matched" if k in pair else "missing") for k in self.expected])
        self.assertEqual([p for _, method, p in retry if method == "PUT"],
                         [STABLE] if committed else [PACKAGE, STABLE])
        self.check_before_promotion(resumed)
        self.check_repeat(3)

    def test_create_denied_before_delivery(self):
        self.check_pair_fault("revoke", False, "PermissionError")

    def test_readback_denied_after_create(self):
        self.check_pair_fault("deny readback", True, "PermissionError")

    def test_disconnected_before_create(self):
        self.check_pair_fault("disconnect before", False, "Incomplete")

    def test_disconnected_after_create(self):
        self.check_pair_fault("disconnect after", True, "Incomplete")

    def test_lost_reply_before_create(self):
        self.check_pair_fault("lost before", False, "Incomplete")

    def test_disagreeing_consumer_blocks_latest(self):
        self.service.fault = "consumer"
        rows, traffic = self.job(1, "PermissionError")
        self.check_matches(rows, "pre-promotion")
        self.assertNotIn(("writer", "PUT", STABLE), traffic)
        self.assertEqual(self.service.observe()[0][LATEST], b"2.2.0")
        self.service.fault = None
        resumed, retry = self.job(2)
        self.check_before_promotion(resumed)
        self.assertEqual([p for _, method, p in retry if method != "GET"], [STABLE])

    def test_clean_publication_and_read_only_repeat(self):
        rows, traffic = self.job(1)
        writes = [path for _, method, path in traffic if method != "GET"]
        self.assertEqual(len(writes), 19)
        self.assertEqual((writes[0], writes[-1]), (PACKAGE, STABLE))
        split = traffic.index(("writer", "PUT", STABLE))
        for part in (traffic[:split], traffic[split+1:]):
            paths = [path for role, method, path in part if role == "consumer" and method == "GET"]
            self.assertEqual(paths.count(f"/panda-suite/-/panda-suite-{self.release.version}.tgz"), 1)
            self.assertGreaterEqual(paths.count(PACKAGE), 3)
            self.assertEqual(sorted(path for path in paths if "/assets/" in path),
                             sorted(f"{remote.RELEASES}/assets/{i}" for i in self.service.asset_ids))
        self.assertEqual([e["destination"] for e in rows if e["state"] == "writing"],
                         [*self.expected, LATEST])
        self.check_before_promotion(rows)
        self.check_repeat(2)

    def test_lost_npm_reply_resume_and_read_only_repeat(self):
        self.service.fault = "lost reply"
        rows, _ = self.job(1, "Incomplete")
        self.assertEqual([e["destination"] for e in rows if e["state"] == "writing"],
                         [self.version, self.candidate])
        self.assertEqual([e["evidence"] for e in rows if e["state"] == "unknown"],
                         ["write acknowledgment lost"] + ["write readback"] * 3)
        self.assertTrue(self.service.observe() == (
            {LATEST: b"2.2.0", self.version: self.expected[self.version],
             self.candidate: self.expected[self.candidate]}, [self.version]))
        self.service.fault = None
        rows, traffic = self.job(2)
        writes = [path for _, method, path in traffic if method != "GET"]
        self.assertEqual(len(writes), 18)
        self.assertEqual(writes[-1], STABLE)
        self.assertEqual([e["destination"] for e in rows
                          if e["evidence"] == "preflight" and e["state"] == "matched"],
                         [self.version, self.candidate])
        self.assertEqual([e["destination"] for e in rows if e["state"] == "writing"],
                         [*self.assets, LATEST])
        self.check_before_promotion(rows)
        self.check_repeat(3)

    def check_repeat(self, attempt):
        before = self.service.observe()
        self.assertTrue(before == (self.expected | {LATEST: b"2.3.0"},
                                   [self.version, *self.assets, LATEST]))
        rows, traffic = self.job(attempt)
        self.assertTrue(all(method == "GET" for _, method, _ in traffic))
        self.check_matches(rows, "already promoted")
        self.assertFalse(any(e["state"] == "writing" for e in rows))
        self.assertTrue(before == self.service.observe())

    def test_late_consumer_failure_stays_incomplete(self):
        self.service.fault = "late consumer"
        _, traffic = self.job(1, "PermissionError")
        self.assertEqual(traffic[-1], ("consumer", "GET", PACKAGE))
        self.service.fault = None
        self.check_repeat(2)

    def check_drift(self, fault):
        self.service.fault = fault
        rows, traffic = self.job(1, "PermissionError")
        self.check_before_promotion(rows)
        self.assertEqual(traffic[-1], ("writer", "PUT", STABLE))
        expected = dict(self.expected)
        if fault == "missing asset":
            del expected[self.assets[-1]]
            expected[LATEST] = b"2.2.0"
        else:
            expected[LATEST] = b"2.10.0"
        self.assertTrue(self.service.observe() == (expected, [self.version, *self.assets]))

    def test_lost_asset_at_delivery_blocks_promotion(self):
        self.check_drift("missing asset")

    def test_competing_newer_stable_blocks_promotion(self):
        self.check_drift("newer stable")


class PublicationContract(ContractCases, unittest.TestCase):
    def test_generation_exhaustion_fails_closed(self):
        self.service.generation = MAX_GENERATION - 1
        self.service.grant("10.2")
        self.run_id = "10.2"
        self.assertEqual(self.authority(), MAX_GENERATION)
        with self.assertRaises(PermissionError):
            self.service.grant("10.3")
        self.assertEqual(self.authority(), MAX_GENERATION)

    def test_oracle_catches_permissive_promotion(self):
        self.stage()
        self.service.alter(self.assets[-1], None)
        request = dict(path=STABLE, body=self.promote, previous="2.2.0")
        self.refused(**request)
        with patch.object(self.service, "check_staging", return_value=None):
            with self.assertRaisesRegex(AssertionError, "changed provider state"):
                self.refused(**request)
        state, effects = self.service.observe()
        self.assertEqual(state[LATEST], b"2.3.0")
        self.assertNotIn(self.assets[-1], state)
        self.assertEqual(effects[-1], LATEST)
