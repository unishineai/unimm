"""Runtime checks for the v1 file protocol. Errors never interpolate raw fields."""
from datetime import datetime, timezone
import hashlib
import json
import re
from uuid import uuid4


TYPES = ("fact", "decision", "rule", "progress", "risk", "lesson", "todo")
CURRENT = ("verified", "inferred", "pending")
STATUSES = CURRENT + ("superseded", "expired")
SCOPES = ("private", "project", "shared", "public")
_ID = re.compile(r"[a-z][a-z0-9-]{0,63}")
_DEVICE = re.compile(r"con|prn|aux|nul|com[0-9]|lpt[0-9]")
_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z")


class MeshError(ValueError):
    """Safe, user-facing diagnostic."""


def check(condition, message):
    if not condition:
        raise MeshError(message)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def instant(value, label="timestamp") -> datetime:
    if isinstance(value, str) and _TIMESTAMP.fullmatch(value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            pass
    raise MeshError(f"invalid {label} (expected UTC ending in Z)")


def uid(prefix):
    return f"{prefix}-{uuid4().hex}"


def digest(value):
    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                           separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def slug(value, label="id"):
    check(isinstance(value, str) and _ID.fullmatch(value)
          and not (label == "project_id" and _DEVICE.fullmatch(value)),
          f"invalid {label} (use a lowercase slug, no device names)")


def fields(record, required, label, optional=""):
    keys = set(required.split())
    check(isinstance(record, dict) and keys <= record.keys() <= keys.union(optional.split()),
          f"invalid {label} fields")


def string(value, label, limit=4096):
    check(isinstance(value, str) and 0 < len(value) <= limit and value.strip()
          and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ud800-\udfff]", value),
          f"invalid {label} (expected nonempty UTF-8 text, at most {limit} characters)")


def payload(record):
    check(record["type"] in TYPES, "invalid type")
    string(record["title"], "title", 256)
    string(record["content"], "content", 16384)
    tags = record["tags"]
    check(isinstance(tags, list) and len(tags) <= 32, "invalid tags")
    for tag in tags:
        string(tag, "tag", 64)
    check(len(set(tags)) == len(tags), "duplicate tags")


def source(record):
    fields(record, "actor tool at evidence", "source")
    for key in ("actor", "tool"):
        string(record[key], key, 128)
    string(record["evidence"], "evidence")
    instant(record["at"], "source.at")


def project_for(space, project_id):
    for project in space["projects"]:
        if project["id"] == project_id:
            return project
    raise MeshError("unknown project")


def validate_space(space):
    fields(space, "version space_id visibility max_age_hours projects", "space")
    check(type(space["version"]) is int and space["version"] == 1, "unsupported space version")
    slug(space["space_id"], "space_id")
    check(space["visibility"] in ("private", "project"), "invalid source space visibility")
    age = space["max_age_hours"]
    check(type(age) is int and 1 <= age <= 8760, "invalid max_age_hours")
    check(isinstance(space["projects"], list), "invalid projects")
    known = set()
    for project in space["projects"]:
        fields(project, "id name", "project")
        slug(project["id"], "project_id")
        string(project["name"], "name", 128)
        check(project["id"] not in known, "conflict: duplicate project")
        known.add(project["id"])


def validate_record(space, row):
    slug(row["id"])
    check(row["space_id"] == space["space_id"], "space mismatch")
    project_for(space, row["project_id"])
    source(row["source"])
    created = instant(row["created_at"], "created_at")
    updated = instant(row["updated_at"], "updated_at")
    check(created <= updated and instant(row["source"]["at"]) <= updated, "invalid timestamp order")


def validate_item(space, item):
    fields(item, "id space_id project_id type title content status confidence source "
           "visibility created_at updated_at valid_until supersedes tags",
           "item", "shared_with public_summary")
    validate_record(space, item)
    payload(item)
    check(item["status"] in STATUSES, "invalid status")
    confidence = item["confidence"]
    check(type(confidence) in (int, float) and 0 <= confidence <= 1, "invalid confidence")
    scope = item["visibility"]
    check(scope in SCOPES, "invalid visibility")
    check(("shared_with" in item) == (scope == "shared"), "invalid shared_with")
    check(("public_summary" in item) == (scope == "public"), "invalid public_summary")
    if scope == "public":
        string(item["public_summary"], "public_summary", 2048)
    if scope == "shared":
        audience = item["shared_with"]
        check(isinstance(audience, list) and 1 <= len(audience) <= 32, "invalid shared_with")
        for name in audience:
            slug(name, "audience")
        check(len(set(audience)) == len(audience), "duplicate audience")
    if item["valid_until"] is not None:
        instant(item["valid_until"], "valid_until")
    if item["supersedes"] is not None:
        slug(item["supersedes"], "supersedes")


def effective_status(item, as_of):
    if item["status"] in CURRENT and item["valid_until"] is not None:
        if instant(item["valid_until"]) <= instant(as_of):
            return "expired"
    return item["status"]


def validate(space, state):
    validate_space(space)
    fields(state, "items proposals audit", "state")
    check(all(isinstance(rows, list) for rows in state.values()), "invalid state arrays")
    by_id = {}
    for index, item in enumerate(state["items"]):
        try:
            validate_item(space, item)
            check(item["id"] not in by_id, "conflict: duplicate item id")
            by_id[item["id"]] = item
        except MeshError as exc:
            raise MeshError(f"items[{index}]: {exc}") from None

    replaced = set()
    for item in state["items"]:
        target = item["supersedes"]
        if target is None:
            continue
        old = by_id.get(target)
        check(old and old["project_id"] == item["project_id"] and old["status"] == "superseded"
              and old["visibility"] == item["visibility"] and target not in replaced,
              "conflict: invalid supersedes link")
        replaced.add(target)
    # A supersession chain cannot revisit a node.
    visited = set()
    for key in by_id:
        path = set()
        while key is not None and key not in visited:
            check(key not in path, "conflict: cyclic supersedes link")
            path.add(key)
            key = by_id[key]["supersedes"]
        visited.update(path)
