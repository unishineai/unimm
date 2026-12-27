import json

from tests.support import CLITest, read_json, snapshot, write_json


class SpaceTests(CLITest):
    def test_help_and_empty_init(self):
        self.assertIn("doctor", self.invoke("--help"))
        self.invoke("init", self.mesh)
        self.assertEqual(read_json(self.state), {"items": [], "proposals": [], "audit": []})
        self.assertEqual(read_json(self.mesh / "space.json")["visibility"], "private")
        self.assertIn("OK", self.invoke("doctor", self.mesh))
        self.assertEqual(json.loads(self.invoke("search", self.mesh, "unknown")), [])
        self.assertIn("project", self.invoke("handoff", self.mesh, "--project", "none", code=1))

    def test_demo_on_empty_folder_and_never_overwrite(self):
        self.mesh.mkdir(parents=True)
        instructions = self.demo()
        self.assertIn("python -m unimm", instructions)
        self.assertIn("inklint", instructions)
        before = snapshot(self.mesh)
        for command in ("init", "demo"):
            self.assertIn("empty", self.invoke(command, self.mesh, code=1))
            self.assertEqual(snapshot(self.mesh), before)
        self.assertIn("OK", self.invoke("doctor", self.mesh))

    def test_two_spaces_and_restricted_project_ids(self):
        self.invoke("init", self.mesh, "--project", "lily", "--project", "mist")
        space = read_json(self.mesh / "space.json")
        self.assertEqual([p["id"] for p in space["projects"]], ["lily", "mist"])
        other = self.base / "second"
        self.invoke("demo", other)
        self.assertNotEqual(space["space_id"], read_json(other / "space.json")["space_id"])
        self.assertEqual(json.loads(self.invoke("search", self.mesh, "标题")), [])
        for slug in ("..", "a/b", "nul", "con", "lpt1", "aux", "Upper", "x" * 65):
            path = self.base / "bad"
            self.invoke("init", path, "--project", slug, code=1)
            self.assertFalse(path.exists())

    def test_views_metadata_directory_and_scope(self):
        self.demo()
        out = self.base / "观察 导出"
        self.invoke("observe", self.mesh, "--out", out)
        health = read_json(out / "health.json")
        expected = {"overview.md", "projects/inklint.md", "projects/moonreel.md",
                    "projects/reedboard.md", "changes.md", "alerts.md", "pending.md",
                    "daily-report.md", "decisions.md", "experience.md", "health.json"}
        files = snapshot(out)
        self.assertEqual(set(files), expected)
        for file in expected - {"health.json"}:
            text = files[file].decode("utf-8")
            for field in ("batch_id", "generated_at", "data_as_of", "fresh_until"):
                self.assertIn(health[field], text)
            self.assertNotIn("灰羽纸笺", text)
            self.assertNotIn("雾灯分镜", text)
        self.assertIn("标题", files["projects/inklint.md"].decode())
        self.assertNotIn("月台", files["projects/inklint.md"].decode())
        self.assertIn("OK", self.invoke("doctor", self.mesh, "--out", out))

    def test_search_is_deterministic_local_and_scoped(self):
        self.demo()
        before = snapshot(self.mesh)
        hits = self.invoke("search", self.mesh, "标题")
        self.assertEqual(hits, self.invoke("search", self.mesh, "标题"))
        self.assertEqual({r["project_id"] for r in json.loads(hits)}, {"inklint"})
        self.assertIn("inklint-decision", self.invoke("search", self.mesh, "ascii"))
        for term in ("灰羽纸笺", "雾灯分镜", "不存在的项目名称"):
            self.assertEqual(json.loads(self.invoke("search", self.mesh, term)), [])
        self.assertEqual(json.loads(self.invoke("search", self.mesh, "标题", "--project", "reedboard")), [])
        self.assertEqual(before, snapshot(self.mesh))

    def test_handoff_contains_all_sections_no_other_projects(self):
        self.demo()
        before = snapshot(self.mesh)
        text = self.invoke("handoff", self.mesh, "--project", "inklint")
        self.assertEqual(before, snapshot(self.mesh))
        for heading in ("项目目标", "当前状态", "已完成事项", "关键决定", "失败尝试",
                        "风险与未知", "下一步", "已验证与推断", "接手者不能擅自做的事"):
            self.assertIn(heading, text)
        for marker in ("月台", "灰羽纸笺", "纸板旋钮"):
            self.assertNotIn(marker, text)
        path = self.base / "交接 包.md"
        self.invoke("handoff", self.mesh, "--project", "inklint", "--out", path)
        self.assertIn("inklint-decision", path.read_text(encoding="utf-8"))
        self.invoke("handoff", self.mesh, "--project", "inklint", "--out", self.state, code=1)
        self.assertEqual(before, snapshot(self.mesh))

    def test_no_implicit_public_or_shared_export(self):
        self.demo()
        before = snapshot(self.mesh)
        self.invoke("observe", self.mesh, "--public", code=1)
        self.invoke("observe", self.mesh, "--p", "--out", self.base / "implicit", code=2)
        self.invoke("observe", self.mesh, "--public", "--out", self.views, code=1)
        self.assertEqual(before, snapshot(self.mesh))
        public = self.base / "public"
        self.invoke("observe", self.mesh, "--public", "--out", public)
        output = b"\n".join(snapshot(public).values()).decode()
        self.assertIn("纸板旋钮的刻度可在离线样机上辨认", output)
        for hidden in ("inklint", "reedboard", "灰羽纸笺", "雾灯分镜", "苇舟甲", "测试员", "Codex"):
            self.assertNotIn(hidden, output)
        self.assertIn("redaction-report.json", snapshot(public))
        self.assertIn("OK", self.invoke("doctor", self.mesh, "--out", public))
        self.invoke("observe", self.mesh, "--out", public, code=1)
        for agent in ("muse", "someone"):
            out = self.base / agent
            self.invoke("observe", self.mesh, "--audience", agent, "--out", out)
            shared = b"\n".join(snapshot(out).values()).decode()
            self.assertEqual("雾灯分镜" in shared, agent == "muse")
            self.assertNotIn("灰羽纸笺", shared)
            self.assertNotIn("标题样例已整理", shared)

    def test_source_contact_redaction_and_read_safe_failures(self):
        self.demo()
        state = read_json(self.state)
        state["items"][0]["content"] = "虚构的联络方式 example" + "@fiction.invalid"
        state["items"][0]["source"]["evidence"] = "测试 [private]不输出[/private]"
        write_json(self.state, state)
        self.invoke("observe", self.mesh)
        for text in (self.invoke("search", self.mesh, "虚构的联络"),
                     self.invoke("handoff", self.mesh, "--project", "inklint"),
                     b"".join(snapshot(self.views).values()).decode()):
            self.assertIn("REDACTED", text)
            self.assertNotIn("不输出", text)
            self.assertNotIn("fiction.invalid", text)
        # Intentionally fake, constructed in memory. No real credential is used.
        self.assertIn("api-key", self.invoke("init", self.base / "unsafe", "--project",
                                             "sk-" + "fake" * 8, code=1))
        self.assertFalse((self.base / "unsafe").exists())

    def test_public_preview_masks_summary_and_withholds_unverified_claims(self):
        self.demo()
        state = read_json(self.state)
        row = next(i for i in state["items"] if i["visibility"] == "public")
        row["public_summary"] = "试验通过。联系 fixture" + "@fiction.invalid [private]内部备注[/private]"
        write_json(self.state, state)
        out = self.base / "redacted"
        self.invoke("observe", self.mesh, "--public", "--out", out)
        report = read_json(out / "redaction-report.json")
        self.assertTrue(report["review_required"])
        self.assertEqual((report["included_summaries"], report["masked_summaries"]), (1, 1))
        text = b"".join(snapshot(out).values()).decode()
        self.assertIn("试验通过", text)
        for hidden in ("内部备注", "fiction.invalid", "苇舟甲", row["id"], row["title"]):
            self.assertNotIn(hidden, text)
        row["status"] = "inferred"
        write_json(self.state, state)
        fresh = self.base / "filtered"
        self.invoke("observe", self.mesh, "--public", "--out", fresh)
        self.assertEqual(read_json(fresh / "redaction-report.json")["included_summaries"], 0)
        self.assertNotIn("试验通过", b"".join(snapshot(fresh).values()).decode())
        self.assertIn("stale", self.invoke("doctor", self.mesh, "--out", out, code=1))
        previous = snapshot(out)
        self.invoke("observe", self.mesh, "--public", "--out", out, code=1)
        self.assertEqual(snapshot(out), previous)

    def test_refuse_unowned_output_and_symlink(self):
        self.demo()
        out = self.base / "other"
        out.mkdir()
        (out / "overview.md").write_text("untouched", encoding="utf-8")
        self.invoke("observe", self.mesh, "--out", out, code=1)
        self.assertEqual(snapshot(out), {"overview.md": b"untouched"})
        link = self.base / "link"
        try:
            link.symlink_to(out, target_is_directory=True)
        except OSError:
            return  # Some Windows accounts cannot create symlinks.
        self.invoke("observe", self.mesh, "--out", link, code=1)
        self.assertEqual(snapshot(out), {"overview.md": b"untouched"})


