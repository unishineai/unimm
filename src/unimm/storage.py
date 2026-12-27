"""UTF-8 storage, single-writer coordination and atomic JSON replacement."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import tempfile

from .ledger import validate_history
from .model import MeshError, check, now, uid, validate
from .security import require_clean


BOARD_PREFIX = "<!doctype html><!-- UniMM read-only board -->"


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2)


def _object(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def _invalid_number(_):
    raise MeshError("invalid JSON number")


def decode(text):
    try:
        return json.loads(text, object_pairs_hook=_object, parse_constant=_invalid_number)
    except (ValueError, RecursionError):
        raise MeshError("invalid JSON or duplicate key") from None


def safe_path(path):
    """Refuse symlinks and Windows junctions, including existing parent components."""
    path = Path(path).absolute()
    for part in (path, *path.parents):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        attributes = getattr(info, "st_file_attributes", 0)
        check(not stat.S_ISLNK(info.st_mode) and not attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,
              "unsafe path: symlink or junction")
    return path.resolve()


def standalone(path):
    """A view directory must never receive another export or raw local content."""
    path = safe_path(path)
    for parent in path.parents:
        check(not (parent / "health.json").is_file(),
              "choose a destination outside any existing view directory")
        index = parent / "index.html"
        try:
            info = index.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISREG(info.st_mode):
            with safe_path(index).open("rb") as stream:
                check(stream.read(len(BOARD_PREFIX)) != BOARD_PREFIX.encode("ascii"),
                      "choose a destination outside any existing board directory")
    return path


def read_text(path):
    path = safe_path(path)
    check(path.is_file(), f"missing file: {path.name}")
    try:
        return path.read_text(encoding="utf-8-sig")
    except UnicodeError:
        raise MeshError(f"invalid UTF-8: {path.name}") from None


def read_json(path):
    raw = read_text(path)
    try:
        value = decode(raw)
    except MeshError:
        require_clean(raw)
        raise MeshError(f"invalid JSON: {path.name}") from None
    require_clean(value)
    return value


def load(root):
    root = safe_path(root)
    check(root.is_dir(), "missing space directory")
    space = read_json(root / "space.json")
    state = read_json(root / "state.json")
    validate(space, state)
    validate_history(space, state)
    return space, state


@contextmanager
def writer(root):
    """An exclusive, empty sentinel is removed only by the writer that created it."""
    lock = safe_path(standalone(root) / ".unimm.lock")
    try:
        handle = lock.open("xb")
    except FileExistsError:
        raise MeshError("space busy: check for another writer or a stale .unimm.lock") from None
    with handle:
        try:
            yield
        finally:
            handle.close()
            lock.unlink()


def write_text(path, text):
    require_clean(text)
    path = safe_path(path)
    data = text.encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as stream:
        tmp = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.replace(tmp, path)
        finally:
            if tmp.exists():
                tmp.unlink()


def json_text(value):
    require_clean(value)
    document = encode(value) + "\n"
    require_clean(document)
    return document


def transact(root, change, *args):
    """Reload under the lock, validate all transitions, then replace just one file."""
    check(root.is_dir(), "missing space directory")
    with writer(root):
        space, state = load(root)
        result = change(space, state, *args)
        document = json_text(state)
        validate(space, state)
        validate_history(space, state)
        write_text(root / "state.json", document)
        return result


def initialize(root, projects, demo=False):
    root = standalone(root)
    check(not root.exists() or root.is_dir() and not any(root.iterdir()),
          "init/demo requires an empty or new directory")
    stamp = now()
    space = {"version": 1, "space_id": uid("s"), "visibility": "private",
             "max_age_hours": 24, "projects": [{"id": p, "name": p} for p in projects]}
    state = {"items": [], "proposals": [], "audit": []}
    if demo:
        template = read_json(Path(__file__).with_name("fictional.json"))
        space["projects"] = template["projects"]
        for row in template["items"]:
            row.update(space_id=space["space_id"], created_at=stamp, updated_at=stamp,
                       valid_until=None, supersedes=None)
            row["source"]["at"] = stamp
            state["items"].append(row)
    require_clean([space, state])
    validate(space, state)
    config, data = json_text(space), json_text(state)
    root.mkdir(parents=True, exist_ok=True)
    with writer(root):
        check(all(p.name == ".unimm.lock" for p in root.iterdir()), "directory must be empty")
        write_text(root / "space.json", config)
        write_text(root / "state.json", data)
