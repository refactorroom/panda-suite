"""Run the tagged workflow's actual shell steps offline, with Git restricted to file URLs."""

from contextlib import closing, ExitStack
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
from socketserver import UnixStreamServer
import sqlite3
import subprocess
import tempfile
from threading import Thread
import unittest

import yaml

from scripts.catalog import ROOT
from scripts.release_parity import build
from scripts.publish_release import LATEST, REPOSITORY, Release

if __package__:
    from .test_release_parity import TAG, inputs
    from .test_remote_publication import Services
else:
    from test_release_parity import TAG, inputs
    from test_remote_publication import Services


def workflow():
    path = ROOT / ".github/workflows/release.yml"
    return yaml.load(path.read_text(), Loader=yaml.BaseLoader)


class Workflow(unittest.TestCase):
    def test_no_credential_or_privileged_job_before_trust(self):
        spec = workflow()
        self.assertEqual(spec["on"], {"push": {"tags": ["v*"]}})
        self.assertEqual(spec["permissions"], {})
        jobs = spec["jobs"]
        self.assertEqual(set(jobs), {"admit", "build", "publish"})
        gate, reader, writer = (jobs[name] for name in ("admit", "build", "publish"))
        self.assertEqual(gate["runs-on"], "ubuntu-latest")
        self.assertEqual([s.strip() for s in gate["if"].split("&&")], [
            "github.repository == 'refactorroom/panda-suite'",
            "github.ref_type == 'tag'", "github.ref_protected", "github.event.created",
            "!github.event.deleted", "!github.event.forced",
            "github.ref_name == vars.PANDA_RELEASE_TAG", "github.sha == vars.PANDA_RELEASE_COMMIT",
        ])
        for job in jobs.values():
            self.assertNotIn("permissions", job)
            self.assertNotIn("secrets", str(job))
            self.assertNotIn("token", str(job).lower())
            for step in job["steps"]:
                self.assertNotIn("uses", step)
                self.assertNotIn("$" + "{{", step["run"])
                self.assertNotIn("npm publish", step["run"])
        for job in (gate, reader):
            self.assertNotIn("environment", job)
            self.assertNotIn("--state", str(job))
        self.assertEqual(reader["needs"], "admit")
        self.assertEqual(reader["runs-on"], {"group": "panda-release-readers"})
        self.assertEqual(writer["needs"], "build")
        self.assertEqual(writer["environment"], "panda-release-rehearsal")
        self.assertEqual(writer["runs-on"], {"group": "panda-release-rehearsal"})
        self.assertEqual(writer["concurrency"], {
            "group": "panda-suite-stable", "cancel-in-progress": "false",
        })
        for job, source in ((gate, "vars.PANDA_RELEASE_SHA256"),
                            (reader, "needs.admit.outputs.checksum"),
                            (writer, "needs.build.outputs.checksum")):
            self.assertEqual(job["steps"][-1]["env"]["RECORD"], "$" + "{{ " + source + " }}")
        for job, step in ((gate, "source"), (reader, "verify")):
            self.assertEqual(job["outputs"]["checksum"], "$" + "{{ steps." + step +
                             ".outputs.checksum }}")

    def test_rehearse_twice_from_same_inputs_and_reject_changed_authority(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp).resolve()
            src = work / "source"
            approved = inputs(src, work, tools=True)
            commit = approved["decision"]["commit"]
            bundles, policies, state = work / "bundles", work / "approved", work / "state"
            for directory in (bundles, policies, state):
                directory.mkdir()
            checksum = build(src, TAG, bundles, work, approved)
            policy = policies / f"{TAG}.json"
            decision = dict(schema_version=1, repository=REPOSITORY, tag=TAG, commit=commit,
                            channel="latest", record_sha256=checksum)
            policy.write_text(json.dumps(decision))
            jobs = workflow()["jobs"]

            def run(name, *, tag=TAG, sha=commit, record=checksum, success=True):
                with tempfile.TemporaryDirectory(dir=work) as cwd:
                    out = work / (Path(cwd).name + ".out")
                    env = dict(
                        PATH=os.environ["PATH"], HOME=str(work), GIT_ALLOW_PROTOCOL="file",
                        GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0=f"url.{src.as_uri()}.insteadOf",
                        GIT_CONFIG_VALUE_0=f"https://github.com/{REPOSITORY}.git",
                        GITHUB_REF_NAME=tag, GITHUB_REF=f"refs/tags/{tag}",
                        GITHUB_SHA=sha, RECORD=record, GITHUB_OUTPUT=str(out),
                    )
                    for step in jobs[name]["steps"]:
                        script = step["run"].replace("/mnt/panda-releases", '"$HOME"').replace(
                            "/mnt/panda-rehearsal", '"$HOME/state"')
                        result = subprocess.run(["bash", "-c", script], cwd=cwd, env=env,
                                                text=True, capture_output=True, timeout=60)
                        if result.returncode:
                            break
                    self.assertEqual(result.returncode == 0, success, result.stderr)
                    if success and name != "publish":
                        self.assertEqual(out.read_text(), f"checksum={checksum}\n")
                    return result

            for tag in ("v2.4.0-rc.1", "v02.4.0", "v2.4.1", "v2.4.0;exit 0"):
                run("admit", tag=tag, success=False)
            run("admit", sha="0" * 40, success=False)
            run("admit")
            run("build", record="0" * 64, success=False)
            run("build")
            policy.write_text(json.dumps(dict(decision, channel="beta")))
            self.assertIn("policy", run("publish", success=False).stderr)
            policy.write_text(json.dumps(decision))
            self.assertEqual(list(state.iterdir()), [])
            self.assertIn("attempt 1", run("publish").stdout)
            self.assertIn("attempt 2", run("publish").stdout)
            with closing(sqlite3.connect(state / "destinations.db")) as db:
                self.assertEqual(db.execute("SELECT data FROM objects WHERE key=?",
                                            (LATEST,)).fetchone(), (b"2.4.0",))
            with closing(sqlite3.connect(state / "journal.db")) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM events WHERE state='writing'")
                                 .fetchone(), (20,))
            # A fresh protected-job checkout must still detect a removed tag.
            subprocess.run(["git", "tag", "-d", TAG], cwd=src, check=True, capture_output=True)
            self.assertIn("missing release tag", run("publish", success=False).stderr)
            self.assertTrue((bundles / TAG / "release.json").is_file())


