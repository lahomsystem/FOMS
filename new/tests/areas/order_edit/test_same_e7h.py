"""견적서 탭의 템플릿과 스타일이 옛것과 같은지 본다."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from flask import render_template

from app import app
from tests.support.asset_urls import with_logo_hashes

ROOT = Path(__file__).resolve().parents[3]
OLD = "orders/partials/estimate_pane.html"
NEW = "order_edit/estimate/estimate_pane.html"
SHEETS = ("frame", "sheet", "items", "pay")

Event = tuple[str, str, tuple[tuple[str, str], ...]]


class _Page(HTMLParser):
    """태그 · 속성 · 글을 차례대로 적는다. 빈칸만 있는 글은 뺀다."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[Event] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.events.append(("열기", tag, tuple((name, value or "") for name, value in attrs)))

    def handle_endtag(self, tag: str) -> None:
        self.events.append(("닫기", tag, ()))

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text:
            self.events.append(("글", text, ()))


def _events(html: str) -> list[Event]:
    page = _Page()
    page.feed(html)
    return page.events


def _draw(name: str) -> str:
    with app.test_request_context("/edit/1"):
        return render_template(name)


def _old_without_moved(html: str) -> str:
    """스크립트와 스타일 파일로 옮긴 두 자리를 빼고, 로고 주소에 내용 번호를 붙인 옛 화면."""
    without_style, styles = re.subn(r"<style>.*?</style>", "", html, flags=re.S)
    plain, handlers = re.subn(r"""\s+onerror="this\.classList\.add\('erp-est-hidden'\)\"""", "", without_style)
    assert (styles, handlers) == (1, 1)
    return with_logo_hashes(plain)


def test_pane_draws_the_same() -> None:
    assert _events(_draw(NEW)) == _events(_old_without_moved(_draw(OLD)))


Rule = tuple[str, str, tuple[str, ...]]


def _rules(css: str) -> list[Rule]:
    """규칙을 (화면 너비 조건, 선택자, 줄들) 로 편다. 이 화면의 스타일에는 @media 한 겹만 있다."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found: list[Rule] = []
    media = ""
    for head, end in re.findall(r"([^{}]*)([{}])", css):
        head = " ".join(head.split())
        if end == "{" and head.startswith("@media"):
            media = head
        elif end == "{":
            found.append((media, head, ()))
        elif head:
            lines = tuple(line.strip() for line in head.split(";") if line.strip())
            found[-1] = (*found[-1][:2], lines)
        else:
            media = ""
    return found


#: `!important` 없이도 이기므로 뗀 규칙. 복제본은 종이 규칙(.erp-est-doc)을 이기도록 이름을 하나 더 적었다.
RENAMED = {".erp-est-export-clone": ".erp-est-doc.erp-est-export-clone"}
#: 같은 일을 하는 규칙이 맨 위에 있어 뺀 것.
DROPPED = (".erp-est-viewport.erp-est-hidden",)


def _plain(rule: Rule) -> Rule:
    media, name, lines = rule
    return media, RENAMED.get(name, name), tuple(line.replace(" !important", "") for line in lines)


def test_styles_keep_every_rule() -> None:
    old = (ROOT / "templates" / OLD).read_text(encoding="utf-8")
    style = re.search(r"<style>(.*?)</style>", old, flags=re.S)
    assert style
    before = [_plain(rule) for rule in _rules(style[1]) if rule[1] not in DROPPED]
    text = "\n".join((ROOT / f"frontend/order_edit/estimate/estimate-{name}.css").read_text(encoding="utf-8") for name in SHEETS)
    after = [_plain(rule) for rule in _rules(text)]
    assert len(before) > 80
    assert sorted(after) == sorted(before)
    assert re.findall(r"([^{}\n]+) \{[^{}]*!important", re.sub(r"/\*.*?\*/", "", text)) == [".erp-est-hidden"]


@pytest.mark.parametrize("name", [OLD, NEW])
def test_logo_comes_first_from_the_main_brand(name: str) -> None:
    logo = next(dict(attrs) for kind, tag, attrs in _events(_draw(name)) if dict(attrs).get("id") == "est-logo-img")
    assert logo["src"] == logo["data-lahom-src"]
    assert logo["data-haud-src"] != logo["data-lahom-src"]
