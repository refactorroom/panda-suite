"""Protected publication. Keep credentials and conditional writes at the trusted runner boundary."""

import base64
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import socket
import sys
import tempfile
import time
from threading import Timer

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.catalog import read_json, unique
from scripts.publish_release import (
    Incomplete, Journal, LATEST, Object, RECORD, REPOSITORY, Release,
    approved, locked, observe, operation, reconcile, remaining, require,
)

BUDGET = 600
PREFIX = "panda-path-"
RELEASES = f"/repos/{REPOSITORY}/releases"
TAGS = "/-/package/panda-suite/dist-tags/"


def asset_name(path):
    require(re.fullmatch(r"[A-Za-z0-9_./-]+", path) and
            not {"", ".", ".."}.intersection(path.split("/")), "unsafe asset path")
    if "/" in path or path.startswith((".", PREFIX)) or path.endswith("."):
        return PREFIX + path.encode().hex()
    return path


def asset_path(name):
    path = bytes.fromhex(name[len(PREFIX):]).decode() if name.startswith(PREFIX) else name
    require(asset_name(path) == name, "noncanonical asset name")
    return path


def encode(data):
    return json.dumps(data, separators=(",", ":")).encode()


def integrity(data):
    return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode()


class Store:
    """Map the T24 logical objects to npm and GitHub API operations."""

    def __init__(self, release, items, request, authorize, deadline):
        self.release, self.request = release, request
        self.authorize, self.deadline = authorize, deadline
        self.version, self.candidate, *assets = items
        self.paths = {item.key: item.key.split("/", 2)[2] for item in assets}
        self.names = {asset_name(path) for path in self.paths.values()}
        require(len(self.names) == len(assets) == len({n.lower() for n in self.names}), "asset collision")
        self.tag = self.candidate.key.split("/")[-1]
        self.tarball = f"panda-suite-{release.version}.tgz"
        self.download = "/panda-suite/-/" + self.tarball
        self.release_id = None
        self.seen_assets = {}
        self.stable = None
        self.seen_integrity = None
        self.seen_candidate = False
        self.consumer = False

    def call(self, service, path, method="GET", body=b"", previous=None):
        if time.monotonic() >= self.deadline:
            raise Incomplete("publication deadline")
        if method != "GET":
            self.authorize()
        left = self.deadline - time.monotonic()
        if left <= 0:
            raise Incomplete("publication deadline")
        data = self.request(service, method, path, body, previous, min(30, left))
        if time.monotonic() >= self.deadline:
            raise Incomplete("publication deadline")
        return data

    def get(self, service, path):
        return json.loads(self.call(service, path), object_pairs_hook=unique)

    def assets(self):
        release = self.get("api", f"{RELEASES}/tags/{self.release.tag}")
        number = release["id"]
        require(type(number) is int and number > 0 and release["tag_name"] == self.release.tag
                and release["draft"] is False and release["prerelease"] is False
                and self.release_id in (None, number), "wrong GitHub release")
        self.release_id = number
        rows = self.get("api", f"{RELEASES}/{number}/assets?per_page=100")
        # The closed inventory has 17 GitHub assets. A full page always contains extras.
        require(type(rows) is list and len(rows) <= len(self.names) < 100, "unexpected asset count")
        assets, ids = {}, set()
        for row in rows:
            name, key = row["name"], row["id"]
            require(name in self.names and name not in assets and type(key) is int and key > 0
                    and key not in ids and row["state"] == "uploaded" and type(row["size"]) is int
                    and row["size"] > 0 and asset_path(name) in self.paths.values(), "unexpected asset")
            assets[name] = row
            ids.add(key)
        # Uploads may add assets. A previously observed name cannot disappear or change identity.
        current = {name: (row["id"], row["size"]) for name, row in assets.items()}
        require(self.seen_assets.items() <= current.items(), "release asset changed during readback")
        if self.consumer:
            require(set(current) == self.names, "incomplete consumer inventory")
        self.seen_assets = current
        return assets

    def registry(self):
        doc = self.get("npm", "/panda-suite")
        require(doc["name"] == "panda-suite" and type(doc["dist-tags"]) is dict
                and type(doc["versions"]) is dict, "wrong registry document")
        # Every registry response, including a read of latest, describes both
        # effects of the same npm create. A partial pair needs investigation.
        present = self.release.version in doc["versions"]
        require(present == (self.tag in doc["dist-tags"]), "incomplete registry pair")
        if present:
            require(doc["dist-tags"][self.tag] == self.release.version, "registry candidate conflict")
            meta = doc["versions"][self.release.version]
            require(meta.get("bin") == {"panda-suite": "bin/panda-suite.js"},
                    "registry executable mismatch")
            dist = meta["dist"]
            require(meta["name"] == "panda-suite" and meta["version"] == self.release.version and
                    dist["tarball"] == "https://registry.npmjs.org" + self.download, "registry identity")
            sri = dist["integrity"]
            require(isinstance(sri, str) and sri and self.seen_integrity in (None, sri),
                    "registry integrity changed")
            self.seen_integrity = sri
            self.seen_candidate = True
        else:
            require(self.seen_integrity is None, "registry version disappeared")
        if self.consumer:
            require(self.seen_integrity and self.seen_candidate, "incomplete registry pair")
        return doc

    def read(self, key):
        if key in self.paths:
            asset = self.assets().get(asset_name(self.paths[key]))
            if asset is None:
                return None
            data = self.call("api", f"{RELEASES}/assets/{asset['id']}")
            require(len(data) == asset["size"], "asset size mismatch")
            return data
        doc = self.registry()
        tags = doc["dist-tags"]
        if key == LATEST:
            self.stable = tags.get("latest")
        elif tags.get("latest") != self.stable:
            raise Incomplete("stable channel changed during registry verification")
        if key == self.version.key:
            if self.release.version not in doc["versions"]:
                return None
            data = self.call("npm", self.download)
            require(self.seen_integrity == integrity(data), "registry integrity")
            return data
        require(key in (LATEST, self.candidate.key), "unknown destination")
        name = key.split("/")[-1]
        if name not in tags:
            return None
        value = tags[name]
        require(isinstance(value, str), "invalid registry tag")
        return value.encode()

    def put(self, key, data, previous):
        if key == self.version.key:
            require(previous is None and self.read(self.candidate.key) is None, "candidate already bound")
            meta = read_json(self.release.bundle / "package.json")
            meta["dist"] = dict(integrity=integrity(data), tarball="https://registry.npmjs.org" + self.download)
            document = {
                "_id": "panda-suite", "name": "panda-suite",
                "versions": {self.release.version: meta}, "dist-tags": {self.tag: self.release.version},
                "_attachments": {self.tarball: {"content_type": "application/octet-stream",
                                                 "length": len(data), "data": base64.b64encode(data).decode()}},
            }
            self.call("npm", "/panda-suite", "PUT", encode(document))
        elif key == self.candidate.key:
            raise ValueError("standalone candidate write forbidden")
        elif key == LATEST:
            self.call("npm", TAGS + key.split("/")[-1], "PUT", encode(data.decode()),
                      None if previous is None else previous.decode())
        else:
            name = asset_name(self.paths[key])
            require(previous is None and self.release_id is not None, "immutable asset")
            self.call("uploads", f"{RELEASES}/{self.release_id}/assets?name={name}", "POST", data)


