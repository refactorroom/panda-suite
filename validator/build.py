"""Build an offline, relocatable validator from a standalone CPython distribution."""

import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = {("darwin", "arm64"): "darwin-arm64", ("linux", "x86_64"): "linux-x64"}
PYTHON = "3.12.16"
# Full python-build-standalone releases include PYTHON.json and upstream licences.
STANDALONE = {
    "darwin-arm64": ("aarch64-apple-darwin", "048c169011966390a1532ff083434b22a8e2fbbf8d70d8a315f4ed1b65152ba2"),
    "linux-x64": ("x86_64-unknown-linux-gnu", "eff872bb6a82e410bc3299ebde0ab017db93baace8635215644c27ed1a9c5cdf"),
}
# PyPI filename, files.pythonhosted.org path and independently retained SHA-256.
WHEELS = {
    "any": [
        ("attrs-26.1.0-py3-none-any.whl",
         "64/b4/17d4b0b2a2dc85a6df63d1157e028ed19f90d4cd97c36717afef2bc2f395",
         "c647aa4a12dfbad9333ca4e71fe62ddc36f4e63b2d260a37a8b83d2f043ac309"),
        ("jsonschema-4.25.1-py3-none-any.whl",
         "bf/9c/8c95d856233c1f82500c2450b8c68576b4cf1c871db3afac5c34ff84e6fd",
         "3fba0169e345c7175110351d456342c364814cfcf3b964ba4587f22915230a63"),
        ("jsonschema_specifications-2025.9.1-py3-none-any.whl",
         "41/45/1a4ed80516f02155c51f51e8cedb3c1902296743db0bbc66608a0db2814f",
         "98802fee3a11ee76ecaca44429fda8a41bff98b00a0f2838151b113f210cc6fe"),
        ("referencing-0.37.0-py3-none-any.whl",
         "2c/58/ca301544e1fa93ed4f80d724bf5b194f6e4b945841c5bfd555878eea9fcb",
         "381329a9f99628c9069361716891d34ad94af76e461dcb0335825aecc7692231"),
        ("typing_extensions-4.16.0-py3-none-any.whl",
         "49/d3/b8441a820a491ddfc024b0b0cf0393375b75ea13866d9c66727e54c2fc80",
         "481caa481374e813c1b176ada14e97f1f67a4539ce9cfeb3f350d78d6370c2e8"),
    ],
    "darwin-arm64": [
        ("pyyaml-6.0.3-cp312-cp312-macosx_11_0_arm64.whl",
         "89/a0/6cf41a19a1f2f3feab0e9c0b74134aa2ce6849093d5517a0c550fe37a648",
         "fc09d0aa354569bc501d4e787133afc08552722d3ab34836a80547331bb5d4a0"),
        ("rpds_py-2026.9.1-cp312-cp312-macosx_11_0_arm64.whl",
         "90/81/ac6a0d064982251856ce009c9e1dd51a34110b3c055aa7d1aad18b4899a3",
         "e21c1429e205828ea886a2293a4a2c8e01f4c25d9893ca330e97a6cf73f52e7b"),
    ],
    "linux-x64": [
        ("pyyaml-6.0.3-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl",
         "8b/9d/b3589d3877982d4f2329302ef98a8026e7f4443c765c46cfecc8858c6b4b",
         "ba1cc08a7ccde2d2ec775841541641e4548226580ab850948cbfda66a1befcdc"),
        ("rpds_py-2026.9.1-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl",
         "1d/6d/b26eb1e75395925b3a142ed351cbed2ec8212f5c9d937aee3df32c701baa",
         "addeda51556dac7c1a2f14cda62db8b621cd12afba3091d03a96c72932387eab"),
    ],
}


SBOM = "rpds_py-2026.9.1.dist-info/sboms/rpds-py.cyclonedx.json"
SBOM_SHA = {
    "darwin-arm64": "68a78a5ba573630537d2d00da64725d4492555f5570edc762511dfe2744f436a",
    "linux-x64": "0c8885a9d45f3c9280aeb1e06701077036748b22bd6e3a4201fe09e6b73f99b5",
}


