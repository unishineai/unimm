"""Single-page loopback delivery and standalone, read-only board exports."""
from http.server import BaseHTTPRequestHandler
from socketserver import TCPServer, ThreadingMixIn
from threading import Thread
import webbrowser

from .model import check, slug
from .security import require_clean
from .storage import safe_path, standalone, write_text, writer


class _BoardHandler(BaseHTTPRequestHandler):
    timeout = 10

    def log_message(self, format, *args):
        # URLs and request headers may contain private text.
        pass

    def _respond(self, status, body=b""):
        self.close_connection = True
        self.send_response_only(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", self.server.policy)
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if status == 405:
            self.send_header("Allow", "GET, HEAD")
        self.end_headers()
        if self.command != "HEAD" and body:
            self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        # The standard error page can echo request fragments.
        self._respond(405 if code == 501 else code)

    def do_GET(self):
        host = f"127.0.0.1:{self.server.server_address[1]}"
        # Browsers omit the default HTTP port from the authority and origin.
        canonical = host.removesuffix(":80")
        if (self.headers.get_all("Host") not in ([host], [canonical])
                or self.headers.get("Sec-Fetch-Site", "none") not in ("none", "same-origin")
                or self.headers.get("Origin", f"http://{canonical}") != f"http://{canonical}"):
            self._respond(403)
            return
        if self.path != "/":
            self._respond(404)
            return
        try:
            page = self.server.render()
            require_clean(page)
            data = page.encode("utf-8")
        except (OSError, ValueError, OverflowError, RecursionError):
            self._respond(503, b"Board unavailable. Check the local space and reload.")
            return
        self._respond(200, data)

    do_HEAD = do_GET


class BoardServer(ThreadingMixIn, TCPServer):
    """No reverse DNS lookup, filesystem handler or configurable bind address."""
    daemon_threads = True

    def __init__(self, port, render, policy):
        self.render = render
        self.policy = policy.rstrip("; ") + "; frame-ancestors 'none'"
        super().__init__(("127.0.0.1", port), _BoardHandler)


def _export(root, directory, page):
    dest = standalone(directory)
    check(dest != root and root not in dest.parents and dest not in root.parents,
          "choose a separate board directory outside the space")
    check(not any((p / name).is_file() for p in dest.parents
                  for name in ("space.json", "state.json")),
          "choose a board directory outside all spaces")
    check(not dest.exists() or dest.is_dir() and not any(dest.iterdir()),
          "board output requires a new or empty directory")
    require_clean(page)
    dest.mkdir(mode=0o700, parents=True, exist_ok=True)
    with writer(dest):
        check(all(p.name == ".unimm.lock" for p in dest.iterdir()),
              "board output directory must be empty")
        write_text(dest / "index.html", page)


def _open_browser(url):
    try:
        if webbrowser.open(url):
            return
    except (OSError, ValueError, webbrowser.Error):
        pass
    print("Open the local URL above in a browser.", flush=True)


def run_board(root, scope="local", *, static=None, lang="zh", port=0, no_browser=False):
    from .board import content_security_policy, render_board

    root = safe_path(root)
    if scope.startswith("shared:"):
        slug(scope[7:], "audience")

    def render():
        return render_board(root, scope, static=static is not None, lang=lang)

    if static is not None:
        _export(root, static, render())
        print("Saved index.html. Review all content before sharing.")
        return

    # Refuse invalid spaces before binding. Every reload reads a fresh projection.
    require_clean(render())
    with BoardServer(port, render, content_security_policy()) as server:
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        print(url, flush=True)
        print("Read-only local board. Reload for changes. Press Ctrl+C to stop.", flush=True)
        if not no_browser:
            # A terminal browser may block until its page has been served.
            Thread(target=_open_browser, args=(url,), daemon=True).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
