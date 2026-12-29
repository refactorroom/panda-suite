"""Join host discovery to reviewer-pinned roots. Never infer origin from a label."""

import re
from dataclasses import dataclass
from pathlib import Path

from .catalog import digest


@dataclass(frozen=True)
class Identity:
    name: str
    selector: str
    source: str
    origin: str
    scope: str
    sha256: str

    def __post_init__(self):
        if not all(
            isinstance(v, str)
            and re.fullmatch(r"[\w.-]{1,128}", v, re.ASCII)
            and v not in (".", "..")
            for v in (self.name, self.origin, self.scope)
        ):
            raise ValueError("invalid identity")
        if self.source not in ("external", "standalone", "plugin") or not re.fullmatch(
            "[0-9a-f]{64}", self.sha256
        ):
            raise ValueError("invalid origin")
        if self.source != "external":
            if (
                self.selector
                != ("panda-suite:" if self.source == "plugin" else "") + self.name
            ):
                raise ValueError("invalid selector")
        elif not re.fullmatch(r"[a-zA-Z0-9_.:-]{1,256}", self.selector):
            raise ValueError("invalid external selector")


@dataclass(frozen=True)
class Resolution:
    status: str
    identity: Identity | None
    diagnostic: str


def resolve_identity(entry, trusted_inventory, expected):
    """Inventory maps Identity to an absolute, canonical skills directory."""
    if entry.get("enabled") is not True:
        return Resolution("unavailable", None, "disabled")
    choices = [i for i in trusted_inventory if i.selector == entry.get("name")]
    if len(choices) > 1:
        return Resolution("ambiguous", None, "origin_ambiguous")
    if not choices or expected not in trusted_inventory:
        return Resolution("unavailable", None, "missing_identity")
    identity = choices[0]
    root = Path(trusted_inventory[identity])
    path = root / identity.name / "SKILL.md"
    try:
        if (
            not root.is_absolute()
            or entry.get("scope") != identity.scope
            or entry.get("path") != str(path)
            or path.resolve(strict=True) != path
            or not path.is_file()
        ):
            return Resolution("unavailable", None, "untrusted_path")
        if digest(path) != identity.sha256:
            return Resolution("unavailable", None, "stale_digest")
    except (OSError, RuntimeError):
        return Resolution("unavailable", None, "untrusted_path")
    if identity != expected:
        return Resolution("competing", identity, "different_origin")
    return Resolution("verified", identity, "")
