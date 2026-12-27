"""Board delivery tests. All requests go to a temporary loopback listener."""
from contextlib import closing, redirect_stdout
from http.client import HTTPConnection
from io import StringIO
from threading import Event, Thread
from unittest import TestCase
from unittest.mock import Mock, patch

from tests.support import CLITest, read_json, snapshot, write_json
from unimm import cli


class BoardCommandTests(CLITest):
    def test_board_defaults_and_preview_options(self):
        with patch("unimm.board_server.run_board") as run:
            cli.dispatch(cli.parser().parse_args(["board", str(self.mesh)]))
            run.assert_called_once_with(self.mesh, "local", static=None, lang="zh",
                                        port=0, no_browser=False)
            args = ["board", str(self.mesh), "--audience", "muse", "--lang", "en",
                    "--port", "8765", "--no-browser"]
            cli.dispatch(cli.parser().parse_args(args))
            run.assert_called_with(self.mesh, "shared:muse", static=None, lang="en",
                                   port=8765, no_browser=True)
        for options in (["--host", "localhost"], ["--port", "-1"], ["--port", "65536"],
                        ["--static", "result", "--port", "1234"],
                        ["--public", "--audience", "muse"], ["--lang", "unknown"]):
            with self.subTest(options=options):
                self.invoke("board", self.mesh, *options, code=2)

    def test_static_is_one_file_and_cannot_replace_an_existing_export(self):
        self.demo()
        before = snapshot(self.mesh)
        dest = self.base / "独立 预览"
        dest.mkdir()
        output = self.invoke("board", self.mesh, "--static", dest, "--public", "--lang", "zh")
        files = snapshot(dest)
        self.assertEqual(set(files), {"index.html"})
        html = files["index.html"].decode("utf-8")
        self.assertTrue(html.startswith("<!doctype html><!-- UniMM read-only board -->"))
        self.assertIn("Content-Security-Policy", html)
        self.assertNotIn("inklint", html)
        self.assertNotIn("灰羽纸笺", html)
        self.assertNotIn(str(self.base), output)
        self.invoke("board", self.mesh, "--static", dest, code=1)
        self.invoke("board", self.mesh, "--static", dest / "private", code=1)
        self.invoke("handoff", self.mesh, "--project", "inklint", "--out", dest / "x.md", code=1)
        self.assertEqual(snapshot(dest), files)
        self.assertEqual(snapshot(self.mesh), before)

    def test_exports_cannot_mix_with_spaces_or_observations(self):
        self.demo()
        other = self.base / "other"
        self.invoke("init", other)
        preview = self.base / "public"
        self.invoke("observe", self.mesh, "--public", "--out", preview)
        before = snapshot(self.base)
        for dest in (self.mesh, self.mesh / "board", other / "board", preview / "board"):
            with self.subTest(destination=dest):
                self.invoke("board", self.mesh, "--static", dest, code=1)
        self.assertEqual(snapshot(self.base), before)
        # An unrelated parent page is not a UniMM export.
        (self.base / "index.html").write_text("unrelated", encoding="utf-8")
        dest = self.base / "another"
        self.invoke("board", self.mesh, "--static", dest, "--audience", "muse")
        self.assertEqual(set(snapshot(dest)), {"index.html"})

    def test_invalid_source_and_scope_fail_before_start_or_export(self):
        dest = self.base / "missing"
        self.invoke("board", self.mesh, "--no-browser", code=1)
        self.demo()
        self.invoke("board", self.mesh, "--audience", "invalid/name", "--static", dest, code=1)
        self.state.write_text("invalid private source", encoding="utf-8")
        error = self.invoke("board", self.mesh, "--static", dest, code=1)
        self.assertNotIn("invalid private source", error)
        self.assertNotIn(str(self.base), error)
        self.assertFalse(dest.exists())

    def test_open_browser_only_for_interactive_mode(self):
        from unimm.board_server import BoardServer, run_board

        self.demo()
        opened = Event()
        with patch.object(BoardServer, "serve_forever", side_effect=KeyboardInterrupt), \
                patch("unimm.board_server.webbrowser.open", side_effect=lambda url: opened.set() or True) as browser:
            output = StringIO()
            with redirect_stdout(output):
                run_board(self.mesh)
            url = output.getvalue().splitlines()[0]
            self.assertRegex(url, r"^http://127\.0\.0\.1:[1-9][0-9]*/$")
            self.assertIn("Ctrl+C", output.getvalue())
            self.assertTrue(opened.wait(3))
            browser.assert_called_once_with(url)
            with redirect_stdout(StringIO()):
                run_board(self.mesh, no_browser=True)
                run_board(self.mesh, static=self.base / "snapshot")
            browser.assert_called_once_with(url)

    def test_served_board_rereads_the_space_and_never_writes_to_it(self):
        from unimm.board import content_security_policy, render_board
        from unimm.board_server import BoardServer

        self.demo()
        server = BoardServer(0, lambda: render_board(self.mesh), content_security_policy())
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(server.shutdown)

        def read_page():
            before = snapshot(self.mesh)
            with closing(HTTPConnection(*server.server_address, timeout=10)) as conn:
                conn.request("GET", "/")
                response = conn.getresponse()
                self.assertEqual(response.status, 200)
                page = response.read().decode("utf-8")
            self.assertEqual(snapshot(self.mesh), before)
            return page

        first = read_page()
        self.assertIn("灰羽纸笺", first)
        self.assertNotIn("Fictional revision", first)
        state = read_json(self.state)
        state["items"][0]["title"] = "Fictional revision"
        write_json(self.state, state)
        self.assertIn("Fictional revision", read_page())


