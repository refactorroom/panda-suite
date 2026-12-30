"""A synthetic tag and target archive shapes, never a live upgrade or binary claim."""

import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from scripts.check_manifest_parity import ROOT, parity
from scripts.release_parity import (
    HOSTS, INDEX, INVENTORY, MANIFESTS, NOTICES, RECORD, TARGETS, build, digest,
    files, host_payload, read_json, revision, validator, verify,
)
from validator.build import dependency_pins, reader_files

VERSION = "2.4.0"
TAG = "v" + VERSION


def project(path, **changes):
    path.write_text(json.dumps(dict(read_json(path), **changes), indent=2) + "\n")


def candidate(root, version=VERSION, *, tools=False):
    tag = "v" + version
    root.mkdir()
    for name in ("bin", "contracts", "skills", "docs", "site"):
        shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
    for name in (*MANIFESTS, *NOTICES, "README.md", "README.th.md", "profiles.json", "package.json",
                 *(src for src, _ in reader_files())):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, root / name)
    if tools:
        # Workflow subprocesses resolve the classifier's frozen baseline in their own checkout.
        shutil.copytree(ROOT / "tests/fixtures/releases", root / "tests/fixtures/releases")
        for name in ("scripts", "validator"):
            for module in (ROOT / name).glob("*.py"):
                shutil.copyfile(module, root / name / module.name)
    if tag != TAG:
        notes = (root / f"docs/{TAG}.md").read_text()
        (root / f"docs/{tag}.md").write_text(notes.replace(TAG, tag))
    project(root / "package.json", version=version)
    project(root / "plugin.json", author={"name": "Preserved"})
    errors = parity(root, write=True)
    if errors:
        raise ValueError(errors)

    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.email=fixture@example.invalid", "-c", "user.name=Fixture",
             "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgSign=false",
             "-c", "tag.gpgSign=false", *args], cwd=root,
            env={"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": os.devnull,
                 "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file"},
        ).decode().strip()

    git("init", "-q", "-b", "main")
    git("add", "-f", ".")
    git("commit", "-qm", "Synthetic release")
    git("tag", tag)
    return dict(version=version, compatibility="compatible", commit=git("rev-parse", "HEAD"),
                notes_sha256=digest(root / f"docs/{tag}.md"))


def runtime(target, version=VERSION):
    deps = dict(dependency_pins())
    readers = {dest: digest(ROOT / src) for src, dest in reader_files()}
    info = dict(version=version, platform=target, python="3.12.1", dependencies=deps, readers=readers)
    members = {dest: ((ROOT / src).read_bytes(), False) for src, dest in reader_files()}
    binary = (bytes.fromhex("cffaedfe0c000001") if target == "darwin-arm64"
              else b"\x7fELF\x02\x01" + bytes(12) + b"\x3e\x00")
    members["bin/python3.12"] = binary, True
    members["runtime.json"] = json.dumps(info).encode(), False
    for name in ("LICENSE", "NOTICES.txt", "lib/python3.12/os.py"):
        members[name] = b"fixture", False
    for name, pin in deps.items():
        key = name.lower().replace("-", "_")
        members[f"deps/{key}-{pin}.dist-info/METADATA"] = b"fixture", False
    return members


def inputs(root, work, version=VERSION, *, tools=False):
    result = dict(decision=candidate(root, version, tools=tools), validators={})
    for target in TARGETS:
        archive = work / f"validator-{version}-{target}.tar"
        host_payload(archive, runtime(target, version))
        result["validators"][target] = digest(archive)
    return result


