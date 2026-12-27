"""Small, offline command-line interface. User content is never an instruction."""
import argparse
from pathlib import Path
import sys

from .ledger import OPERATIONS, REQUEST_KEYS, propose, review
from .model import TYPES, MeshError, check
from .observations import diagnose, observe, project
from .security import SecretError, require_clean
from .storage import encode, initialize, load, read_json, standalone, transact, write_text


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, allow_abbrev=False, **kwargs)

    def error(self, message):
        # argparse's original error can reflect a secret passed as an invalid value.
        hint = "Invalid or missing arguments."
        if message.startswith("the following arguments are required: "):
            hint = message + "."
        for option in ("--operation", "--type"):
            if message.startswith(f"argument {option}:"):
                hint = f"Invalid value for {option}."
        self.print_usage(sys.stderr)
        self.exit(2, f"{hint} See --help for accepted values.\n")


def _port(value):
    number = int(value)
    if not 0 <= number <= 65535:
        raise argparse.ArgumentTypeError("port outside 0–65535")
    return number


def parser():
    cli = Parser(prog="unimm", description="UniMM · Unified Memory Mesh (local only)")
    commands = cli.add_subparsers(dest="command", required=True)

    def command(name, help_text):
        sub = commands.add_parser(name, help=help_text, description=help_text)
        sub.add_argument("path", type=Path, help="local UniMM space")
        return sub

    init = command("init", "Create an empty private space and its views")
    init.add_argument("--project", action="append", default=[], help="project slug (repeatable)")
    command("demo", "Build three fictional projects in a new or empty directory")
    command("mcp", "Serve the experimental JSON-RPC tool subset over UTF-8 stdio")
    board = command("board", "Open a read-only board on 127.0.0.1 or export one offline HTML file")
    mode = board.add_mutually_exclusive_group()
    mode.add_argument("--static", type=Path, metavar="DIR",
                      help="save index.html in a new or empty directory outside all spaces")
    mode.add_argument("--port", type=_port, default=0,
                      help="local port 0–65535 (default: 0, automatically assigned)")
    board.add_argument("--no-browser", action="store_true", help="print the URL without opening it")
    board.add_argument("--lang", choices=("zh", "en"), default="zh",
                       help="initial interface language (default: zh)")
    preview = board.add_mutually_exclusive_group()
    preview.add_argument("--public", action="store_true", help="preview verified public summaries")
    preview.add_argument("--audience", help="preview only this exact shared recipient's records")
    doctor = command("doctor", "Verify structure, expiry, conflicts, secrets and batch consistency")
    doctor.add_argument("--out", type=Path, help="view directory to verify (default: PATH/views)")
    views = command("observe", "Refresh the Markdown and JSON observation batch")
    views.add_argument("--out", type=Path, help="new or matching UniMM view directory")
    scope = views.add_mutually_exclusive_group()
    scope.add_argument("--public", action="store_true", help="local public preview, requires --out")
    scope.add_argument("--audience", help="exact shared recipient slug, requires --out")
    handoff = command("handoff", "Read a current project handoff as UTF-8 Markdown")
    handoff.add_argument("--project", required=True)
    handoff.add_argument("--out", type=Path, help="write a new .md file instead of stdout")
    find = command("search", "Print deterministic, case-insensitive local matches as JSON")
    find.add_argument("query")
    find.add_argument("--project", help="restrict to one project")
    draft = command("propose", "Request an edit. Prints only the new proposal ID on success")
    draft.add_argument("--from-json", type=Path, help="one JSON request instead of individual fields")
    draft.add_argument("--project", dest="project_id", help="required project slug")
    draft.add_argument("--operation", choices=OPERATIONS, help="defaults to add")
    draft.add_argument("--target", dest="target_id", help="required for modify or deprecate")
    draft.add_argument("--type", choices=TYPES, help="required for add or modify")
    draft.add_argument("--title", help="required for add or modify")
    draft.add_argument("--content", help="required for add or modify")
    draft.add_argument("--tag", action="append", dest="tags",
                       help="optional tag (repeatable, e.g. goal, done, failed)")
    draft.add_argument("--source-tool", help="required proposing tool")
    draft.add_argument("--actor", help="proposer label")
    draft.add_argument("--reason", help="why this change is needed")
    draft.add_argument("--evidence", help="required to verify the claim later")
    command("proposals", "Show the local review queue and its history as JSON")
    for name, help_text in (
        ("approve", "Approve a pending request without applying it"),
        ("reject", "Decline a pending or approved request before application"),
        ("apply", "Commit an approved proposal and record the transition"),
    ):
        action = command(name, help_text)
        action.add_argument("proposal_id")
        if name == "approve":
            action.add_argument("--verify", action="store_true",
                                help="explicitly attest to a claim after reviewing its evidence")
    return cli


