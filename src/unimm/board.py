"""One self-contained document, with the same CSP for files and loopback HTTP."""
from base64 import b64encode
from functools import cache
from hashlib import sha256
from html import escape
import json
from pathlib import Path

from .board_data import board_data
from .model import check
from .storage import BOARD_PREFIX


@cache
def _asset(suffix):
    return Path(__file__).with_suffix(suffix).read_text(encoding="utf-8")


def _hash(suffix):
    return b64encode(sha256(_asset(suffix).encode("utf-8")).digest()).decode("ascii")


def content_security_policy():
    return ("default-src 'none'; connect-src 'none'; img-src 'none'; font-src 'none'; "
            "object-src 'none'; base-uri 'none'; form-action 'none'; frame-src 'none'; "
            "script-src-attr 'none'; style-src-attr 'none'; "
            f"script-src 'sha256-{_hash('.js')}'; style-src 'sha256-{_hash('.css')}'; "
            "require-trusted-types-for 'script'; trusted-types 'none'")


def render_board(root, scope="local", *, static=False, lang="zh"):
    check(lang in ("zh", "en"), "invalid board language")
    data = board_data(root, scope)
    english = lang == "en"
    title = "Project overview" if english else "项目总览"
    warning = ""
    if static and data["scope"] == "owner":
        notice = ("Private content. Keep this snapshot with the space owner."
                  if english else "此快照含私有内容，仅限负责人查看，请勿外发。")
        warning = f'<div id="privacy-warning" class="notice">{notice}</div>'
    # This is a text node, never executable script, markup or an attribute.
    # Escape once, after encoding, and never interpolate user content into JS or CSS.
    payload = escape(json.dumps(data, ensure_ascii=False, separators=(",", ":")), quote=False)
    return f'''{BOARD_PREFIX}
<html lang="{'en' if english else 'zh-CN'}" data-mode="{'static' if static else 'local'}">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{content_security_policy()}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark">
<meta name="referrer" content="no-referrer">
<title>{title} · UniMM</title>
<style>{_asset('.css')}</style>
</head>
<body>
<a id="skip" href="#main"></a>
<div class="layout">
  <button id="shade" type="button" tabindex="-1"></button>
  <aside id="rail"></aside>
  <div class="workspace">
    {warning}
    <header id="top"></header>
    <main id="main" tabindex="-1"></main>
  </div>
</div>
<div id="feedback" role="status"></div>
<noscript>请启用 JavaScript 查看本地看板。 Enable JavaScript to view the offline board.</noscript>
<div id="board-data" hidden>{payload}</div>
<script>{_asset('.js')}</script>
</body>
</html>
'''
