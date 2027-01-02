"""Release-only compatibility check. Ordinary source parity requires no approval."""

import re

if __package__:
    from .catalog import ROOT, digest, read_json
    from .release_index import INVENTORY, VERSION
else:
    from catalog import ROOT, digest, read_json
    from release_index import INVENTORY, VERSION


# Captured from the inventory, profiles and public catalog at each peeled release
# commit. These anchors also work in a shallow checkout without fetching a tag.
RELEASES = {
    "2.2.0": "f2eb917640702937a79d259f242478141c9f3bd449ac57ee85b20ce6658b540e",
    "2.3.0": "2d711ed3c6a3f079c37529c1fbfc86eddd9cf9eaa31637c5a299e5f687fec44d",
}
# Update with its snapshot after each release. qualify() rejects a stale value.
PREVIOUS = "2.3.0"


def previous(version=PREVIOUS):
    """The immediate predecessor. Name an older release only for a historical comparison."""
    path = ROOT / f"tests/fixtures/releases/v{version}.json"
    if version not in RELEASES or digest(path) != RELEASES[version]:
        raise ValueError("prior release snapshot mismatch")
    return read_json(path)


def snapshot(root, commit):
    # Called after source parity has rederived these projections from the skills.
    return dict(
        version=read_json(root / "package.json")["version"],
        commit=commit,
        inventory_sha256=digest(root / INVENTORY),
        profiles=read_json(root / "profiles.json")["profiles"],
        modes={k: v["mode"] for k, v in read_json(root / "bin/public-catalog.json").items()},
    )


def compare(candidate, old=None):
    old = old or previous()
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


def qualify(root, candidate, approval, old=None):
    old = old or previous()
    classification = compare(candidate, old)
    if classification == "unchanged":
        raise ValueError("cannot rebuild the existing release")
    version = candidate["version"]
    notes = root / f"docs/v{version}.md"
    if not notes.is_file() or notes.is_symlink():
        raise ValueError("missing migration notes")
    # Every release keeps its guide, so the newest older guide names the predecessor.
    guides = [tuple(map(int, m[1].split("."))) for p in notes.parent.glob("v*.md")
              if (m := re.fullmatch(rf"v({VERSION})\.md", p.name))]
    older = max((g for g in guides if g < tuple(map(int, version.split(".")))), default=None)
    if older != tuple(map(int, old["version"].split("."))):
        found = "v" + ".".join(map(str, older)) if older else "none"
        raise ValueError(f"stale predecessor: compared with v{old['version']} but the newest older guide is "
                         f"{found}. Pin that release's snapshot and update PREVIOUS")
    expected = dict(
        version=version, commit=candidate["commit"], compatibility=classification,
        notes_sha256=digest(notes),
    )
    if approval != expected:
        raise ValueError("missing or mismatched maintainer decision")
    text = notes.read_text()
    # A passing mention is not enough. The title names the release being upgraded.
    if not text.startswith(f"# Upgrade from v{old['version']} "):
        raise ValueError("migration title names another predecessor")
    sections = re.split(r"^## ", text, flags=re.MULTILINE)
    if len(sections) != 3:
        raise ValueError("expected two migration sections")
    for label, section in zip(("EN", "TH"), sections[1:]):
        heading, _, body = section.partition("\n")
        if heading != f"{label} · v{version}" or not body.strip():
            raise ValueError("stale or empty migration section")
        if label == "TH" and not re.search("[ก-๙]", body):
            raise ValueError("missing Thai migration guidance")
        terms = ["v" + old["version"]]
        # Only the release that made Lead explicit needs the breaking Lead warning.
        if (candidate["modes"].get("panda-lead") == "user-only"
                and old["modes"].get("panda-lead") != "user-only"):
            terms += ["$panda-lead", "$panda-review"]
        if not all(term in body for term in terms):
            raise ValueError("missing predecessor or Lead migration guidance")
    return notes
