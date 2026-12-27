"""Board diagnostics use the selected audience and never refresh a batch."""
from datetime import timedelta

from tests.support import CLITest, read_json, snapshot, write_json
from unimm.board_health import board_health
from unimm.ledger import propose
from unimm.model import instant, now
from unimm.observations import Projection, diagnose, observe, project
from unimm.storage import initialize, load


class BoardHealthTests(CLITest):
    def setUp(self):
        super().setUp()
        initialize(self.mesh, [], demo=True)
        observe(self.mesh)

    def owner(self, at=None):
        space, state = load(self.mesh)
        view = Projection(space["projects"], state["items"], at or now(),
                          space["max_age_hours"], "owner", "fixture")
        return board_health(self.mesh, space, state, view)

    def test_clean_board_is_read_only(self):
        before = snapshot(self.mesh)
        self.assertEqual(self.owner(), {"batch": "ok", "scan": "pass", "issues": []})
        self.assertEqual(before, snapshot(self.mesh))

    def test_owner_gets_record_and_proposal_diagnostics(self):
        space, state = load(self.mesh)
        target, old, future = state["items"][:3]
        request = propose(space, state, {"operation": "deprecate", "target_id": target["id"],
                                         "project_id": "inklint", "source_tool": "fixture"})
        target["content"] = "Changed since the proposal"
        old["valid_until"] = "2000-01-01T00:00:00Z"
        future["updated_at"] = "2100-01-01T00:00:00Z"
        state["items"].append({**target, "id": "duplicate-title", "content": "Other text"})
        write_json(self.state, state)
        observe(self.mesh)
        before = snapshot(self.mesh)
        report = self.owner()
        actual = {(d["kind"], d["project_id"], d["id"], d["file"]) for d in report["issues"]}
        self.assertEqual(actual, {
            ("expired", "inklint", old["id"], None),
            ("future", "inklint", future["id"], None),
            ("conflict", "inklint", "duplicate-title", None),
            ("conflict", "inklint", request["id"], None),
        })
        self.assertEqual(len(diagnose(self.mesh)), len(actual))
        self.assertEqual(before, snapshot(self.mesh))

    def test_stale_batch_and_per_project_evidence(self):
        later = (instant(now()) + timedelta(days=2)).isoformat().replace("+00:00", "Z")
        report = self.owner(later)
        self.assertEqual(report["batch"], "stale")
        self.assertCountEqual([issue["project_id"] for issue in report["issues"]
                               if issue["kind"] == "stale" and issue["project_id"]],
                              ["inklint", "moonreel", "reedboard"])

    def test_stale_private_evidence_appears_only_for_owner(self):
        state = read_json(self.state)
        state["items"] = [r for r in state["items"] if r["visibility"] == "private"]
        row = state["items"][0]
        row["updated_at"] = row["created_at"] = row["source"]["at"] = "2001-01-01T00:00:00Z"
        write_json(self.state, state)
        observe(self.mesh)
        self.assertEqual(diagnose(self.mesh), [])
        report = self.owner()
        self.assertEqual(report["issues"], [
            {"kind": "stale", "project_id": row["project_id"], "id": None, "file": None}
        ])
        space, state = load(self.mesh)
        for scope in ("public", "shared:muse"):
            hidden = board_health(self.mesh, space, state, project(space, state, scope))
            self.assertEqual(hidden, {"batch": "not_checked", "scan": "pass", "issues": []})

    def test_project_page_from_another_batch_is_inconsistent(self):
        file = self.views / "projects" / "inklint.md"
        batch = read_json(self.views / "health.json")["batch_id"]
        file.write_text(file.read_text(encoding="utf-8").replace(batch, "mixed"), encoding="utf-8")
        before = snapshot(self.mesh)
        report = self.owner()
        self.assertEqual(report["batch"], "inconsistent")
        self.assertEqual(report["issues"], [{"kind": "inconsistent", "project_id": "inklint",
                                             "id": None, "file": "projects/inklint.md"}])
        self.assertEqual(diagnose(self.mesh),
                         ["inconsistent batch or content: projects/inklint.md"])
        self.assertEqual(before, snapshot(self.mesh))

    def test_missing_files_and_invalid_manifest_never_repaired(self):
        (self.views / "overview.md").rename(self.base / "kept.md")
        self.assertEqual(self.owner()["batch"], "missing")
        manifest = self.views / "health.json"
        manifest.rename(self.base / "kept.json")
        before = snapshot(self.mesh)
        self.assertEqual(self.owner()["batch"], "missing")
        self.assertEqual(before, snapshot(self.mesh))
        manifest.write_text("untrusted content", encoding="utf-8")
        report = self.owner()
        self.assertEqual(report["batch"], "inconsistent")
        self.assertNotIn("untrusted content", str(report))

    def test_local_scan_and_unexpected_names_do_not_echo_input(self):
        (self.views / "sensitive-name.txt").write_text("fixture", encoding="utf-8")
        report = self.owner()
        self.assertEqual(report["batch"], "inconsistent")
        self.assertNotIn("sensitive-name", str(report))
        (self.views / "overview.md").write_text("ghp_" + "FAKE" * 9, encoding="utf-8")
        before = snapshot(self.mesh)
        report = self.owner()
        self.assertEqual(report["scan"], "blocked")
        self.assertEqual(report["batch"], "inconsistent")
        self.assertIn("scan", {d["kind"] for d in report["issues"]})
        self.assertNotIn("FAKE", str(report))
        self.assertEqual(before, snapshot(self.mesh))

    def test_preview_never_opens_local_batch_or_consults_unfiltered_records(self):
        space, state = load(self.mesh)
        summary = next(r for r in state["items"] if r["visibility"] == "public")
        state["items"].append({**summary, "id": "other", "title": "Another fact",
                               "public_summary": "Second, unrelated public summary"})
        # Every public summary receives the same synthetic title.
        for scope in ("public", "shared:muse", "shared:unknown"):
            with self.subTest(scope=scope):
                view = project(space, state, scope)
                self.assertEqual(board_health(None, None, None, view),
                                 {"batch": "not_checked", "scan": "pass", "issues": []})
        later = (instant(now()) + timedelta(days=2)).isoformat().replace("+00:00", "Z")
        view = project(space, state, "public", later)
        report = board_health(None, None, None, view)
        self.assertEqual(report["issues"], [
            {"kind": "stale", "project_id": "project-1", "id": None, "file": None}
        ])
