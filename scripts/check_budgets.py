"""Count LF-normalized Unicode characters. Round each independently loaded segment up."""

if __package__:
    from .catalog import ROOT, digest, read_json, resolve_catalog
else:
    from catalog import ROOT, digest, read_json, resolve_catalog


def estimate(text):
    return (len(text.replace("\r\n", "\n").replace("\r", "\n")) + 3) // 4


def measure(root=ROOT):
    data = read_json(root / "contracts/resources.json")
    catalog = resolve_catalog(root)
    rows = {}
    for name in sorted(catalog):
        folder = root / "skills" / name
        file = folder / "SKILL.md"
        text = file.read_text()
        k = text.index("\n---\n") + 5
        paths = {x for loads in data[name]["loads"].values() for x in loads}
        sizes = {p: estimate((folder / p).read_text()) for p in sorted(paths)}
        d, b = estimate(text[:k]), estimate(text[k:])
        rows[name] = dict(
            discovery=d,
            body=b,
            resources=sizes,
            largest=max(sizes.values(), default=0),
            worst=d + b + sum(sizes.values()),
            single=d + b + max(sizes.values(), default=0),
            cap=int(catalog[name]["metadata"]["token_budget"]),
        )
    return rows


def check(rows, root=ROOT):
    config = root / "tests/baselines/exceptions.json"
    approved = read_json(config)["preserved"] if config.exists() else {}
    failed = False
    print("skill discovery body largest single worst status reasons")
    for name, r in rows.items():
        errors, warnings = [], []
        for key, tokens, warn, limit in [
            ("discovery", r["discovery"], 120, 160),
            ("body", r["body"], 1400, r["cap"]),
            *((p, n, 1500, 2500) for p, n in r["resources"].items()),
        ]:
            if tokens > limit:
                path = f"skills/{name}/" + ("SKILL.md" if key in ("body", "discovery") else key)
                waiver = approved.get(path, {})
                if (
                    name in ("panda-debugger", "buddhist-method")
                    and waiver.get("metric") == key
                    and waiver.get("tokens") == tokens
                    and waiver.get("sha256") == digest(root / path)
                    and all(waiver.get(k) for k in ("reason", "review", "trigger"))
                ):
                    warnings.append("preserved:" + key)
                else:
                    errors.append(key)
            elif tokens > warn:
                warnings.append(key)
        failed |= bool(errors)
        print(
            name,
            *(r[k] for k in ("discovery", "body", "largest", "single", "worst")),
            "FAIL" if errors else "WARN" if warnings else "PASS",
            "errors=" + ",".join(errors),
            "warnings=" + ",".join(warnings),
        )
    total = sum(r["discovery"] for r in rows.values())
    print("discovery total", total, "FAIL" if total > 3600 else "WARN" if total > 3000 else "PASS")
    return failed or total > 3600


if __name__ == "__main__":
    raise SystemExit(int(check(measure())))