# The archive's top-level LICENSE is CPython's. Ship the Suite's own terms beside it.
SUITE_NOTICE = {
    "notices/panda-suite.txt": "c8f8fbc832502872ecc749f2020f193e8a1485032637a4df53c1f6f5219a5557",
}
# Reviewed for v2.2.0. The same PyYAML and rpds-py wheels link LibYAML 0.2.5 and one Rust
# standard library release per target. Recheck these texts when either wheel pin changes.
LINKED_NOTICES = {
    "notices/libyaml.txt": "c40112449f254b9753045925248313e9270efa36d226b22d82d4cc6c43c57f29",
    "notices/rust/LICENSE-APACHE": "62c7a1e35f56406896d7aa7ca52d0cc0d272ac022b5d2796e7d6905db8a3636a",
    "notices/rust/LICENSE-MIT": "b71bd43a069ca0641a9ecfe585ca7b3c53b5cc1608f8b68321168698e28b5ea1",
}
RUST_NOTICES = {
    "darwin-arm64": {
        "COPYRIGHT-library.html": "68129500b616d5838629e68f55ff3aed5e096dacf60ce9eb41bbe599a563afa6",
        "git-commit-hash": "f6e78d0b4f41af96b54fa00ce28cf91a22aa427bcc75010ef6da6170860acdbd",
    },
    "linux-x64": {
        "COPYRIGHT-library.html": "5647be074c8edf7339fd863055923a8fc80bc5610a8d4661ec3b767b9d392c27",
        "git-commit-hash": "b3b0b363f55d5de9e262946a19b6b4d2613a3c42a75e134baf0ef2b8e54177d6",
    },
}


def dependency_pins():
    for line in (ROOT / "validator/runtime.txt").read_text().splitlines():
        name, pin = line.split("==")
        yield name, pin


def reader_files():
    for module in (
        "catalog",
        "checkpoint",
        "validate_plan_dag",
        "validate_worker",
        "worker_roles",
        "check_budgets",
    ):
        rel = "scripts/" + module + ".py"
        yield rel, rel
    for name in ("checkpoint", "worker", "worker-v2", "plan", "plan-v2"):
        rel = "tests/schemas/" + name + ".schema.json"
        yield rel, rel
    yield "validator/run.py", "run.py"


def build(home):
    target = (sys.platform, platform.machine())
    base = Path(sys.base_prefix)
    full = base.name == "install" and (base.parent / "PYTHON.json").is_file()
    if target not in PLATFORMS or sys.version_info[:2] != (3, 12) or not (full or (base / "BUILD").exists()):
        raise SystemExit("Build on target with standalone CPython 3.12")
    folder = home / ".panda-suite" / "validators" / version() / PLATFORMS[target]
    folder.mkdir(parents=True, exist_ok=False)

    def copy(src, dest):
        file = folder / dest
        file.parent.mkdir(exist_ok=True, parents=True)
        shutil.copy2(src, file)

    copy(base / "bin/python3.12", "bin/python3.12")
    shutil.copytree(
        base / "lib",
        folder / "lib",
        ignore=shutil.ignore_patterns("site-packages", "__pycache__", "*.pyc", "*.a", "libpython3.12.so"),
    )
    versions = {}
    for name, pin in dependency_pins():
        dist = distribution(name)
        if dist.version != pin:
            raise ValueError(name + " version mismatch")
        versions[name] = pin
        for f in dist.files:
            if ".." not in f.parts and not f.is_absolute() and f.suffix != ".pyc":
                copy(dist.locate_file(f), Path("deps") / f)
    readers = {}

    for src, dest in reader_files():
        copy(ROOT / src, dest)
        readers[dest] = hashlib.sha256((folder / dest).read_bytes()).hexdigest()

    (folder / "runtime.json").write_text(
        json.dumps(
            dict(
                version=version(),
                platform=PLATFORMS[target],
                python=platform.python_version(),
                dependencies=versions,
                readers=readers,
            )
        )
    )
    if full:
        meta = json.loads((base.parent / "PYTHON.json").read_text())
        if meta["target_triple"] != STANDALONE[PLATFORMS[target]][0] or meta["python_version"] != PYTHON:
            raise ValueError("wrong standalone build")
        notices(base.parent, folder, meta)
    return folder


