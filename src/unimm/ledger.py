"""Proposal transitions. The CLI reviewer is the only caller of review()."""
from copy import deepcopy

from .model import (CURRENT, check, digest, effective_status, fields, instant, now, payload,
                    project_for, slug, string, uid, validate_item, validate_record)
from .security import require_clean

OPERATIONS = ("add", "modify", "deprecate")
REQUEST_KEYS = ("project_id", "source_tool", "actor", "reason", "evidence",
                "operation", "target_id", "type", "title", "content", "tags")
_TRANSITIONS = {
    None: {"propose": "pending"},
    "pending": {"approve": "approved", "reject": "rejected"},
    "approved": {"apply": "applied", "reject": "rejected"},
}
_UNKNOWN = "未知"


def _item(state, item_id):
    return next((row for row in state["items"] if row["id"] == item_id), None)


def target_matches(state, proposal, at):
    if proposal["operation"] == "add":
        return True
    target = _item(state, proposal["target_id"])
    return (target is not None and target == proposal["original"]
            and effective_status(target, at) in CURRENT)


def _record(state, proposal, action):
    actor = proposal["source"]["actor"] if action == "propose" else "local-reviewer"
    state["audit"].append({
        "action": action, "proposal_id": proposal["id"], "actor": actor,
        "at": proposal["updated_at"], "digest": digest(proposal), "result_id": proposal["result_id"],
    })


def propose(space, state, request):
    """Accept a narrow request, never an externally supplied proposal state."""
    require_clean(request)
    fields(request, "project_id source_tool", "proposal request", " ".join(REQUEST_KEYS))
    project_for(space, request["project_id"])
    operation = request.get("operation", "add")
    check(operation in OPERATIONS, "invalid operation")
    at = now()
    original = None
    if operation == "add":
        check("target_id" not in request, "add cannot have a target")
    else:
        slug(request.get("target_id"), "target_id")
        original = _item(state, request["target_id"])
        check(original and original["project_id"] == request["project_id"]
              and original["visibility"] == "project" and effective_status(original, at) in CURRENT,
              "unavailable target: expected a current item in this project")
    text = {"type", "title", "content"}
    new = None
    if operation == "deprecate":
        check(text.isdisjoint(request) and "tags" not in request,
              "deprecate cannot include replacement text")
    else:
        check(text <= request.keys(), "type, title and content are required")
        new = {k: request[k] for k in text}
        new["tags"] = request.get("tags", (original or {}).get("tags", []))
        payload(new)
    proposal = {
        "id": uid("p"), "space_id": space["space_id"], "project_id": request["project_id"],
        "operation": operation, "target_id": request.get("target_id"),
        "original": deepcopy(original), "new": new, "reason": request.get("reason", _UNKNOWN),
        "source": {"actor": request.get("actor", _UNKNOWN), "tool": request["source_tool"],
                   "at": at, "evidence": request.get("evidence", _UNKNOWN)},
        "status": "pending", "created_at": at, "updated_at": at, "verify": False, "result_id": None,
    }
    _validate_proposal(space, proposal)
    state["proposals"].append(proposal)
    _record(state, proposal, "propose")
    return proposal


def _new_item(proposal, item_id, at):
    previous = proposal["original"] or {}
    verified = proposal["verify"]
    return {
        "id": item_id, "space_id": proposal["space_id"], "project_id": proposal["project_id"],
        **proposal["new"], "visibility": "project", "source": proposal["source"].copy(),
        "status": "verified" if verified else "pending", "confidence": 1 if verified else 0,
        "created_at": at, "updated_at": at, "supersedes": proposal["target_id"],
        "valid_until": previous.get("valid_until"),
    }


def review(space, state, action, proposal_id, verify=False):
    row = next((p for p in state["proposals"] if p["id"] == proposal_id), None)
    check(row is not None, "unknown proposal")
    status = _TRANSITIONS.get(row["status"], {}).get(action)
    check(status, "apply requires an approved proposal" if action == "apply"
          else "proposal is not available for this review action")
    at = now()
    if action in ("approve", "apply"):
        check(target_matches(state, row, at), "conflict: target changed or expired; review again")
    if action == "approve":
        check(not verify or row["operation"] != "deprecate", "deprecation has no new fact")
        check(not verify or row["source"]["evidence"].strip() != _UNKNOWN,
              "explicit verification requires evidence")
        row["verify"] = verify
    if action == "apply":
        if row["original"] is not None:
            previous = _item(state, row["target_id"])
            previous.update(status="superseded", updated_at=at)
        if row["operation"] == "deprecate":
            row["result_id"] = row["target_id"]
        else:
            row["result_id"] = uid("m")
            state["items"].append(_new_item(row, row["result_id"], at))
    row.update(status=status, updated_at=at)
    _record(state, row, action)
    return row


