"""The reviewer is the only CLI actor that may approve and apply a proposal."""
import json

from tests.support import CLITest, read_json, snapshot, write_json
from tests.test_security import fake_samples


class ProposalTests(CLITest):
    def setUp(self):
        super().setUp()
        self.demo()
        self.start = read_json(self.state)

    def propose(self, *extra, code=0):
        return self.invoke(
            "propose", self.mesh, "--project", "inklint", "--type", "decision",
            "--title", "保留空白测试集", "--content", "保留十个虚构用例作为回归基线。",
            "--source-tool", "DSH", *extra, code=code,
        ).strip()

    def test_approval_is_separate_and_only_apply_changes_items(self):
        pid = self.propose("--reason", "重复验证", "--evidence", "样例 10/10，命中 4 条")
        self.assertRegex(pid, r"^p-[a-f0-9]+$")
        proposals = json.loads(self.invoke("proposals", self.mesh))
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0]["id"], pid)
        self.assertEqual(proposals[0]["status"], "pending")
        self.assertEqual(proposals[0]["source"]["tool"], "DSH")
        self.assertEqual(proposals[0]["reason"], "重复验证")
        self.assertIsNone(proposals[0]["original"])
        before = snapshot(self.mesh)
        self.assertIn("approved", self.invoke("apply", self.mesh, pid, code=1))
        self.assertEqual(before, snapshot(self.mesh))
        self.invoke("approve", self.mesh, pid, "--verify")
        self.assertEqual(read_json(self.state)["items"], self.start["items"])
        self.assertIn("OK", self.invoke("doctor", self.mesh))
        self.invoke("apply", self.mesh, pid)
        after = read_json(self.state)
        self.assertEqual([row["action"] for row in after["audit"]], ["propose", "approve", "apply"])
        self.assertTrue(all(r["proposal_id"] == pid for r in after["audit"]))
        self.assertEqual(after["proposals"][0]["status"], "applied")
        item = after["items"][-1]
        self.assertEqual(after["proposals"][0]["result_id"], item["id"])
        self.assertEqual(item["status"], "verified")
        self.assertEqual(item["visibility"], "project")
        self.assertEqual(item["source"]["tool"], "DSH")
        self.assertEqual(after["items"][:-1], self.start["items"])
        self.assertIn("stale", self.invoke("doctor", self.mesh, code=1))
        self.invoke("observe", self.mesh)
        self.assertIn("OK", self.invoke("doctor", self.mesh))
        for name in ("daily-report.md", "changes.md", "decisions.md"):
            self.assertIn("保留空白测试集", (self.views / name).read_text(encoding="utf-8"))
        before = self.state.read_bytes()
        for action in ("apply", "approve", "reject"):
            self.invoke(action, self.mesh, pid, code=1)
        self.assertEqual(self.state.read_bytes(), before)

    def test_verification_needs_evidence_and_is_opt_in(self):
        pid = self.propose()
        self.assertIn("evidence", self.invoke("approve", self.mesh, pid, "--verify", code=1))
        self.invoke("approve", self.mesh, pid)
        self.invoke("apply", self.mesh, pid)
        item = read_json(self.state)["items"][-1]
        self.assertEqual((item["status"], item["confidence"]), ("pending", 0))
        self.assertIn("未知", item["source"]["evidence"])

    def test_rejection_blocks_application(self):
        pid = self.propose()
        self.invoke("reject", self.mesh, pid)
        before = read_json(self.state)
        self.assertEqual(before["proposals"][0]["status"], "rejected")
        self.assertEqual(before["items"], self.start["items"])
        self.assertEqual([a["action"] for a in before["audit"]], ["propose", "reject"])
        self.invoke("apply", self.mesh, pid, code=1)
        self.invoke("approve", self.mesh, pid, code=1)
        self.assertEqual(read_json(self.state), before)

    def test_change_preserves_history_and_obsolete_approval_is_rejected(self):
        original = next(r for r in self.start["items"] if r["id"] == "inklint-decision")
        ids = [self.propose("--operation", "modify", "--target", original["id"],
                            "--reason", reason) for reason in ("草案一", "草案二")]
        for pid in ids:
            self.invoke("approve", self.mesh, pid)
        self.invoke("apply", self.mesh, ids[0])
        state = read_json(self.state)
        self.assertEqual(state["proposals"][0]["original"], original)
        old = next(r for r in state["items"] if r["id"] == original["id"])
        self.assertEqual(old["content"], original["content"])
        self.assertEqual(old["status"], "superseded")
        new = state["items"][-1]
        self.assertEqual(new["supersedes"], original["id"])
        self.assertNotEqual(new["id"], original["id"])
        self.assertEqual(new["tags"], original["tags"])
        self.assertIn("conflict", self.invoke("apply", self.mesh, ids[1], code=1))
        self.assertEqual(read_json(self.state), state)
        self.assertIn("conflict", self.invoke("doctor", self.mesh, code=1))
        self.assertNotIn(original["title"], self.invoke("handoff", self.mesh, "--project", "inklint"))

    def test_deprecate_archives_without_deleting(self):
        pid = self.invoke("propose", self.mesh, "--project", "inklint", "--source-tool", "DSH",
                          "--operation", "deprecate", "--target", "inklint-todo",
                          "--reason", "已检查", "--evidence", "十条虚构样例").strip()
        self.invoke("approve", self.mesh, pid)
        self.invoke("apply", self.mesh, pid)
        state = read_json(self.state)
        self.assertEqual(len(state["items"]), len(self.start["items"]))
        self.assertIsNone(state["proposals"][0]["new"])
        self.assertEqual(state["proposals"][0]["result_id"], "inklint-todo")
        self.assertEqual(next(i["status"] for i in state["items"] if i["id"] == "inklint-todo"),
                         "superseded")
        self.assertEqual(json.loads(self.invoke("search", self.mesh, "inklint-todo")), [])
        self.invoke("observe", self.mesh)
        self.assertIn("OK", self.invoke("doctor", self.mesh))

    def test_refuse_unsafe_or_incomplete_requests(self):
        before = snapshot(self.mesh)
        for target in ("moonreel-goal", "inklint-private", "reedboard-public", "missing"):
            self.propose("--operation", "modify", "--target", target, code=1)
        self.propose("--operation", "modify", code=1)
        self.propose("--target", "inklint-todo", code=1)
        self.propose("--operation", "deprecate", "--target", "inklint-todo", code=1)
        self.invoke("propose", self.mesh, "--project", "inklint", "--source-tool", "Test", code=1)
        self.invoke("approve", self.mesh, "unknown", code=1)
        self.assertEqual(snapshot(self.mesh), before)

    def test_missing_proposal_fields_and_usage_errors_guide_the_reviewer(self):
        message = self.invoke("propose", self.mesh, "--project", "inklint", code=1)
        self.assertIn("--source-tool", message)
        invalid = self.invoke("propose", self.mesh, "--operation", "UntrustedValue", code=2)
        self.assertIn("Invalid value for --operation", invalid)
        self.assertNotIn("UntrustedValue", invalid)
        missing = self.invoke("handoff", self.mesh, code=2)
        self.assertIn("required: --project", missing)

    def test_json_requests_cannot_inject_review_state_or_scope(self):
        path = self.base / "草案.json"
        request = {"project_id": "inklint", "source_tool": "DSH", "type": "risk",
                   "title": "复测", "content": "文件末行尚未验证"}
        for key, value in (("status", "approved"), ("visibility", "public"),
                           ("verify", True), ("shared_with", ["someone"]), ("actor", [])):
            write_json(path, {**request, key: value})
            self.invoke("propose", self.mesh, "--from-json", path, code=1)
        self.assertEqual(read_json(self.state), self.start)
        write_json(path, request)
        self.propose("--from-json", path, code=1)
        pid = self.invoke("propose", self.mesh, "--from-json", path).strip()
        self.assertEqual(read_json(self.state)["proposals"][0]["id"], pid)
        self.assertEqual(read_json(self.state)["items"], self.start["items"])

    def test_all_fake_sample_families_rejected_before_writing(self):
        before = snapshot(self.mesh)
        examples = dict(fake_samples())
        for family, sample in examples.items():
            with self.subTest(family=family):
                message = self.propose("--evidence", sample, code=1)
                self.assertIn(family, message)
                self.assertTrue("FAKE" not in message and sample not in message)
        self.assertEqual(snapshot(self.mesh), before)

    def test_inconsistent_approval_is_not_applied(self):
        pid = self.propose()
        self.invoke("approve", self.mesh, pid)
        approved = read_json(self.state)
        for change in ("audit", "text", "verify"):
            state = read_json(self.state)
            if change == "audit":
                state["audit"].pop()
            if change == "text":
                state["proposals"][0]["new"]["content"] = "未审议的改动"
            if change == "verify":
                state["proposals"][0]["verify"] = True
            write_json(self.state, state)
            self.invoke("apply", self.mesh, pid, code=1)
            self.assertEqual(read_json(self.state), state)
            write_json(self.state, approved)

    def test_retirement_of_reviewed_item_requires_an_applied_record(self):
        pid = self.propose()
        self.invoke("approve", self.mesh, pid)
        self.invoke("apply", self.mesh, pid)
        self.invoke("observe", self.mesh)
        state = read_json(self.state)
        state["items"][-1]["status"] = "superseded"
        write_json(self.state, state)
        self.assertIn("conflict", self.invoke("doctor", self.mesh, code=1))
        self.invoke("observe", self.mesh, code=1)

    def test_can_withdraw_approval_before_application(self):
        pid = self.propose("--evidence", "测试夹具")
        self.invoke("approve", self.mesh, pid, "--verify")
        self.invoke("reject", self.mesh, pid)
        self.invoke("apply", self.mesh, pid, code=1)
        state = read_json(self.state)
        self.assertEqual([r["action"] for r in state["audit"]], ["propose", "approve", "reject"])
        self.assertEqual(state["items"], self.start["items"])

    def test_empty_project_can_gain_handoff_sections_by_review(self):
        other = self.base / "new"
        self.invoke("init", other, "--project", "cloud")
        pid = self.invoke("propose", other, "--project", "cloud", "--source-tool", "DSH",
                          "--type", "fact", "--title", "虚构目标", "--content", "量出云朵的宽度",
                          "--tag", "goal", "--tag", "measurement", "--evidence", "虚构简报").strip()
        self.invoke("approve", other, pid, "--verify")
        self.invoke("apply", other, pid)
        handoff = self.invoke("handoff", other, "--project", "cloud")
        self.assertIn("量出云朵的宽度", handoff.split("## 当前状态")[0])
        self.assertEqual(read_json(other / "state.json")["items"][0]["tags"], ["goal", "measurement"])
        before = self.state.read_bytes()
        self.propose("--tag", "double", "--tag", "double", code=1)
        self.assertEqual(before, self.state.read_bytes())

    def test_busy_writer_cannot_lose_an_update(self):
        lock = self.mesh / ".unimm.lock"
        lock.touch()
        self.assertIn("busy", self.propose(code=1))
        self.assertTrue(lock.is_file())
        self.assertEqual(read_json(self.state), self.start)
