import unittest

from scripts.catalog import ROOT, memberships, read_json, resolve_catalog


class Catalog(unittest.TestCase):
    def test_profiles(self):
        catalog = resolve_catalog(ROOT)
        profiles = read_json(ROOT / "profiles.json")
        sets = memberships(profiles, set(catalog))
        self.assertEqual(
            [len(sets[k]) for k in ("core", "architect", "security", "docs-brand", "full")],
            [8, 14, 5, 4, 32],
        )
        self.assertEqual(sets["full"], set(catalog))
        for issue in ("cycle", "duplicate", "unknown"):
            entry = profiles["profiles"]["core"]
            if issue == "cycle":
                entry["extends"].append("architect")
            else:
                entry["members"].append(entry["members"][0] if issue == "duplicate" else "missing")
            with self.assertRaises(ValueError):
                memberships(profiles, set(catalog))
            profiles = read_json(ROOT / "profiles.json")
