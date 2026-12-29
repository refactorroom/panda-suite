"""Release-only compatibility check. Ordinary source parity requires no approval."""

import re

if __package__:
    from .catalog import ROOT, digest, read_json
    from .release_index import INVENTORY, VERSION
else:
    from catalog import ROOT, digest, read_json
    from release_index import INVENTORY, VERSION


# Captured from the inventory, profiles and public catalog at the peeled v2.2.0
# commit. This anchor also works in a shallow checkout without fetching a tag.
BASE = ROOT / "tests/fixtures/releases/v2.2.0.json"
BASE_SHA256 = "f2eb917640702937a79d259f242478141c9f3bd449ac57ee85b20ce6658b540e"


def previous():
    if digest(BASE) != BASE_SHA256:
        raise ValueError("prior release snapshot mismatch")
    return read_json(BASE)


def snapshot(root, commit):
    # Called after source parity has rederived these projections from the skills.
    return dict(
        version=read_json(root / "package.json")["version"],
        commit=commit,
        inventory_sha256=digest(root / INVENTORY),
        profiles=read_json(root / "profiles.json")["profiles"],
        modes={k: v["mode"] for k, v in read_json(root / "bin/public-catalog.json").items()},
    )


def compare(candidate):
    old = previous()
    version = candidate["version"]
    if not re.fullmatch(VERSION, version):
        raise ValueError("expected a stable version")
    if version == old["version"]:
        if any(candidate[key] != old[key] for key in ("inventory_sha256", "profiles", "modes")):
            raise ValueError("inventory, selectors or invocation changed at unchanged version")
        return "unchanged"
    if tuple(map(int, version.split("."))) < tuple(map(int, old["version"].split("."))):
        raise ValueError("release version regressed")
    if any(candidate["modes"].get(name) != mode for name, mode in old["modes"].items()):
        return "breaking"
    for name, profile in old["profiles"].items():
        new = candidate["profiles"].get(name)
        if not new or any(set(profile[k]) - set(new[k]) for k in ("members", "extends")):
            return "breaking"
    return "compatible"


def qualify(root, candidate, approval):
    classification = compare(candidate)
    if classification == "unchanged":
        raise ValueError("cannot rebuild the existing release")
    version = candidate["version"]
    notes = root / f"docs/v{version}.md"
    if not notes.is_file() or notes.is_symlink():
        raise ValueError("missing migration notes")
    expected = dict(
        version=version, commit=candidate["commit"], compatibility=classification,
        notes_sha256=digest(notes),
    )
    if approval != expected:
        raise ValueError("missing or mismatched maintainer decision")
    sections = re.split(r"^## ", notes.read_text(), flags=re.MULTILINE)
    if len(sections) != 3:
        raise ValueError("expected two migration sections")
    for label, section in zip(("EN", "TH"), sections[1:]):
        heading, _, body = section.partition("\n")
        if heading != f"{label} · v{version}" or not body.strip():
            raise ValueError("stale or empty migration section")
        if label == "TH" and not re.search("[ก-๙]", body):
            raise ValueError("missing Thai migration guidance")
        if candidate["modes"].get("panda-lead") == "user-only" and not all(
            term in body for term in ("$panda-lead", "$panda-review", "v2.2.0")
        ):
            raise ValueError("missing Lead and specialist migration guidance")
    return notes
