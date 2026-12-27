"""Small, offline command-line interface. User content is never an instruction."""
import argparse
from pathlib import Path
import sys

from .model import MeshError, check
from .observations import diagnose, observe, project
from .security import SecretError, require_clean
from .storage import encode, initialize, load, standalone, write_text


class Parser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, allow_abbrev=False, **kwargs)

    def error(self, message):
        # argparse's original error can reflect a secret passed as an invalid value.
        self.print_usage(sys.stderr)
        self.exit(2, "Invalid or missing arguments. See --help for accepted values.\n")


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
    elif cmd == "observe":
        scope = "public" if args.public else "local"
        if args.audience is not None:
            scope = "shared:" + args.audience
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