class OfflineRelay(BaseHTTPRequestHandler):
    """Answer the actual protected client's HTTP over private Unix sockets only."""

    def log_message(self, *args):
        pass

    def handle_request(self):
        try:
            status, data = self.exchange()
        except Exception as exc:
            self.server.errors.append(exc)
            status, data = 403, b""
        self.send_response(status)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Panda-Guard", "exclusive-v2")
        self.send_header("X-Panda-Record", self.server.api.release.checksum)
        self.send_header("X-Panda-Run", self.server.api.run)
        self.send_header("X-Panda-Generation", str(self.server.api.generation))
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = handle_request

    def exchange(self):
        api, role = self.server.api, self.server.role
        release, generation = api.release, api.generation
        upstream = self.headers["X-Panda-Upstream"]
        for key, expected in (("Run", api.run), ("Repository", REPOSITORY), ("Tag", TAG),
                              ("Commit", release.commit), ("Record", release.checksum), ("Channel", "latest")):
            if self.headers["X-Panda-" + key] != expected:
                raise AssertionError(key)
        if role == "admission":
            if (upstream, self.command, self.path) != ("control", "GET", "/authority"):
                raise AssertionError("unexpected authority request")
            return 200, json.dumps(dict(
                repository=REPOSITORY, channel="latest", tag=TAG, main=release.commit,
                peeled=release.commit, record_sha256=release.checksum, protected_main=True,
                protected_tag=True, policy_active=api.allowed, exclusive=True, run=api.run,
                generation=generation, environment="panda-release-production")).encode()
        if self.headers["X-Panda-Generation"] != str(generation) or not api.allowed:
            raise AssertionError("expired writer")
        if role == "consumer" and self.command != "GET":
            raise AssertionError("consumer mutation")
        previous = self.headers.get("X-Panda-Previous")
        if (previous is None) != (self.command == "GET"):
            raise AssertionError("missing precondition or unexpected write")
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if api.interrupt and api.writes:
            return 503, b"private relay diagnostic"
        if role == "consumer":
            api.downloads.append((len(api.writes), self.path))
        data = api.connect(role, generation)(upstream, self.command, self.path, body,
                                             None if previous == "absent" else previous, 10)
        if api.interrupt and api.writes:
            return 503, b"private relay diagnostic"
        return 200, data


