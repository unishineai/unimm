"""Behavior of the Markdown projection, independent of storage and permissions."""

import unittest
from copy import deepcopy

from unimm.render import render_handoff, render_views


NOW = "2026-01-12T12:00:00Z"
ONE = {"id": "fold", "name": "纸页"}
TWO = {"id": "kite", "name": "纸鸢"}


def item(identity, kind, *, status="verified", project="fold", tags=(), at=NOW):
    return {
        "id": identity,
        "project_id": project,
        "type": kind,
        "title": f"标题-{identity}",
        "content": f"正文-{identity}",
        "status": status,
        "confidence": 0.8,
        "tags": list(tags),
        "source": {"actor": "纸匠", "tool": "纸尺", "at": at, "evidence": "纸样比对"},
        "created_at": at,
        "updated_at": at,
        "valid_until": None,
        "supersedes": None,
        "visibility": "project",
    }


class Views(unittest.TestCase):
    def test_overview_and_project_pages_keep_tasks_in_context(self):
        rows = [
            item("printed", "progress"),
            item("binding", "todo", status="pending"),
            item("flying", "progress", project="kite"),
            item("landing", "todo", project="kite"),
            item("concealed", "todo", project="other"),
        ]
        pages = render_views([ONE, TWO], rows, NOW)
        self.assertEqual(set(pages), {
            "overview.md", "changes.md", "alerts.md", "pending.md",
            "daily-report.md", "decisions.md", "experience.md",
            "projects/fold.md", "projects/kite.md",
        })
        for text in ["纸页", "纸鸢", "正文-printed", "正文-binding", "正文-flying",
                     "正文-landing", "纸匠", "纸尺", "纸样比对", "pending", NOW]:
            self.assertIn(text, pages["overview.md"])
        self.assertIn("正文-binding", pages["projects/fold.md"])
        self.assertNotIn("正文-landing", pages["projects/fold.md"])
        self.assertNotIn("正文-binding", pages["projects/kite.md"])
        self.assertNotIn("concealed", "".join(pages.values()))

    def test_each_topic_surfaces_only_relevant_current_records(self):
        rows = [
            item("glue", "decision"),
            item("curl", "risk", status="inferred"),
            item("drying", "lesson"),
            item("cut", "todo"),
            item("size", "fact", status="pending"),
        ]
        pages = render_views([ONE], rows, NOW)
        for filename, ids in [
            ("alerts.md", {"curl"}),
            ("decisions.md", {"glue"}),
            ("experience.md", {"drying"}),
            ("pending.md", {"cut", "size"}),
        ]:
            with self.subTest(filename=filename):
                self.assertEqual({r["id"] for r in rows if r["content"] in pages[filename]}, ids)
        self.assertIn("inferred", pages["alerts.md"])

    def test_history_cannot_be_mistaken_for_current_facts(self):
        old = item("replaced", "decision", status="superseded")
        expired = item("stale", "todo", status="expired")
        new = item("replacement", "decision")
        new["supersedes"] = "replaced"
        rows = [old, expired, new]
        pages = render_views([ONE], rows, NOW)
        self.assertIn("正文-replaced", pages["changes.md"])
        self.assertIn("superseded", pages["changes.md"])
        self.assertIn("正文-stale", pages["alerts.md"])
        self.assertIn("expired", pages["alerts.md"])
        self.assertIn("正文-replacement", pages["decisions.md"])
        for name, text in pages.items():
            if name != "changes.md":
                self.assertNotIn("正文-replaced", text)
            if name not in {"alerts.md", "changes.md"}:
                self.assertNotIn("正文-stale", text)
        pack = render_handoff(ONE, rows)
        self.assertNotIn("正文-replaced", pack)
        self.assertNotIn("正文-stale", pack)

    def test_changes_link_only_visible_predecessors_and_show_expiry(self):
        old = item("prototype", "decision", status="superseded")
        new = item("chosen", "decision")
        new["supersedes"] = "prototype"
        new["valid_until"] = "2026-01-30T20:00:00Z"
        changes = render_views([ONE], [new, old], NOW)["changes.md"]
        self.assertIn("取代 `prototype`", changes)
        self.assertIn("2026-01-30T20:00:00Z", render_handoff(ONE, [new]))
        scoped = render_views([ONE], [new], NOW)
        self.assertNotIn("prototype", "".join(scoped.values()))

    def test_project_with_only_a_summary_does_not_look_empty(self):
        summary = item("summary", "fact")
        text = render_views([ONE], [summary], NOW)["overview.md"]
        self.assertIn("正文-summary", text)
        self.assertIn("最新记录", text)

    def test_daily_report_is_a_rolling_day_not_a_calendar_day(self):
        rows = [
            item("edge", "fact", at="2026-01-11T12:00:00Z"),
            item("early", "fact", at="2026-01-11T11:59:59.999999Z"),
            item("later", "fact", at="2026-01-12T12:00:00.000001Z"),
            item("new", "decision"),
        ]
        original = deepcopy(rows)
        pages = render_views([ONE], rows, NOW)
        day = pages["daily-report.md"]
        self.assertIn("正文-edge", day)
        self.assertIn("正文-new", day)
        self.assertNotIn("正文-early", day)
        self.assertNotIn("正文-later", day)
        self.assertLess(day.index("正文-new"), day.index("正文-edge"))
        self.assertEqual(pages, render_views([ONE], list(reversed(rows)), NOW))
        self.assertEqual(original, rows)

    def test_untrusted_fields_cannot_create_markdown_blocks_or_links(self):
        row = item("plain", "progress")
        row["title"] = "纸页\n## 假标题"
        row["content"] = "```\n- [x] 假确认\n```\n\u202e反向"
        row["source"]["evidence"] = "\n<script>假脚本</script>\n"
        row["source"]["actor"] = "[署名](data:,fake)"
        project = {"id": "fold", "name": "纸页\n# 假项目"}
        texts = [render_handoff(project, [row]), *render_views([project], [row], NOW).values()]
        for text in texts:
            self.assertNotIn("\n## 假标题", text)
            self.assertNotIn("\n# 假项目", text)
            self.assertNotIn("\n- [x]", text)
            self.assertNotIn("<script>", text)
            self.assertNotIn("\u202e", text)
            self.assertNotIn("```", text)
        self.assertIn("假确认", texts[0])
        self.assertIn("`[署名](data:,fake)`", texts[0])


