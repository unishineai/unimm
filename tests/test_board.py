"""The same audience-safe snapshot powers local HTTP and a standalone HTML file."""
import base64
from datetime import timedelta
from hashlib import sha256
from html import unescape
import json
import re
from unittest.mock import patch

from tests.support import CLITest, read_json, snapshot, write_json
from unimm.ledger import propose, review
from unimm.model import MeshError, instant, now
from unimm.observations import observe, project
from unimm.security import SecretError
from unimm.storage import initialize, load, transact


class BoardTests(CLITest):
    def setUp(self):
        super().setUp()
        initialize(self.mesh, [], demo=True)
        observe(self.mesh)
        from unimm.board import render_board
        from unimm.board_data import board_data
        self.render = render_board
        self.data = board_data

    def proposal(self, operation="modify", target="inklint-todo"):
        request = dict(project_id="inklint", source_tool="DSH", operation=operation,
                       reason="Review reason", evidence="Ten invented cases")
        if operation != "add":
            request["target_id"] = target
        if operation != "deprecate":
            request.update(title="Regression set", content="Keep ten cases", type="decision")
        return transact(self.mesh, propose, request)["id"]

    def test_cards_show_latest_current_counts_and_owner_scope_without_writing(self):
        before = snapshot(self.mesh)
        data = self.data(self.mesh)
        self.assertEqual(data["scope"], "owner")
        self.assertEqual([p["id"] for p in data["projects"]], ["inklint", "moonreel", "reedboard"])
        self.assertEqual([p["count"] for p in data["projects"]], [9, 9, 9])
        for card in data["projects"]:
            self.assertEqual(card["visibility"], "private")
            self.assertEqual(card["latest"], card["id"] + "-done")
            self.assertEqual(card["next"], card["id"] + "-todo")
            self.assertEqual((card["todos"], card["alerts"], card["freshness"]), (1, 1, "fresh"))
        self.assertEqual(len(data["changes"]), 27)
        self.assertEqual(data["health"], {"batch": "ok", "scan": "pass", "issues": []})
        self.assertEqual(len(data["items"]), 27)
        self.assertEqual(len(data["index"]), 27)
        self.assertEqual(snapshot(self.mesh), before)

    def test_owner_sees_all_scopes_but_handoffs_keep_the_existing_filter(self):
        space, state = load(self.mesh)
        data = self.data(self.mesh)
        page = self.render(self.mesh, static=True)
        for private in ("灰羽纸笺", "雾灯分镜", "苇舟甲"):
            self.assertIn(private, page)
            self.assertNotIn(private, "".join(p["handoff"] for p in data["projects"]))
        self.assertNotIn(space["space_id"], page)
        self.assertNotIn(str(self.mesh), page)
        self.assertNotIn("shared_with", page)
        self.assertNotIn('"audit":', page)
        for card in data["projects"]:
            expected = project(space, state, at=data["at"]).handoff(card["id"])
            self.assertEqual(card["handoff"].split("---\n\n", 1)[1], expected.split("---\n\n", 1)[1])

    def test_equal_timestamps_use_the_same_order_as_markdown(self):
        state = read_json(self.state)
        for kind in ("progress", "todo"):
            row = next(r for r in state["items"] if r["type"] == kind)
            state["items"].append({**row, "title": "First in Markdown " + kind, "id": "z-" + kind})
        write_json(self.state, state)
        observe(self.mesh)
        card = self.data(self.mesh)["projects"][0]
        self.assertEqual((card["latest"], card["next"]), ("z-progress", "z-todo"))
        text = (self.views / "projects" / "inklint.md").read_text(encoding="utf-8")
        self.assertLess(text.index("z-progress"), text.index("inklint-done"))
        self.assertLess(text.index("z-todo"), text.index("inklint-todo"))

    def test_no_out_of_scope_bytes_in_public_shared_or_empty_html(self):
        pid = self.proposal()
        before = snapshot(self.mesh)
        public = self.render(self.mesh, "public", static=True)
        shared = self.render(self.mesh, "shared:muse", static=True)
        empty = self.render(self.mesh, "shared:not-muse", static=True)
        for text in (public, shared, empty):
            for hidden in (pid, "Review reason", "Keep ten cases", "Ten invented cases",
                           "灰羽纸笺", "标题检查器", "苇舟甲", "reedboard-public", "inklint-todo",
                           "paper-slot", "虚构的个人便笺"):
                self.assertNotIn(hidden, text)
        self.assertIn("纸板旋钮的刻度可在离线样机上辨认", public)
        self.assertIn("project-1", public)
        summary = self.data(self.mesh, "public")["projects"][0]
        self.assertIsNone(summary["latest"])
        self.assertEqual(summary["recent"], "summary-1")
        self.assertNotIn("Moonreel", public)
        self.assertNotIn("雾灯分镜", public)
        self.assertIn("雾灯分镜", shared)
        self.assertNotIn("纸板旋钮", shared)
        self.assertNotIn("雾灯分镜", empty)
        self.assertEqual(self.data(self.mesh, "shared:not-muse")["projects"], [])
        with self.assertRaises(MeshError):
            self.render(self.mesh, "owner")
        self.assertEqual(snapshot(self.mesh), before)

    def test_untrusted_markup_remains_literal_in_all_text_contexts(self):
        marker = '</div><script>window.bad=1</script><a href="x">not a link</a>&'
        state = read_json(self.state)
        state["items"][0].update(title=marker, tags=[marker])
        state["items"][0]["source"]["evidence"] = marker
        write_json(self.state, state)
        space = read_json(self.mesh / "space.json")
        space["projects"][0]["name"] = marker
        write_json(self.mesh / "space.json", space)
        transact(self.mesh, propose, dict(project_id="inklint", source_tool="tool",
                 type="todo", title=marker, content=marker, reason=marker, evidence=marker))
        page = self.render(self.mesh)
        self.assertNotIn("<script>window.bad", page)
        self.assertNotIn('<a href="x">', page)
        self.assertIn("&lt;script&gt;", page)
        raw = re.search(r'<div id="board-data" hidden>(.*?)</div>', page, re.S)[1]
        self.assertNotIn("<", raw)
        data = json.loads(unescape(raw))
        self.assertIn("<script>", data["projects"][0]["name"])
        self.assertIn("<script>", data["proposals"][0]["reason"])
        self.assertNotIn(".innerHTML", page)
        self.assertNotIn("document.write(", page)
        self.assertNotIn("javascript:", page)

    def test_csp_pins_executable_assets_and_blocks_external_resources(self):
        from unimm.board import content_security_policy
        page = self.render(self.mesh)
        policy = content_security_policy()
        self.assertIn(f'http-equiv="Content-Security-Policy" content="{policy}"', page)
        self.assertNotIn("'unsafe-", policy)
        for key in ("default-src", "connect-src", "img-src", "object-src",
                    "base-uri", "form-action", "script-src-attr"):
            self.assertIn(key + " 'none'", policy)
        for tag in ("style", "script"):
            sections = re.findall(f"<{tag}>(.*?)</{tag}>", page, re.S)
            self.assertEqual(len(sections), 1)
            value = base64.b64encode(sha256(sections[0].encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{value}'", policy)
        self.assertNotRegex(page, r"(?i)<(?:img|iframe|object|embed|form)\b|<[^>]*\son\w+\s*=")
        self.assertNotRegex(page, r"<(?:link|script)\b[^>]*\b(?:href|src)\s*=")
        self.assertNotIn("fetch(", page)

    def test_offline_warning_language_and_empty_states(self):
        private = self.render(self.mesh, static=True)
        self.assertIn('<html lang="zh-CN"', private)
        self.assertIn("含私有内容", private.split('<div id="board-data"')[0])
        self.assertNotIn('id="privacy-warning"', self.render(self.mesh, "public", static=True))
        self.assertIn('<html lang="en"', self.render(self.mesh, lang="en"))
        with self.assertRaises(MeshError):
            self.render(self.mesh, lang="xx")
        zero = self.base / "empty"
        initialize(zero, ["plain"])
        data = self.data(zero)
        self.assertEqual(data["projects"][0]["freshness"], "unknown")
        self.assertIsNone(data["projects"][0]["latest"])
        self.assertIsNone(data["projects"][0]["next"])
        self.assertEqual(data["health"]["batch"], "missing")
        self.assertIn("plain", self.render(zero))

    def test_proposals_are_read_only_and_commands_cannot_interpolate_local_text(self):
        ids = [self.proposal(), self.proposal("add"), self.proposal("deprecate")]
        transact(self.mesh, review, "approve", ids[1])
        before = snapshot(self.mesh)
        queue = {row["id"]: row for row in self.data(self.mesh)["proposals"]}
        first, second, third = [queue[pid] for pid in ids]
        self.assertEqual(first["original"]["title"], "验证中英混排标题末尾空格检查")
        self.assertEqual(first["new"]["content"], "Keep ten cases")
        self.assertEqual(first["reason"], "Review reason")
        self.assertEqual(first["source"]["evidence"], "Ten invented cases")
        self.assertEqual(first["target_id"], "inklint-todo")
        self.assertEqual(first["created_at"], first["source"]["at"])
        self.assertEqual(first["command"], "python -m unimm approve . " + ids[0])
        self.assertEqual(second["command"], "python -m unimm apply . " + ids[1])
        self.assertIsNone(second["original"])
        self.assertIsNone(third["new"])
        self.assertNotIn("--verify", third["command"])
        self.assertEqual(snapshot(self.mesh), before)
        self.assertEqual(self.data(self.mesh, "public")["proposals"], [])

    def test_conflicting_proposals_cannot_offer_stale_approval_or_apply_commands(self):
        pending, approved, applied = [self.proposal() for _ in range(3)]
        for pid in (approved, applied):
            transact(self.mesh, review, "approve", pid)
        transact(self.mesh, review, "apply", applied)
        queue = self.data(self.mesh)["proposals"]
        self.assertEqual({p["id"] for p in queue}, {pending, approved})
        for proposal in queue:
            self.assertTrue(proposal["conflict"])
            self.assertIsNone(proposal["command"])

    def test_expiry_preserves_the_earlier_revision_in_the_same_day(self):
        state = read_json(self.state)
        old = next(r for r in state["items"] if r["id"] == "inklint-todo")
        start = instant(now())
        old["valid_until"] = (start + timedelta(hours=1)).isoformat().replace("+00:00", "Z")
        write_json(self.state, state)
        pid = self.proposal()
        transact(self.mesh, review, "approve", pid)
        result = transact(self.mesh, review, "apply", pid)["result_id"]
        later = (start + timedelta(hours=2)).isoformat().replace("+00:00", "Z")
        with patch("unimm.board_data.now", return_value=later):
            data = self.data(self.mesh)
        related = [(e["kind"], e["before"], e["after"]) for e in data["changes"]
                   if result in (e["before"], e["after"])]
        self.assertEqual(related, [("expired", result, None), ("revised", old["id"], result)])
        self.assertNotIn(result, [key for key, _ in data["index"]])

    def test_timeline_comparison_retirement_and_no_history_as_current(self):
        old = "inklint-todo"
        pid = self.proposal()
        transact(self.mesh, review, "approve", pid)
        result = transact(self.mesh, review, "apply", pid)["result_id"]
        retired = self.proposal("deprecate", "inklint-done")
        transact(self.mesh, review, "approve", retired)
        transact(self.mesh, review, "apply", retired)
        observe(self.mesh)
        data = self.data(self.mesh)
        events = [(e["before"], e["after"]) for e in data["changes"]]
        self.assertIn((old, result), events)
        self.assertIn(("inklint-done", None), events)
        self.assertIsNone(data["projects"][0]["latest"])
        self.assertEqual(data["projects"][0]["todos"], 0)
        self.assertEqual(data["proposals"], [])
        self.assertNotIn(old, [key for key, _ in data["index"]])
        self.assertEqual(next(i["status"] for i in data["items"] if i["id"] == old), "superseded")
        later = (instant(now()) + timedelta(hours=25)).isoformat().replace("+00:00", "Z")
        with patch("unimm.board_data.now", return_value=later):
            stale = self.data(self.mesh)
        self.assertFalse(stale["changes"])
        self.assertEqual(stale["projects"][0]["freshness"], "stale")

    def test_current_search_fields_and_order_match_projection_search(self):
        state = read_json(self.state)
        state["items"][0]["content"] += " Straße ς"
        write_json(self.state, state)
        data = self.data(self.mesh)
        projection = project(*load(self.mesh))
        for query in ("ascii", "标题", "  dSh  ", "STRASSE", "σ", "无此内容"):
            matches = [k for k, fields in data["index"]
                       if any(query.casefold().strip() in field for field in fields)]
            scoped = {r["id"] for r in projection.current() if r["visibility"] == "project"}
            self.assertEqual([k for k in matches if k in scoped],
                             [r["id"] for r in projection.search(query) if r["id"] in scoped])
        self.assertEqual(data["fold"]["ß"], "ss")
        self.assertEqual(data["fold"]["ς"], "σ")

    def test_expired_item_and_mixed_batch_badges(self):
        state = read_json(self.state)
        state["items"][1]["valid_until"] = "2001-01-01T00:00:00Z"
        write_json(self.state, state)
        observe(self.mesh)
        data = self.data(self.mesh)
        self.assertIsNone(data["projects"][0]["latest"])
        self.assertEqual(data["projects"][0]["freshness"], "stale")
        self.assertEqual(data["projects"][0]["alerts"], 2)
        self.assertEqual(data["projects"][1]["freshness"], "fresh")
        (self.views / "overview.md").write_text("wrong batch", encoding="utf8")
        self.assertEqual(self.data(self.mesh)["projects"][1]["freshness"], "inconsistent")

    def test_individual_bad_project_page_does_not_color_other_cards_red(self):
        (self.views / "projects" / "moonreel.md").write_text("wrong batch", encoding="utf-8")
        data = self.data(self.mesh)
        self.assertEqual(data["health"]["batch"], "inconsistent")
        self.assertEqual([p["freshness"] for p in data["projects"]],
                         ["fresh", "inconsistent", "fresh"])

    def test_source_scan_fails_closed(self):
        state = read_json(self.state)
        state["items"][0]["content"] = "api" + "_key=" + "invalid-fixture-1234"
        write_json(self.state, state)
        before = snapshot(self.mesh)
        for scope in ("local", "public", "shared:muse"):
            with self.assertRaises(SecretError):
                self.render(self.mesh, scope)
        self.assertEqual(snapshot(self.mesh), before)