def readback(store, release, items, journal, phase):
    """Use only known local paths to reconstruct the remote bundle from fresh downloads."""
    expected = list(release.destinations(release.verify()))
    require(len(items) == 19 and items == expected, "missing, duplicate or unexpected destination")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        for item in items:
            data = observe(store, item, journal, phase)
            if item.key == store.version.key:
                name = store.tarball
            elif item.key == store.candidate.key or item.key.endswith("/" + RECORD + ".sha256"):
                continue  # Both literals were verified by observe. Neither belongs inside the set.
            else:
                name = store.paths[item.key]
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        require(set(store.assets()) == store.names, "incomplete asset set")
        Release(root, release.tag, release.commit, release.checksum).verify()


class PublicationJournal(Journal):
    """Keep recovery coordinates and both effects of npm's single create request."""

    def __init__(self, db, release, items, run, generation):
        self.version, self.candidate = items[:2]
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS publication_fences (
                generation INTEGER PRIMARY KEY, workflow_run TEXT UNIQUE NOT NULL,
                tag TEXT, attempt INTEGER, UNIQUE(tag, attempt))""")
            last, = db.execute("SELECT COALESCE(MAX(generation), 0) FROM publication_fences").fetchone()
            require(generation > last, "stale publication generation")
            require(not db.execute("SELECT 1 FROM publication_fences WHERE workflow_run=?", (run,)).fetchone(),
                    "replayed workflow attempt")
            super().__init__(db, release)
            db.execute("INSERT INTO publication_fences VALUES (?,?,?,?)",
                       (generation, run, release.tag, self.run[-1]))
            db.execute("""CREATE TABLE IF NOT EXISTS publication_attempts (
                tag TEXT, commit_sha TEXT, record_sha256 TEXT, attempt INTEGER,
                repository TEXT, channel TEXT, next_action TEXT, PRIMARY KEY(tag, attempt))""")
            db.execute("INSERT INTO publication_attempts VALUES (?,?,?,?,?,?,?)",
                       (*self.run, REPOSITORY, "latest", "reauthorize and reobserve"))

    def note(self, item, state, evidence, observed=None):
        combined = item == self.version and state == "writing"
        if not combined and state != "complete":
            return super().note(item, state, evidence, observed)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            super().note(item, state, evidence, observed)
            if combined:
                super().note(self.candidate, state, "combined npm create")
            else:
                changed = self.db.execute(
                    """UPDATE publication_attempts SET next_action='retain evidence'
                       WHERE tag=? AND commit_sha=? AND record_sha256=? AND attempt=?""", self.run)
                require(changed.rowcount == 1, "missing publication attempt")


def publish(release, state, authorize, connect, *, run):
    """Serialize cooperating runners and require service-side fencing for every mutation."""
    require(re.fullmatch(r"[1-9][0-9]*\.[1-9][0-9]*", run), "invalid workflow attempt")
    with operation(BUDGET) as deadline:
        return _publish(release, state, authorize, connect, run, deadline)


def _publish(release, state, authorize, connect, run, deadline):
    latest = Object.literal(LATEST, release.version.encode())
    with locked(state, wait=False, guarded=True) as (db, check_lock):
        generation = None

        def check():
            remaining(30)
            check_lock()
            release.verify()
            remaining(30)
            observed = authorize()
            require(type(observed) is int and 0 < observed < 2**63, "invalid publication generation")
            if generation is not None and generation != observed:
                raise Incomplete("publication generation changed")
            check_lock()
            if time.monotonic() >= deadline:
                raise Incomplete("publication deadline")
            return observed

        generation = check()
        items = list(release.destinations(release.verify()))
        require(len(items) == len({item.key for item in items}) == 19, "unexpected release shape")
        journal = PublicationJournal(db, release, items, run, generation)
        try:
            writer = Store(release, items, connect("writer", generation), check, deadline)

            def independent():
                check()
                request = connect("consumer", generation)
                require(request is not writer.request, "consumer must be independent")
                reader = Store(release, items, request, check, deadline)
                # Constrain the release ID before following any returned asset paths.
                reader.release_id = writer.release_id
                reader.consumer = True
                return reader

            def compare(reader):
                require(reader.release_id == writer.release_id and reader.seen_assets == writer.seen_assets
                        and reader.seen_candidate and reader.seen_integrity == writer.seen_integrity,
                        "independent release identity changed")

            current = observe(writer, latest, journal, "admission", allow_missing=True)
            if current == latest.source:
                readback(writer, release, items, journal, "already promoted")
            else:
                # Do not create a missing version or asset before discovering a
                # later immutable conflict. Reconcile still reads again per write.
                for item in items:
                    observe(writer, item, journal, "preflight", allow_missing=True)
                for item in items:
                    reconcile(writer, item, journal, "stage")
                readback(writer, release, items, journal, "pre-promotion")
                staged = independent()
                predecessor = observe(staged, latest, journal, "consumer predecessor", allow_missing=True)
                if predecessor != current:
                    raise Incomplete("independent predecessor changed")
                readback(staged, release, items, journal, "staged consumer")
                compare(staged)
                check()
                reconcile(writer, latest, journal, "promote", expected_previous=current)
            consumer = independent()
            if current != latest.source:
                require(consumer.request is not staged.request, "consumer session reused")
            observe(consumer, latest, journal, "consumer")
            readback(consumer, release, items, journal, "consumer")
            compare(consumer)
            observe(consumer, latest, journal, "consumer final")
            check()
        except BaseException as exc:
            journal.note(journal.record, "incomplete", type(exc).__name__)
            raise
        journal.note(journal.record, "complete", "remote consumer verified", release.checksum)
        return journal.run[-1]


def admit(release, inputs, env):
    required = {
        "GITHUB_REPOSITORY": REPOSITORY, "GITHUB_EVENT_NAME": "workflow_dispatch",
        "GITHUB_REF": "refs/tags/" + release.tag, "GITHUB_REF_PROTECTED": "true",
        "GITHUB_REF_TYPE": "tag", "GITHUB_REF_NAME": release.tag,
        "PANDA_ADMITTED_SHA256": release.checksum,
        "GITHUB_SHA": release.commit, "PANDA_PUBLISH_ENABLED": "true",
        "PANDA_RELEASE_TAG": release.tag, "PANDA_RELEASE_COMMIT": release.commit,
        "PANDA_RELEASE_SHA256": release.checksum,
    }
    require(all(env.get(key) == value for key, value in required.items()), "dispatch refused")
    approved(inputs, release.tag, release.commit, release.checksum)


class LocalConnection(http.client.HTTPConnection):
    """A fixed protected socket, never a URL from an API response or a checkout."""
    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(f"/run/panda-release/{self.host}.sock")


def relay(release, role, run, generation=None):
    """Run service-specific HTTP requests through a separately controlled writer or consumer.

    The service enforces conditional writes at delivery. A local lock cannot fence
    a previously accepted but delayed update to an npm tag.
    """
    require(role in ("admission", "writer", "consumer"), "unknown session")

    require(role == "admission" or type(generation) is int and 0 < generation < 2**63,
            "missing publication generation")

    def request(service, method, path, body, expected, timeout):
        services = ("control",) if role == "admission" else ("api", "uploads", "npm")
        require(service in services and path.startswith("/") and not path.startswith("//"),
                "unknown upstream")
        require(method == "GET" or (role == "writer" and method in ("POST", "PUT")), "read-only session")
        headers = {
            "X-Panda-Upstream": service, "X-Panda-Repository": REPOSITORY,
            "X-Panda-Commit": release.commit, "X-Panda-Tag": release.tag,
            "X-Panda-Record": release.checksum, "X-Panda-Channel": "latest",
            "Content-Type": "application/octet-stream" if service == "uploads" else "application/json",
            "Accept": "application/octet-stream" if "/releases/assets/" in path else "application/json",
            "Cache-Control": "no-cache", "X-Panda-Run": run,
        }
        if generation is not None:
            headers["X-Panda-Generation"] = str(generation)
        if method != "GET":
            headers["X-Panda-Previous"] = "absent" if expected is None else expected
        timeout = remaining(timeout)
        end = time.monotonic() + timeout
        conn = LocalConnection(role, timeout=timeout)
        timer = sock = response = None

        def cancel():
            # getresponse() may detach the socket on Connection: close.
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

        try:
            conn.connect()
            sock = conn.sock.dup()
            timer = Timer(max(0, end - time.monotonic()), cancel)
            timer.start()
            remaining(timeout)
            conn.request(method, path, body, headers)
            response = conn.getresponse()
            if response.status in (408, 429, 502, 503, 504):
                raise ConnectionError("unknown delivery")
            # A 404 may be a private repository or a masked denial. Never infer absence.
            if response.status not in ((200,) if method == "GET" else (200, 201, 204)):
                raise PermissionError("upstream refused operation")
            if (response.getheader("Link") or response.getheader("X-Panda-Record") != release.checksum
                    or response.getheader("X-Panda-Run") != run
                    or response.getheader("X-Panda-Guard") != "exclusive-v2"
                    or (generation is not None and response.getheader("X-Panda-Generation") != str(generation))):
                raise Incomplete("missing protected response")
            data = response.read()
        except PermissionError:
            raise
        except (OSError, http.client.HTTPException) as error:
            remaining(timeout)
            if isinstance(error, http.client.HTTPException):
                raise ConnectionError("incomplete upstream response") from None
            raise
        finally:
            if timer is not None:
                timer.cancel()
                timer.join()
            if sock is not None:
                sock.close()
            if response is not None:
                response.close()
            conn.close()
        # Check even a successful short read, without masking a definitive denial.
        remaining(timeout)
        if time.monotonic() >= end:
            raise TimeoutError("relay deadline")
        return data

    return request


def authority(release, run):
    """Require current admission from outside the candidate and before opening a writer."""
    check = relay(release, "admission", run)
    raw = check("control", "GET", "/authority", b"", None, remaining(10))
    actual = json.loads(raw, object_pairs_hook=unique)
    generation = actual.pop("generation", None)
    require(type(generation) is int and 0 < generation < 2**63, "invalid publication generation")
    expected = dict(run=run, environment="panda-release-production",
                    repository=REPOSITORY, channel="latest", tag=release.tag, main=release.commit,
                    peeled=release.commit, record_sha256=release.checksum, protected_main=True,
                    protected_tag=True, exclusive=True, policy_active=True)
    require(actual == expected and all(actual[k] is True for k in expected if expected[k] is True),
            "current authorization or exclusive writer unavailable")
    return generation


def main():
    # Start before the first protected Git check. A nested retry cannot extend it.
    with operation(BUDGET):
        dispatch()


def dispatch():
    inputs = Path("/mnt/panda-releases")
    tag = os.environ["PANDA_RELEASE_TAG"]
    release = Release(inputs / "bundles" / tag, tag, os.environ["PANDA_RELEASE_COMMIT"],
                      os.environ["PANDA_RELEASE_SHA256"])

    run = os.environ["GITHUB_RUN_ID"] + "." + os.environ["GITHUB_RUN_ATTEMPT"]

    def authorize():
        admit(release, inputs, os.environ)
        return authority(release, run)

    # Check the dispatch before touching durable state. The lease is checked under the lock.
    admit(release, inputs, os.environ)
    attempt = publish(release, Path("/mnt/panda-publication"), authorize,
                      lambda role, generation: relay(release, role, run, generation), run=run)
    print(f"Verified remote consumer for {release.tag}, attempt {attempt}, record {release.checksum}")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        raise SystemExit(f"Publication incomplete ({type(error).__name__}). Inspect the protected journal.") from None
