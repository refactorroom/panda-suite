"""Assemble once from a clean local tag. No network, publishing or host writes."""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.catalog import ROOT, digest, read_json, unique
from scripts.check_manifest_parity import parity
from scripts.release_index import HOSTS, INDEX, INVENTORY, MANIFESTS, NOTICES, VERSION, projections
from scripts.release_version import qualify, snapshot
from validator.build import reader_files


TARGETS = ("darwin-arm64", "linux-x64")
RECORD = "release.json"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def files(archive):
    """Return unique regular members only. Never unpack a supplied archive to disk."""
    result = {}
    with tarfile.open(archive) as tar:
        for member in tar:
            name = member.name
            require(member.isfile() and not name.startswith("/") and "\\" not in name
                    and not {"", ".", ".."}.intersection(name.split("/"))
                    and name not in result, f"invalid archive member {name}")
            result[name] = (tar.extractfile(member).read(), bool(member.mode & 0o111))
    return result


def source_files(root, paths):
    return {name: ((root / name).read_bytes(), bool((root / name).stat().st_mode & 0o111))
            for name in paths}


def host_payload(path, members):
    with tarfile.open(path, "x") as tar:
        for name, (data, executable) in sorted(members.items()):
            entry = tarfile.TarInfo(name)
            entry.mode = 0o755 if executable else 0o644
            entry.size = len(data)
            tar.addfile(entry, io.BytesIO(data))
    require(files(path) == members, "host payload drift")


def integrity(path):
    raw = hashlib.sha512(path.read_bytes()).digest()
    return "sha512-" + base64.b64encode(raw).decode()


def pack(root, output, version, skills):
    args = ["npm", "pack", "--offline", "--ignore-scripts", "--json", "--pack-destination", output]
    preview, = json.loads(subprocess.check_output([*args, "--dry-run"], cwd=root))
    actual, = json.loads(subprocess.check_output(args, cwd=root))
    filename = f"panda-suite-{version}.tgz"
    archive = output / filename
    require(actual["filename"] == filename and actual["version"] == version
            and actual["integrity"] == integrity(archive), "npm identity or integrity")
    require(preview["files"] == actual["files"], "npm preview drift")
    paths = [*MANIFESTS, *NOTICES, "README.md", "README.th.md", "package.json", "profiles.json"]
    paths.extend(str(p.relative_to(root)) for p in (root / "bin").iterdir())
    expected = {**source_files(root, paths), **skills}
    for name, data in read_json(root / "bin/packaged-files.json").items():
        require(name in skills and expected.pop(name)[0] == base64.b64decode(data, validate=True),
                "embedded skill drift")
    require(len(actual["files"]) == len(expected) and
            {f["path"]: f["size"] for f in actual["files"]} ==
            {name: len(data) for name, (data, _) in expected.items()}, "npm file list drift")
    packed = files(archive)
    package = json.loads(packed["package/package.json"][0], object_pairs_hook=unique)
    require(package.get("bin") == {"panda-suite": "bin/panda-suite.js"}
            and packed.get("package/bin/panda-suite.js", (None, False))[1], "npm executable")
    require(packed == {"package/" + k: v for k, v in expected.items()},
            "npm extracted bytes or executable bits differ")


def validator(path, target, version, reader_digest, source):
    members = files(path)

    def read(name):
        require(name in members and members[name][0], f"{target}: missing {name}")
        return members[name][0]

    info = json.loads(read("runtime.json"), object_pairs_hook=unique)
    require(info["version"] == version and info["platform"] == target
            and re.fullmatch(r"3\.12\.[0-9]+", info["python"]), "wrong validator identity")
    binary = read("bin/python3.12")
    architecture = (binary.startswith(bytes.fromhex("cffaedfe0c000001")) if target == "darwin-arm64"
                    else binary.startswith(b"\x7fELF\x02\x01") and binary[18:20] == b"\x3e\x00")
    require(architecture and members["bin/python3.12"][1], "wrong validator executable")
    for name in ("LICENSE", "NOTICES.txt", "lib/python3.12/os.py"):
        read(name)
    deps, readers = info["dependencies"], info["readers"]
    raw = json.dumps([deps, readers], separators=(",", ":")).encode()
    require(hashlib.sha256(raw).hexdigest() == reader_digest, "CLI reader binding")
    require(readers == {dest: digest(source / src) for src, dest in reader_files()},
            "validator readers differ from tagged source")
    for name, expected in readers.items():
        require(hashlib.sha256(read(name)).hexdigest() == expected, f"reader mismatch {name}")
    for name, pin in deps.items():
        read(f"deps/{name.lower().replace('-', '_')}-{pin}.dist-info/METADATA")


def artifacts(folder, version):
    """Closed set. Per-platform notices travel inside each validator."""
    names = [*MANIFESTS, INDEX, *NOTICES, "package.json", "profiles.json", INVENTORY,
             f"docs/v{version}.md", f"panda-suite-{version}.tgz"]
    names.extend(f"{host}-{version}.tar" for host in HOSTS)
    names.extend(f"validator-{version}-{target}.tar" for target in TARGETS)
    rows = []
    for name in sorted(names):
        path = folder / name
        require(path.is_file() and path.resolve() == path.absolute(), f"missing artifact {name}")
        row = dict(name=name, size=path.stat().st_size, sha256=digest(path))
        if name.endswith(".tgz"):
            row["integrity"] = integrity(path)
        rows.append(row)
    return rows


