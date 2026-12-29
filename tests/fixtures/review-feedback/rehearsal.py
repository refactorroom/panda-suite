"""Disposable checkout for testing Review, Execute and Git without a provider."""

from hashlib import sha256
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GIT = runpy.run_path(str(ROOT / "skills/panda-git/scripts/inspect_index.py"))
REVIEW = runpy.run_path(str(ROOT / "skills/panda-review/scripts/feedback.py"))
CART = (HERE.parent / "scenario-coverage/checkout/cart.py").read_bytes()
BROKEN = CART.replace(b'cents:{total', b'cent:{total')
REPAIRED = CART.replace(b'def receipt(amount):', b'def receipt(amount) -> str:')


class Checkout(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        # A nested Git invocation can inherit a caller's worktree, index or hooks.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(HOME=directory.name, XDG_CONFIG_HOME=directory.name, GIT_CONFIG_NOSYSTEM="1")
        isolated = patch.dict(os.environ, env, clear=True)
        isolated.start()
        self.addCleanup(isolated.stop)
        self.cart = self.root / "cart.py"
        self.caller = self.root / "consumer.py"
        self.cart.write_bytes(CART)
        self.caller.write_bytes((HERE / "consumer.py").read_bytes())
        self.git("init", "-q")
        self.git("add", "cart.py", "consumer.py")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD").decode().strip()

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
            cwd=self.root)

    def patch(self):
        return self.git("diff", *GIT["PATCH"], self.base, "--")

    def digest(self):
        return sha256(self.patch()).hexdigest()

    def state(self):
        return (self.git("rev-parse", "HEAD"), (self.root / ".git/index").read_bytes(),
                {p.name: p.read_bytes() for p in self.root.iterdir() if p.is_file()})

    def observe(self, action="export", amount=101):
        result = subprocess.run([sys.executable, "-B", "-E", "-s", "consumer.py", action, str(amount)],
                                cwd=self.root, capture_output=True, text=True, timeout=10)
        return result.returncode, (result.stderr or result.stdout).strip().splitlines()[-1]

    def repair(self, *, authorized, reviewed):
        if authorized is not True or self.digest() != reviewed or self.cart.read_bytes() != BROKEN:
            return False
        self.cart.write_bytes(REPAIRED)
        return True