class DiagnosticsTests(CLITest):
    def setUp(self):
        super().setUp()
        self.demo()

    def test_regeneration_cannot_make_old_evidence_fresh(self):
        state = read_json(self.state)
        for item in state["items"]:
            item["created_at"] = item["updated_at"] = item["source"]["at"] = "2001-01-01T00:00:00Z"
        write_json(self.state, state)
        self.invoke("observe", self.mesh)
        self.assertIn("stale", self.invoke("doctor", self.mesh, code=1))
        self.assertEqual(read_json(self.views / "health.json")["freshness"], "stale")
        self.assertIn("freshness: stale", self.invoke("handoff", self.mesh, "--project", "inklint"))

    def test_one_quiet_project_is_not_hidden_by_active_neighbours(self):
        state = read_json(self.state)
        for item in state["items"]:
            if item["project_id"] == "inklint":
                item["created_at"] = item["updated_at"] = item["source"]["at"] = "2001-01-01T00:00:00Z"
        write_json(self.state, state)
        self.invoke("observe", self.mesh)
        self.assertIn("inklint", self.invoke("doctor", self.mesh, code=1))
        page = (self.views / "projects" / "inklint.md").read_text(encoding="utf-8")
        self.assertIn("freshness: stale", page)
        self.assertIn("data_as_of: 2001-01-01T00:00:00Z", page)
        self.assertIn("freshness: fresh",
                      (self.views / "projects" / "moonreel.md").read_text(encoding="utf-8"))

    def test_explicit_export_does_not_pollute_another_batch(self):
        before = snapshot(self.mesh)
        self.invoke("observe", self.mesh, "--public", "--out", self.views / "preview", code=1)
        self.assertEqual(before, snapshot(self.mesh))

    def test_internal_files_cannot_be_saved_inside_a_public_preview(self):
        out = self.base / "external"
        self.invoke("observe", self.mesh, "--public", "--out", out)
        before = snapshot(out)
        for args in (("observe", self.mesh, "--out", out / "local"),
                     ("handoff", self.mesh, "--project", "inklint", "--out", out / "notes.md"),
                     ("demo", out / "mesh"), ("init", out / "empty")):
            with self.subTest(command=args[0]):
                self.invoke(*args, code=1)
        self.assertEqual(before, snapshot(out))

    def test_scan_untrusted_input_and_views_without_echo(self):
        # Deliberately malformed, fake test fixture only. Simulates manual file edits.
        sample = "ghp_" + "FAKE" * 9
        state = read_json(self.state)
        state["items"][0]["content"] = sample
        before = snapshot(self.views)
        write_json(self.state, state)
        for action in ("doctor", "observe"):
            message = self.invoke(action, self.mesh, code=1)
            self.assertIn("github-token", message)
            self.assertFalse("FAKE" in message)
        self.assertEqual(before, snapshot(self.views))
        state["items"][0]["content"] = "Revised."
        write_json(self.state, state)
        (self.views / "overview.md").write_text(sample, encoding="utf-8")
        message = self.invoke("doctor", self.mesh, code=1)
        self.assertTrue("github-token" in message and "FAKE" not in message)

    def test_stale_inconsistent_and_missing(self):
        manifest = self.views / "health.json"
        health = read_json(manifest)
        health["generated_at"] = "2001-01-01T00:00:00Z"
        write_json(manifest, health)
        self.assertIn("stale", self.invoke("doctor", self.mesh, code=1))
        self.invoke("observe", self.mesh)
        page = self.views / "overview.md"
        current = read_json(manifest)["batch_id"]
        page.write_text(page.read_text(encoding="utf-8").replace(current, "mixed"), encoding="utf-8")
        self.assertIn("batch", self.invoke("doctor", self.mesh, code=1))
        self.invoke("observe", self.mesh)
        page.rename(self.base / "kept.md")
        self.assertIn("missing", self.invoke("doctor", self.mesh, code=1))

    def test_expiry_no_longer_current(self):
        state = read_json(self.state)
        item = state["items"][0]
        item["valid_until"] = "2001-01-02T00:00:00Z"
        item["created_at"] = item["updated_at"] = item["source"]["at"] = "2001-01-01T00:00:00Z"
        write_json(self.state, state)
        self.assertIn("expired", self.invoke("doctor", self.mesh, code=1))
        self.assertNotIn(item["id"], self.invoke("search", self.mesh, item["title"]))
        self.invoke("observe", self.mesh)
        self.assertIn("expired", self.invoke("doctor", self.mesh, code=1))
        self.assertNotIn(item["title"], self.invoke("handoff", self.mesh, "--project", "inklint"))

    def test_conflict_and_invalid_source_fields(self):
        state = read_json(self.state)
        sample = state["items"][0]
        for patch, hint in (({}, "conflict"), ({"id": "conflict", "content": "矛盾"}, "conflict"),
                            ({"id": "item", "space_id": "elsewhere"}, "space"),
                            ({"id": "item", "confidence": True}, "confidence"),
                            ({"id": "item", "status": "guessed"}, "status"),
                            ({"id": "item", "type": "note"}, "type"),
                            ({"id": "item", "project_id": "unknown"}, "project"),
                            ({"id": "item", "valid_until": "no-date"}, "valid_until")):
            with self.subTest(hint=hint):
                write_json(self.state, {**state, "items": [*state["items"], {**sample, **patch}]})
                self.assertIn(hint, self.invoke("doctor", self.mesh, code=1))

    def test_invalid_json_duplicate_keys_and_missing_files(self):
        for invalid in ("{", '{"items":[],"items":[],"audit":[],"proposals":[]}', "[]", "null"):
            self.state.write_text(invalid, encoding="utf-8")
            self.invoke("doctor", self.mesh, code=1)
        self.state.rename(self.base / "kept.json")
        self.assertIn("missing", self.invoke("doctor", self.mesh, code=1))
        self.invoke("doctor", self.base / "absent", code=1)
