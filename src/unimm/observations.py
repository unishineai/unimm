"""One explicit visibility filter for all CLI and stdio reads."""
from dataclasses import dataclass
from datetime import timedelta

from .ledger import target_matches
from .model import CURRENT, check, digest, effective_status, instant, now, project_for, slug, string, uid
from .render import render_handoff, render_views
from .security import redact, require_clean
from .storage import (json_text, load, read_json, read_text, safe_path,
                      standalone, write_text, writer)


def _local_item(item, status):
    row = {**item, "status": status}
    row.pop("shared_with", None)
    row["title"] = redact(row["title"])
    row["content"] = redact(row["content"])
    row["tags"] = [redact(tag) for tag in row["tags"]]
    row["source"] = {key: redact(value) for key, value in row["source"].items()}
    return row


def _summary(item, project_id, number):
    # A positive allowlist. No raw text, author, links or original IDs cross this boundary.
    return {
        "project_id": project_id, "id": f"summary-{number}", "title": "公开摘要",
        "type": item["type"], "content": redact(item["public_summary"]),
        "status": item["status"], "updated_at": item["updated_at"],
        "created_at": item["updated_at"], "valid_until": item["valid_until"],
        "source": {"actor": "未知", "tool": "UniMM", "at": item["updated_at"],
                   "evidence": "公开摘要，原始证据保留在本地"},
        "confidence": item["confidence"], "supersedes": None, "visibility": "public",
        "tags": [],
    }


@dataclass
class Projection:
    projects: list
    items: list
    at: str
    hours: int
    scope: str
    origin: str

    def current(self):
        return [item for item in self.items if item["status"] in CURRENT]

    def for_project(self, project_id):
        project = project_for({"projects": self.projects}, project_id)
        return Projection([project], [r for r in self.items if r["project_id"] == project_id],
                          self.at, self.hours, self.scope, self.origin)

    def metadata(self, batch):
        deadline = instant(self.at) + timedelta(hours=self.hours)
        current = self.current()
        for item in current:
            if item["valid_until"]:
                deadline = min(deadline, instant(item["valid_until"]))
        latest = max((r["updated_at"] for r in current), key=instant, default="unknown")
        freshness = "unknown"
        stale_projects = []
        if current:
            newest = {}
            for row in current:
                pid, stamp = row["project_id"], instant(row["updated_at"])
                newest[pid] = max(newest.get(pid, stamp), stamp)
            for pid, stamp in newest.items():
                cutoff = stamp + timedelta(hours=self.hours)
                deadline = min(deadline, cutoff)
                if cutoff <= instant(self.at):
                    stale_projects.append(pid)
            freshness = "stale" if deadline <= instant(self.at) else "fresh"
            if instant(latest) > instant(self.at):
                freshness = "future"
        return {
            "batch_id": batch, "generated_at": self.at, "data_as_of": latest,
            "freshness": freshness, "stale_projects": sorted(stale_projects),
            "fresh_until": deadline.isoformat().replace("+00:00", "Z"),
            "scope": self.scope, "origin": self.origin,
            "fingerprint": digest([self.projects, self.items, self.hours]),
        }

    def handoff(self, project_id, batch=None):
        one = self.for_project(project_id)
        text = header(one.metadata(batch or uid("b"))) + render_handoff(one.projects[0], one.items)
        require_clean(text)
        return text

    def search_index(self):
        """Share matching fields, case folding and tie-breaking with offline readers."""
        for item in sorted(self.current(), key=lambda r: (r["project_id"], r["id"])):
            parts = [item[k] for k in ("id", "project_id", "type", "title", "content")]
            parts.extend([*item["tags"], *item["source"].values()])
            yield item, [part.casefold() for part in parts]

    def search(self, query):
        string(query, "query", 2048)
        needle = query.casefold().strip()
        return [item for item, fields in self.search_index()
                if any(needle in word for word in fields)]


def project(space, state, scope="local", at=None):
    at = at or now()
    if scope not in ("local", "public"):
        check(isinstance(scope, str) and scope.startswith("shared:"), "invalid view scope")
        slug(scope[7:], "audience")
    projects = []
    items = []
    for group in space["projects"]:
        pid = group["id"]
        alias = f"project-{len(projects) + 1}" if scope == "public" else pid
        first = len(items)
        for row in state["items"]:
            if row["project_id"] != pid:
                continue
            visibility = row["visibility"]
            status = effective_status(row, at)
            if scope == "local" and visibility == "project":
                items.append(_local_item(row, status))
            elif scope in ("local", "public") and visibility == "public" and status == "verified":
                summary = _summary(row, alias, len(items) + 1)
                if scope == "local":
                    summary["id"] = row["id"]
                items.append(summary)
            elif (scope.startswith("shared:") and visibility == "shared"
                  and scope[7:] in row["shared_with"] and status in CURRENT):
                items.append(_local_item(row, status))
        if scope == "local" or len(items) > first:
            name = "项目摘要" if scope == "public" else redact(group["name"])
            projects.append({"id": alias, "name": name})
    visible = {(r["project_id"], r["id"]) for r in items}
    for row in items:
        if (row["project_id"], row["supersedes"]) not in visible:
            row["supersedes"] = None
    return Projection(projects, items, at, space["max_age_hours"], scope,
                      digest([space["space_id"], scope]))


def header(meta):
    keys = ("batch_id", "generated_at", "data_as_of", "fresh_until", "freshness", "scope")
    return "---\n" + "".join(f"{key}: {meta[key]}\n" for key in keys) + "---\n\n"


