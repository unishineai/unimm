"""Offline detection for JSON input and redaction of local observation text."""

import math
import re
from ipaddress import IPv6Address


# Restrict both ends of the diagnostic to fixed words and numeric indices.
_FIELDS = frozenset("""
    id projects project_id space_id items type title content status source actor tool
    evidence time visibility tags shared_with public_summary proposals operation
    target_id original new reason proposer source_tool audit arguments changes
    old_content new_content name
""".split())
_FLAGS = re.IGNORECASE | re.ASCII
_API = r"api[-_ ]?key|access[-_ ]?key(?:[-_ ]?id)?|密钥"
_CRED = (
    r"password|passphrase|passwd|pwd|private[-_ ]?key|authorization|"
    r"secret(?:[-_ ]?(?:access[-_ ]?)?key)?|client[-_ ]?secret|"
    r"(?:(?:access|refresh|auth|session)[-_ ]?)?token|密码|口令"
)
# Ignore common empty values, redaction markers and function calls in examples.
_ASSIGN = (
    r"""['"]?\s*(?:[:：]|=(?!=))\s*"""
    r"""(?![a-z_][a-z0-9_.]*\s*\(|r['"]|\[REDACTED\]|(?:none|null|已脱敏)(?=$|[\s,;"']))"""
    r"""(?:['"][^\s'"]|[^\s'"()])"""
)
_FIELD = re.compile(rf"(?<![a-z0-9])(?:{_API}|{_CRED})\Z", _FLAGS)
_RULES = {
    "api-key": (
        rf"(?<![a-z0-9])(?:sk-[a-z0-9_-]{{12,}}|[sr]k_(?:live|test)_[a-z0-9]{{12,}}"
        rf"|AIza[a-z0-9_-]{{30,}}|(?:{_API}){_ASSIGN})"
    ),
    "credential": rf"(?<![a-z0-9])(?:{_CRED}){_ASSIGN}",
    "private-key": r"-----BEGIN [a-z0-9 -]*PRIVATE KEY(?: BLOCK)?-----",
    "github-token": r"(?<![a-z0-9])(?:gh[pousr]_|github_pat_)[a-z0-9_]{12,}",
    "aws-key": r"(?<![a-z0-9])(?:AKIA|ASIA)[a-z0-9]{16}",
    "jwt": r"(?<![a-z0-9])eyJ[a-z0-9_-]{3,}\.[a-z0-9_-]{3,}\.[a-z0-9_-]{3,}",
    "bearer-token": r"\bBearer\s+[a-z0-9._~+/-]{8,}",
    "database-url": r"[a-z][a-z0-9+.-]{1,30}://[^\s@/:]*:[^\s@/]+@",
}
_PATTERNS = {name: re.compile(pattern, _FLAGS) for name, pattern in _RULES.items()}


class SecretError(ValueError):
    """Contains only scanner rule names and safe locations."""


def find_secrets(value: object) -> list[str]:
    """Return rule names and safe JSON paths, never matched text or arbitrary keys."""
    hits = []

    def scan(text: str, path: str) -> None:
        for name, pattern in _PATTERNS.items():
            if pattern.search(text):
                hits.append(f"{name} at {path}")

    def visit(node: object, path: str) -> None:
        if isinstance(node, str):
            scan(node, path)
        elif isinstance(node, dict):
            for index, (key, child) in enumerate(node.items()):
                if not isinstance(key, str):
                    raise TypeError("Expected a string field name")
                scan(key, f"{path}.<key{index}>")
                field = key if key in _FIELDS else f"<field{index}>"
                if _FIELD.search(key) and child not in (None, ""):
                    hits.append(f"credential at {path}.{field}")
                visit(child, f"{path}.{field}")
        elif isinstance(node, list):
            for index, child in enumerate(node):
                visit(child, f"{path}[{index}]")
        elif isinstance(node, float):
            if not math.isfinite(node):
                raise ValueError("Expected a finite JSON number")
        elif node is not None and not isinstance(node, int):
            raise TypeError("Expected JSON data")

    visit(value, "$")
    return hits


def require_clean(value: object) -> None:
    if hits := find_secrets(value):
        raise SecretError(", ".join(hits))


_MASK = "[REDACTED]"
_MARKERS = {"[private]": "[/private]", "<private>": "</private>", "[[private:": "]]"}
_FRAGMENT = re.compile("|".join(map(re.escape, [*_MARKERS, *_MARKERS.values()])), _FLAGS)
_QUOTED_PATH = re.compile(r"""(["'])(?:[a-z]:[\\/]|\\\\|/)[^\n\r]*?\1""", _FLAGS)
_END = r"""[^\s'"<>，。；、！？：）】),;]+"""
_CONTACT = re.compile(
    rf"(?:[a-z][a-z0-9+.-]{{1,30}}://|[a-z]:[\\/]|\\\\|(?<![\w./:])/){_END}"
    r"|(?<![\w.%+-])[\w.%+-]+@[\w.-]+\.[a-z]{2,}"
    r"|(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?!\d)"
    r"|(?<![-\w])(?:\+\d{1,3}[ .-]?)?(?:\(\d{3}\)|\d{3})[ .-]?\d{3,4}[ .-]?\d{4}(?![-\w])",
    _FLAGS,
)
_IPV6 = re.compile(r"(?<![\w:])[a-f0-9:]{2,39}(?![\w:])", _FLAGS)


def _mask_fragments(text: str) -> str:
    """An unclosed private marker hides the rest of this field."""
    closers = []
    kept = []
    start = 0
    for match in _FRAGMENT.finditer(text):
        token = match.group().lower()
        if token in _MARKERS:
            if not closers:
                kept.extend((text[start:match.start()], _MASK))
            closers.append(_MARKERS[token])
        elif closers and token == closers[-1]:
            closers.pop()
            start = match.end()
    if not closers:
        kept.append(text[start:])
    return "".join(kept)


def _mask_ipv6(match: re.Match) -> str:
    candidate = match.group()
    if candidate.count(":") >= 2:
        try:
            IPv6Address(candidate)
            return _MASK
        except ValueError:
            pass
    return candidate


def redact(text: str) -> str:
    """Best effort for display only. Always scan the original before writing."""
    text = _mask_fragments(text)
    text = _QUOTED_PATH.sub(_MASK, text)
    text = _CONTACT.sub(_MASK, text)
    return _IPV6.sub(_mask_ipv6, text)
