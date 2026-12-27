"""Run from a build host against a Windows directory build or an installed EXE.

Only the harness uses Python. Test processes get a system-only PATH and a fresh
working directory, which is useful isolation but does not replace a clean VM.
"""
import argparse
from base64 import b64encode
from contextlib import closing
from hashlib import sha256
from html import unescape
from http.client import HTTPConnection
import json
import os
from pathlib import Path
import re
import subprocess as sp
from tempfile import TemporaryDirectory
import time


PROJECTS = {"inklint", "moonreel", "reedboard"}


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def isolated(root):
    windows = Path(os.environ["SystemRoot"])
    system = windows / "System32"
    env = {"SystemRoot": str(windows), "WINDIR": str(windows),
           "PATH": os.pathsep.join(map(str, (system, windows))),
           "ComSpec": str(system / "cmd.exe"), "USERPROFILE": str(root),
           "TEMP": str(root), "TMP": str(root)}
    for key in ("APPDATA", "LOCALAPPDATA"):
        (root / key).mkdir()
        env[key] = str(root / key)
    return dict(cwd=root, env=env, creationflags=sp.CREATE_NO_WINDOW)


def snapshot(space):
    return {f.relative_to(space): f.read_bytes() if f.is_file() else None
            for f in space.rglob("*")}


def check_page(page, mode, expected=PROJECTS):
    check(f'data-mode="{mode}"' in page, "wrong board mode")
    check("default-src 'none'" in page and "connect-src 'none'" in page, "missing CSP")
    for tag in ("script", "style"):
        body = page.partition(f"<{tag}>")[2].partition(f"</{tag}>")[0]
        digest = b64encode(sha256(body.encode()).digest()).decode()
        check(body.strip() and f"{tag}-src 'sha256-{digest}'" in page, f"invalid {tag} resource")
    payload = page.partition('<div id="board-data" hidden>')[2].partition("</div>")[0]
    data = json.loads(unescape(payload))
    check({p["id"] for p in data["projects"]} == expected, "wrong board projects")
    check(data["health"]["batch"] == "ok", "board reports inconsistent views")
    if mode == "static":
        check('id="privacy-warning"' in page, "missing private export warning")
    return data