def verify(folder, checksum):
    """Use the record digest retained separately by the caller, never one from the bundle."""
    folder = folder.absolute()
    path = folder / RECORD
    require(path.resolve() == path and digest(path) == checksum, "detached record digest")
    record = read_json(path)
    index = read_json(folder / INDEX)
    version = index["version"]
    require(re.fullmatch(VERSION, version) and re.fullmatch("[a-f0-9]{40}", index["commit"]),
            "invalid release identity")
    rows = artifacts(folder, version)
    allowed = {r["name"] for r in rows} | {RECORD}
    require(not any(p.is_symlink() or (not p.is_dir() and str(p.relative_to(folder)) not in allowed)
                    for p in folder.rglob("*")), "unexpected release artifact")
    for name, sha in index["files"].items():
        require(name in allowed and digest(folder / name) == sha, "projection drift")
    inventory = digest(folder / INVENTORY)
    require(inventory == index["inventory_sha256"] and record == dict(
        schema_version=1, version=version, tag="v" + version, commit=index["commit"],
        inventory_sha256=inventory, artifacts=rows,
    ), "release identity or artifact mismatch")
    return record

def revision(root, tag):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root).decode().strip()

    version = read_json(root / "package.json")["version"]
    require(re.fullmatch(VERSION, version) and tag == "v" + version, "wrong release tag")
    commit = git("rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}")
    require(commit == git("rev-parse", "HEAD") and not git("status", "--porcelain"),
            "expected clean checkout of release tag")
    return commit


def assemble(root, output, version, commit, validators, hashes):
    require(set(hashes) == set(TARGETS), "expected both target checksums")
    for name, content in projections(root, commit).items():
        (root / name).write_text(content)
    inventory = read_json(root / INVENTORY)
    skills = source_files(root, [f"skills/{name}/{file}"
                                 for name, paths in inventory.items() for file in paths])
    for name in (*MANIFESTS, INDEX, INVENTORY, *NOTICES, "package.json", "profiles.json",
                 f"docs/v{version}.md"):
        (output / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, output / name)
    reader, = re.findall(r"^const readerDigest = '([a-f0-9]{64})';$",
                         (root / "bin/validator.js").read_text(), re.MULTILINE)
    for target in TARGETS:
        filename = f"validator-{version}-{target}.tar"
        archive = output / filename
        shutil.copyfile(validators / filename, archive)
        require(digest(archive) == hashes[target], f"unexpected {target} checksum")
        validator(archive, target, version, reader, root)
    for host, paths in HOSTS.items():
        members = {**skills, **source_files(root, [*paths, *NOTICES, "README.md", "README.th.md"])}
        host_payload(output / f"{host}-{version}.tar", members)
    pack(root, output, version, skills)
    record = dict(schema_version=1, version=version, tag="v" + version, commit=commit,
                  inventory_sha256=digest(root / INVENTORY), artifacts=artifacts(output, version))
    path = output / RECORD
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    checksum = digest(path)
    verify(output, checksum)
    return checksum


def build(root, tag, destination, validators, approval):
    """Only expose a complete verified set. A retained version must be reused."""
    commit = revision(root, tag)
    target = destination / tag
    require(not destination.resolve().is_relative_to(root.resolve()),
            "use an output directory outside the checkout")
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        work = Path(tmp).resolve()
        source, output = work / "source", work / "bundle"
        source.mkdir()
        output.mkdir()
        # Stage the immutable tree, excluding ignored files and any later edits.
        archive = work / "source.tar"
        subprocess.run(["git", "archive", "--format=tar", "-o", archive, commit],
                       check=True, cwd=root)
        with tarfile.open(archive) as tar:
            require(all(m.isfile() or m.isdir() for m in tar), "non-regular source file")
            tar.extractall(source, filter="data")
        errors = parity(source)
        require(not errors, "\n".join(errors))
        candidate = snapshot(source, commit)
        require(tag == "v" + candidate["version"], "tag disagrees with archived version")
        require(isinstance(approval, dict) and set(approval) == {"decision", "validators"},
                "external approval and validator checksums required")
        qualify(source, candidate, approval["decision"])
        checksum = assemble(source, output, candidate["version"], commit,
                            validators, approval["validators"])
        require(revision(root, tag) == commit, "tag changed during assembly")
        output.rename(target)
    return checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("build")
    create.add_argument("tag")
    create.add_argument("destination", type=Path)
    create.add_argument("validators", type=Path)
    create.add_argument("approval", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("bundle", type=Path)
    check.add_argument("checksum")
    args = parser.parse_args()
    if args.action == "build":
        print(build(ROOT, args.tag, args.destination.resolve(), args.validators,
                    read_json(args.approval)))
    else:
        print(verify(args.bundle.resolve(), args.checksum)["tag"])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError,
            tarfile.TarError) as error:
        raise SystemExit(f"Release parity failed: {error}") from error
