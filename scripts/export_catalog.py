"""Generate advisory routing for the standalone npm distribution."""

import json

if __package__:
    from .catalog import ROOT, read_json, resolve_catalog
else:
    from catalog import ROOT, read_json, resolve_catalog


def public_catalog(root=ROOT):
    peers = {}
    for edge in read_json(root / "contracts/composition.json")["edges"]:
        if edge["kind"] == "recommend":
            peers.setdefault(edge["from"], []).append(edge["to"])
    return {
        name: dict(
            tier=row["tier"],
            trigger=row["description"],
            mode=row["metadata"]["invocation_mode"],
            collaborators=peers.get(name, []),
        )
        for name, row in resolve_catalog(root).items()
    }


if __name__ == "__main__":
    print(json.dumps(public_catalog(), indent=2, ensure_ascii=False))