class FixtureIsolation(unittest.TestCase):
    def test_git_redirection_cannot_change_an_outer_repository(self):
        for fixture in ("pin", "release"):
            with self.subTest(fixture=fixture), tempfile.TemporaryDirectory() as tmp:
                outer = Path(tmp) / "outer"
                env = dict(PATH=os.environ["PATH"], HOME=tmp, TMPDIR=tmp, GIT_CONFIG_NOSYSTEM="1")
                subprocess.run(["git", "init", "-q", str(outer)], env=env, check=True)
                (outer / "keep").write_text("unrelated")
                subprocess.run(["git", "add", "keep"], cwd=outer, env=env, check=True)
                repo = outer / ".git"

                def snapshot():
                    return {f.relative_to(outer): digest(f) for f in outer.rglob("*") if f.is_file()}

                before = snapshot()
                redirected = dict(env, GIT_DIR=str(repo), GIT_WORK_TREE=str(outer),
                                  GIT_INDEX_FILE=str(repo / "index"))
                if fixture == "pin":
                    script = "console.log(require('./tests/cli-fixture').pinned({after() {}}))"
                    cli = subprocess.check_output(["node", "-e", script], cwd=ROOT, env=redirected, text=True)
                    source = Path(cli.strip()).parents[1]
                    self.assertTrue(source.resolve().is_relative_to(Path(tmp).resolve()))
                    ref = "HEAD"
                else:
                    source = Path(tmp) / "source"
                    with patch.dict(os.environ, redirected, clear=True):
                        candidate(source)
                    ref = "refs/tags/" + TAG
                self.assertEqual(snapshot(), before)
                subprocess.run(["git", "rev-parse", "--verify", ref], cwd=source, env=env,
                               stdout=subprocess.DEVNULL, check=True)


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.work = Path(temp.name).resolve()
        cls.root = cls.work / "source"
        cls.approval = inputs(cls.root, cls.work)
        cls.checksum = build(cls.root, TAG, cls.work, cls.work, cls.approval)
        cls.bundle = cls.work / TAG

    def test_all_projections_and_detached_record(self):
        record = verify(self.bundle, self.checksum)
        self.assertEqual(record["commit"], self.approval["decision"]["commit"])
        self.assertEqual(record["tag"], TAG)
        self.assertEqual(record["inventory_sha256"], digest(self.root / INVENTORY))
        self.assertNotIn(RECORD, [a["name"] for a in record["artifacts"]])
        self.assertEqual(len(record["artifacts"]), 16)
        for path in ("package.json", "plugin.json", ".claude-plugin/plugin.json", INDEX):
            self.assertEqual(read_json(self.bundle / path)["version"], VERSION)
        self.assertEqual(read_json(self.bundle / "plugin.json")["author"], {"name": "Preserved"})
        for _, market in HOSTS.values():
            self.assertEqual((self.bundle / market).read_bytes(), (ROOT / market).read_bytes())
        for readme in ("README.md", "README.th.md"):
            self.assertIn(f"**{VERSION}** · 35 ", (self.root / readme).read_text())
        with self.assertRaises(FileExistsError):
            build(self.root, TAG, self.work, self.work, self.approval)

    def test_detached_migration_guides(self):
        # Never use the checkout or resolve through a case-insensitive filesystem.
        def follow(root, name, target):
            members = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}
            path, sep, fragment = target.partition("#")
            if (path or name) not in members or not sep or fragment != "v240":
                raise ValueError("missing local guide")
            text = members[path or name].read_text()
            if text.count("\n## v2.4.0\n") != 1:
                raise ValueError("missing anchor")
            return text.split("\n## v2.4.0\n")[1].strip()

        with tempfile.TemporaryDirectory() as tmp:
            isolated = Path(tmp)
            note = isolated / f"v{VERSION}.md"
            shutil.copyfile(self.bundle / "docs" / note.name, note)
            self.assertEqual(digest(note), self.approval["decision"]["notes_sha256"])
            _, en, th = note.read_text().split("\n## ")
            guides = {"README.md": en, "README.th.md": th}
            for archive in [f"panda-suite-{VERSION}.tgz", *(f"{h}-{VERSION}.tar" for h in HOSTS)]:
                root = isolated / archive
                root.mkdir()
                with tarfile.open(self.bundle / archive) as tar:
                    tar.extractall(root, filter="data")
                if archive.endswith(".tgz"):
                    root = root / "package"
                for name, section in guides.items():
                    text = (root / name).read_text()
                    target, = re.findall(r"\]\(([^)]+)\)", next(
                        line for line in text.splitlines() if line.startswith("**") and "v2.3.0" in line))
                    self.assertEqual(text.count("](#v240)"), 1)
                    self.assertIn("restore that revision, reinstall" if name == "README.md"
                                  else "กลับไปใช้คอมมิตนั้น ติดตั้งปลั๊กอินใหม่", text)
                    self.assertNotIn("#restore-a-plugin", text)
                    self.assertIn('`export PANDA_SUITE_SKIP_UPDATE_CHECK=1`', section)
                    self.assertIn('`node "$CLI" update --repin --dry-run --destination .agents/skills`', section)
                    # The bilingual consumer test executes these exact command blocks.
                    self.assertEqual(follow(root, name, target), section.split("\n", 1)[1].strip())
                    self.assertNotIn("](", section)
                    for bad in ("docs/v2.4.0.md#v240", name.lower()+"#v240", "../"+name+"#v240", "#v230", "#v220"):
                        with self.assertRaises(ValueError):
                            follow(root, name, bad)
                    (root / name).unlink()
                    with self.assertRaises(ValueError):
                        follow(root, name, target)

    def test_fail_closed_and_leave_no_candidate(self):
        with self.assertRaisesRegex(ValueError, "wrong release tag"):
            revision(self.root, "v2.4.1")
        folder = self.work / "rejected"
        folder.mkdir()
        with self.assertRaisesRegex(ValueError, "checksum"):
            build(self.root, TAG, folder, self.work,
                  dict(self.approval, validators=dict.fromkeys(TARGETS, "0" * 64)))
        self.assertEqual(list(folder.iterdir()), [])
        changed = folder / TAG
        shutil.copytree(self.bundle, changed)
        for name in (INDEX, "plugin.json", f"validator-{VERSION}-linux-x64.tar",
                     f"panda-suite-{VERSION}.tgz", "LICENSE", RECORD):
            path = changed / name
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            with self.assertRaises(ValueError):
                verify(changed, self.checksum)
            path.write_bytes(raw)
        (changed / "plugin.json").unlink()
        with self.assertRaisesRegex(ValueError, "missing artifact"):
            verify(changed, self.checksum)

    def test_archive_controls(self):
        target = TARGETS[0]
        raw = runtime(target)
        info = json.loads(raw["runtime.json"][0])
        binding = hashlib.sha256(json.dumps(
            [info["dependencies"], info["readers"]], separators=(",", ":")
        ).encode()).hexdigest()
        stale = self.work / "stale"
        stale.mkdir()
        for src, _ in reader_files():
            (stale / src).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / src, stale / src)
        (stale / "validator/run.py").write_text("changed")
        with self.assertRaisesRegex(ValueError, "tagged source"):
            validator(self.bundle / f"validator-{VERSION}-{target}.tar", target, VERSION,
                      binding, stale)
        for i, (members, reason) in enumerate([
            (runtime(TARGETS[1]), "identity"), (runtime(target, "2.2.0"), "identity"),
            (runtime(target, "2.3.0"), "identity"),
            (dict(raw, **{"bin/python3.12": runtime(TARGETS[1])["bin/python3.12"]}), "executable"),
            (dict(raw, **{"run.py": (b"wrong", False)}), "reader mismatch"),
            ({k: v for k, v in raw.items() if k != "NOTICES.txt"}, "missing"),
        ]):
            path = self.work / f"bad-{i}.tar"
            host_payload(path, members)
            with self.assertRaisesRegex(ValueError, reason):
                validator(path, target, VERSION, binding, ROOT)

    def test_offline_hosts_and_portable_copy(self):
        for host, (plugin, market) in HOSTS.items():
            members = files(self.bundle / f"{host}-{VERSION}.tar")
            self.assertEqual({k for k in members if not k.startswith("skills/")},
                             {plugin, market, *NOTICES, "README.md", "README.th.md"})
            entry = json.loads(members[market][0])["plugins"][0]
            local = "./" if host == "claude" else {"source": "local", "path": "./"}
            self.assertEqual(entry["source"], local)
            manifest = json.loads(members[plugin][0])
            self.assertEqual(entry["name"], manifest["name"])
            for pin in ("2.2.0", "2.3.0", None):
                cache = self.work / f"{host}-{pin}"
                cache.mkdir()
                project_file = cache / plugin
                project_file.parent.mkdir(exist_ok=True)
                project_file.write_text(json.dumps({"name": entry["name"], "version": pin or "2.3.0"}))
                installed = read_json(project_file)
                if installed["name"] == entry["name"] and pin in (None, manifest["version"]):
                    with tarfile.open(self.bundle / f"{host}-{VERSION}.tar") as tar:
                        tar.extractall(cache, filter="data")
                self.assertEqual(read_json(project_file)["version"], pin or VERSION)
                self.assertEqual((cache / "skills").exists(), pin is None)
            portable = self.work / (host + "-portable")
            shutil.copytree(cache / "skills/panda-review", portable)
            expected = read_json(self.bundle / INVENTORY)["panda-review"]
            self.assertEqual({str(p.relative_to(portable)): digest(p)
                              for p in portable.rglob("*") if p.is_file()}, expected)

    def test_unbound_source_refuses_to_issue_a_pin(self):
        app = self.work / "untagged"
        app.mkdir()
        self.assertNotIn("commit", read_json(self.root / INDEX))
        args = ["node", self.root / "bin/panda-suite.js", "install", "--profile", "core",
                "--write-lock", "--destination", "dest"]
        result = subprocess.run(args, cwd=app, capture_output=True, text=True,
                                env=dict(os.environ, HOME=str(self.work / "home"),
                                         PANDA_SUITE_SKIP_UPDATE_CHECK="1"))
        self.assertEqual(result.returncode, 1)
        self.assertIn("Pinned release unavailable", result.stderr)
        self.assertEqual(list(app.iterdir()), [])

    def test_packed_lock_uses_tag_commit(self):
        app = self.work / "app"
        app.mkdir()
        with tarfile.open(self.bundle / f"panda-suite-{VERSION}.tgz") as tar:
            tar.extractall(app, filter="data")

        def cli(*args):
            return subprocess.check_output(
                ["node", "package/bin/panda-suite.js", *args, "--destination", "dest"],
                cwd=app, stderr=subprocess.PIPE, env=dict(os.environ, HOME=str(self.work / "home"), PANDA_SUITE_SKIP_UPDATE_CHECK="1"),
            )

        cli("install", "--skill", "buddhist-method", "--write-lock")
        lock = read_json(app / ".panda/skills-lock.json")
        record = read_json(self.bundle / RECORD)
        for key in ("version", "inventory_sha256", "commit"):
            self.assertEqual(lock[key], record[key])
        # A single byte-identical skill cannot establish package compatibility.
        previous = dict(version="2.2.0", commit="663d84506a6c9f5bc2e14308f46a18588397c373",
                        inventory_sha256="e27558b62f240ddd41f271f5c182b2432f17616a99583dcd3bc351c13bee0f76")
        skill = json.dumps(lock["skills"]["buddhist-method"], sort_keys=True, separators=(",", ":"))
        self.assertEqual(hashlib.sha256(skill.encode()).hexdigest(),
                         "46e7d3e38cccf7fb296748eae21ac394ac21b85d6f1b91bb69e4197aa4e12eea")
        pin_path = app / ".panda/skills-lock.json"
        project(pin_path, **previous)
        def snapshot():
            return {p.relative_to(app): digest(p) for p in app.rglob("*")
                    if p.is_file() and p.relative_to(app).parts[0] != "package"}
        before = snapshot()
        matching = record["inventory_sha256"] == previous["inventory_sha256"]
        for flags in ([], ["--dry-run"], ["--repin", "--dry-run"], ["--repin"]):
            if matching and "--repin" in flags:
                self.assertEqual(read_json(self.bundle / INDEX)["development"], previous)
                cli("update", *flags)
                if "--dry-run" not in flags:
                    self.assertEqual(read_json(pin_path), lock)
                    continue
            else:
                with self.assertRaises(subprocess.CalledProcessError) as caught:
                    cli("update", *flags)
                self.assertEqual(caught.exception.returncode, 1)
                expected = (b"Pinned release unavailable" if matching else
                            b"Project lock commit or inventory digest mismatch")
                self.assertIn(expected, caught.exception.stderr)
            self.assertEqual(snapshot(), before)
        if not matching:
            self.assertNotIn("development", read_json(self.bundle / INDEX))
            project(pin_path, **lock)
        cli("update")
        checks = json.loads(cli("doctor", "--json"))["data"]["checks"]
        self.assertEqual(checks["release"]["commit"], lock["commit"])
        self.assertEqual(checks["lock"]["status"], "ok")
        self.assertEqual((app / "package" / INDEX).read_bytes(), (self.bundle / INDEX).read_bytes())