class ProtectedWorkflow(unittest.TestCase):
    def test_denied_interrupted_resumed_and_read_only_in_fresh_jobs(self):
        jobs = yaml.load((ROOT / ".github/workflows/publish.yml").read_text(), Loader=yaml.BaseLoader)["jobs"]
        with ExitStack() as stack:
            work = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/tmp"))).resolve()
            src = work / "source"
            approval = inputs(src, work, tools=True)
            commit = approval["decision"]["commit"]
            for name in ("bundles", "approved", "state"):
                (work / name).mkdir()
            checksum = build(src, TAG, work / "bundles", work, approval)
            policy = dict(schema_version=1, repository=REPOSITORY, tag=TAG, commit=commit,
                          channel="latest", record_sha256=checksum)
            (work / "approved" / f"{TAG}.json").write_text(json.dumps(policy))
            api = Services(Release(work / "bundles" / TAG, TAG, commit, checksum))
            errors = []
            for role in ("admission", "writer", "consumer"):
                server = stack.enter_context(UnixStreamServer(str(work / (role + ".sock")), OfflineRelay))
                server.api, server.role, server.errors = api, role, errors
                thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
                thread.start()
                stack.callback(thread.join)
                stack.callback(server.shutdown)

            # Substitute only the three protected mount points in memory, never on a runner.
            (work / "entry.py").write_text('''from pathlib import Path
import sys
home = Path.home()
def local(event, args):
    if event == "socket.connect" and args[1] not in {str(home / (role + ".sock"))
                                                     for role in ("admission", "writer", "consumer")}:
        raise PermissionError("not a test socket")
sys.addaudithook(local)
__file__ = "scripts/publish_remote.py"
text = Path(__file__).read_text()
for old, new in [("/mnt/panda-releases", home), ("/mnt/panda-publication", home / "state"),
                 ("/run/panda-release", home)]:
    assert old in text
    text = text.replace(old, str(new))
exec(compile(text, __file__, "exec"))
''')

            def job(name, attempt, success, **changes):
                api.run, api.generation = f"10.{attempt}", attempt
                env = dict(PATH=os.environ["PATH"], HOME=str(work), GIT_ALLOW_PROTOCOL="file",
                           GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_COUNT="1",
                           GIT_CONFIG_KEY_0=f"url.{src.as_uri()}.insteadOf",
                           GIT_CONFIG_VALUE_0=f"https://github.com/{REPOSITORY}.git",
                           GITHUB_OUTPUT=str(work / "output"), GITHUB_EVENT_NAME="workflow_dispatch",
                           GITHUB_REF="refs/tags/" + TAG, GITHUB_REF_TYPE="tag", GITHUB_REF_NAME=TAG,
                           GITHUB_REPOSITORY=REPOSITORY, GITHUB_REF_PROTECTED="true", GITHUB_SHA=commit,
                           GITHUB_RUN_ID="10", GITHUB_RUN_ATTEMPT=str(attempt), RECORD=checksum,
                           PANDA_RELEASE_SHA256=checksum, PANDA_RELEASE_TAG=TAG, PANDA_RELEASE_COMMIT=commit,
                           PANDA_ADMITTED_SHA256=checksum, PANDA_PUBLISH_ENABLED="true")
                script, = [step["run"] for step in jobs[name]["steps"]]
                script = script.replace("/mnt/panda-releases", '"$HOME"').replace(
                    "python3 -I scripts/publish_remote.py", 'python3 -I "$HOME/entry.py"')
                with tempfile.TemporaryDirectory(dir=work) as cwd:
                    result = subprocess.run(["bash", "-c", script], cwd=cwd, env=env | changes,
                                            text=True, capture_output=True, timeout=60)
                self.assertFalse(errors, errors)
                self.assertEqual(result.returncode == 0, success, result.stderr)
                self.assertNotIn("private relay diagnostic", result.stdout + result.stderr)
                return result

            job("admit", 1, True)
            self.assertEqual((work / "output").read_text(), f"checksum={checksum}\n")
            api.allowed, api.interrupt = False, False
            job("publish", 1, False, PANDA_ADMITTED_SHA256="0" * 64)
            job("publish", 1, False)
            self.assertFalse(api.sessions)
            api.downloads = []
            api.allowed, api.interrupt = True, True
            self.assertIn("Incomplete", job("publish", 2, False).stderr)
            self.assertEqual(len(api.writes), 1)
            api.interrupt = False
            self.assertIn("Verified remote consumer", job("publish", 3, True).stdout)
            self.assertEqual(len(api.writes), 19)
            self.assertTrue(api.writes[-1][1].endswith("/latest"))
            def independent(writes):
                paths = [p for count, p in api.downloads if count == writes]
                self.assertEqual(paths.count("/panda-suite/-/panda-suite-2.4.0.tgz"), 1)
                self.assertEqual(sorted(p.rsplit("/", 1)[1] for p in paths if "/assets/" in p),
                                 sorted(map(str, range(1, 18))))
                self.assertGreaterEqual(paths.count("/panda-suite"), 3)
            independent(18)
            independent(19)
            api.downloads.clear()
            job("publish", 4, True)
            independent(19)
            self.assertEqual(len(api.writes), 19)
            with closing(sqlite3.connect(work / "state/journal.db")) as db:
                self.assertEqual(db.execute("SELECT generation FROM publication_fences ORDER BY generation")
                                 .fetchall(), [(2,), (3,), (4,)])
                self.assertEqual(db.execute("SELECT state FROM events WHERE state IN ('incomplete','complete') "
                                            "ORDER BY rowid").fetchall(),
                                 [("incomplete",), ("complete",), ("complete",)])
                self.assertNotIn("private relay diagnostic", str(list(db.iterdump())))