def dispatch(args):
    root = args.path
    cmd = args.command
    if cmd in ("init", "demo"):
        initialize(root, getattr(args, "project", []), cmd == "demo")
        batch, count = observe(root)
        print(f"Created {cmd} space. {count} view files, batch {batch}.")
        if cmd == "demo":
            display = str(root).replace('"', '""')
            print(f'python -m unimm doctor "{display}"')
            print(f'python -m unimm handoff "{display}" --project inklint')
            print(f'python -m unimm search "{display}" "标题"')
    elif cmd == "mcp":
        from .mcp import serve
        return serve(root)
    elif cmd in ("board", "observe"):
        scope = "public" if args.public else "local"
        if args.audience is not None:
            scope = "shared:" + args.audience
        if cmd == "board":
            from .board_server import run_board
            run_board(root, scope, static=args.static, lang=args.lang,
                      port=args.port, no_browser=args.no_browser)
            return 0
        batch, count = observe(root, args.out, scope)
        print(f"Generated {count} view files. Batch {batch}.")
        if args.public:
            print("Review redaction-report.json and every page locally before any sharing.")
    elif cmd == "doctor":
        issues = diagnose(root, args.out)
        for issue in issues:
            print(f"WARNING: {issue}")
        if issues:
            return 1
        print("OK: structure, scopes, secrets, conflicts, expiry, batch and freshness checked.")
    elif cmd == "handoff":
        text = project(*load(root)).handoff(args.project)
        if args.out is None:
            print(text, end="")
        else:
            path = standalone(args.out)
            check(path.suffix.lower() == ".md" and not path.exists(), "choose a new .md file")
            write_text(path, text)
            print("Saved UTF-8 handoff.")
    elif cmd == "search":
        view = project(*load(root))
        if args.project is not None:
            view = view.for_project(args.project)
        print(encode(view.search(args.query)))
    elif cmd == "propose":
        request = {k: vars(args)[k] for k in REQUEST_KEYS if vars(args)[k] is not None}
        if args.from_json is not None:
            check(not request, "--from-json cannot be combined with proposal fields")
            request = read_json(args.from_json)
        else:
            check("project_id" in request, "missing --project for proposal")
            check("source_tool" in request, "missing --source-tool for proposal")
        print(transact(root, propose, request)["id"])
    elif cmd == "proposals":
        print(encode(load(root)[1]["proposals"]))
    elif cmd in ("approve", "reject", "apply"):
        result = transact(root, review, cmd, args.proposal_id, getattr(args, "verify", False))
        print(f"{result['id']} {result['status']}")
        if cmd == "apply":
            print(f"Result: {result['result_id']}. Run observe to refresh views.")
    return 0


def main(argv=None):
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        arguments = sys.argv[1:] if argv is None else argv
        require_clean(arguments)
        return dispatch(parser().parse_args(arguments))
    except (MeshError, SecretError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
    except OSError as exc:
        print(f"ERROR: filesystem operation failed ({type(exc).__name__}).", file=sys.stderr)
    except (ValueError, OverflowError, RecursionError):
        print("ERROR: invalid input, date or encoding.", file=sys.stderr)
    return 1