def inputs(target):
    if target not in STANDALONE:
        raise ValueError("unsupported target")
    triple, sha = STANDALONE[target]
    archive = f"cpython-{PYTHON}+20261215-{triple}-pgo+lto-full.tar.zst"
    url = "https://github.com/astral-sh/python-build-standalone/releases/download/20261215/"
    result = {archive: (url + archive.replace("+", "%2B"), sha)}
    wheels = WHEELS["any"] + WHEELS[target]
    if sorted(w.split("-")[:2] for w, _, _ in wheels) != sorted(
        [name.lower().replace("-", "_"), version] for name, version in dependency_pins()
    ):
        raise ValueError("wheel pins differ from runtime.txt")
    for wheel, path, sha in wheels:
        result[wheel] = (f"https://files.pythonhosted.org/packages/{path}/{wheel}", sha)
    return result


def parity_requirements():
    """Pin the Linux aggregate to the same wheels as the runtime."""
    for name, (url, sha) in inputs("linux-x64").items():
        if name.endswith(".whl"):
            yield f"{url} --hash=sha256:{sha}"


def require_target(target):
    if os.environ.get("GITHUB_ACTIONS") == "true":
        expected = {"darwin-arm64": ("macOS", "ARM64"), "linux-x64": ("Linux", "X64")}
        if expected.get(target) != (os.environ.get("RUNNER_OS"), os.environ.get("RUNNER_ARCH")):
            raise ValueError("unexpected hosted runner")
    if PLATFORMS.get((sys.platform, platform.machine())) != target or target not in STANDALONE:
        raise ValueError("wrong OS or CPU")


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_input(path, sha):
    if not path.is_file() or path.is_symlink() or checksum(path) != sha:
        raise ValueError(f"missing or untrusted input {path.name}")


