"""Generate advisory routing for the standalone npm distribution."""

import json

if __package__:
    from .catalog import ROOT, read_json, resolve_catalog
else:
    from catalog import ROOT, read_json, resolve_catalog


def public_catalog(root=ROOT):
    peers = read_json(root / "contracts/chains.json")["expanded"]
    return {
        name: dict(
            trigger=row["description"],
            mode=row["metadata"]["invocation_mode"],
            collaborators=peers.get(name, []),
        )
        for name, row in resolve_catalog(root).items()
    }


if __name__ == "__main__":
    print(json.dumps(public_catalog(), indent=2, ensure_ascii=False))
