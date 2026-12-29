import json
import runpy
import subprocess
import sys
import unittest

from scripts.catalog import ROOT, resolve_catalog

SKILL = ROOT / "skills/panda-examine"
FIXTURE = ROOT / "tests/fixtures/examine"


def node(key, parent=None):
    return dict(id=key, parent=parent, question=f"Keep {key}?",
                choices=["keep", "remove"], recommended="keep",
                reason="This preserves existing callers.")


class Examine(unittest.TestCase):
    def setUp(self):
        self.replay = runpy.run_path(str(SKILL / "scripts/decisions.py"))["replay"]
        self.tree = [node("boundary"), node("parse", ["boundary", "keep"]),
                     node("errors", ["parse", "keep"]), node("fallback", ["boundary", "remove"]),
                     node("api")]

    def test_short_tail_and_confirmation(self):
        state = self.replay(self.tree, [])
        self.assertEqual(state["stage"], "summary")
        self.assertEqual([n["id"] for n in state["pending"]], ["boundary", "api"])
        for event in [None, {}, {"confirm": True}, {"boundary": "yes"}, {"parse": "keep"}]:
            with self.assertRaises(ValueError):
                self.replay(self.tree, [event])
        events = [{"boundary": "keep", "api": "remove"}]
        self.assertEqual(self.replay(self.tree, events)["pending"][0]["id"], "parse")
        events.extend([{"parse": "keep"}, {"errors": "remove"}])
        state = self.replay(self.tree, events)
        self.assertEqual(state["pending"], [])
        self.assertEqual(state["stage"], "awaiting confirmation")
        self.assertEqual(self.replay(self.tree, events + [{"confirm": True}])["stage"], "confirmed")

    def test_reversal(self):
        events = [{"boundary": "keep", "api": "keep"}, {"parse": "keep"},
                  {"errors": "keep"}, {"confirm": True}, {"boundary": "remove"}]
        with self.assertRaises(ValueError):
            self.replay(self.tree, events[:-1] + [{"boundary": "remove", "parse": "remove"}])
        state = self.replay(self.tree, events)
        self.assertEqual(state["answers"], {"api": "keep", "boundary": "remove"})
        self.assertEqual(state["superseded"], [{"boundary": "keep", "parse": "keep", "errors": "keep"}])
        self.assertEqual([n["id"] for n in state["pending"]], ["fallback"])
        self.assertEqual(state["stage"], "summary")
        self.assertEqual(self.replay(self.tree, events + [{"boundary": "keep"}])["pending"][0]["id"], "parse")

    def test_round_limits(self):
        for count, adlc, expected in [(7, False, 6), (5, True, 3), (3, False, 3), (2, True, 2)]:
            tree = [node(str(i)) for i in range(count)]
            state = self.replay(tree, [], adlc)
            self.assertEqual(state["stage"], "round" if expected >= 3 else "summary")
            self.assertEqual(len(state["pending"]), expected)
            for i, item in enumerate(state["pending"], 1):
                self.assertTrue(item["text"].startswith(f"{i}. "))
                self.assertEqual(item["text"].count("[Recommended]"), 1)
                self.assertIn("keep [Recommended]", item["text"])
                self.assertIn(tree[i-1]["reason"], item["text"])
        five = [node(str(i)) for i in range(5)]
        state = self.replay(five, [{"0": "keep", "1": "remove", "2": "keep"}], True)
        self.assertEqual(state["stage"], "summary")
        self.assertEqual([n["id"] for n in state["pending"]], ["3", "4"])
        with self.assertRaises(ValueError):
            self.replay(five, [{"3": "keep"}], True)
        with self.assertRaises(ValueError):
            self.replay(tree, [{"confirm": 1}])
        for bad in [[node("a"), node("a")], [node("a", ["a", "keep"])],
                    [dict(node("a"), recommended="other")], [dict(node("a"), reason="A. B.")]]:
            with self.assertRaises(ValueError):
                self.replay(bad, [])

    def test_real_boundary_and_wrapper(self):
        service = runpy.run_path(str(FIXTURE / "service.py"))
        self.assertEqual(service["page"](" ok "), "ok")
        states = []
        for caller in ("submit", "retry"):
            store = {}
            service[caller]("3", store)
            states.append(store)
            with self.assertRaises(ValueError):
                service[caller]("-", store)
        self.assertEqual(states, [{"quantity": 3, "ready": True}, {"quantity": 3}])
        text = (ROOT / "skills/panda-simplify/SKILL.md").read_text()
        for phrase in ("impact", "leverage", "change risk", "reversal cost",
                       "thin wrappers", "fragmented state", "duplicate validation", "over-mocking"):
            self.assertIn(phrase, text)
        self.assertNotIn("panda-examine", (ROOT / "skills/panda-requirements/SKILL.md").read_text())

    def test_selection_and_handoff(self):
        edges = json.loads((ROOT / "contracts/composition.json").read_text())["edges"]
        self.assertEqual({(r["from"], r["kind"]) for r in edges if r["to"] == "panda-examine"},
                         {("panda-lead", "handoff"), ("panda-simplify", "recommend")})
        self.assertFalse(any(r["from"] == "panda-examine" for r in edges))
        entry = " ".join((SKILL / "SKILL.md").read_text().split())
        for requirement in ("explicit selection and one user-chosen proposal",
                            "Never start Plan", "empty frontier", "explicit confirmation",
                            "Never pad", "one or two remaining", "at most three"):
            self.assertIn(requirement, entry)
        simplify = " ".join((ROOT / "skills/panda-simplify/SKILL.md").read_text().split())
        self.assertIn("pass only the user-chosen candidate", simplify)
        self.assertIn("over removing a harmless one-caller wrapper", simplify)

    def test_standalone(self):
        self.assertEqual(resolve_catalog()["panda-examine"]["metadata"]["invocation_mode"], "user-only")
        result = subprocess.run([sys.executable, "-I", str(SKILL / "scripts/decisions.py")],
                                input=json.dumps(dict(tree=self.tree, events=[])), text=True,
                                check=True, capture_output=True)
        self.assertEqual(json.loads(result.stdout), self.replay(self.tree, []))