def documents(view, batch):
    meta = view.metadata(batch)
    project_headers = {
        f"projects/{group['id']}.md": header(view.for_project(group["id"]).metadata(batch))
        for group in view.projects
    }
    pages = {name: project_headers.get(name, header(meta)) + body
             for name, body in render_views(view.projects, view.items, view.at).items()}
    if view.scope == "public":
        report = {
            **meta, "included_summaries": len(view.items),
            "masked_summaries": sum("[REDACTED]" in row["content"] for row in view.items),
            "policy": "Only current verified public summaries. Local identifiers, original "
                      "text, evidence, tags, actors and all other records withheld.",
            "review_required": True,
        }
        pages["redaction-report.json"] = json_text(report)
    meta.update(format="unimm-views-v1", files={name: digest(body) for name, body in pages.items()})
    pages["health.json"] = json_text(meta)
    require_clean(pages)
    return pages


def _destination(root, out):
    root = safe_path(root)
    dest = standalone(out if out is not None else root / "views")
    check(dest != root and dest not in root.parents, "output must be a separate directory")
    check(dest.name not in {"space.json", "state.json", ".unimm.lock"}, "reserved output name")
    return dest


def _inventory(dest):
    files = set()
    if dest.exists():
        check(dest.is_dir(), "output must be a directory")
        for path in dest.iterdir():
            safe_path(path)
            if path.name == "projects" and path.is_dir():
                for child in path.iterdir():
                    safe_path(child)
                    check(child.is_file(), "unexpected directory in output")
                    files.add(f"projects/{child.name}")
            else:
                check(path.is_file(), "unexpected directory in output")
                files.add(path.name)
    return files


def observe(root, out=None, scope="local"):
    check(scope == "local" or out is not None, "public/shared preview requires --out")
    dest = _destination(root, out)
    check(scope == "local" or dest != safe_path(root / "views"),
          "choose a separate output directory for public/shared previews")
    check(root.is_dir(), "missing space directory")
    with writer(root):
        view = project(*load(root), scope)
        batch = uid("b")
        pages = documents(view, batch)
        existing = _inventory(dest)
        if existing:
            check("health.json" in existing and existing <= pages.keys(),
                  "choose an empty directory; unexpected or obsolete files")
            old = read_json(dest / "health.json")
            check(isinstance(old, dict) and old.get("format") == "unimm-views-v1"
                  and old.get("scope") == scope and old.get("origin") == view.origin,
                  "output belongs to another scope or space")
        # Commit health last. An interrupted refresh fails batch validation.
        for name, text in pages.items():
            write_text(dest / name, text)
    return batch, len(pages)


@dataclass(frozen=True)
class Diagnostic:
    """Keep display identifiers separate from the CLI's diagnostic wording."""
    kind: str
    message: str
    project_id: str | None = None
    id: str | None = None
    file: str | None = None


def record_diagnostics(state, at, *, summaries=False):
    known = {}
    for item in state["items"]:
        status = effective_status(item, at)
        pid, key_id = item["project_id"], item["id"]
        if status == "expired":
            yield Diagnostic("expired", f"expired item: {key_id}", pid, key_id)
        if instant(item["updated_at"]) > instant(at):
            yield Diagnostic("future", f"future timestamp: {key_id}", pid, key_id)
        # Public summaries all have the same synthetic title.
        if status in CURRENT and not summaries:
            key = (item["project_id"], item["visibility"], item["type"], item["title"].casefold())
            if key in known and known[key] != item["content"]:
                yield Diagnostic("conflict", f"conflict: different current content for {key_id}",
                                 pid, key_id)
            known[key] = item["content"]
    for proposal in state["proposals"]:
        if proposal["status"] in ("pending", "approved") and not target_matches(state, proposal, at):
            yield Diagnostic("conflict", f"conflict: obsolete proposal {proposal['id']}",
                             proposal["project_id"], proposal["id"])


def batch_diagnostics(root, space, state, at, out=None):
    dest = _destination(root, out)
    manifest = read_json(dest / "health.json")
    check(isinstance(manifest, dict) and manifest.get("format") == "unimm-views-v1",
          "invalid health.json")
    scope = manifest.get("scope")
    check(out is not None or scope == "local", "wrong default scope")
    batch = manifest.get("batch_id")
    slug(batch, "batch_id")
    generated = instant(manifest.get("generated_at"), "generated_at")
    expires = instant(manifest.get("fresh_until"), "fresh_until")
    if generated > instant(at):
        yield Diagnostic("future", "future batch timestamp", file="health.json")
    if instant(at) >= min(expires, generated + timedelta(hours=space["max_age_hours"])):
        yield Diagnostic("stale", "stale batch: refresh required", file="health.json")
    view = project(space, state, scope, manifest["generated_at"])
    live = project(space, state, scope, at)
    current = live.metadata(batch)
    for pid in current["stale_projects"]:
        yield Diagnostic("stale", f"stale data: review evidence for {pid}", pid)
    if manifest.get("fingerprint") != current["fingerprint"]:
        yield Diagnostic("stale", "stale views: source changed or expired", file="health.json")
    expected = documents(view, batch)
    actual = _inventory(dest)
    if actual - expected.keys():
        yield Diagnostic("inconsistent", "unexpected files in view directory")
    for name, wanted in expected.items():
        pid = name.split("/")[1].removesuffix(".md") if name.startswith("projects/") else None
        if name not in actual:
            yield Diagnostic("missing", f"missing view: {name}", project_id=pid, file=name)
            continue
        text = read_text(dest / name)
        require_clean(text)
        if text != wanted:
            yield Diagnostic("inconsistent", f"inconsistent batch or content: {name}",
                             project_id=pid, file=name)


def diagnose(root, out=None):
    space, state = load(root)
    at = now()
    issues = [d.message for d in record_diagnostics(state, at)]
    issues.extend(d.message for d in batch_diagnostics(root, space, state, at, out))
    return issues
