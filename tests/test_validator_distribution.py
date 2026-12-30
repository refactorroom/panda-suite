"""Distribution controls. Native execution is required separately on both runners."""

import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yaml

from validator import build


class Distribution(unittest.TestCase):
    def test_closed_inputs_and_target(self):
        for target in ("linux-x64", "darwin-arm64"):
            inputs = build.inputs(target)
            self.assertEqual(len(inputs), 1 + len(list(build.dependency_pins())))
            for name, (url, sha) in inputs.items():
                self.assertTrue(url.startswith("https://"))
                self.assertRegex(sha, r"^[0-9a-f]{64}$")
                self.assertEqual(Path(name).name, name)
        with self.assertRaises(ValueError):
            build.inputs("linux-arm64")
        with self.assertRaises(ValueError):
            build.require_target("linux-x64" if build.platform.system() == "Darwin" else "darwin-arm64")

    def test_untrusted_file_or_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input"
            path.write_bytes(b"expected")
            sha = build.checksum(path)
            build.verify_input(path, sha)
            link = path.with_name("alias")
            link.symlink_to(path)
            with self.assertRaises(ValueError):
                build.verify_input(link, sha)
            path.write_bytes(b"substituted")
            with self.assertRaises(ValueError):
                build.verify_input(path, sha)

    def test_legal_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "licenses"
            source.mkdir()
            target = root / "output"
            target.mkdir()
            meta = {"license_path": "licenses/LICENSE.cpython.txt", "build_info": {
                "extensions": {"_ssl": [{"license_paths": ["licenses/LICENSE.openssl.txt"]}]}}}
            a = source / "LICENSE.cpython.txt"
            a.write_text("Python license terms\n")
            b = source / "LICENSE.openssl.txt"
            with patch.object(build, "dependency_pins", return_value=[]):
                for content in (None, "", "placeholder", "Fixture notice"):
                    if content is not None:
                        b.write_text(content)
                    with self.assertRaises(ValueError):
                        build.notices(root, target, meta)
                b.write_text("Example dependency licensing terms\n")
                build.notices(root, target, meta)
                self.assertIn(b.read_text(), (target / "NOTICES.txt").read_text())
                self.assertEqual(a.read_bytes(), (target / "LICENSE").read_bytes())
            with self.assertRaises(ValueError):
                build.notices(root, target, meta)

    def test_release_omits_gui_and_installer_payloads(self):
        for name in ("lib/itcl4.3.9/itcl.tcl", "lib/thread3.0.7/ttrace.tcl", "lib/libtcl9tk9.0.so",
                     "lib/tk9.0/a", "lib/python3.12/lib-dynload/_tkinter.cpython-312-darwin.so",
                     "lib/python3.12/lib-dynload/_dbm.cpython-312-x86_64-linux-gnu.so",
                     "lib/python3.12/lib-dynload/_dbm.cpython-312-darwin.so",
                     "lib/python3.12/test/wheeldata/wheel.whl", "lib/python3.12/ensurepip/_bundled/pip.whl"):
            self.assertTrue(build.excluded(name), name)
        for name in ("lib/python3.12/unittest/main.py", "tests/schemas/worker.schema.json",
                     "lib/python3.12/LICENSE.txt", "lib/python3.12/lib-dynload/_ssl.so",
                     "lib/python3.12/dbm/dumb.py", "notices/libyaml.txt"):
            self.assertFalse(build.excluded(name), name)

    def test_linked_library_notices_are_complete_and_target_bound(self):
        names = {"notices/panda-suite.txt", "notices/libyaml.txt",
                 "notices/rust/LICENSE-APACHE", "notices/rust/LICENSE-MIT",
                 "notices/rust/COPYRIGHT-library.html", "notices/rust/git-commit-hash"}
        texts = {target: build.linked_notices(target) for target in build.STANDALONE}
        for target, files in texts.items():
            self.assertEqual(set(files), names)
            self.assertIn(b"Kirill Simonov", files["notices/libyaml.txt"])
            self.assertEqual(files["notices/panda-suite.txt"], (build.ROOT / "LICENSE").read_bytes())
            build.verify_linked_notices(target, files)
            for name in names:
                with self.subTest(target=target, name=name):
                    with self.assertRaisesRegex(ValueError, "linked library notices"):
                        build.verify_linked_notices(target, {k: v for k, v in files.items() if k != name})
                    with self.assertRaisesRegex(ValueError, "linked library notices"):
                        build.verify_linked_notices(target, {**files, name: files[name] + b"changed"})
            with self.assertRaisesRegex(ValueError, "linked library notices"):
                build.verify_linked_notices(target, {**files, "notices/extra.txt": b"unreviewed"})
        # Each wheel embeds its own Rust release, so the reports are not interchangeable.
        with self.assertRaisesRegex(ValueError, "linked library notices"):
            build.verify_linked_notices("linux-x64", texts["darwin-arm64"])

    def test_evidence_rejects_berkeley_db_and_missing_linked_notices(self):
        from io import BytesIO
        import tarfile

        target = "linux-x64"
        info = dict(platform=target, dependencies=dict(build.dependency_pins()),
                    version=build.version(), python=build.PYTHON)
        base = {"runtime.json": json.dumps(info).encode(), "deps/" + build.SBOM: b"{}", "LICENSE": b"a",
                "NOTICES.txt": b"b", "lib/python3.12/LICENSE.txt": b"c", **build.linked_notices(target)}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("packed.tap", "absent.tap"):
                (folder / name).write_text("")

            def check(files):
                archive = folder / f"validator-{build.version()}-{target}.tar"
                with tarfile.open(archive, "w") as tar:
                    for name, data in files.items():
                        member = tarfile.TarInfo(name)
                        member.size = len(data)
                        tar.addfile(member, BytesIO(data))
                return build.evidence(target, folder, {"local": True})

            with patch.object(build, "test_count", return_value=2), patch.object(build, "verify_dependencies"), \
                    patch.object(build, "crate_inputs", return_value={}), patch.object(build, "verify_licences"):
                self.assertEqual(check(base)["target"], target)
                with self.assertRaisesRegex(ValueError, "optional runtime contents"):
                    check({**base, "lib/python3.12/lib-dynload/_dbm.cpython-312-x86_64-linux-gnu.so": b"x"})
                with self.assertRaisesRegex(ValueError, "linked library notices"):
                    check({k: v for k, v in base.items() if k != "notices/libyaml.txt"})
                with self.assertRaisesRegex(ValueError, "linked library notices"):
                    check({k: v for k, v in base.items() if k != "notices/panda-suite.txt"})

    def test_native_manifest_is_target_bound(self):
        from hashlib import sha256
        from zipfile import ZipFile

        target = "linux-x64"
        component = dict(name="unicode-ident", version="1.0.22", scope="required",
                         hashes=[{"alg": "SHA-256", "content": "2" * 64}])
        components = [component] + [dict(component, name=f"lib{i}") for i in range(14)]
        components.append(dict(component, name="builder", scope="excluded"))
        raw = json.dumps({"components": components}).encode()
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            wheel = next(name for name in build.inputs(target) if name.startswith("rpds_py-"))

            def download(cmd, check):
                self.assertTrue(check)
                dest = cmd[-2]
                if dest.name == wheel:
                    with ZipFile(dest, "w") as z:
                        z.writestr(build.SBOM, raw)
                else:
                    dest.write_bytes(b"unused")

            with patch.dict(build.SBOM_SHA, {target: sha256(raw).hexdigest()}), \
                    patch.object(build, "verify_input") as verify, patch.object(build, "require_target"), \
                    patch.object(build.subprocess, "run", side_effect=download):
                build.fetch(target, folder / "inputs")
                self.assertEqual(verify.call_count, 23)
                self.assertEqual(len(list((folder / "inputs").glob("*.crate"))), 15)
                self.assertFalse((folder / "inputs/builder-1.0.22.crate").exists())
                self.assertEqual(build.crate_inputs(target, raw)["unicode-ident-1.0.22.crate"],
                                 ("https://static.crates.io/crates/unicode-ident/unicode-ident-1.0.22.crate", "2" * 64))
                for platform, data in ((target, raw + b" "), ("darwin-arm64", raw)):
                    with self.assertRaisesRegex(ValueError, "manifest"):
                        build.crate_inputs(platform, data)

    def test_crate_licence_bytes_must_cover_nested_and_unicode_terms(self):
        import io
        import tarfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def render(crate, files):
                path = root / (crate + ".crate")
                with tarfile.open(path, "w:gz") as t:
                    for name, value in files:
                        member = tarfile.TarInfo(crate + "/" + name)
                        if value is None:
                            member.type = tarfile.SYMTYPE
                            member.linkname = "LICENSE-MIT"
                            t.addfile(member)
                        else:
                            member.size = len(value)
                            t.addfile(member, io.BytesIO(value))
                return build.crate_notices(root, {path.name: ("unused", build.checksum(path))})

            pair = [("LICENSE-APACHE", b"Apache terms"), ("LICENSE-MIT", b"MIT terms")]
            required = pair + [("LICENSE-UNICODE", b"Unicode terms")]
            self.assertIn("Unicode terms", render("unicode-ident-1.0.22", required))
            nested = [("pyo3-runtime/" + n, v) for n, v in pair]
            self.assertIn("pyo3-runtime/LICENSE-MIT", render("pyo3-0.29.3", pair + nested))
            with self.assertRaises(ValueError):
                render("pyo3-0.29.3", pair)
            for wrong in (pair, required * 2, *[pair + [("LICENSE-UNICODE", v)] for v in (None, b" ", b"TODO")]):
                with self.assertRaises(ValueError):
                    render("unicode-ident-1.0.22", wrong)
            with self.assertRaisesRegex(ValueError, "untrusted"):
                build.crate_notices(root, {"pyo3-0.29.3.crate": ("unused", "0" * 64)})

    def test_required_runtime_must_actually_run(self):
        good = """TAP version 13
ok 1 - offline pack and standalone installs match original release inventory
ok 2 - offline packed CLI validates without a system Python
# PANDA_VALIDATOR_EXERCISED linux-x64
1..2
# tests 2
# pass 2
# fail 0
# skipped 0
# cancelled 0
# todo 0
"""
        self.assertEqual(build.test_count(good, "linux-x64"), 2)
        for wrong in ("", good[good.index("# tests"):], good.replace("linux", "darwin"),
                      good.replace("tests 2", "tests 0"), good.replace("pass 2", "pass 1"),
                      good.replace("fail 0", "fail 1"), good.replace("skipped 0", "skipped 1"),
                      good.replace("tests 2", "tests 1").replace("pass 2", "pass 1"),
                      good.replace("1..2", ""), good.replace("ok 2", "ok 1"),
                      good.replace("ok 2", "not ok 2"), good.replace("Python", "Python # SKIP"),
                      good.replace("# PANDA_VALIDATOR_EXERCISED linux-x64", ""),
                      good + "Bail out!\n", good + good):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                build.test_count(wrong, "linux-x64")

    def test_missing_runtime_requires_the_specific_failed_assertion(self):
        missing = """TAP version 13
not ok 1 - offline packed CLI validates without a system Python
  error: 'PANDA_VALIDATOR_BUILD is required'
  code: 'ERR_ASSERTION'
1..1
# tests 1
# pass 0
# fail 1
# skipped 0
# cancelled 0
# todo 0
"""
        self.assertEqual(build.test_count(missing, None), 1)
        for wrong in ("PANDA_VALIDATOR_BUILD is required\n# fail 1\n", missing * 2,
                      missing.replace("skipped 0", "skipped 1"), missing.replace("ERR_ASSERTION", "ENOENT"),
                      missing.replace("not ok", "ok"), missing.replace("offline packed", "something else"),
                      missing.replace("  error:", "# diagnostic:"),
                      missing + "# PANDA_VALIDATOR_EXERCISED linux-x64\n"):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                build.test_count(wrong, None)

    def test_hosted_identity_requires_complete_github_hosted_attempt(self):
        sha = "a" * 40
        env = dict(GITHUB_ACTIONS="true", GITHUB_SHA=sha, GITHUB_REPOSITORY="owner/repo",
                   GITHUB_RUN_ID="1", GITHUB_RUN_ATTEMPT="2", PANDA_RUNNER_ENVIRONMENT="github-hosted",
                   GITHUB_WORKFLOW_REF="owner/repo/.github/workflows/tests.yml@refs/pull/1/merge")
        def identity(values):
            with patch.dict(build.os.environ, values, clear=True), \
                    patch.object(build.subprocess, "check_output", side_effect=[sha, b""]):
                return build.identity()

        self.assertEqual(identity(env)["commit"], sha)
        for key in env.keys() - {"GITHUB_ACTIONS"}:
            with self.subTest(key=key), self.assertRaises(ValueError):
                identity(env | {key: ""})
        for change in (dict(PANDA_RUNNER_ENVIRONMENT="self-hosted"), dict(GITHUB_RUN_ATTEMPT="0"),
                       dict(GITHUB_RUN_ID="x"), dict(GITHUB_REPOSITORY="other/repo")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                identity(env | change)

    def test_installed_dependency_bytes_and_names_are_pinned(self):
        target = "linux-x64"
        data = {"attrs/__init__.py": b"original", "attrs.dist-info/RECORD": b"metadata"}
        digest = build.dependency_digest(data)
        with patch.dict(build.DEPENDENCY_DIGESTS, {target: digest}):
            build.verify_dependencies(target, dict(reversed(data.items())))
            for bad in (data | {"attrs/__init__.py": b"modified"}, data | {"extra": b""},
                        {"attrs/__init__.py": b"original"}, {"renamed": b"original"}):
                with self.assertRaisesRegex(ValueError, "dependency"):
                    build.verify_dependencies(target, bad)

    def test_parity_installer_only_accepts_locked_linux_wheels(self):
        expected = [f"{url} --hash=sha256:{sha}" for file, (url, sha) in build.inputs("linux-x64").items()
                    if file.endswith(".whl")]
        self.assertEqual(list(build.parity_requirements()), expected)
        self.assertEqual(len(expected), len(list(build.dependency_pins())))

    def test_matrix_preserves_existing_checks(self):
        doc = yaml.load((build.ROOT / ".github/workflows/tests.yml").read_text(), Loader=yaml.BaseLoader)
        self.assertEqual(doc["permissions"], {"contents": "read"})
        jobs = doc["jobs"]
        self.assertTrue({"python", "node", "consumer"} <= jobs.keys())
        self.assertIn("github.head_ref != 'dev'", str(jobs["node"]))
        self.assertIn("github.event.pull_request.base.sha", str(jobs["python"]))
        leg = jobs["validator"]
        self.assertEqual({row["target"] for row in leg["strategy"]["matrix"]["include"]},
                         {"darwin-arm64", "linux-x64"})
        self.assertEqual(leg["env"]["PANDA_VALIDATOR_REQUIRED"], "1")
        self.assertEqual({row["target"]: row["runner"] for row in leg["strategy"]["matrix"]["include"]},
                         {"darwin-arm64": "macos-15", "linux-x64": "ubuntu-24.04"})
        for job, command in ((leg, "exercise"), (jobs["validator-parity"], "verify-both")):
            step, = [s for s in job["steps"] if "build.py " + command in s.get("run", "")]
            self.assertEqual(step["env"]["PANDA_RUNNER_ENVIRONMENT"], "${{ runner.environment }}")
        install, = [s["run"] for s in jobs["validator-parity"]["steps"] if "pip install" in s.get("run", "")]
        for flag in ("--no-index", "--no-cache-dir", "--ignore-installed", "--require-hashes",
                     "--no-deps", "parity-requirements"):
            self.assertIn(flag, install)
        self.assertIn("validator/build.py", str(leg))
        self.assertIn("verify-both", str(jobs["validator-parity"]))
        self.assertEqual(jobs["validator-parity"]["needs"], "validator")
        self.assertIn("always()", jobs["validator-parity"]["if"])

    def test_full_node_lanes_use_the_exercised_archive_before_upload(self):
        jobs = yaml.load((build.ROOT / ".github/workflows/tests.yml").read_text(),
                         Loader=yaml.BaseLoader)["jobs"]
        steps = jobs["validator"]["steps"]
        exercise, = [i for i, step in enumerate(steps) if "build.py exercise" in step.get("run", "")]
        upload, = [i for i, step in enumerate(steps) if "upload-artifact" in step.get("uses", "")]
        full = [step for step in steps[exercise + 1:upload] if "tests/*.test.js" in step.get("run", "")]
        self.assertEqual(len(full), 1)
        self.assertNotIn("if", full[0])
        script = full[0]["run"]
        self.assertEqual(script.count("tests/*.test.js"), 2)
        for part in ("PANDA_BASE_TGZ", "receipt.json", "tar -xf", "runtime.json",
                     "env -u PANDA_VALIDATOR_REQUIRED -u PANDA_VALIDATOR_BUILD",
                     'PANDA_VALIDATOR_BUILD="$runtime"', "node-only.tap", "bundled.tap", "pipefail"):
            self.assertIn(part, script)
        record = steps[upload - 1]
        self.assertNotIn("if", record)
        self.assertIn('validator/lanes.py record "$TARGET" "$RUNNER_TEMP/proof"', record["run"])
        check = jobs["validator-parity"]["steps"][-1]["run"]
        self.assertIn('for target in darwin-arm64 linux-x64', check)
        self.assertLess(check.index('validator/lanes.py check "$target"'), check.index("verify-both"))

    def test_full_lanes_bind_same_results_to_exact_receipt(self):
        from validator import lanes

        target = "linux-x64"
        tap = ("TAP version 13\n    ok 1 - fresh install\n    1..1\nok 1 - packed CLI consumer contract\n"
               "ok 2 - offline packed CLI validates without a system Python\n"
               "# Previous SHA-256 c7ecf1d1bd310357b0974f128d5a1f907c24f5deaeb8b42ea5253f47a327f780\n"
               "# Base SHA-256 863e2e67f1bb6a80baaac5203bbb495b2acde0a1ea8f80164fd4b5996b332af2\n"
               "# PANDA_VALIDATOR_EXERCISED linux-x64\n1..2\n# tests 3\n# suites 0\n# pass 3\n"
               "# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n# duration_ms 12.4\n")
        absent = tap.replace("PANDA_VALIDATOR_EXERCISED linux-x64",
                             "No packaged runtime supplied. Only absent-component and Node-only checks ran.")
        with tempfile.TemporaryDirectory() as tmp:
            proof = Path(tmp)
            receipt = proof / "receipt.json"
            receipt.write_text(json.dumps(dict(target=target)))
            (proof / "node-only.tap").write_text(absent)
            bundle = proof / "bundled.tap"
            bundle.write_text(tap)
            # Both modes report matching, internally consistent totals but omit the migrations.
            with self.assertRaisesRegex(ValueError, "case inventory"):
                lanes.run("record", target, proof)
            self.assertFalse((proof / "lanes.json").exists())

            # Keep the parser and binding controls small under an explicit three-case inventory.
            rows = [line for line in tap.splitlines() if line.lstrip().startswith("ok ")]
            inventory = hashlib.sha256(("\n".join(rows) + "\n").encode()).hexdigest()
            with patch.object(lanes, "CASE_DIGEST", inventory):
                lanes.run("record", target, proof)
                lanes.run("check", target, proof)
            with self.assertRaisesRegex(ValueError, "case inventory"):
                lanes.run("check", target, proof)
            self.enterContext(patch.object(lanes, "CASE_DIGEST", inventory))
            for bad in (tap[tap.index("# PANDA"):], tap.replace("ok 1", "not ok 1"),
                        tap.replace("1..2", "1..3"), tap.replace("ok 2", "ok 3"),
                        tap.replace("# skipped 0", "# skipped 1"), tap + "# pass 3\n",
                        tap.replace("linux-x64", "darwin-arm64"), tap.replace("fresh", "other"),
                        tap.replace("    ok 1 - fresh install\n", ""), tap.replace("    1..1\n", ""),
                        tap.replace("    ok 1 - fresh install\n    1..1\n", "").replace(" 3\n", " 2\n"),
                        tap.replace("Base SHA-256 8", "Base SHA-256 9"),
                        tap.replace("Previous SHA-256 c", "Previous SHA-256 d"),
                        tap + "# Set PANDA_PREVIOUS_TGZ for the v2.3.0 compatibility lane.\n",
                        tap + "# Set PANDA_BASE_TGZ for the packed mixed v2.2.0 rehearsal.\n", absent):
                bundle.write_text(bad)
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    lanes.run("record", target, proof)
            bundle.write_text(tap.replace("12.4", "13.4"))
            with self.assertRaisesRegex(ValueError, "changed"):
                lanes.run("check", target, proof)
            bundle.write_text(tap)
            receipt.write_text(json.dumps(dict(target=target, changed=True)))
            with self.assertRaisesRegex(ValueError, "changed"):
                lanes.run("check", target, proof)
            (proof / "lanes.json").unlink()
            with self.assertRaises(FileNotFoundError):
                lanes.run("check", target, proof)

    def test_pair_bound_to_both_receipts_and_exact_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = {"commit": "1" * 40, "attempt": "1"}
            records = {}
            for target in build.STANDALONE:
                folder = root / f"validator-{target}"
                folder.mkdir()
                records[target] = dict(archive=target + ".tar", sha256=target, source=original)
                (folder / "receipt.json").write_text(json.dumps(records[target]))

            def evidence(target, folder, source):
                self.assertEqual(folder.name, "validator-" + target)
                return dict(records[target], source=source)

            with patch.object(build, "evidence", side_effect=evidence), \
                    patch("scripts.release_parity.validator") as parity:
                self.assertEqual(set(build.verify_pair(root, original)), set(build.STANDALONE))
                self.assertEqual(parity.call_count, 2)
                for stale in (dict(original, commit="2" * 40), dict(original, attempt="2")):
                    with self.assertRaises(ValueError):
                        build.verify_pair(root, stale)
                path = root / "validator-linux-x64/receipt.json"
                changed = copy.deepcopy(records["linux-x64"])
                changed["sha256"] = "0" * 64
                path.write_text(json.dumps(changed))
                with self.assertRaises(ValueError):
                    build.verify_pair(root, original)
                path.unlink()
                with self.assertRaises(FileNotFoundError):
                    build.verify_pair(root, original)

    def test_required_environment_and_exact_legal_bytes(self):
        with patch.dict(build.os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "PANDA_VALIDATOR_REQUIRED"):
                build.exercise("linux-x64", None, None)
            self.assertEqual(build.identity(), {"local": True})
        with self.assertRaises(ValueError):
            build.verify_licences({"LICENSE": "0" * 64, "NOTICES.txt": "0" * 64})

    def test_wheels_bound_to_dependency_versions(self):
        with patch.object(build, "dependency_pins", return_value=[("attrs", "0.0.1")]):
            with self.assertRaises(ValueError):
                build.inputs("darwin-arm64")

    def test_archived_bytes_must_be_the_ones_exercised(self):
        from io import BytesIO
        from subprocess import CompletedProcess
        import tarfile

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            archive = out / "candidate.tar"
            with tarfile.open(archive, "x") as tar:
                member = tarfile.TarInfo("deps/reader.py")
                member.size = 3
                tar.addfile(member, BytesIO(b"old"))

            def run(cmd, **kwargs):
                if "PANDA_VALIDATOR_BUILD" not in kwargs["env"]:
                    return CompletedProcess(cmd, 1, stdout="")
                self.assertEqual((Path(kwargs["env"]["PANDA_VALIDATOR_BUILD"]) /
                                  "deps/reader.py").read_bytes(), b"old")
                archive.write_bytes(archive.read_bytes().replace(b"old", b"new"))
                return CompletedProcess(cmd, 0, stdout="")

            def receipt(*args):
                return dict(sha256=build.checksum(archive), bytes=archive.stat().st_size)

            with patch.dict(build.os.environ, {"PANDA_VALIDATOR_REQUIRED": "1"}, clear=True), \
                    patch.object(build, "package", return_value=archive), \
                    patch.object(build.subprocess, "run", side_effect=run), \
                    patch.object(build, "evidence", side_effect=receipt):
                with self.assertRaisesRegex(ValueError, "archive changed"):
                    build.exercise("linux-x64", out, out)
            self.assertFalse((out / "receipt.json").exists())

    def test_release_source_matches_exact_case_and_repository_before_checkout(self):
        import subprocess

        doc = yaml.load((build.ROOT / ".github/workflows/tests.yml").read_text(), Loader=yaml.BaseLoader)
        steps = doc["jobs"]["node"]["steps"]
        checkout = next(i for i, step in enumerate(steps) if "uses" in step)
        checks = [step for step in steps[:checkout] if "GITHUB_HEAD_REF" in step.get("run", "")]
        self.assertEqual(len(checks), 1)
        guard = checks[0]
        self.assertEqual(guard["if"], "github.event_name == 'pull_request' && github.base_ref == 'main'")
        self.assertEqual(guard["env"], {
            "HEAD_REPO_ID": "${{ github.event.pull_request.head.repo.id }}",
            "BASE_REPO_ID": "${{ github.event.repository.id }}",
        })
        for branch, head, base, valid in (
            ("dev", "71", "71", True), ("Dev", "71", "71", False), ("DEV", "71", "71", False),
            ("dev", "72", "71", False), ("dev", "", "", False), ("feature", "71", "71", False),
        ):
            env = dict(GITHUB_HEAD_REF=branch, HEAD_REPO_ID=head, BASE_REPO_ID=base)
            result = subprocess.run(["bash", "-c", guard["run"]], env=env, capture_output=True)
            self.assertEqual(result.returncode == 0, valid, (branch, head, base))


class FinalPackage(unittest.TestCase):
    def test_final_transcript_is_bound_to_the_exact_package_and_target(self):
        tap = ("TAP version 13\nok 1 - offline packed CLI validates without a system Python\n"
               "# Final SHA-256 " + "e" * 64 + "\n# PANDA_VALIDATOR_EXERCISED linux-x64\n"
               "1..1\n# tests 1\n# suites 0\n# pass 1\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n")
        build.final_checks(tap, "linux-x64", "e" * 64)
        for change in (tap.replace("linux-x64", "darwin-arm64"), tap.replace("e"*64, "a"*64),
                       tap.replace("skipped 0", "skipped 1"), tap.replace("ok 1", "not ok 1"),
                       tap.replace("# Final", "# Source"), tap + "1..1\n", tap[:-10]):
            with self.subTest(change=change), self.assertRaises(ValueError):
                build.final_checks(change, "linux-x64", "e" * 64)

    def test_final_output_cannot_modify_bundle_even_through_a_link(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            bundle, link = base / "bundle", base / "link"
            bundle.mkdir()
            link.symlink_to(bundle, target_is_directory=True)
            for folder in (bundle, link):
                with self.assertRaisesRegex(ValueError, "outside the release bundle"):
                    build.final_package("linux-x64", bundle, "0"*64, base / "receipt", folder / "proof")
            self.assertFalse(list(bundle.iterdir()))

    def test_candidate_needs_approved_bytes_and_commit(self):
        import subprocess
        script = """
const { verifiedCandidate } = require('./tests/candidate-package');
const assert = require('node:assert/strict');
const file = require.resolve('./package.json');
const bytes = require('node:fs').readFileSync(file);
const digest = require('node:crypto').createHash('sha256').update(bytes).digest('hex');
const env = { PANDA_CANDIDATE_TGZ: file, PANDA_CANDIDATE_SHA256: digest,
              PANDA_CANDIDATE_COMMIT: '1'.repeat(40) };
assert.equal(verifiedCandidate({}), null);
assert.deepEqual(verifiedCandidate(env), bytes);
for (const k of Object.keys(env)) {
  assert.throws(() => verifiedCandidate({ ...env, [k]: undefined }));
  assert.throws(() => verifiedCandidate({ ...env, [k]: '0'.repeat(env[k].length) }));
}
"""
        subprocess.run(["node", "-e", script], cwd=build.ROOT, check=True)