def check_listener(pid, port, options):
    # Ask Windows which sockets this child owns. A printed URL alone cannot
    # distinguish a loopback bind from a wildcard bind.
    powershell = Path(options["env"]["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    command = (f"Get-NetTCPConnection -State Listen -OwningProcess {pid} -ErrorAction Stop | "
               'ForEach-Object { "$($_.LocalAddress):$($_.LocalPort)" }')
    result = sp.run([powershell, "-NoProfile", "-NonInteractive", "-Command", command],
                    capture_output=True, timeout=45, **options)
    check(result.returncode == 0, "Windows could not verify the child TCP listener")
    check(result.stdout.splitlines() == [f"127.0.0.1:{port}".encode()],
          "expected exactly one listener on 127.0.0.1")


def live_board(command, space, options, action="board", expected=PROJECTS):
    log = space.parent / "board.log"
    with log.open("wb") as stream, sp.Popen(
        [*command, action, space, "--no-browser"], stdout=stream, stderr=sp.STDOUT,
        stdin=sp.DEVNULL, **options
    ) as server:
        try:
            deadline = time.monotonic() + 45
            while True:
                check(server.poll() is None, f"{action} exited before printing a URL")
                match = re.search(rb"(?m)^http://127\.0\.0\.1:(\d{1,5})/\r?$", log.read_bytes())
                if match:
                    break
                check(time.monotonic() < deadline, f"{action} did not print a loopback URL")
                time.sleep(0.05)
            port = int(match[1])
            check_listener(server.pid, port, options)
            for method, status in (("GET", 200), ("HEAD", 200), ("POST", 405)):
                with closing(HTTPConnection("127.0.0.1", port, timeout=10)) as conn:
                    conn.request(method, "/")
                    response = conn.getresponse()
                    check(response.status == status, f"{method} returned {response.status}")
                    if method == "GET":
                        check_page(response.read().decode("utf-8"), "local", expected)
                    elif method == "POST":
                        check(response.getheader("Allow") == "GET, HEAD", "unexpected write methods")
            print(f"PASS {action} 127.0.0.1:{port} only, GET 200, HEAD 200, POST 405")
        finally:
            if server.poll() is None:
                server.terminate()  # Only this Popen handle, never kill by process name.
                server.wait(timeout=10)


def check_launchers(command, root, options, run):
    # Always pass a path. Changing USERPROFILE does not redirect Windows Known Folders.
    occupied = root / "其他 文件"
    occupied.mkdir()
    (occupied / "keep.txt").write_text("用户示例文件", encoding="utf-8")
    protected = snapshot(occupied)
    for action, projects in (("open", {"my-project"}), ("open-demo", PROJECTS)):
        path = root / f"{action} 空目录"
        path.mkdir()
        live_board(command, path, options, action, projects)
        check(run("doctor", path).startswith("OK:"), f"{action} initialization failed")
        saved = snapshot(path)
        live_board(command, path, options, action, projects)
        check(snapshot(path) == saved, f"{action} changed an existing space")
        run(action, occupied, "--no-browser", expected=1)
        check(snapshot(occupied) == protected, f"{action} changed unrelated files")
        print(f"PASS {action} initialized, reopened unchanged and refused unrelated data")


def exercise(command, root):
    options = isolated(root)
    space, export = root / "虚构 演示", root / "静态 看板"

    def run(*args, data="", expected=0):
        result = sp.run([*command, *args], input=data.encode(), capture_output=True,
                        timeout=60, **options)
        check(result.returncode == expected and b"Traceback" not in result.stderr,
              f"{args[0]} unexpected exit or exception (exit {result.returncode})")
        return result.stdout.decode("utf-8")

    help_text = " ".join(run("--help").split())
    for entry in ("board", "unimm.exe open [PATH]", "unimm.exe open-demo [PATH]"):
        check(entry in help_text, f"--help missing {entry}")
    check_launchers(command, root, options, run)
    hints = run("demo", space).splitlines()
    for subcommand in ("doctor", "handoff", "search"):
        check(any(line.startswith(fr'.\unimm.exe {subcommand} "{space}"') for line in hints),
              f"demo lacks a Windows {subcommand} example")
    check(not any("python -m unimm" in line for line in hints), "demo requires external Python")
    check(run("doctor", space).startswith("OK:"), "initial doctor failed")
    manifest = space / "views" / "health.json"
    previous = json.loads(manifest.read_bytes())["batch_id"]
    run("observe", space)
    check(json.loads(manifest.read_bytes())["batch_id"] != previous, "observe did not refresh")
    print("PASS help, demo, doctor, observe under a Chinese path with spaces")

    proposal = run("propose", space, "--project", "inklint", "--operation", "modify",
                   "--target", "inklint-todo", "--source-tool", "DSH", "--type", "todo",
                   "--title", "虚构回归", "--content", "保留虚构样例。",
                   "--evidence", "虚构输入。", "--reason", "检查复制指令。").strip()
    before = snapshot(space)
    handoff = run("handoff", space, "--project", "inklint")
    check("Inklint" in handoff and "标题" in handoff, "handoff missing project data")
    hits = json.loads(run("search", space, "标题", "--project", "inklint"))
    check(hits and all(h["project_id"] == "inklint" for h in hits), "wrong search results")
    messages = [
        {"jsonrpc": "2.0", "id": 0, "method": "initialize",
         "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                    "clientInfo": {"name": "smoke", "version": "1"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
         "params": {"name": "list_projects", "arguments": {}}},
    ]
    replies = run("mcp", space, data="".join(json.dumps(m) + "\n" for m in messages))
    init, projects = map(json.loads, replies.splitlines())
    check(init["result"]["protocolVersion"] == "2024-11-05", "MCP handshake failed")
    rows = json.loads(projects["result"]["content"][0]["text"])["data"]
    check({r["id"] for r in rows} == PROJECTS, "MCP demo projects missing")
    print("PASS UTF-8 handoff and search, MCP stdio initialize and list_projects")

    run("board", space, "--static", export)
    check(list(export.iterdir()) == [export / "index.html"], "expected one offline file")
    data = check_page((export / "index.html").read_text(encoding="utf-8"), "static")
    row, = data["proposals"]
    check(row["id"] == proposal and row["status"] == "pending"
          and row["command"] == fr".\unimm.exe approve . {proposal}",
          "expected a pending proposal with an EXE approval command")
    print("PASS demo command hints and pending proposal copy command, no approval executed")
    print("PASS static board, 3 projects, embedded CSS and JS, CSP and privacy notice")
    live_board(command, space, options)
    check(run("doctor", space).startswith("OK:"), "final doctor failed")
    check(snapshot(space) == before, "read-only checks changed the demo space")
    print("PASS final doctor, demo files unchanged after read-only checks")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", type=Path, required=True, help="path to a Windows onedir unimm.exe")
    parser.add_argument("--work-root", type=Path, help="existing parent for the temporary test folder")
    args = parser.parse_args()
    exe = args.exe.resolve(strict=True)
    if os.name != "nt" or not exe.is_file() or exe.suffix.lower() != ".exe":
        parser.error("a Windows executable and Windows test host are required")
    print(f"EXE SHA256 {sha256(exe.read_bytes()).hexdigest()}", flush=True)
    with TemporaryDirectory(prefix="UniMM 验收 ", dir=args.work_root) as work:
        exercise([exe], Path(work).resolve())


if __name__ == "__main__":
    main()
