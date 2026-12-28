"""새로 쓴 코드에서 화면을 느리게 하는 모양을 찾는다. ``perf_scan.py`` 가 부른다.

보는 자리는 ``foms/areas/<구역>/`` 의 ``queries`` · ``service`` · ``routes``, ``foms/core/``, ``frontend/`` 다.
폴더가 있는 대로 보므로 구역이 늘어도 고칠 것이 없다.

화면 스크립트(``entries.json`` 의 ``screens``)는 화면을 열 때마다 처음부터 다시 돈다. 그때마다 문서에 이벤트를 걸고
떼지 않으면 탭을 오갈수록 쌓여 단추 하나가 여러 번 움직인다. 화면을 갈아 끼우지 않는 쪽(협력사 화면 · 인쇄 창)은
창을 새로 읽어 쌓이지 않으므로 보지 않는다.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

LISTENER = "fragment-replayed-global-listener"
POLLING = "shell-polling"

_HOT_PYTHON = re.compile(r"foms/(?:core/|areas/[^/]+/(?:queries|service|routes)(?:/|\.py$))")
# 새 코드는 db.query 대신 session.execute(select(...)) 로 읽는 곳이 많다.
LOOP_QUERY = re.compile(r"\.query\s*\(|\bdb\.session\.|\b(?:db|session)\.(?:execute|scalars?|get)\s*\(")
# 번호를 몇백 개씩 묶어 in_() 으로 읽는 되풀이는 이 규칙이 권하는 고침이라 걸지 않는다.
_BATCHES = re.compile(r"^\s*for\s+\w+\s+in\s+range\(.+,.+,.+\)\s*:")

_IMPORT = re.compile(r"""(?:from|import)\s*\(?\s*['"](\.[^'"]+)['"]""")
_LISTEN = re.compile(r"\b(window|document(?:\.body)?)\.addEventListener\s*\(")
_CALL_HEAD = re.compile(r"\s*([^,]+?)\s*,\s*([\w.]+)\s*[,)]")
# 창을 닫을 때 묻는 beforeunload 는 여러 번 걸려도 물음 창이 한 번만 뜬다.
_ENDS_ALONE = re.compile(r"\bonce\s*:\s*true|\bsignal\b|^\s*['\"]beforeunload['\"]")
_INTERVAL = re.compile(r"\bsetInterval\s*\(")
_COMMENT = re.compile(r"^\s*(?:\*|//|/\*)")
_USES = re.compile(r"{%-?\s*(extends|include|from|import)\s+['\"]([^'\"]+)['\"]")
_SHELL_SCRIPTS = "partials/shared/layout_scripts.html"


class Trouble(NamedTuple):
    rule: str
    line: int
    text: str


def is_hot(path: str) -> bool:
    """직원이 화면을 열 때마다 지나는 새 코드인가."""
    return bool(_HOT_PYTHON.match(path)) or (path.startswith("frontend/") and path.endswith(".ts"))


def reads_in_batches(path: str, line: str) -> bool:
    """새 코드에서, 묶음으로 나눠 읽는 되풀이의 첫 줄인가."""
    return is_hot(path) and bool(_BATCHES.match(line))


def script_troubles(root: Path, path: str) -> list[Trouble]:
    """화면을 열 때마다 다시 도는 스크립트에서, 걸어 놓고 떼지 않는 이벤트와 끄지 않는 되풀이."""
    if path not in replayed_scripts(root):
        return []
    text = (root / path).read_text(encoding="utf-8")
    lines = text.splitlines()
    spots = [(LISTENER, at) for at in _listeners_left_on(text)]
    if "clearInterval" not in text:
        spots += [(POLLING, found.start()) for found in _INTERVAL.finditer(text)]
    troubles = [Trouble(rule, line, lines[line - 1]) for rule, at in spots for line in [text.count("\n", 0, at) + 1]]
    return [each for each in troubles if "// perf-ok" not in each.text and not _COMMENT.match(each.text)]


def _listeners_left_on(text: str) -> Iterator[int]:
    for found in _LISTEN.finditer(text):
        arguments = _arguments(text, found.end())
        head = _CALL_HEAD.match(arguments + ")")
        taken_off = head and re.search(
            rf"\b{re.escape(found[1])}\.removeEventListener\s*\(\s*{re.escape(head[1])}\s*,\s*{re.escape(head[2])}\s*[,)]", text
        )
        if not taken_off and not _ENDS_ALONE.search(arguments):
            yield found.start()


def _arguments(text: str, start: int) -> str:
    """여는 괄호 바로 뒤에서 짝이 맞는 닫는 괄호까지."""
    depth = 1
    for at in range(start, len(text)):
        depth += {"(": 1, ")": -1}.get(text[at], 0)
        if depth == 0:
            return text[start:at]
    return text[start:]


@lru_cache(maxsize=4)
def replayed_scripts(root: Path) -> frozenset[str]:
    """셸이 화면을 갈아 끼울 때마다 다시 도는 ``frontend/`` 파일."""
    pages = _Pages(root)
    waiting = [
        table.parent / source
        for table in sorted((root / "frontend").glob("*/entries.json"))
        for name, source in json.loads(table.read_text(encoding="utf-8")).get("screens", {}).items()
        if pages.swap_in(f"dist/{name}.js")
    ]
    seen: set[Path] = set()
    while waiting:
        file = waiting.pop().resolve()
        if file in seen or not file.is_file():
            continue
        seen.add(file)
        for name in _IMPORT.findall(file.read_text(encoding="utf-8")):
            waiting += [file.parent / f"{name}.ts", file.parent / name / "index.ts"]
    return frozenset(file.relative_to(root.resolve()).as_posix() for file in seen)


class _Pages:
    """템플릿끼리 누가 누구를 담는지."""

    def __init__(self, root: Path) -> None:
        folder = root / "templates"
        self.texts = {file.relative_to(folder).as_posix(): file.read_text(encoding="utf-8") for file in folder.rglob("*.html")}
        self.holders: dict[str, set[str]] = {}
        for page, text in self.texts.items():
            for how, other in _USES.findall(text):
                inner, outer = (page, other) if how == "extends" else (other, page)
                self.holders.setdefault(inner, set()).add(outer)

    def swap_in(self, script: str) -> bool:
        """이 스크립트를 싣는 화면이 셸 안에서 갈아 끼워지는가. 어느 템플릿에도 없으면 그렇다고 보고 살핀다."""
        pages = [page for page, text in self.texts.items() if script in text]
        return not pages or any(not self._stands_alone(top) for page in pages for top in self._tops(page))

    def _tops(self, page: str) -> set[str]:
        seen, waiting = {page}, [page]
        while waiting:
            more = self.holders.get(waiting.pop(), set()) - seen
            seen |= more
            waiting += more
        return {each for each in seen if not self.holders.get(each)}

    def _stands_alone(self, page: str) -> bool:
        text = self.texts.get(page, "")
        return "<html" in text and _SHELL_SCRIPTS not in text
