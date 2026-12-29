import shutil
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from scripts.catalog import OWNERS
from scripts.codex_guard import ROOT
from scripts.codex_session import Session


class SessionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve()
        root = self.repo / ".agents/skills"
        shutil.copytree(ROOT / "skills", root)
        self.items = [dict(name=d.name, enabled=True, path=str(d / "SKILL.md"))
                      for d in root.iterdir() if d.is_dir()]
        self.pick = dict(type="skill", name="panda-clean",
                         path=str(root / "panda-clean/SKILL.md"))
        self.text = dict(type="text", text="previous: $panda-clean")
        self.session = Session(self.repo, sys.executable)

    def request(self, *entries):
        return self.session.turn("t", list(entries), dict(errors=[], skills=self.items))

    def test_turn_override_is_never_inherited(self):
        config = tomllib.loads(self.session.config)
        self.assertFalse(config["features"]["omit_skill_descriptions"])
        self.assertEqual(config["default_permissions"], "panda")
        for inputs, expected in [
            ([self.text], "panda"),
            ([self.pick, self.text], "panda-clean"),
            ([self.text], "panda"),
        ]:
            params = self.request(*inputs)
            self.assertEqual(params["permissions"], expected)
            self.assertEqual(params["input"], inputs)
            self.assertIsNot(params["input"][0], inputs[0])
            rule = config["permissions"][expected]
            self.assertFalse(rule["network"]["enabled"])
            denied = {p for p, access in rule["filesystem"].items() if access == "deny"}
            self.assertEqual(denied, {str(self.repo / ".agents/skills" / name)
                                      for name in OWNERS - {expected}})
            self.assertNotIn("write", rule["filesystem"].values())

    def test_conflicts_and_drift_stop_submission(self):
        for entries in ([], [self.pick, self.pick], [dict(self.pick, path="/wrong")],
                        [dict(self.pick, type="mention")]):
            with self.assertRaises(ValueError):
                self.request(*entries)
        self.items.append(self.items[0])
        with self.assertRaises(ValueError):
            self.request(self.pick)
        self.items.pop()
        Path(self.pick["path"]).write_text("changed")
        with self.assertRaises(ValueError):
            self.request(self.pick)

    def test_preselection_and_reset_even_on_failure(self):
        updates = []
        def switch(thread, profile):
            updates.append((thread, profile))
            return {"threadId": thread, "threadSettings": {
                "activePermissionProfile": {"id": profile},
                "approvalPolicy": "never", "sandboxPolicy": {"type": "readOnly",
                                                        "networkAccess": False}}}
        listing = dict(cwd=str(self.repo), errors=[], skills=self.items)
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            with self.session.permission_window("t", [self.pick], listing, switch) as params:
                self.assertEqual(updates, [("t", "panda-clean")])
                self.assertEqual(params["permissions"], "panda-clean")
                raise RuntimeError("interrupted")
        self.assertEqual(updates[-1], ("t", "panda"))
        def wrong(thread, mode):
            receipt = switch(thread, mode)
            receipt["threadId"] = "stale"
            return receipt
        with self.assertRaises(ValueError):
            with self.session.permission_window("t", [self.pick], listing, wrong):
                self.fail("stale receipt accepted")
        self.assertEqual(updates[-1], ("t", "panda"))

    def test_resume_requires_fresh_server_and_pinned_origin(self):
        from unittest.mock import Mock

        listing = dict(cwd=str(self.repo), errors=[], skills=self.items)
        for mode, items in (("panda-clean", [self.pick]), ("panda", [self.text])):
            client = Mock()
            host = dict(thread={"id": "t"}, cwd=str(self.repo), model="m",
                        modelProvider="local", activePermissionProfile={"id": mode},
                        approvalPolicy="never", sandbox=dict(type="readOnly", networkAccess=False))
            client.call.side_effect = [dict(data=[], nextCursor=None), dict(data=[listing]),
                                       host, dict(data=[listing]), {"turn": {"id": "u"}}]
            with self.session.resumed_turn(lambda: client, "t", items, "m", "local") as result:
                self.assertEqual(result, (client, "u"))
            client.close.assert_called_once()
            calls = client.call.call_args_list
            self.assertEqual(calls[2].args[1]["permissions"], mode)
            self.assertEqual(calls[-1].args[1]["permissions"], mode)
            self.assertEqual(calls[-1].args[1]["input"], items)

        for changed in (dict(thread={"id": "wrong"}), dict(modelProvider="remote"),
                        dict(activePermissionProfile={"id": "panda-clean"}),
                        dict(sandbox=dict(type="readOnly", networkAccess=True))):
            client = Mock()
            client.call.side_effect = [dict(data=[]), dict(data=[listing]), dict(host, **changed)]
            with self.assertRaises(ValueError):
                with self.session.resumed_turn(lambda: client, "t", [self.text], "m", "local"):
                    self.fail("invalid resume accepted")
            client.close.assert_called_once()
            self.assertNotIn("turn/start", [c.args[0] for c in client.call.call_args_list])

        client = Mock()
        client.call.return_value = dict(data=["t"])
        with self.assertRaises(ValueError):
            with self.session.resumed_turn(lambda: client, "t", [self.text], "m", "local"):
                self.fail("loaded thread reused")
        client.close.assert_called_once()