def _validate_proposal(space, row):
    fields(row, "id space_id project_id operation target_id original new reason source status "
           "created_at updated_at verify result_id", "proposal")
    validate_record(space, row)
    string(row["reason"], "reason")
    check(row["operation"] in OPERATIONS and type(row["verify"]) is bool, "invalid proposal")
    check(row["source"]["at"] == row["created_at"], "invalid proposal source date")
    check(row["status"] in ("pending", "approved", "applied", "rejected"), "invalid proposal status")
    check(not row["verify"] or (row["operation"] != "deprecate"
          and row["source"]["evidence"].strip() != _UNKNOWN), "invalid verification")
    if row["operation"] == "add":
        check(row["original"] is None and row["target_id"] is None, "invalid add target")
    else:
        original = row["original"]
        validate_item(space, original)
        check(original["id"] == row["target_id"] and original["project_id"] == row["project_id"]
              and original["visibility"] == "project" and original["status"] in CURRENT,
              "invalid proposal target")
    if row["operation"] == "deprecate":
        check(row["new"] is None, "invalid deprecation")
    else:
        fields(row["new"], "type title content tags", "replacement")
        payload(row["new"])
    if row["status"] == "applied":
        slug(row["result_id"], "result_id")
    else:
        check(row["result_id"] is None, "unexpected result")


def validate_history(space, state):
    """Replay the allowed transitions and verify snapshots, including reviewer decisions."""
    proposals = {}
    for row in state["proposals"]:
        _validate_proposal(space, row)
        check(row["id"] not in proposals, "conflict: duplicate proposal")
        proposals[row["id"]] = row
    statuses, last = {}, {}
    for event in state["audit"]:
        fields(event, "proposal_id action actor at digest result_id", "audit event")
        pid = event["proposal_id"]
        slug(pid, "proposal_id")
        check(pid in proposals, "audit references unknown proposal")
        row = proposals[pid]
        action = event["action"]
        check(isinstance(action, str), "invalid audit action")
        step = _TRANSITIONS.get(statuses.get(pid), {}).get(action)
        check(step, "invalid audit transition")
        stamp = event["at"]
        check(instant(stamp) >= instant(last.get(pid, row["created_at"])), "invalid audit time")
        actor = row["source"]["actor"] if action == "propose" else "local-reviewer"
        check(actor == event["actor"], "audit actor mismatch")
        if action == "propose":
            check(stamp == row["created_at"], "proposal time mismatch")
        expected = {**row, "status": step, "updated_at": stamp,
                    "result_id": row["result_id"] if step == "applied" else None,
                    "verify": row["verify"] if action == "approve" or statuses.get(pid) == "approved"
                    else False}
        check(event["result_id"] == expected["result_id"] and digest(expected) == event["digest"],
              "audit digest mismatch")
        statuses[pid], last[pid] = step, stamp

    retired_by = {}
    for row in proposals.values():
        if row["status"] == "applied" and row["target_id"] is not None:
            check(row["target_id"] not in retired_by, "conflict: multiple retirements")
            retired_by[row["target_id"]] = row
    for pid, row in proposals.items():
        check(row["status"] == statuses.get(pid) and row["updated_at"] == last.get(pid),
              "proposal state lacks matching audit")
        if row["verify"]:
            check(any(e["proposal_id"] == pid and e["action"] == "approve" for e in state["audit"]),
                  "verification lacks approval")
        if row["status"] != "applied":
            continue
        if row["original"] is not None:
            retired = {**row["original"], "status": "superseded", "updated_at": row["updated_at"]}
            check(_item(state, row["target_id"]) == retired, "conflict: inconsistent item history")
        if row["operation"] == "deprecate":
            check(row["target_id"] == row["result_id"], "invalid deprecation result")
        else:
            actual = _item(state, row["result_id"])
            expected = _new_item(row, row["result_id"], row["updated_at"])
            retirement = retired_by.get(row["result_id"])
            if retirement:
                check(retirement["original"] == expected, "conflict: inconsistent original")
                expected.update(status="superseded", updated_at=retirement["updated_at"])
            check(expected == actual, "conflict: applied item differs from approval")
