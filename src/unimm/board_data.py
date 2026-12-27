"""Build an in-memory board from validated v1 records. Never mutate a space."""
from datetime import timedelta
from functools import cache
from sys import maxunicode

from .board_health import board_health
from .ledger import target_matches
from .model import effective_status, instant, now, uid
from .observations import Projection, _local_item, project
from .render import _ordered
from .security import redact, require_clean
from .storage import load


@cache
def _casefold_exceptions():
    # Browsers can lowercase individual characters, but lack Python's full casefold.
    return {c: c.casefold() for c in map(chr, range(maxunicode + 1))
            if c.casefold() != c.lower()}


def _owner(space, state, at):
    # Keep this path out of ordinary observe/search/MCP. Only the owner board
    # may show the source scopes together, including private items and history.
    projects = [{"id": p["id"], "name": redact(p["name"])} for p in space["projects"]]
    items = [_local_item(row, effective_status(row, at)) for row in state["items"]]
    return Projection(projects, items, at, space["max_age_hours"], "owner", "")


def _item(row):
    keys = ("id", "project_id", "type", "status", "title", "content", "updated_at",
            "visibility", "source", "tags", "valid_until")
    return {key: row[key] for key in keys}


def _text(row):
    if row is None:
        return None
    return {"title": redact(row["title"]), "content": redact(row["content"]),
            "type": row["type"], "tags": [redact(t) for t in row["tags"]]}


def _queue(state, at):
    results = []
    for row in state["proposals"]:
        if row["status"] not in ("pending", "approved"):
            continue
        action = "approve" if row["status"] == "pending" else "apply"
        conflict = not target_matches(state, row, at)
        # The ID is a validated slug. No paths, free text or --verify in a command.
        results.append({
            "id": row["id"], "project_id": row["project_id"], "operation": row["operation"],
            "target_id": row["target_id"], "created_at": row["created_at"],
            "status": row["status"], "updated_at": row["updated_at"], "verify": row["verify"],
            "original": _text(row["original"]), "new": _text(row["new"]),
            "source": {k: redact(v) for k, v in row["source"].items()},
            "reason": redact(row["reason"]), "conflict": conflict,
            "command": None if conflict else f"python -m unimm {action} . {row['id']}",
        })
    return sorted(results, key=lambda r: instant(r["updated_at"]), reverse=True)


def _changes(view):
    """Use retained versions for comparisons. A retirement is not a new fact."""
    end = instant(view.at)
    start = end - timedelta(hours=24)
    replaced = {row["supersedes"] for row in view.items if row["supersedes"]}
    events = []

    def add(stamp, before, after, kind):
        if start <= instant(stamp) <= end:
            events.append({"at": stamp, "before": before, "after": after, "kind": kind})

    for row in view.items:
        previous, key = row["supersedes"], row["id"]
        if row["status"] == "superseded":
            # On retirement the ledger sets updated_at to the retirement time.
            if key not in replaced:
                add(row["updated_at"], key, None, "retired")
            stamp = row["created_at"]
        else:
            stamp = row["updated_at"]
        if row["status"] == "expired":
            expiry = row["valid_until"]
            if not expiry or instant(expiry) > end:
                # An explicitly expired import might have no recorded expiry date.
                add(stamp, key, None, "expired")
                continue
            add(expiry, key, None, "expired")
        add(stamp, previous, key, "revised" if previous else "recorded")
    return sorted(events, key=lambda e: instant(e["at"]), reverse=True)


def _card(view, group, visibility, health, handoff):
    one = view.for_project(group["id"])
    metadata = one.metadata("board")
    rows = _ordered(one.current())
    todos = [r for r in rows if r["type"] == "todo"]
    expired = sum(r["status"] == "expired" for r in one.items)
    freshness = metadata["freshness"]
    # A broken project page affects its own card. An invalid manifest or an
    # overview from another batch affects every project in the workspace.
    issues = {i["kind"] for i in health["issues"]
              if i["project_id"] in (None, group["id"]) and not i["id"]}
    if issues & {"inconsistent", "future", "scan"}:
        freshness = "inconsistent"
    elif expired or (rows and issues & {"stale", "missing"}):
        freshness = "stale"
    return {
        **group, "visibility": visibility, "count": len(rows), "todos": len(todos),
        "alerts": expired + sum(r["type"] == "risk" for r in rows),
        "latest": next((r["id"] for r in rows if r["type"] == "progress"), None),
        "recent": rows[0]["id"] if rows else None,
        "next": todos[0]["id"] if todos else None,
        "freshness": freshness, "fresh_until": metadata["fresh_until"],
        "as_of": metadata["data_as_of"], "handoff": handoff,
    }


def board_data(root, scope="local"):
    space, state = load(root)
    at = now()
    # Only the standard, narrower projection is ever handed to a next tool.
    handoffs = project(space, state, scope, at)
    owner = scope == "local"
    view = _owner(space, state, at) if owner else handoffs
    health = board_health(root, space, state, view)
    visibility = space["visibility"] if owner else scope.split(":")[0]
    batch = uid("b")
    cards = [_card(view, group, visibility, health, handoffs.handoff(group["id"], batch))
             for group in view.projects]
    data = {
        "scope": view.scope, "visibility": visibility, "at": at, "health": health,
        "projects": cards, "items": [_item(row) for row in _ordered(view.items)],
        "changes": _changes(view), "proposals": _queue(state, at) if owner else [],
        "index": [[row["id"], fields] for row, fields in view.search_index()],
        "fold": _casefold_exceptions(),
    }
    require_clean(data)
    return data
