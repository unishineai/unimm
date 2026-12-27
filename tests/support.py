"""Black-box helpers. All writable roots belong to this test run."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def snapshot(path):
    return {p.relative_to(path).as_posix(): p.read_bytes() for p in path.rglob("*") if p.is_file()}


class CLITest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.mesh = self.base / "虚构 空间" / "demo"
        self.views = self.mesh / "views"
        self.state = self.mesh / "state.json"

    def invoke(self, *args, code=0, data=None):
        result = subprocess.run(
            [sys.executable, "-m", "unimm", *map(str, args)],
            input=data, capture_output=True, encoding="utf-8", cwd=ROOT, timeout=20,
        )
        self.assertEqual(result.returncode, code, result.stderr or result.stdout[:300])
        self.assertNotIn("Traceback", result.stderr)
        if not code:
            self.assertEqual(result.stderr, "")
        return result.stdout + result.stderr

    def demo(self):
        return self.invoke("demo", self.mesh)
