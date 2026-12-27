"""Exercise the actual UTF-8 stdio process. No network SDK or host configuration."""
import json
from tests.support import CLITest, read_json, snapshot, write_json


def request(rid, method, **params):
    return {"jsonrpc": "2.0", "id": rid, "method": method, "params": params}


def call(rid, tool, **arguments):
    return request(rid, "tools/call", name=tool, arguments=arguments)


def unpack(response):
    return json.loads(response["result"]["content"][0]["text"])


INIT = request(0, "initialize", protocolVersion="2024-11-05", capabilities={},
               clientInfo={"name": "fictional-harness", "version": "0"})
READY = {"jsonrpc": "2.0", "method": "notifications/initialized"}
DRAFT = {"project_id": "inklint", "type": "decision", "source_tool": "DSH",
         "title": "保留回归输入", "content": "保留每个空格用例。", "tags": ["testing"],
         "evidence": "十条虚构输入"}


class StdioTests(CLITest):
    def setUp(self):
        super().setUp()
        self.demo()

    def exchange(self, *messages):
        data = "".join((row if isinstance(row, str) else json.dumps(row, ensure_ascii=False))
                       + "\n" for row in messages)
        text = self.invoke("mcp", self.mesh, data=data)
        replies = [json.loads(line) for line in text.splitlines()]
        for response in replies:
            self.assertEqual(response["jsonrpc"], "2.0")
        return replies

    def test_initialize_list_and_exact_write_surface(self):
        before = snapshot(self.mesh)
        init, tools, ping = self.exchange(INIT, READY, request(1, "tools/list"), request(2, "ping"))
        self.assertEqual(init["result"]["protocolVersion"], "2024-11-05")
        self.assertIn("tools", init["result"]["capabilities"])
        self.assertEqual(ping["result"], {})
        advertised = {t["name"]: t for t in tools["result"]["tools"]}
        self.assertEqual(set(advertised), {"list_projects", "get_overview", "get_project",
                                           "get_handoff", "search_memory", "propose_update"})
        for name, spec in advertised.items():
            self.assertEqual(spec["annotations"]["readOnlyHint"], name != "propose_update")
            self.assertFalse(spec["inputSchema"]["additionalProperties"])
            self.assertNotIn("visibility", spec["inputSchema"]["properties"])
        self.assertEqual(snapshot(self.mesh), before)

    def test_all_five_reads_are_scoped_and_have_provenance(self):
        before = snapshot(self.mesh)
        rows = self.exchange(INIT, READY, call(1, "list_projects"), call(2, "get_overview"),
                             call(3, "get_project", project_id="inklint"),
                             call(4, "get_handoff", project_id="inklint"),
                             call(5, "search_memory", query="标题"),
                             call(6, "search_memory", query="灰羽纸笺"))
        self.assertEqual([row["id"] for row in rows], list(range(7)))
        for row in rows[1:]:
            value = unpack(row)
            self.assertTrue(value["source"])
            self.assertIn("status", value)
            self.assertIn("data_as_of", value["freshness"])
            self.assertEqual(value["freshness"]["freshness"], "fresh")
            for restricted in ("灰羽纸笺", "雾灯分镜", "苇舟甲"):
                self.assertNotIn(restricted, str(value))
        self.assertEqual({p["id"] for p in unpack(rows[1])["data"]},
                         {"inklint", "moonreel", "reedboard"})
        self.assertIn("项目总览", unpack(rows[2])["data"])
        self.assertNotIn("moonreel", str(unpack(rows[3])))
        self.assertIn("证据", unpack(rows[4])["data"])
        self.assertIn(unpack(rows[4])["freshness"]["batch_id"], unpack(rows[4])["data"])
        match = unpack(rows[5])["data"][0]
        self.assertIn("evidence", match["source"])
        self.assertIn("status", match)
        self.assertEqual(unpack(rows[6])["data"], [])
        self.assertEqual(snapshot(self.mesh), before)

    def test_proposal_is_pending_and_preserves_items_even_in_same_session(self):
        before = read_json(self.state)
        views = snapshot(self.views)
        _, created, searched = self.exchange(
            INIT, READY, call("draft", "propose_update", **DRAFT),
            call("query", "search_memory", query=DRAFT["title"]))
        self.assertEqual(created["id"], "draft")
        body = unpack(created)
        self.assertEqual(body["status"], "pending")
        self.assertEqual(body["source"]["tool"], "DSH")
        self.assertIn("data_as_of", body["freshness"])
        self.assertEqual(unpack(searched)["data"], [])
        state = read_json(self.state)
        self.assertEqual(state["items"], before["items"])
        self.assertEqual(state["proposals"][0]["id"], body["data"]["proposal_id"])
        self.assertEqual(state["proposals"][0]["status"], "pending")
        self.assertEqual([a["action"] for a in state["audit"]], ["propose"])
        self.assertEqual(snapshot(self.views), views)

    def test_retiring_an_old_item_cannot_refresh_unrelated_evidence(self):
        state = read_json(self.state)
        for item in state["items"]:
            if item["project_id"] == "inklint":
                item["created_at"] = item["updated_at"] = item["source"]["at"] = "2001-01-01T00:00:00Z"
        write_json(self.state, state)
        _, result = self.exchange(
            INIT, READY, call(1, "propose_update", project_id="inklint", source_tool="DSH",
                              operation="deprecate", target_id="inklint-todo"))
        pid = unpack(result)["data"]["proposal_id"]
        self.invoke("approve", self.mesh, pid)
        self.invoke("apply", self.mesh, pid)
        self.invoke("observe", self.mesh)
        _, project, handoff = self.exchange(
            INIT, READY, call(2, "get_project", project_id="inklint"),
            call(3, "get_handoff", project_id="inklint"))
        for reply in (project, handoff):
            meta = unpack(reply)["freshness"]
            self.assertEqual(meta["freshness"], "stale")
            self.assertEqual(meta["data_as_of"], "2001-01-01T00:00:00Z")
        self.assertIn("stale data", self.invoke("doctor", self.mesh, code=1))

    def test_forbidden_and_malformed_calls_do_not_write(self):
        before = snapshot(self.mesh)
        notification = call(99, "propose_update", **DRAFT)
        del notification["id"]
        replies = self.exchange(
            call("early", "propose_update", **DRAFT), INIT, READY, notification,
            call(1, "approve"), call(2, "apply"), call(3, "delete"),
            call(4, "propose_update", **DRAFT, visibility="public"),
            call(5, "propose_update", **DRAFT, status="approved"),
            call(6, "propose_update", **DRAFT, operation="modify", target_id="inklint-private"),
            call(7, "get_project", project_id="unknown"),
            call(8, "search_memory", query=[], include_private=True),
            call(9, "list_projects", path="another-space"),
            request(10, "tools/call", name="propose_update", arguments=[]),
            call(11, "publish"), call(12, "propose_update", **DRAFT, verify=True),
            request(13, "unknown"), call(14, "propose_update", **DRAFT, shared_with=["muse"]),
        )
        self.assertEqual(len(replies), 16)
        self.assertIn("error", replies[0])
        for row in replies[2:]:
            self.assertTrue("error" in row or row.get("result", {}).get("isError"))
        self.assertEqual(before, snapshot(self.mesh))

    def test_parse_errors_and_secret_rejection_never_echo_values(self):
        # Fake invalid samples assembled only for this protocol test.
        before = snapshot(self.mesh)
        sample = "ghp_" + "FAKE" * 7
        replies = self.exchange(
            "{", [], None, {"jsonrpc": "1.0", "method": "ping", "id": 1},
            INIT, READY, call(4, "propose_update", **DRAFT, reason=sample),
            request(sample, "ping"), request(6, "ping"),
        )
        self.assertEqual(replies[0]["error"]["code"], -32700)
        self.assertEqual(replies[1]["error"]["code"], -32600)
        self.assertEqual(replies[2]["error"]["code"], -32600)
        self.assertEqual(replies[3]["error"]["code"], -32600)
        self.assertTrue("FAKE" not in str(replies))
        self.assertIn("github-token", str(replies))
        self.assertEqual(replies[-1]["result"], {})
        self.assertEqual(before, snapshot(self.mesh))
