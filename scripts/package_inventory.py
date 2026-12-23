"""Build trusted pack-time file inventories from complete skill sources."""

import json
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inventory(root=ROOT):
    result = {}
    for entry in sorted(root.glob("skills/*/SKILL.md")):
        folder = entry.parent
        files = {}
        for p in sorted(folder.rglob("*")):
            if p.is_symlink():
                raise ValueError(p)
            if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store":
                files[p.relative_to(folder).as_posix()] = sha256(p.read_bytes()).hexdigest()
        result[folder.name] = files
    return result


if __name__ == "__main__":
    (ROOT / "bin/skill-inventory.json").write_text(json.dumps(inventory(), indent=2) + "\n")
