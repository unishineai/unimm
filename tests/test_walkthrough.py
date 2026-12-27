"""Run the documented shell-neutral quick starts in clean, offline checkouts."""
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

from tests.support import ROOT, read_json, snapshot


class WalkthroughTests(unittest.TestCase):
    def test_heading_checker_runs_real_labeled_examples(self):
        fixture = ROOT / "examples" / "fictional-projects"
        before = (fixture / "cases.json").read_bytes()
        result = subprocess.run([sys.executable, fixture / "check_headings.py"],
                                capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout),
                         {"passed": 10, "cases": 10, "flagged": 4, "false_positives": 0,
                          "false_negatives": 0, "flagged_rows": [2, 3, 4, 10]})
        self.assertEqual(before, (fixture / "cases.json").read_bytes())

    def test_quick_starts_and_review_loop_in_both_languages(self):
        for name in ("README.md", "README.zh-CN.md"):
            with self.subTest(readme=name), tempfile.TemporaryDirectory() as tmp:
                checkout = Path(tmp)
                # Only the new source, the checkout entry point and the invented fixture.
                for path in ("unimm", "src/unimm", "examples/fictional-projects"):
                    shutil.copytree(ROOT / path, checkout / path, ignore=shutil.ignore_patterns("__pycache__"))
                self.run_walkthrough(checkout, (ROOT / name).read_text(encoding="utf-8"))

    def run_walkthrough(self, cwd, doc):
        mesh = cwd / "mesh-demo"
        views = mesh / "views"
        state = mesh / "state.json"
        recipe = re.findall(r"<!-- (quickstart|propose|review) -->\s*```sh\n(.*?)\n```", doc, re.S)
        self.assertEqual([phase for phase, _ in recipe], ["quickstart", "propose", "review"])
        pid = ""
        for phase, block in recipe:
            for line in block.splitlines():
                command = shlex.split(line)
                self.assertEqual(command[0], "python")
                args = [pid if word == "PROPOSAL_ID" else word for word in command[1:]]
                result = subprocess.run([sys.executable, *args], cwd=cwd, capture_output=True,
                                        encoding="utf-8", timeout=20)
                self.assertEqual(result.returncode, 0, result.stderr)
                if "propose" in args:
                    pid = result.stdout.strip()
                    self.assertRegex(pid, r"^p-[a-f0-9]+$")
                if "proposals" in args:
                    self.assertEqual(json.loads(result.stdout)[0]["id"], pid)
                if "approve" in args:
                    self.assertEqual(read_json(state)["items"], start)
                if "check_headings.py" in args[0]:
                    self.assertEqual(json.loads(result.stdout)["passed"], 10)
            if phase == "quickstart":
                start = read_json(state)["items"]
                self.assertEqual(len(start), 27)
                old_batch = read_json(views / "health.json")["batch_id"]
                overview = (views / "overview.md").read_text(encoding="utf-8")
                for group in ("inklint", "moonreel", "reedboard"):
                    for tag in ("-done", "-todo"):
                        self.assertIn(group + tag, overview)
                self.assertIn("inklint-todo", (mesh / "handoffs" / "inklint.md").read_text(encoding="utf-8"))
                before = snapshot(views)
            if phase == "propose":
                self.assertEqual(start, read_json(state)["items"])
                self.assertEqual(snapshot(views), before)
                self.assertEqual(read_json(state)["proposals"][0]["status"], "pending")
        final = read_json(state)
        self.assertEqual([e["action"] for e in final["audit"]], ["propose", "approve", "apply"])
        self.assertEqual(final["items"][-1]["status"], "verified")
        self.assertNotEqual(read_json(views / "health.json")["batch_id"], old_batch)
        for name in ("changes.md", "decisions.md", "daily-report.md"):
            self.assertIn(final["items"][-1]["title"], (views / name).read_text(encoding="utf-8"))
        self.assertNotIn("inklint-todo", (views / "pending.md").read_text(encoding="utf-8"))
