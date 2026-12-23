"""Emit deterministic inventory profiles and optional host observations."""

import argparse
import json
import math
from pathlib import Path

if __package__:
    from .catalog import ROOT, digest, memberships, read_json, unique
    from .check_budgets import measure
else:
    from catalog import ROOT, digest, memberships, read_json, unique
    from check_budgets import measure


def observations(path):
    fields = ("input_tokens", "output_tokens", "cache_hits", "wall_ms", "tool_calls")
    for number, line in enumerate(path.read_text().splitlines(), 1):
        try:
            row = json.loads(line, object_pairs_hook=unique)
            if (
                not isinstance(row, dict)
                or not isinstance(row.get("run_id"), str)
                or not row["run_id"].strip()
            ):
                raise ValueError("run ID required")
            for field in fields:
                v = row.setdefault(field, None)
                if v is not None and (
                    type(v) not in (int, float)
                    or not math.isfinite(v)
                    or v < 0
                    or (field != "wall_ms" and not isinstance(v, int))
                ):
                    raise ValueError(field)
            yield row
        except ValueError as exc:
            raise ValueError(f"{path}:{number}: {exc}") from exc


def expand(start, peers, available):
    ordered, missing = [], set()

    def load(name, stack):
        if name in stack:
            raise ValueError("unbounded load " + name)
        if name not in available:
            missing.add(name)
        elif name not in ordered:
            ordered.append(name)
            for peer in peers.get(name, []):
                load(peer, stack + [name])

    for name in start:
        load(name, [])
    return ordered, sorted(missing)


def report(profile="full", root=ROOT):
    rows = measure(root)
    selection = memberships(read_json(root / "profiles.json"), set(rows))[profile]
    rows = {key: r for key, r in rows.items() if key in selection}
    fixed = ["panda-" + name for name in ("lead", "plan", "execute", "review")]
    peers = read_json(root / "contracts/chains.json")
    sums = {metric: sum(r[metric] for r in rows.values()) for metric in ("discovery", "body")}
    for name, r in rows.items():
        r["references"] = sum(
            value
            for file, value in r["resources"].items()
            if file.startswith("references/") and file.endswith(".md")
        )
    sums["references"] = sum(r["references"] for r in rows.values())
    chains = {}
    for tag, edges in peers.items():
        try:
            skills, missing = expand(fixed, edges, selection)
        except ValueError:
            chains[tag] = None
            continue
        sums[tag] = sum(
            rows[n][metric] for n in skills for metric in ("body", "discovery", "references")
        )
        worst = sum(rows[n]["worst"] for n in skills)
        chains[tag] = dict(
            skills=skills,
            missing=missing,
            all_text=worst,
            session=worst + sums["discovery"] - sum(rows[n]["discovery"] for n in skills),
        )
    return dict(
        estimator="lf-ceil4-v1",
        profile=profile,
        distribution="standalone",
        version=read_json(root / "package.json")["version"],
        revision=digest(root / "bin/skill-inventory.json"),
        totals=sums,
        skills=rows,
        chains=chains,
    )


def compare(current, previous):
    if current["estimator"] != previous["estimator"]:
        raise ValueError("remeasure both revisions with the same estimator")
    previous = previous.get("base", previous)
    if any(
        current[k] != previous.get(k, v)
        for k, v in [("distribution", "standalone"), ("profile", "full")]
    ):
        raise ValueError("incompatible cohorts")
    return {
        k: v - previous["totals"][k]
        for k, v in current["totals"].items()
        if k in previous["totals"]
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--profile", default="full")
    cli.add_argument("--compare", type=Path)
    cli.add_argument("--observations", type=Path)
    args = cli.parse_args()
    result = report(args.profile)
    if args.compare:
        result["delta"] = compare(result, read_json(args.compare))
    if args.observations:
        result["observations"] = list(observations(args.observations))
    print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
