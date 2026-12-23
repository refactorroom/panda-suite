"""Compare against the immutable PR base. No model, network or credential access."""

import argparse
import hashlib
import json
import re
import subprocess

if __package__:
    from .catalog import ROOT, read_json, unique
    from .profile_suite import compare, report
else:
    from catalog import ROOT, read_json, unique
    from profile_suite import compare, report


def original(ref, baseline):
    """Reproduce old Markdown-only cohorts from Git blobs, without running base code."""
    if not re.fullmatch("[a-f0-9]{40}", ref):
        raise ValueError("base must be an immutable commit")
    listing = subprocess.check_output(["git", "ls-tree", "-r", "-z", ref, "--", "skills"]).split(
        b"\0"
    )
    objects = {
        path.decode()[7:]: meta.split()[-1]
        for item in listing
        if item
        for meta, path in [item.split(b"\t", 1)]
    }
    data = subprocess.check_output(
        ["git", "cat-file", "--batch"], input=b"\n".join(objects.values()) + b"\n"
    )
    sizes = {}
    for name in objects:
        header, data = data.split(b"\n", 1)
        length = int(header.split()[-1])
        blob, data = data[:length], data[length + 1 :]
        if [length, hashlib.sha256(blob).hexdigest()] != baseline["files"].get(name):
            raise ValueError("base content differs: " + name)
        key, rel = name.split("/", 1)
        row = sizes.setdefault(key, dict(discovery=0, body=0, references=0))
        if rel == "SKILL.md":
            text = blob.decode().replace("\r\n", "\n")
            k = text.index("\n---\n") + 5
            row.update(discovery=(k + 3) // 4, body=(len(text) - k + 3) // 4)
        elif rel.startswith("references/") and rel.endswith(".md"):
            row["references"] += (len(blob.decode().replace("\r\n", "\n")) + 3) // 4
    if objects.keys() != baseline["files"].keys():
        raise ValueError("base inventory mismatch")
    totals = {k: sum(row[k] for row in sizes.values()) for k in ("discovery", "body", "references")}
    for k, names in [
        ("fixed", "lead plan execute review"),
        ("expanded", "lead plan execute review craft brainstorm impact"),
    ]:
        totals[k] = sum(sum(sizes["panda-" + n].values()) for n in names.split())
    if totals != baseline["totals"]:
        raise ValueError("base reproduction failed")
    return totals


def select_cohort(data, ref):
    for name in ("base", "prior"):
        if data[name]["revision"] == ref:
            return dict(estimator=data["estimator"], base=data[name])
    raise ValueError("Baseline initialization required for " + ref)


def initial_limits(policy, ref, current):
    if current["revision"] != policy["candidate"]:
        raise ValueError("Initial approval bound to a different candidate")
    if ref == policy["base"]:
        return policy["initial"]
    return policy.get("other_initial", {}).get(ref, {})


def load_base(ref, root=ROOT):
    if not re.fullmatch("[a-f0-9]{40}", ref):
        raise ValueError("invalid base revision")
    path = "tests/baselines/suite.json"
    if subprocess.check_output(["git", "ls-tree", ref, "--", path]):
        return json.loads(
            subprocess.check_output(["git", "show", ref + ":" + path]), object_pairs_hook=unique
        ), False
    data = read_json(root / "tests/baselines/v2.0.0.json")
    data = select_cohort(data, ref)
    original(ref, data["base"])
    print("Initial freeze against independently reproduced base " + ref)
    return data, True


def regressions(current, base, limits, initial=False):
    delta = compare(current, base)
    errors = []

    def allowed(metric, old, new):
        bound = limits.get(metric, {})
        return (
            bound.get("old") == old
            and new <= bound.get("limit", -1)
            and all(
                isinstance(bound.get(field), str) and bound[field].strip()
                for field in ("reason", "review", "trigger")
            )
            and (
                initial
                or (
                    bound.get("from_revision") == base["revision"]
                    and bound.get("to_revision") == current["revision"]
                )
            )
        )

    for k, change in delta.items():
        if change > 0 and not allowed(k, current["totals"][k] - change, current["totals"][k]):
            errors.append(f"{k} +{change}")
    if not initial:
        for key, row in current["skills"].items():
            for field in ("discovery", "body", "largest", "worst"):
                prior = base["skills"].get(key, {}).get(field, 0)
                if row[field] > prior and not allowed(f"skills.{key}.{field}", prior, row[field]):
                    errors.append(f"{key} {field} increased")
        for key, chain in current["chains"].items():
            previous = base["chains"].get(key)
            if not chain or not previous:
                errors.append(f"{key} unknown session")
            elif chain["session"] > previous["session"] and not allowed(
                f"chains.{key}.session", previous["session"], chain["session"]
            ):
                errors.append(f"{key} increased session")
    return errors


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--base-ref", required=True)
    args = cli.parse_args()
    current = report()
    base, initial = load_base(args.base_ref)
    policy = read_json(ROOT / "tests/baselines/exceptions.json")
    reference = read_json(ROOT / "tests/baselines/suite.json")
    issues = []
    if reference != current:
        issues.append("candidate snapshot stale")
    if initial:
        approvals = initial_limits(policy, args.base_ref, current)
        if not approvals:
            issues.append("no reviewed initial limits for " + args.base_ref)
    else:
        # Grants for subsequent revisions must have been reviewed on the immutable base.
        approved = json.loads(
            subprocess.check_output(
                ["git", "show", args.base_ref + ":tests/baselines/exceptions.json"]
            ),
            object_pairs_hook=unique,
        )
        approvals = approved.get("grants", {})
        if approved["preserved"] != policy["preserved"]:
            issues.append("preservation exceptions changed without prior review")
    issues += regressions(current, base, approvals, initial)
    before = base.get("base", base)
    print("| Estimated tokens | Base | Candidate | Delta |\n|---|---:|---:|---:|")
    for key, delta in compare(current, base).items():
        print(f"| {key} | {before['totals'][key]} | {current['totals'][key]} | {delta:+} |")
    print(
        f"\nSkills {len(before['skills'])} → {len(current['skills'])}. Preserved exceptions {len(policy['preserved'])}."
    )
    print(
        "Worst declared session", max(row["session"] for row in current["chains"].values() if row)
    )
    if __package__:
        from .score_pairs import defects
    else:
        from score_pairs import defects
    rows = read_json(ROOT / "tests/fixtures/ci/scoring.json")
    scores = defects(rows["keys"], rows["findings"])
    print("Synthetic scoring control", json.dumps(scores, sort_keys=True))
    print("Live quality and latency unmeasured.")
    if scores != dict(TP=1, FP=2, FN=1, precision=1 / 3, recall=0.5, severity=1, clean_fp=1):
        issues.append("fixture scoring regression")
    if issues:
        raise SystemExit("Review required: " + ", ".join(issues))


if __name__ == "__main__":
    main()