def crate_inputs(target, data):
    # Trust only the exact CycloneDX manifest from the locked target wheel.
    if hashlib.sha256(data).hexdigest() != SBOM_SHA[target]:
        raise ValueError("unexpected rpds-py manifest")
    result = {}
    for component in json.loads(data)["components"]:
        if component["scope"] == "excluded":
            continue
        name, pin = component["name"], component["version"]
        sha, = [h["content"] for h in component["hashes"] if h["alg"] == "SHA-256"]
        if (component["scope"] != "required" or not re.fullmatch(r"[a-z0-9_-]+", name) or
                not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", pin) or not re.fullmatch("[a-f0-9]{64}", sha)):
            raise ValueError("unexpected rpds-py dependency")
        file = f"{name}-{pin}.crate"
        result[file] = (f"https://static.crates.io/crates/{name}/{file}", sha)
    if len(result) != 15:
        raise ValueError("incomplete rpds-py manifest")
    return result


def wheel_crates(target, folder):
    wheel, = [name for name in inputs(target) if name.startswith("rpds_py-")]
    with zipfile.ZipFile(folder / wheel) as z:
        return crate_inputs(target, z.read(SBOM))


def fetch(target, dest):
    require_target(target)
    dest.mkdir(mode=0o700)

    def download(locked):
        for name, (url, sha) in locked.items():
            subprocess.run(["curl", "-q", "--fail", "--location", "--proto", "=https",
                            "--retry", "3", "--output", dest / name, url], check=True)
            verify_input(dest / name, sha)

    download(inputs(target))
    download(wheel_crates(target, dest))


def licence_text(name, text):
    if not text.strip() or re.match(r"(?i)\s*(placeholder|fixture|todo|tbd)\b", text):
        raise ValueError(f"invalid licence {name}")
    return text


def legal(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"missing licence {path.name}")
    return licence_text(path.name, path.read_text(encoding="utf-8"))


def crate_notices(source, locked):
    sections = []
    for file, (_, sha) in sorted(locked.items()):
        path = source / file
        data = path.read_bytes() if path.is_file() and not path.is_symlink() else None
        if data is None or hashlib.sha256(data).hexdigest() != sha:
            raise ValueError(f"missing or untrusted input {file}")
        crate = path.stem
        name = crate.rsplit("-", 1)[0]
        pair = ["LICENSE-APACHE", "LICENSE-MIT"]
        names = ["LICENSE.md"] if name in ("archery", "rpds") else pair.copy()
        if name == "pyo3":
            names.extend("pyo3-runtime/" + n for n in pair)
        if name == "unicode-ident":
            names.append("LICENSE-UNICODE")
        with tarfile.open(fileobj=io.BytesIO(data)) as tar:
            for item in names:
                label = f"{crate}/{item}"
                matches = [m for m in tar if m.name == label]
                if len(matches) != 1 or not matches[0].isfile():
                    raise ValueError(f"invalid licence {label}")
                text = licence_text(label, tar.extractfile(matches[0]).read().decode("utf-8"))
                sections.append(f"rpds-py / {label}\n{text}")
    return "\n\n".join(sections)


def verify_linked_notices(target, files):
    expected = SUITE_NOTICE | LINKED_NOTICES | {
        "notices/rust/" + name: sha for name, sha in RUST_NOTICES[target].items()}
    if {name: hashlib.sha256(data).hexdigest() for name, data in files.items()} != expected:
        raise ValueError("unexpected linked library notices")


def linked_notices(target):
    """Read the Suite licence and notices for wheel libraries whose own licence files omit them."""
    folder = ROOT / "validator/notices"
    files = {name: (ROOT / "validator" / name).read_bytes() for name in LINKED_NOTICES}
    files["notices/panda-suite.txt"] = (ROOT / "LICENSE").read_bytes()
    files.update({"notices/rust/" + name: (folder / "rust" / target / name).read_bytes()
                  for name in RUST_NOTICES[target]})
    verify_linked_notices(target, files)
    return files


def excluded(name):
    # The release CLI never installs wheels or runs Tcl/Tk or CPython's test suite.
    # The Linux _dbm extension links Berkeley DB, whose terms cover source availability.
    return name.startswith(("lib/itcl", "lib/thread", "lib/tcl", "lib/tk", "lib/libtcl",
                            "lib/python3.12/lib-dynload/_tkinter", "lib/python3.12/tkinter/",
                            "lib/python3.12/lib-dynload/_dbm",
                            "lib/python3.12/idlelib/", "lib/python3.12/turtle", "lib/python3.12/test/",
                            "lib/python3.12/ensurepip/"))


def notices(root, folder, meta):
    def source(name):
        if not re.fullmatch(r"licenses/LICENSE\.[\w.-]+\.txt", name):
            raise ValueError("unexpected licence path")
        return legal(root / name)

    primary = meta["license_path"]
    (folder / "LICENSE").write_text(source(primary))
    required = {file for extension in meta["build_info"]["extensions"].values()
                for variant in extension for file in variant.get("license_paths", [])}
    required.update("licenses/" + p.name for p in (root / "licenses").glob("LICENSE.*.txt"))
    sections = [f"python-build-standalone / {name}\n{source(name)}" for name in sorted(required - {primary})]
    for name, pin in dependency_pins():
        dist = name.lower().replace("-", "_") + "-" + pin + ".dist-info"
        paths = sorted((folder / "deps" / dist / "licenses").glob("*"))
        if not paths:
            raise ValueError(f"missing dependency licence {name}")
        sections.extend(f"{name} {pin} / {p.name}\n{legal(p)}" for p in paths)
    (folder / "NOTICES.txt").write_text("\n\n".join(sections))


def test_count(tap, target):
    """Check Node 20's two positive tests or the single required negative control."""
    validator = "offline packed CLI validates without a system Python"
    package = "offline pack and standalone installs match original release inventory"
    missing = target is None
    results = ["not ok 1 - " + validator] if missing else ["ok 1 - " + package, "ok 2 - " + validator]
    count = len(results)
    if (not tap.startswith("TAP version 13\n") or re.search(r"^Bail out!", tap, re.M)
            or re.findall(r"^(?:not )?ok\b.*$", tap, re.M) != results
            or re.findall(r"^\d+\.\..*$", tap, re.M) != [f"1..{count}"]):
        raise ValueError("unexpected TAP plan or results")
    expected = dict(tests=count, fail=int(missing), skipped=0, cancelled=0, todo=0)
    expected["pass"] = count - int(missing)
    for label, value in expected.items():
        if re.findall(rf"^# {label}\b.*$", tap, re.M) != [f"# {label} {value}"]:
            raise ValueError("inconsistent TAP field " + label)
    markers = re.findall(r"^# PANDA_VALIDATOR_EXERCISED\b.*$", tap, re.M)
    if markers != ([] if missing else ["# PANDA_VALIDATOR_EXERCISED " + target]):
        raise ValueError("incomplete validator exercise")
    if missing and (re.findall(r"^  error: (.*)$", tap, re.M) != ["'PANDA_VALIDATOR_BUILD is required'"]
                    or re.findall(r"^  code: (.*)$", tap, re.M) != ["'ERR_ASSERTION'"]):
        raise ValueError("missing negative control")
    return count


# All installed wheel members and pip metadata except the unshipped command's RECORD row.
DEPENDENCY_DIGESTS = {
    "darwin-arm64": "eb7c1057b14ed34150f69c402d20f84fef9665556c3690c5ff77c8d1828370fd",
    "linux-x64": "46bd24260d0717e890d0e5e4d81d422fe566f7aeff62da2af1ad83716a2c730f",
}


def dependency_digest(files):
    hashes = {path: hashlib.sha256(data).hexdigest() for path, data in files.items()}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def verify_dependencies(target, files):
    if dependency_digest(files) != DEPENDENCY_DIGESTS[target]:
        raise ValueError("unexpected installed dependency contents")


def package(target, source, output):
    require_target(target)
    output.mkdir(mode=0o700)
    locked = inputs(target)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        for name, (_, sha) in locked.items():
            verify_input(source / name, sha)
            shutil.copyfile(source / name, work / name)
            verify_input(work / name, sha)
        native = crate_notices(source, wheel_crates(target, work))
        with (work / "source.tar").open("wb") as out:
            subprocess.run(["zstd", "-dc", work / next(iter(locked))], stdout=out, check=True)
        with tarfile.open(work / "source.tar") as tar:
            tar.extractall(work, (m for m in tar if m.name == "python/PYTHON.json" or
                                  m.name.startswith(("python/install/", "python/licenses/"))), filter="data")
        python = [work / "python/install/bin/python3.12", "-I", "-B"]
        env = {"PATH": os.environ["PATH"], "HOME": tmp, "PIP_CONFIG_FILE": os.devnull}
        subprocess.run([*python, "-m", "pip", "--isolated", "install", "--disable-pip-version-check",
                        "--no-index", "--no-cache-dir", "--only-binary=:all:", "--no-deps", "--no-compile",
                        "--find-links", work, "-r", ROOT / "validator/runtime.txt"], env=env, check=True)
        folder = Path(subprocess.check_output([*python, __file__, work / "stage"], env=env, text=True).strip())
        if folder != work / "stage/.panda-suite/validators" / version() / target:
            raise ValueError("unrecognized staging location")
        with (folder / "NOTICES.txt").open("a", encoding="utf-8") as out:
            out.write("\n\n" + native)
        for name, data in linked_notices(target).items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(data)
        # pip records an absolute build-path-dependent launcher that the CLI never ships.
        deps = folder / "deps"
        record, = deps.glob("jsonschema-*.dist-info/RECORD")
        record.write_bytes(b"".join(line for line in record.read_bytes().splitlines(keepends=True)
                                    if not line.startswith(b"../../../bin/jsonschema,")))
        verify_dependencies(target, {p.relative_to(deps).as_posix(): p.read_bytes()
                                     for p in deps.rglob("*") if p.is_file()})
        archive = output / f"validator-{version()}-{target}.tar"
        with tarfile.open(archive, "x") as tar:
            for file in sorted(folder.rglob("*")):
                if file.is_file() and not excluded(file.relative_to(folder).as_posix()):
                    tar.add(file, arcname=file.relative_to(folder), recursive=False)
    return archive


def version():
    return json.loads((ROOT / "package.json").read_text())["version"]


def verify_licences(digests):
    # Content equality is distinct from the external decision to redistribute.
    if digests != {
        "LICENSE": "86e61415828a8b5b06ec8d024e6f086ce155a8b85fd0c419c0ba4dc004e74fdd",
        "lib/python3.12/LICENSE.txt": "3b2f81fe21d181c499c59a256c8e1968455d6689d269aa85373bfb6af41da3bf",
        "NOTICES.txt": "7e87db57f33c39743470aa8eedad83331957279f70ee6558f41edfa3a1cc0d26",
    }:
        raise ValueError("unexpected legal contents")


def evidence(target, folder, source):
    archive = folder / f"validator-{version()}-{target}.tar"
    packed = (folder / "packed.tap").read_text()
    count = test_count(packed, target)
    test_count((folder / "absent.tap").read_text(), None)
    with tarfile.open(archive) as tar:
        def read(name):
            return tar.extractfile(name).read()

        info = json.loads(read("runtime.json"))
        if (info["platform"] != target or info["dependencies"] != dict(dependency_pins()) or
                info["version"] != version() or info["python"] != PYTHON):
            raise ValueError("unexpected runtime manifest")
        if any(excluded(name) for name in tar.getnames()):
            raise ValueError("unexpected optional runtime contents")
        verify_linked_notices(target, {m.name: tar.extractfile(m).read()
                                       for m in tar if m.name.startswith("notices/")})
        verify_dependencies(target, {m.name[5:]: tar.extractfile(m).read()
                                     for m in tar if m.name.startswith("deps/")})
        locked = inputs(target) | crate_inputs(target, read("deps/" + SBOM))
        notices = {name: hashlib.sha256(read(name)).hexdigest()
                   for name in ("LICENSE", "NOTICES.txt", "lib/python3.12/LICENSE.txt")}
    verify_licences(notices)
    return dict(target=target, source=source, builder=checksum(ROOT / "validator/build.py"),
                inputs={name: sha for name, (_, sha) in locked.items()},
                archive=archive.name, sha256=checksum(archive), bytes=archive.stat().st_size,
                manifest=info, dependency_digest=DEPENDENCY_DIGESTS[target],
                licences=notices, redistribution="pending independent review",
                tests=count, packed=checksum(folder / "packed.tap"), absent=checksum(folder / "absent.tap"))


def identity():
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return {"local": True}
    sha = os.environ.get("GITHUB_SHA", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    workflow = os.environ.get("GITHUB_WORKFLOW_REF", "")
    run = os.environ.get("GITHUB_RUN_ID", "")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "")
    if (os.environ.get("PANDA_RUNNER_ENVIRONMENT") != "github-hosted"
            or not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", repo)
            or not re.fullmatch(re.escape(repo) + r"/\.github/workflows/tests\.yml@refs/\S+", workflow)
            or not all(re.fullmatch("[1-9][0-9]*", field) for field in (run, attempt))):
        raise ValueError("expected GitHub-hosted Tests workflow and run attempt")
    if (not re.fullmatch("[a-f0-9]{40}", sha) or
            subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() != sha or
            subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT)):
        raise ValueError("expected clean hosted source revision")
    return dict(commit=sha, repository=repo, run=run, attempt=attempt, workflow=workflow,
                environment="github-hosted")



