import unittest

from scripts.catalog import ROOT, read_json


def diff(mapping, remote, desired):
    if not mapping or remote["status"] not in (
        "todo",
        "in-progress",
        "in-review",
        "blocked",
        "done",
    ):
        raise ValueError("unresolved")
    after = dict(remote, status=desired["status"], evidence=sorted(set(desired["evidence"])))
    return {} if after == remote else dict(before=remote.copy(), after=after)


class Tracker(unittest.TestCase):
    def test_fake_adapter(self):
        item = read_json(ROOT / "tests/fixtures/issue-sync/open.json")
        writes = []

        def apply(change, approved=False):
            if change and approved:
                if item != change["before"]:
                    raise ValueError("stale")
                item.update(change["after"])
                item["revision"] += 1
                writes.append(change)

        def compare():
            return diff(
                ("project", "plan", "T1"), item, dict(status="in-review", evidence=["PR9", "PR9"])
            )

        proposal = compare()
        apply(proposal)
        self.assertFalse(writes)
        apply(proposal, True)
        with self.assertRaises(ValueError):
            apply(proposal, True)
        apply(compare(), True)
        self.assertEqual(len(writes), 1)
        item["status"] = "abandoned"
        with self.assertRaises(ValueError):
            compare()
