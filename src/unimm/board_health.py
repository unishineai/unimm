"""Read-only health summary for the board's selected audience."""
from pathlib import Path

from .observations import Diagnostic, Projection, batch_diagnostics, record_diagnostics
from .security import SecretError
from .storage import safe_path


def _local_batch(root, space, state, at):
    try:
        if not safe_path(root / "views" / "health.json").exists():
            yield Diagnostic("missing", "missing manifest", file="health.json")
            return
        yield from batch_diagnostics(root, space, state, at)
    except SecretError:
        yield Diagnostic("scan", "suspected credential in views")
    except (OSError, ValueError, OverflowError, RecursionError):
        # Never send the contents, an arbitrary filename or exception text to the browser.
        yield Diagnostic("inconsistent", "unreadable view batch")


def board_health(root: Path, space: dict, state: dict, view: Projection) -> dict:
    """Sources have already passed load(). Only the owner can inspect local views."""
    owner = view.scope == "owner"
    visible = state if owner else {"items": view.items, "proposals": []}
    findings = list(record_diagnostics(visible, view.at, summaries=view.scope == "public"))
    batch = "not_checked"
    if owner:
        checks = list(_local_batch(root, space, state, view.at))
        findings.extend(checks)
        kinds = {d.kind for d in checks}
        if kinds & {"inconsistent", "future", "scan"}:
            batch = "inconsistent"
        elif "missing" in kinds:
            batch = "missing"
        else:
            batch = "stale" if "stale" in kinds else "ok"
    # Batch metadata covers the Markdown scope, which may omit private projects.
    for pid in view.metadata("board")["stale_projects"]:
        findings.append(Diagnostic("stale", "stale evidence", pid))

    # Preserve doctor order while merging overlapping evidence and batch alerts.
    keys = dict.fromkeys((d.kind, d.project_id, d.id, d.file) for d in findings)
    issues = [{"kind": kind, "project_id": pid, "id": row_id, "file": file}
              for kind, pid, row_id, file in keys]
    scan = "blocked" if any(d.kind == "scan" for d in findings) else "pass"
    return {"batch": batch, "scan": scan, "issues": issues}
