"""Exercise standalone extraction without importing any installed skills."""

from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "skills/panda-skill-lab"
CASES = ROOT / "tests/reviewer/v2"
task = runpy.run_path(str(LAB / "scripts/task.py"))["task"]
EXAMPLE = """# Synthetic

> Ask only
> this question.

## Prompts
1. Unselected prompt
2. สวัสดี

## Reviewer key
1. HIDDEN
2. HIDDEN

## Reviewer notes
Never share this line.
"""


class ExtractionTests(unittest.TestCase):
    def test_malformed_input(self):
        for old, new in [
            ("## Prompts", ""), ("## Reviewer key", ""),
            ("## Prompts", "## Reviewer key\n## Prompts"),
            ("## Prompts", "## Prompts\n## Prompts"),
            ("## Reviewer key", "## Reviewer key\n## Reviewer key"),
            ("> Ask only", ">   "), ("> Ask only", "> first\n\n> second"),
            ("> this question.", "unquoted"), ("2. สวัสดี", "1. duplicate"),
            ("1. HIDDEN", "2. HIDDEN"), ("2. HIDDEN", "3. HIDDEN"),
            ("2. HIDDEN", "2. "), ("2. สวัสดี", "2. one\ncontinued"),
            ("1. Unselected prompt", "0. prompt"),
        ]:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                task(EXAMPLE.replace(old, new), 2)
        for invalid in (True, None, "", 0, -1, 3, 1.0):
            with self.subTest(case_id=invalid), self.assertRaises(ValueError):
                task(EXAMPLE, invalid)

    def test_standalone_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shutil.copytree(LAB, root / "lab")
            source = root / "trusted.md"
            for data, selector, status in [
                (None, "1", 2), (b"\xffHIDDEN", "1", 2), (b"", "1", 2),
                (EXAMPLE.encode(), "3", 2), (EXAMPLE.encode(), "-1", 2),
                (EXAMPLE.encode(), "x", 2), (EXAMPLE.encode(), "2", 0),
                (EXAMPLE.replace("2. HIDDEN", "bad HIDDEN").encode(), "2", 2),
            ]:
                if data is not None:
                    source.write_bytes(data)
                result = subprocess.run(
                    [sys.executable, "-I", "-B", "lab/scripts/task.py", source, selector],
                    capture_output=True, cwd=root, timeout=10)
                self.assertEqual(status, result.returncode)
                self.assertEqual(result.stdout, b"" if status else
                                 "Ask only this question.\n\nสวัสดี\n".encode())
                self.assertEqual(bool(result.stderr), bool(status))
                self.assertNotIn(b"HIDDEN", result.stderr)
                self.assertNotIn(b"Traceback", result.stderr)

    def test_neutral_template(self):
        self.assertEqual(task((LAB / "assets/cases.md").read_text(), 2),
                         "[Common instruction shown to every session. Omit the skill name for discovery.]"
                         "\n\n[Nearby control changing one deciding fact]")

    def test_all_reviewer_cases(self):
        counts = {}
        for path in CASES.glob("*/*.md"):
            text = path.read_text(encoding="utf-8")
            header, body = text.split("## Prompts\n")
            common = " ".join(re.findall(r"^> (.*)$", header, re.M))
            prompts = body.split("## Reviewer key\n")[0].strip().splitlines()
            self.assertNotIn(path.parent.name, counts)
            counts[path.parent.name] = len(prompts)
            for number, line in enumerate(prompts, 1):
                with self.subTest(path=path.name, number=number):
                    self.assertTrue(line.startswith(f"{number}. "))
                    self.assertEqual(task(text, number), common + "\n\n" + line.split(". ", 1)[1])
        self.assertEqual(counts, dict(lab=6, lead=12, brain=9, plan=10,
                                      debug=9, exec=7, test=9, review=9))
