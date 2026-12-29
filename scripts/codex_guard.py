"""Print a Codex read-only profile for one isolated standalone test install.

Never change a real host config. Use only in a disposable, single-source
workspace without duplicate skills, credentials, history or package archives.
"""

import argparse
import json
import shutil
from contextlib import contextmanager
from copy import deepcopy
from tempfile import TemporaryDirectory
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def profile(workspace, executable, *, selected=None, session=False):
    """Bind filesystem rules to the canonical CLI and pinned repository skills."""
    repo = Path(workspace).resolve(strict=True)
    cli = Path(executable).resolve(strict=True)
    if not cli.is_file():
        raise ValueError("invalid executable")
    root = repo / ".agents/skills"
    if root.resolve(strict=True) != root:
        raise ValueError("symlinked skills root")
    metadata = json.loads((ROOT / "bin/public-catalog.json").read_bytes())
    inventory = json.loads((ROOT / "bin/skill-inventory.json").read_bytes())
    protected = sorted(
        n for n, entry in metadata.items() if entry["mode"] == "user-only"
    )
    if set(protected) != {
        "panda-" + n for n in ("clean", "correct", "examine", "craft", "lead", "red", "release", "setup", "verify-bootstrap")
    }:
        raise ValueError("protected set drift")
    if set(inventory) != set(metadata) or {
        p.name for p in root.iterdir() if p.is_dir()
    } != set(inventory):
        raise ValueError("unexpected skill inventory")
    for name, files in inventory.items():
        folder = root / name
        if folder.resolve() != folder or any(p.is_symlink() for p in folder.rglob("*")):
            raise ValueError("symlinked skill")
        for file in (
            ["SKILL.md", "agents/openai.yaml"] if name in protected else ["SKILL.md"]
        ):
            if sha256((folder / file).read_bytes()).hexdigest() != files[file]:
                raise ValueError("skill digest drift")
    entries = {":minimal": "read", ":project_roots": "read", str(cli): "read"}
    if selected is not None and selected not in protected:
        raise ValueError("unknown protected selector")
    if session and selected is not None:
        raise ValueError("session must start with all denials")
    for name in protected:
        entries[str(root / name)] = "deny"
    if any(any(c in key for c in "*?[]") for key in entries):
        raise ValueError("ambiguous path")
    lines = ['default_permissions = "panda"']
    modes = [("panda", selected)]
    if session:
        modes.extend((name, name) for name in protected)
    for mode, exception in modes:
        lines.append(f"[permissions.{mode}.filesystem]")
        for key, value in entries.items():
            if exception and key == str(root / exception):
                continue
            lines.append(f'{json.dumps(key, ensure_ascii=False)} = "{value}"')
        lines.extend([f"[permissions.{mode}.network]", "enabled = false"])
    return "\n".join(lines) + "\n"


@contextmanager
def clean_turn(workspace, executable, inputs):
    """Bind a trusted current picker request to a new single-turn CODEX_HOME.

    The caller owns the app-server lifetime. Verify unique discovery before
    sending the returned inputs once, then stop the server before scope exit.
    Never accept model output or replayed history as picker input.
    """
    bound = deepcopy(inputs)
    if not isinstance(bound, list) or not bound:
        raise ValueError("missing current input")
    target = Path(workspace).resolve(strict=True) / ".agents/skills/panda-clean/SKILL.md"
    selected = None
    for item in bound:
        if not isinstance(item, dict):
            raise ValueError("invalid input")
        if item.get("type") == "text" and isinstance(item.get("text"), str):
            continue
        if selected or item != dict(type="skill", name="panda-clean", path=str(target)):
            raise ValueError("ambiguous Clean selector")
        selected = "panda-clean"
    config = profile(workspace, executable, selected=selected)
    with TemporaryDirectory() as directory:
        home = Path(directory).resolve()
        (home / "config.toml").write_text(
            config + "[features]\nomit_skill_descriptions = false\n"
        )
        yield home, bound


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument(
        "--selected",
        help="Exact protected selector for a single, explicitly requested test in a fresh disposable home. Never reuse its configuration.",
    )
    args = parser.parse_args()
    binary = shutil.which("codex")
    if not binary:
        parser.error("Codex CLI required")
    print(profile(args.workspace, binary, selected=args.selected), end="")