def exercise(target, source, output):
    if os.environ.get("PANDA_VALIDATOR_REQUIRED") != "1":
        raise ValueError("PANDA_VALIDATOR_REQUIRED=1 is mandatory")
    origin = identity()
    archive = package(target, source, output)
    with tempfile.TemporaryDirectory() as tmp:
        runtime = Path(tmp) / "relocated"
        runtime.mkdir(mode=0o700)
        # Extract from the same immutable bytes that establish the tested identity.
        blob = archive.read_bytes()
        tested = (hashlib.sha256(blob).hexdigest(), len(blob))
        with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
            if not all(member.isfile() for member in tar):
                raise ValueError("only regular archive members allowed")
            tar.extractall(runtime, filter="data")
        del blob, tar
        env = dict(os.environ, npm_config_offline="true", PANDA_SUITE_SKIP_UPDATE_CHECK="1")
        env.pop("PANDA_VALIDATOR_BUILD", None)
        for name in ("TGZ", "COMMIT", "SHA256"):
            env.pop("PANDA_CANDIDATE_" + name, None)
        test = ["node", "--test", "--test-reporter=tap", "tests/validator.test.js"]
        for name, cmd in (("absent", test), ("packed", [*test, "tests/package.test.js"])):
            if name == "packed":
                env["PANDA_VALIDATOR_BUILD"] = str(runtime)
            result = subprocess.run(cmd, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, timeout=600)
            print(result.stdout, end="")
            (output / (name + ".tap")).write_text(result.stdout)
            if result.returncode != (1 if name == "absent" else 0):
                raise ValueError(f"unexpected exit for {name}")
    if identity() != origin:
        raise ValueError("changed source")
    receipt = evidence(target, output, origin)
    if (receipt["sha256"], receipt["bytes"]) != tested:
        raise ValueError("archive changed after extraction")
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(archive.name, receipt["sha256"], receipt["bytes"])