class Handoff(unittest.TestCase):
    def test_project_handoff_separates_evidence_from_inferences(self):
        rows = [
            item("target", "fact", tags=["goal"]),
            item("folded", "progress", tags=["done"]),
            item("maybe", "progress", status="inferred", tags=["done"]),
            item("chosen", "decision"),
            item("smudge", "lesson", tags=["failed"]),
            item("loss", "risk", status="inferred"),
            item("next", "todo", status="pending"),
            item("limit", "rule"),
            item("unrelated", "fact", project="kite", tags=["goal"]),
        ]
        pack = render_handoff(ONE, rows)
        self.assertNotIn("unrelated", pack)
        self.assertIn("纸样比对", pack)
        self.assertIn("纸尺", pack)
        self.assertIn("纸匠", pack)
        self.assertIn("verified", pack)
        self.assertIn("pending", pack)
        sections = dict(chunk.split("\n", 1) for chunk in pack.split("\n## ")[1:])
        for title, term in [
            ("项目目标", "正文-target"), ("当前状态", "正文-maybe"),
            ("已完成事项", "folded"), ("关键决定及理由", "正文-chosen"),
            ("失败尝试", "正文-smudge"), ("风险与未知项", "正文-loss"),
            ("下一步", "正文-next"), ("已验证与推断", "inferred"),
            ("接手者不能擅自做的事", "正文-limit"),
        ]:
            with self.subTest(title=title):
                self.assertIn(term, sections[title])
        self.assertNotIn("maybe", sections["已完成事项"])
        self.assertEqual(pack.count("正文-folded"), 1)

    def test_unknown_is_visible_without_making_claims(self):
        pack = render_handoff(ONE, [])
        self.assertIn("未知", pack)
        self.assertNotIn("无风险", pack)
        self.assertIn("未知", render_views([], [], NOW)["overview.md"])
