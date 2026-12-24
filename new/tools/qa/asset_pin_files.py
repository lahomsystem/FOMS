"""``asset_pin_codemod.py`` 가 함께 쓰는 것 — 정규식 · 조각 글자 · 파일 읽고 쓰기.

파일은 바이트로 읽고 써서 줄 끝(CRLF · LF)과 인코딩을 그대로 둔다. 바꾼 것은 ``pending`` 에 모았다가
``flush()`` 에서 한 번에 쓴다(``--write`` 가 없으면 아무것도 쓰지 않는다).
"""
from __future__ import annotations

import collections
import pathlib
import re

SQ = chr(39)
Q = "[\x27\x22]"
#: 손으로 적는 번호에 쓰이는 글자.
PIN = r"[A-Za-z0-9_.\-]+"
SKIP_STATIC = ("static/dist/", "static/vendor/")
CSS_BUNDLE_DIR = "templates/partials/shared/css_bundles"
JS_CHAIN_DIR = "templates/partials/shared/js_chains"

#: ``url_for('static', filename='…'`` 까지. ``p`` 가 static 아래 상대 경로다.
STATIC_ARG = r"url_for\(\s*" + Q + "static" + Q + r"\s*,\s*filename\s*=\s*" + Q + r"(?P<p>[^\x27\x22]+)" + Q
RE_JCOMMENT = re.compile(r"(\{#.*?#\})", re.S)
RE_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)
RE_ASSET_CALL = re.compile(r"asset_url\(\s*" + Q + r"(?P<p>[^\x27\x22]+)" + Q + r"\s*\)")


def asset_call(path: str) -> str:
    return "asset_url(" + SQ + path + SQ + ")"


def link_tag(path: str) -> str:
    return "<link rel=\"stylesheet\" href=\"{{ " + asset_call(path) + " }}\">"


def include_tag(partial_rel: str) -> str:
    return "{% include " + SQ + partial_rel.split("templates/", 1)[1] + SQ + " %}"


def sub_outside_comments(pattern: re.Pattern, repl, text: str) -> tuple[str, int]:
    """Jinja 주석 ``{# … #}`` 밖에서만 바꾼다. (바꾼 글, 바꾼 수)를 돌려준다."""
    parts = RE_JCOMMENT.split(text)
    total = 0
    for i in range(0, len(parts), 2):
        parts[i], n = pattern.subn(repl, parts[i])
        total += n
    return "".join(parts), total


class Tree:
    """저장소 한 벌. 세는 값(``count``)과 사람에게 알릴 말(``notes``)도 여기에 모은다."""

    def __init__(self, root: pathlib.Path, write: bool) -> None:
        self.root = root
        self.write = write
        self.count: collections.Counter = collections.Counter()
        self.changed: set[str] = set()
        self.notes: list[str] = []
        self.pending: dict[str, str | None] = {}

    def read(self, rel: str) -> str | None:
        if rel in self.pending:
            return self.pending[rel]
        path = self.root / rel
        if not path.is_file():
            return None
        return path.read_bytes().decode("utf-8")

    def put(self, rel: str, text: str | None) -> None:
        """``text`` 가 None 이면 그 파일을 지운다."""
        if self.read(rel) == text:
            return
        self.pending[rel] = text
        self.changed.add(rel)

    def flush(self) -> None:
        if not self.write:
            return
        for rel, text in self.pending.items():
            path = self.root / rel
            if text is None:
                if path.exists():
                    path.unlink()
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

    def templates(self) -> list[str]:
        found = {p.relative_to(self.root).as_posix() for p in (self.root / "templates").rglob("*.html")}
        found |= {rel for rel, text in self.pending.items() if rel.startswith("templates/") and text is not None}
        return sorted(found)

    def static_files(self, suffixes: tuple[str, ...]) -> list[str]:
        """``static/`` 아래 우리가 쓴 파일(``dist`` · ``vendor`` 는 뺀다)."""
        found = []
        for path in sorted((self.root / "static").rglob("*")):
            rel = path.relative_to(self.root).as_posix()
            if not rel.startswith(SKIP_STATIC) and path.suffix in suffixes and path.is_file():
                found.append(rel)
        return found
