import shutil
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

from scripts.codex_guard import ROOT
from scripts.codex_session import Session


class ProtectedSelection(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        repo = Path(folder.name).resolve()
        root = repo / ".agents/skills"
        shutil.copytree(ROOT / "skills", root)
        self.session = Session(repo, sys.executable)
        self.names = {"panda-" + n for n in ("clean", "correct", "examine", "craft", "lead", "red", "release", "setup", "verify-bootstrap")}
        self.paths = {d.name: str(d / "SKILL.md") for d in root.iterdir() if d.is_dir()}
        self.listing = dict(errors=[], skills=[
            dict(name=n, enabled=True, path=p) for n, p in self.paths.items()
        ])

    def test_only_current_typed_picker_can_remove_one_denial(self):
        config = tomllib.loads(self.session.config)
        self.assertEqual(set(config["permissions"]), {"panda"} | self.names)
        for name in sorted(self.names):
            quote = dict(type="text", text=f"Explain `${name}`")
            pick = dict(type="skill", name=name, path=self.paths[name])
            for items, expected in (([quote], "panda"), ([pick, quote], name), ([quote], "panda")):
                with self.subTest(name=name, mode=expected):
                    params = self.session.turn("t", items, self.listing)
                    self.assertEqual(params["permissions"], expected)
                    self.assertEqual(params["input"], items)
                    rules = config["permissions"][expected]
                    self.assertFalse(rules["network"]["enabled"])
                    fs = rules["filesystem"]
                    self.assertEqual({Path(k).name for k, v in fs.items() if v == "deny"},
                                     self.names - {expected})
                    self.assertEqual(set(fs.values()), {"read", "deny"})
            for bad in ([dict(pick, path=self.paths["panda-write"])], [pick, pick],
                        [dict(pick, type="mention")], [dict(pick, name="panda-write")]):
                with self.assertRaises(ValueError):
                    self.session.turn("t", bad, self.listing)

    def test_reset_after_each_exception_and_eligible_selection(self):
        for name in sorted(self.names | {"panda-write"}):
            changes = []

            def switch(thread, mode):
                changes.append(mode)
                return dict(threadId=thread, threadSettings=dict(
                    activePermissionProfile=dict(id=mode), approvalPolicy="never",
                    sandboxPolicy=dict(type="readOnly", networkAccess=False)))

            inputs = [dict(type="skill", name=name, path=self.paths[name])]
            with self.assertRaisesRegex(RuntimeError, "cancelled"):
                with self.session.permission_window("t", inputs, self.listing, switch):
                    raise RuntimeError("cancelled")
            self.assertEqual(changes, [name, "panda"] if name in self.names else [])