class BoardHTTPTests(TestCase):
    def setUp(self):
        from unimm.board_server import BoardServer

        self.render = Mock(return_value="<p>本地</p>")
        self.policy = "default-src 'none'"
        self.server = BoardServer(0, self.render, self.policy)
        self.addCleanup(self.server.server_close)
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        thread = Thread(target=self.server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(self.server.shutdown)

    def request(self, method="GET", path="/", **headers):
        conn = HTTPConnection(*self.server.server_address, timeout=5)
        try:
            conn.request(method, path, headers=headers)
            result = conn.getresponse()
            return result.status, result.headers, result.read()
        finally:
            conn.close()

    def test_read_head_and_refresh(self):
        status, headers, body = self.request()
        self.assertEqual(status, 200)
        self.assertEqual(body.decode(), "<p>本地</p>")
        self.assertEqual(headers.get_content_charset(), "utf-8")
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["X-Frame-Options"], "DENY")
        self.assertEqual(headers["Cross-Origin-Opener-Policy"], "same-origin")
        self.assertEqual(headers["Content-Security-Policy"], self.policy + "; frame-ancestors 'none'")
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))
        status, headers, head = self.request("HEAD")
        self.assertEqual((status, head, int(headers["Content-Length"])), (200, b"", len(body)))
        self.render.return_value = "changed"
        self.assertEqual(self.request()[2], b"changed")

    def test_only_one_read_route_and_exact_host(self):
        for method in ("POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            with self.subTest(method=method):
                status, headers, body = self.request(method)
                self.assertEqual((status, body), (405, b""))
                self.assertEqual(headers["Allow"], "GET, HEAD")
        for path in ("/state.json", "/space.json", "/?public", "/index.html"):
            self.assertEqual(self.request(path=path)[0], 404)
        self.assertEqual(self.request(Host="localhost")[0], 403)
        self.assertEqual(self.request(Host="127.0.0.1")[0], 403)
        self.assertEqual(self.request(**{"Sec-Fetch-Site": "cross-site"})[0], 403)
        self.render.assert_not_called()

    def test_browser_omits_the_port_for_default_http(self):
        # Simulate the default port on our ephemeral listener without binding port 80.
        with closing(HTTPConnection(*self.server.server_address, timeout=5)) as conn:
            with patch.object(self.server, "server_address", ("127.0.0.1", 80)):
                conn.request("GET", "/", headers={"Host": "127.0.0.1", "Origin": "http://127.0.0.1"})
                self.assertEqual(conn.getresponse().status, 200)

    def test_render_errors_never_send_memory_or_last_good_page(self):
        self.assertEqual(self.request()[0], 200)
        self.render.side_effect = ValueError("local fixture contents")
        status, _, body = self.request()
        self.assertEqual(status, 503)
        self.assertNotIn(b"local fixture contents", body)
        self.assertNotIn("本地".encode(), body)
        self.render.side_effect = None
        self.render.return_value = "ghp_" + "FAKE" * 9
        status, _, body = self.request()
        self.assertEqual(status, 503)
        self.assertNotIn(b"FAKE", body)