def verify_pair(root, source):
    from scripts.release_parity import validator
    from scripts.catalog import read_json

    reader, = re.findall(r"^const readerDigest = '([a-f0-9]{64})';$",
                         (ROOT / "bin/validator.js").read_text(), re.MULTILINE)
    digests = {}
    for target in STANDALONE:
        folder = root / f"validator-{target}"
        receipt = read_json(folder / "receipt.json")
        if receipt != evidence(target, folder, source):
            raise ValueError(f"stale {target} evidence")
        validator(folder / receipt["archive"], target, version(), reader, ROOT)
        digests[target] = receipt["sha256"]
    return digests


def final_checks(tap, target, package_digest):
    """Accept only the named Node test on the selected package and actual platform."""
    required = ["ok 1 - offline packed CLI validates without a system Python", "1..1",
                "# tests 1", "# suites 0", "# pass 1", "# fail 0", "# cancelled 0",
                "# skipped 0", "# todo 0"]
    results = re.findall(r"^(?:(?:not )?ok\b|\d+\.\.|# (?:tests|suites|pass|fail|cancelled|skipped|todo)\b).*$",
                         tap, re.M)
    if (not tap.startswith("TAP version 13\n") or results != required
            or re.search(r"^ *(?:Bail out!|not ok\b)| # (?:SKIP|TODO)\b", tap, re.M | re.I)
            or re.findall(r"^# Final SHA-256.*$", tap, re.M) != ["# Final SHA-256 " + package_digest]
            or re.findall(r"^# PANDA_VALIDATOR_EXERCISED.*$", tap, re.M) !=
            ["# PANDA_VALIDATOR_EXERCISED " + target]):
        raise ValueError("incomplete final package exercise")


