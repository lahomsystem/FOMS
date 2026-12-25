"""템플릿을 옮기는 도구와 견주는 도구를 시험할 작은 저장소. 임시 폴더에 만든다."""
from __future__ import annotations

import json
import random
import re
from collections.abc import Iterator
from pathlib import Path

from tools.qa import move_template, same_template
from tools.qa.code_tree import Tree
from tools.qa.template_table import read_templates
from tools.qa.template_tree import ENV

OLD, NEW, ROWS = "templates/orders/board.html", "templates/board/page.html", "templates/board/_rows.html"

#: 옛 템플릿 한 벌. 줄마다 도구가 틀리기 쉬운 것을 하나씩 넣었다.
FILES = {
    "templates/base.html": "<html>{% block head %}{% endblock %}<body>{% block content %}{% endblock %}</body></html>\n",
    "templates/partials/pager.html": "<nav>{{ page }} / {{ pages }}</nav>\n",
    "templates/macros.html": "{% macro money(n) %}{{ n }}원{% endmacro %}\n",
    OLD: """{% extends 'base.html' %}
{% from 'macros.html' import money %}
{% block head %}
<link rel="stylesheet" href="{{ asset_url('css/board.css') }}">
<link rel="stylesheet" href="{{ url_for('static', filename='css/board-more.css') }}">
{% endblock %}
{% block content %}
{% set tone = 'warm' %}
<ul class="board" data-tone="{{ tone }}">
  {% for order in orders %}
  <li class="row {% if order.late %}is-late{% endif %}" data-id="{{ order.id }}">
    <b>{{ order.title|upper }}</b> <i>{{ money(order.price) }}</i>
    {% if order.count > 3 and not order.done %}
    <em title="많음">{{ order.count }}개</em>
    {% elif order.done %}
    <em>끝남</em>
    {% endif %}
  </li>
  {% endfor %}
</ul>
{% include 'partials/pager.html' %}
<script src="{{ asset_url('js/board.js') }}" defer></script>
{% endblock %}
""",
}
MOVES = {NEW: {"about": "현황판 화면.", "from": [OLD]}, ROWS: {"about": "주문 줄.", "from": [f"{OLD}:11-18"]}}
ASSETS = {"css/board.css": "dist/board.css", "css/board-more.css": "dist/board.css", "js/board.js": "dist/board.js"}


def build(root: Path, table: dict[str, object] | None = None, files: dict[str, str] | None = None, ending: str = "\n") -> Path:
    """작은 저장소와 표를 만들고 표의 경로를 준다."""
    for name, text in {**FILES, **(files or {})}.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(text.replace("\n", ending).encode("utf-8"))
    where = root / "table.json"
    where.write_text(json.dumps({"moves": MOVES, **(table or {})}, ensure_ascii=False), encoding="utf-8")
    return where


def moved(root: Path, table: dict[str, object] | None = None, files: dict[str, str] | None = None, ending: str = "\n") -> Path:
    """옮기는 도구로 옮긴 저장소의 표."""
    where = build(root, table, files, ending)
    assert move_template.main([str(where), "--write"], root) == 0
    return where


def verdicts(root: Path, table: Path) -> dict[str, str]:
    tree = Tree(root)
    return {result.new: result.verdict for result in same_template.Judge(read_templates(table, tree), tree, tree).results()}


def refusal(root: Path, old: str, first: int, last: int, files: dict[str, str] | None = None) -> list[str]:
    """``old`` 를 옮기면서 그 줄 범위를 떼려 할 때 도구가 말하는 까닭."""
    table = {"moves": {"templates/new/page.html": {"from": ["templates/old.html"]},
                       "templates/new/_part.html": {"from": [f"templates/old.html:{first}-{last}"]}}}
    where = build(root, table, {**(files or {}), "templates/old.html": old})
    tree = Tree(root)
    mover = move_template.Mover(read_templates(where, tree), tree)
    return [line for new in mover.build() for line in new.wrong]


_JINJA = re.compile(r"\{#.*?#\}|\{%.*?%\}|\{\{.*?\}\}", re.S)
_SWAPS = ((" and ", " or "), (" == ", " != "), (" != ", " == "), (" > ", " >= "), (" not in ", " in "), ("|length", "|count + 1"),
          ("true", "false"), ("loop.first", "loop.last"), ("|safe", "|e"), ("|tojson", ""))


def _spots(text: str) -> Iterator[tuple[str, int, int, str]]:
    """틀리게 고칠 자리: (무엇을, 처음, 끝, 바꿀 글)."""
    comments = [match.span() for match in re.finditer(r"\{#.*?#\}|<!--.*?-->", text, re.S)]
    for tag in re.finditer(r"<[a-zA-Z][^<>]*>", text):
        for attr in re.finditer(r"""\s[\w:-]+=("[^"{}]*"|'[^'{}]*')""", tag[0]):
            yield "속성 빼기", tag.start() + attr.start(), tag.start() + attr.end(), ""
            yield "속성 값 바꾸기", tag.start() + attr.end() - 1, tag.start() + attr.end() - 1, "x"
    for found in _JINJA.finditer(text):
        if found[0].startswith("{#") or any(start <= found.start() < end for start, end in comments):
            continue
        if head := re.match(r"\{%-?\s*(?:el)?if\s+(.*?)\s*-?%\}", found[0], re.S):
            yield "조건 뒤집기", found.start() + head.start(1), found.start() + head.end(1), f"not ({head[1]})"
        for old, new in _SWAPS:
            if (at := found[0].find(old)) >= 0:
                yield "값 바꾸기", found.start() + at, found.start() + at + len(old), new
        if name := re.search(r"\.(\w+)", found[0]):
            yield "읽는 이름 바꾸기", found.start() + name.end(), found.start() + name.end(), "_x"
        if found[0].startswith("{{"):
            yield "값 빼기", found.start(), found.end(), ""
    lines = text.splitlines(keepends=True)
    at = 0
    for number, line in enumerate(lines):
        after = lines[number + 1] if number + 1 < len(lines) else ""
        inside = any(start < at + len(line) and at < end for start, end in comments)
        if line.strip() and not inside:
            yield "줄 빼기", at, at + len(line), ""
            yield "줄 겹치기", at, at, line
            if after.strip() and after.strip() != line.strip():
                yield "차례 바꾸기", at, at + len(line) + len(after), after + line
        at += len(line)


def wrong_copies(text: str, count: int, seed: int) -> Iterator[tuple[str, int, str]]:
    """일부러 틀리게 고친 사본 ``count`` 개쯤: (무엇을, 몇 번째 줄, 틀린 글). 종류마다 고르게 고르고, 읽을 수 없게 된 것은 뺀다."""
    kinds: dict[str, list[tuple[int, int, str]]] = {}
    for kind, start, end, new in _spots(text):
        kinds.setdefault(kind, []).append((start, end, new))
    dice = random.Random(seed)
    for kind, spots in sorted(kinds.items()):
        good = 0
        for start, end, new in dice.sample(spots, len(spots)):
            if good >= max(1, count // len(kinds)):
                break
            copy = text[:start] + new + text[end:]
            try:
                ENV.parse(copy)
            except Exception:  # noqa: BLE001 - 구문이 깨진 사본은 누구나 잡으니 세지 않는다
                continue
            good += 1
            yield kind, text.count("\n", 0, start) + 1, copy
