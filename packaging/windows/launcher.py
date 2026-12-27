"""Windows entry point. Only first-run shortcuts can initialize a space."""
import ctypes
from pathlib import Path
import sys

from unimm import cli
from unimm.model import MeshError
from unimm.security import SecretError
from unimm.storage import load, standalone


def documents():
    # CSIDL_PERSONAL respects the user's actual Documents folder, including moves.
    buffer = ctypes.create_unicode_buffer(260)
    result = ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer)
    if result or not buffer.value:
        raise OSError("Documents unavailable")
    return Path(buffer.value)


def open_space(args):
    demo = args[0] == "open-demo"
    parser = cli.Parser(prog="unimm.exe " + args[0])
    parser.add_argument("path", nargs="?", type=Path, help="local space (default in Documents)")
    parser.add_argument("--no-browser", action="store_true", help="print the loopback URL only")
    options = parser.parse_args(args[1:])
    path = options.path or documents() / ("UniMM-Demo" if demo else "UniMM")
    # Never nest an application space in a view or overwrite unrelated files.
    if str(path.absolute()).startswith("\\\\"):
        raise OSError("network path")
    root = standalone(path)
    fresh = not root.exists() or (root.is_dir() and not any(root.iterdir()))
    if fresh:
        init = ["demo", str(root)] if demo else ["init", str(root), "--project", "my-project"]
        status = cli.main(init)
        if status:
            return status
    elif demo:
        space, _ = load(root)
        if {p["id"] for p in space["projects"]} != {"inklint", "moonreel", "reedboard"}:
            print("演示目录已被其他工作区占用。请另选空目录。", file=sys.stderr)
            return 1
    if demo and fresh:
        print("本次已生成虚构演示数据。", flush=True)
    elif demo:
        print("重新打开演示空间。可能含有后来加入的私有数据，分享前请逐项复核。", flush=True)
    print("本地只读看板。请保留此窗口，按 Ctrl+C 结束服务。", flush=True)
    return cli.main(["board", str(root)] + (["--no-browser"] if options.no_browser else []))


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    if args and args[0] not in ("open", "open-demo"):
        if args in (["--help"], ["-h"]):
            parser = cli.parser()
            parser.epilog = ("Windows shortcuts: unimm.exe open [PATH] [--no-browser] "
                             "or unimm.exe open-demo [PATH] [--no-browser]. "
                             "Double-click for the private space in Documents.")
            parser.print_help()
            return 0
        return cli.main(args)
    try:
        status = open_space(args or ["open"])
    except (MeshError, SecretError, OSError, ValueError, OverflowError, RecursionError):
        status = 1
    if status:
        print("无法打开工作区。请核对目录、权限和数据完整性。可用 doctor 检查现有空间。",
              file=sys.stderr)
        if len(args) <= 1 and sys.stdin is not None and sys.stdin.isatty():
            try:
                input("按回车键退出。")
            except EOFError:
                pass
    return status


if __name__ == "__main__":
    raise SystemExit(main())