def final_package(target, bundle, record_sha256, receipt_path, output):
    """Exercise the reviewed bytes after assembly without creating a replacement package."""
    from scripts.release_parity import revision, verify, validator

    if output.resolve().is_relative_to(bundle.resolve()):
        raise ValueError("keep evidence outside the release bundle")
    require_target(target)
    release = verify(bundle, record_sha256)
    if revision(ROOT, release["tag"]) != release["commit"]:
        raise ValueError("final source mismatch")
    package = bundle / f"panda-suite-{version()}.tgz"
    archive = bundle / f"validator-{version()}-{target}.tar"
    digests = {a["name"]: a["sha256"] for a in release["artifacts"]}
    reader, = re.findall(r"^const readerDigest = '([a-f0-9]{64})';$",
                         (ROOT / "bin/validator.js").read_text(), re.MULTILINE)
    native = receipt_path.read_bytes()
    receipt = json.loads(native)
    source = receipt["source"]
    if (receipt["target"] != target or receipt["archive"] != archive.name
            or receipt["sha256"] != digests[archive.name] or source["commit"] != release["commit"]
            or not source["run"] or not source["attempt"] or source["environment"] != "github-hosted"):
        raise ValueError("wrong hosted validator receipt")
    validator(archive, target, version(), reader, ROOT)
    blob = archive.read_bytes()
    if hashlib.sha256(blob).hexdigest() != digests[archive.name]:
        raise ValueError("archive changed before extraction")
    with tempfile.TemporaryDirectory() as tmp:
        runtime = Path(tmp) / "runtime"
        with tarfile.open(fileobj=io.BytesIO(blob)) as tar:
            if not all(member.isfile() for member in tar):
                raise ValueError("non-file in release archive")
            tar.extractall(runtime, filter="data")
        env = dict(HOME=tmp, PATH=os.environ["PATH"], npm_config_offline="true",
                   PANDA_SUITE_SKIP_UPDATE_CHECK="1", PANDA_VALIDATOR_BUILD=str(runtime),
                   PANDA_VALIDATOR_REQUIRED="1", PANDA_CANDIDATE_TGZ=str(package),
                   PANDA_CANDIDATE_COMMIT=release["commit"],
                   PANDA_CANDIDATE_SHA256=digests[package.name])
        result = subprocess.run(["node", "--test", "--test-reporter=tap", "tests/validator.test.js"],
                                cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=600)
    print(result.stdout, end="")
    if result.returncode:
        raise ValueError("final package failed")
    final_checks(result.stdout, target, digests[package.name])
    verify(bundle, record_sha256)
    if revision(ROOT, release["tag"]) != release["commit"]:
        raise ValueError("source changed during test")
    with output.open("x") as out:
        json.dump(dict(target=target, source=release["commit"], record=record_sha256,
                       archive=digests[archive.name], package=digests[package.name],
                       reader=reader, native_receipt_sha256=hashlib.sha256(native).hexdigest(),
                       os=sys.platform, arch=platform.machine(),
                       tap=result.stdout), out, indent=2)


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["final", target, folder, record, receipt, output]:
            sys.path.insert(0, str(ROOT))
            final_package(target, Path(folder).absolute(), record, Path(receipt), Path(output))
        case ["fetch", target, dest]:
            fetch(target, Path(dest).resolve())
        case ["exercise", target, src, dest]:
            exercise(target, Path(src).resolve(), Path(dest).resolve())
        case ["parity-requirements"]:
            print("\n".join(parity_requirements()))
        case ["verify-both", root]:
            origin = identity()
            if origin.get("local"):
                raise SystemExit("hosted evidence required")
            sys.path.insert(0, str(ROOT))
            print(json.dumps(verify_pair(Path(root), origin)))
        case [home]:
            print(build(Path(home).resolve()))
        case _:
            raise SystemExit("expected STAGING_HOME, fetch TARGET DIR, exercise TARGET INPUTS OUT, parity-requirements, verify-both DIR or final TARGET BUNDLE RECORD_SHA256 RECEIPT OUTPUT")
