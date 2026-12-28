"""The supported Panda projections and the offline identity shipped in npm."""

import hashlib
import json
import re

from jsonschema import Draft202012Validator

if __package__:
    from .catalog import ROOT, digest, read_json
else:
    from catalog import ROOT, digest, read_json


HOSTS = {
    "agents": ("plugin.json", ".agents/plugins/marketplace.json"),
    "claude": (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"),
}
MANIFESTS = tuple(name for paths in HOSTS.values() for name in paths)
NOTICES = ("LICENSE", "SOURCE_NOTICES.md")
INDEX = "bin/release-index.json"
INVENTORY = "bin/skill-inventory.json"
BINDING = "bin/release.js"
VERSION = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}"

# T22 pins describe the skill sources, even while a development checkout
# shares a version with a published release. Never infer a commit from HEAD.
DEVELOPMENT = (
    "2.2.0",
    "e27558b62f240ddd41f271f5c182b2432f17616a99583dcd3bc351c13bee0f76",
    "663d84506a6c9f5bc2e14308f46a18588397c373",
)


def fields(obj, required, optional=()):
    """Closed distribution subset. Additional host features need explicit review."""
    if not isinstance(obj, dict) or not set(required) <= obj.keys() <= set(required) | set(optional):
        raise ValueError("unsupported or missing fields")
    for key, value in obj.items():
        if key in ("plugins", "keywords", "capabilities", "defaultPrompt"):
            if not isinstance(value, list) or not value:
                raise ValueError(key)
            if key != "plugins" and not all(isinstance(v, str) and v.strip() for v in value):
                raise ValueError(key)
        elif key in ("author", "metadata", "interface", "extensions", "com.openai", "policy", "owner"):
            if not isinstance(value, dict):
                raise ValueError(key)
        elif key != "source" and (not isinstance(value, str) or not value.strip()):
            raise ValueError(key)


def check_manifest(name, doc):
    if name == HOSTS["agents"][0]:
        schema = read_json(ROOT / "tests/schemas/plugin.schema.json")
        if not Draft202012Validator(schema).is_valid(doc):
            raise ValueError("Agent Plugins 1.0.0 schema")
        fields(doc["extensions"], ["com.openai"])
        fields(doc["extensions"]["com.openai"], ["interface"])
        fields(doc["extensions"]["com.openai"]["interface"], [
            "displayName", "shortDescription", "developerName", "category",
            "capabilities", "defaultPrompt",
        ])
    elif name == HOSTS["claude"][0]:
        fields(doc, ["name", "version", "description", "author", "repository"],
               ["license", "homepage", "keywords"])
        fields(doc["author"], ["name"], ["email", "url"])
    elif name == HOSTS["claude"][1]:
        fields(doc, ["name", "owner", "metadata", "plugins"])
        fields(doc["owner"], ["name"], ["email"])
        fields(doc["metadata"], ["description"])
        fields(doc["plugins"][0], ["name", "source", "description", "category"])
    else:
        fields(doc, ["name", "interface", "plugins"])
        fields(doc["interface"], ["displayName"])
        entry = doc["plugins"][0]
        fields(entry, ["name", "source", "policy", "category"])
        if entry["policy"] != {"installation": "AVAILABLE", "authentication": "ON_INSTALL"}:
            raise ValueError("unsupported marketplace policy")


def projections(root, commit=None):
    package = read_json(root / "package.json")
    version = package["version"]
    if package["name"] != "panda-suite" or not re.fullmatch(VERSION, version):
        raise ValueError("expected stable panda-suite version")
    inventory = digest(root / INVENTORY)
    paths = ("package.json", "profiles.json", *MANIFESTS, *NOTICES)
    matches_development = (
        inventory == DEVELOPMENT[1]
        and digest(root / "profiles.json") == "98d4f06fe559c59adf5d52bced83b49e6ef01260d271fa2e20a15881127287b3"
    )
    if commit is None and matches_development and version == DEVELOPMENT[0]:
        commit = DEVELOPMENT[2]
    index = dict(
        schema_version=1, package=package["name"], version=version,
        inventory_sha256=inventory, files={p: digest(root / p) for p in paths},
    )
    if commit:
        index["commit"] = commit
        if matches_development and version != DEVELOPMENT[0]:
            index["development"] = dict(
                version=DEVELOPMENT[0], inventory_sha256=inventory, commit=DEVELOPMENT[2],
            )
    raw = json.dumps(index, indent=2, sort_keys=True) + "\n"
    binding, count = re.subn(
        r"^const releaseDigest = '[a-f0-9]{64}';$",
        f"const releaseDigest = '{hashlib.sha256(raw.encode()).hexdigest()}';",
        (root / BINDING).read_text(), flags=re.MULTILINE,
    )
    if count != 1:
        raise ValueError("missing release index binding")
    return {INDEX: raw, BINDING: binding}
