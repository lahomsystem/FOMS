"""주문 목록 화면의 모양을 CSS 파일로 꺼낸 뒤에도 옛것과 같은 화면을 그리는지 본다."""

from __future__ import annotations

import base64
import mimetypes
import os
import re
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable
from urllib.parse import urlsplit

import pytest
from flask import render_template

from app import app
from tests.support.asset_urls import hashed_asset_ref

ROOT = Path(__file__).resolve().parents[3]
PAGE = ROOT / "frontend/order_list/page"
PIECES = ["toolbar.css", "table.css", "columns.css", "long-text.css"]
OLD_SCRIPT = "__FOMS_ORDERS_INDEX_BOUND"
OLD_GLOBAL = "08-order-list-page.css"
#: 새 화면은 로고를 내용 번호가 붙은 주소로 부른다
LOGO = "images/lahom-logo.png"
#: 바깥 부트스트랩을 담아 둔 선반이 없는 컴퓨터에서는, 새 화면이 부트스트랩에서 빌려 쓰는 숨김 규칙만 대신 준다.
BORROWED_RULE = ".d-none { display: none !important; }"
IMAGE = re.compile(r'src="/(static/[^"?]+\.(?:png|webp|jpg|svg))[^"]*"')
STATUS = {"RECEIVED": "접수", "ON_HOLD": "보류", "AS_RECEIVED": "AS 접수", "REGIONAL_MEASURED": "지방 실측",
          "COMPLETED": "완료"}

Event = tuple[str, str, tuple[tuple[str, str], ...]]


class _Page(HTMLParser):
    """태그 · 속성 · 글을 차례대로 적는다. <style> 덩이와 빈칸만 있는 글은 뺀다."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[Event] = []
        self.styles = 0
        self._in_style = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "style":
            self.styles += 1
            self._in_style = True
        else:
            # class 안의 줄바꿈과 들여쓰기는 뜻이 없어 한 칸으로 줄인다.
            self.events.append(("열기", tag, tuple(
                (name, " ".join((value or "").split()) if name == "class" else value or "") for name, value in attrs)))

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self._in_style = False
        else:
            self.events.append(("닫기", tag, ()))

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if text and not self._in_style:
            self.events.append(("글", text, ()))


def _parse(html: str) -> _Page:
    page = _Page()
    page.feed(html)
    return page


def _is_own_css(event: Event) -> bool:
    return event[1] == "link" and "dist/order-list.css" in dict(event[2]).get("href", "")


def _is_own_script(event: Event) -> bool:
    return event[0] == "열기" and event[1] == "script" and "dist/order-list.js" in dict(event[2]).get("src", "")


def without_own_files(events: list[Event]) -> list[Event]:
    """새 화면이 싣는 제 CSS 와 제 스크립트(여닫는 태그 둘)만 뺀다."""
    kept: list[Event] = []
    closing = False
    for event in events:
        if closing:
            assert event == ("닫기", "script", ())
            closing = False
        elif _is_own_script(event):
            closing = True
        elif not _is_own_css(event):
            kept.append(event)
    return kept


TRASH_QUESTION = "이 주문을 휴지통으로 이동하시겠습니까?"
# 화면에 적혀 있던 모양과 묻는 말 가운데 옮긴 것 전부다. (태그, 옛 속성) → 새 속성
MOVED: dict[tuple[str, str, str], tuple[str, str] | None] = {
    ("form", "style", "display: none;"): ("class", "d-none"),
    ("div", "style", "display: none;"): None,
    ("button", "style", "font-size: 0.6rem; line-height: 1; width: 18px; height: 18px;"): None,
    ("button", "style", "padding: 2px 6px; font-size: 0.75rem;"): None,
    ("pre", "style", "white-space: pre-wrap; word-break: break-all; margin-bottom: 0;"): ("class", "options-plain-text"),
    ("i", "class", "fas fa-map-marker-alt text-warning ms-1"):
        ("class", "fas fa-map-marker-alt text-warning ms-1 order-list-region-mark"),
    ("i", "style", "font-size: 0.8em;"): None,
    ("img", "class", "erp-lahom-logo ms-1"): ("class", "order-list-brand-logo ms-1"),
    ("img", "src", f"/static/{LOGO}"): ("src", f"/static/{hashed_asset_ref(LOGO)}"),
    ("button", "onclick", f"return confirm('{TRASH_QUESTION}');"): ("data-ask-first", TRASH_QUESTION),
}


def _waits_for_script(attrs: dict[str, str]) -> bool:
    """스크립트가 실려야 보내는 단추가 되는 둘. 그 전에는 눌러도 묻지 않고 보내는 일이 없다."""
    return attrs.get("id") == "bulk-action-btn" or "data-foms-delete-reason" in attrs


def _is_moved_place(tag: str, attrs: dict[str, str]) -> bool:
    if tag in ("form", "div"):
        return attrs.get("id") == "main-filter-form" or attrs.get("class") in ("options-full-content", "notes-full-content")
    return True


def _without_old_script(events: list[Event]) -> list[Event]:
    """옛 화면에 적혀 있던 스크립트 한 덩이를 뺀다. 새 화면에서는 frontend/order_list/page 가 그 일을 한다."""
    [at] = [at for at, (kind, text, _) in enumerate(events) if kind == "글" and OLD_SCRIPT in text]
    assert (events[at - 1], events[at + 1]) == (("열기", "script", ()), ("닫기", "script", ()))
    return events[:at - 1] + events[at + 2:]


def moved(events: list[Event]) -> list[Event]:
    """옛 화면의 태그를 새 화면에 있어야 할 꼴로 바꾼다. 속성의 순서는 보지 않는다."""
    answer: list[Event] = []
    for kind, name, attrs in _without_old_script(events):
        if kind == "열기" and _is_moved_place(name, dict(attrs)):
            attrs = tuple(new for old in attrs if (new := MOVED.get((name, *old), old)) is not None)
        if kind == "열기" and _waits_for_script(dict(attrs)):
            attrs = tuple(("type", "button") if old == ("type", "submit") else old for old in attrs)
        answer.append((kind, name, tuple(sorted(attrs))))
    return answer


def in_any_order(events: list[Event]) -> list[Event]:
    return [(kind, name, tuple(sorted(attrs))) for kind, name, attrs in events]


def _order(number: int, **values: Any) -> SimpleNamespace:
    base = dict(id=number, received_date="2026-01-02", received_time="10:30", customer_name="홍길동",
                phone="010-0000-0000", address="서울시 어딘가 1길 2", product="붙박이장", options="", notes="",
                status="RECEIVED", payment_amount=1200000, measurement_date="2026-01-05", measurement_time="14:00",
                scheduled_date="2026-01-20", manager_name="김철수", happy_call="", is_regional=False,
                orderer_name="", channel_source=None, partner_name=None, structured_data={})
    return SimpleNamespace(**{**base, **values})


ORDERS = [
    _order(1, options='{"product_name": "옷장", "color": "흰색", "misc": "서랍"}', notes="문 앞에 놓아 주세요. " * 8,
           happy_call="부재"),
    _order(2, options='{"online_options_summary": "색상: 흰색\\n폭: 1200", "option_type": "direct"}',
           customer_name="[복사: 원본 #1] 이영희", notes="짧은 비고", status="ON_HOLD"),
    _order(3, options="아주 긴 옵션 글 " * 9, address="경기도 어딘가 긴 주소 " * 12, is_regional=True,
           orderer_name="라홈", status="AS_RECEIVED", channel_source="NAVER"),
    _order(4, options="짧은 옵션", status="REGIONAL_MEASURED", payment_amount=None, happy_call="콜백"),
]


def _draw(template: str, parent: str, orders: list[SimpleNamespace]) -> str:
    with app.test_request_context("/"):
        html = render_template(
            template, parent_template=parent, orders=orders, STATUS=STATUS, ALL_STATUS=STATUS,
            BULK_ACTION_STATUS=STATUS, status_list=STATUS, active_column_filters={"id": "1"}, naver_triage_pending=3,
            current_status=None, current_region=None, search_query="", page=1, per_page=100, total_orders=len(orders))
    return re.sub(r'(name="csrf-token" content=")[^"]*', r"\1", html)


@pytest.mark.parametrize("parent", ["orders/layout.html", "orders/gnav_swap_shell.html"])
@pytest.mark.parametrize("orders", [ORDERS, []], ids=["주문 있음", "비었음"])
def test_the_list_page_draws_the_same(parent: str, orders: list[SimpleNamespace]) -> None:
    old = _parse(_draw("orders/index.html", parent, orders))
    new = _parse(_draw("order_list/index.html", parent, orders))
    assert in_any_order(without_own_files(new.events)) == moved(old.events)
    assert sum(map(_is_own_css, new.events)) == 1
    assert sum(map(_is_own_script, new.events)) == 1
    assert new.styles == old.styles - 1


def _rules(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (PAGE / name).read_text(encoding="utf-8"), flags=re.S)


#: 스크립트가 너비를 재고 끄는 동안 body 에 붙이는 이름이라 목록 안으로 좁힐 수 없다. 다른 화면은 쓰지 않는 이름이다.
ON_BODY = ("body.resizing", ".order-list-region-mark")


@pytest.mark.parametrize("name", PIECES)
def test_no_rule_reaches_other_pages(name: str) -> None:
    """다른 화면으로 옮겨 가도 이 CSS 는 남아 있다. 규칙마다 주문 목록 안에서만 듣게 막아 둔다."""
    heads = [head.strip() for head in re.findall(r"([^{}]+)\{", _rules(name)) if not head.strip().startswith("@")]
    assert heads
    loose = [one.strip() for head in heads for one in re.split(r",(?![^(]*\))", head)
             if ".order-list-container" not in one and one.strip() not in ON_BODY]
    assert loose == []


SNAPSHOT = """() => [document.body, ...document.querySelectorAll('.order-list-container, .order-list-container *')]
  .filter(e => !['SCRIPT', 'STYLE', 'LINK', 'TEMPLATE', 'OPTION'].includes(e.tagName))
  .flatMap(e => ['', '::before', '::after'].map(part => {
    const look = getComputedStyle(e, part || null), box = e.getBoundingClientRect();
    if (part && ['none', 'normal'].includes(look.content)) return '';
    const names = String(e.className).trim().replace(/\\s+/g, ' ').replace('order-list-brand-logo', 'erp-lahom-logo')
      .replace(/ order-list-region-mark$|^options-plain-text$|^d-none$/, '');
    return [e.tagName, e.id, names, part, box.x, box.y, box.width, box.height,
      ...[...look].filter(p => !p.startsWith('--')).map(p => p + ':' + look.getPropertyValue(p))].join('|');
  }))"""
FINISH = "() => document.getAnimations().forEach(a => { try { a.finish(); } catch { a.cancel(); } })"
OPEN_LONG_TEXT = """() => document.querySelectorAll('.options-cell, .notes-cell').forEach(cell => {
  const full = cell.querySelector('.options-full-content, .notes-full-content');
  if (!full) return;
  cell.querySelector('.options-summary, .notes-summary').style.display = 'none';
  full.style.display = 'block';
  cell.classList.add('expanded');
})"""
PICK_ROWS = """() => {
  document.querySelectorAll('tbody tr:nth-child(odd)').forEach(row => row.classList.add('selected'));
  document.body.classList.add('resizing');
}"""


Keep = Callable[[str], None]


def _walk(page: Any, keep: Keep) -> None:
    keep("처음")
    page.evaluate(OPEN_LONG_TEXT)
    keep("긴 글을 펼침")
    page.evaluate(PICK_ROWS)
    keep("줄을 고르고 열 너비를 끄는 중")
    for spot in ("tbody tr:nth-child(1) td.th-id", "tbody tr:nth-child(2) td.th-id", "#toggle-all-notes",
                 "tbody .toggle-options"):
        target = page.locator(spot).first
        if target.is_visible():
            target.hover(force=True)
            keep(f"마우스를 올림 {spot}")


def _with_images(html: str) -> str:
    """그림을 주소가 아니라 내용으로 넣는다. 고객명 열은 스크립트가 도는 순간 그림이 와 있느냐에 따라 너비가 달라져서,
    파일이 오는 때에 맡기면 옛것과 새것이 어쩌다 달라진다."""
    def inside(found: re.Match[str]) -> str:
        file = ROOT / found.group(1)
        return f'src="data:{mimetypes.guess_type(file.name)[0]};base64,{base64.b64encode(file.read_bytes()).decode()}"'

    return IMAGE.sub(inside, html)


def _looks(browser: Any, html: str, width: int, motion: str, *, with_old_global: bool, own_script: str = "",
           walk: Callable[[Any, Keep], None] = _walk) -> dict[str, list[str]]:
    shelf = Path(os.environ.get("FOMS_CDN_SHELF") or "/nowhere")
    own_css = "\n".join((PAGE / name).read_text(encoding="utf-8") for name in PIECES)
    html = _with_images(html)
    if not (shelf / "cdn.jsdelivr.net").is_dir():
        html = html.replace("</head>", f"<style>{BORROWED_RULE}</style></head>", 1)

    def answer(route: Any) -> None:
        url = urlsplit(route.request.url)
        file = ROOT / url.path.lstrip("/") if url.hostname == "list.test" else shelf / str(url.hostname) / url.path[1:]
        if url.path == "/":
            route.fulfill(body=html, content_type="text/html; charset=utf-8")
        elif url.path.endswith("dist/order-list.css"):
            route.fulfill(body=own_css, content_type="text/css; charset=utf-8")
        elif own_script and url.path.endswith("dist/order-list.js"):
            route.fulfill(body=own_script, content_type="text/javascript; charset=utf-8")
        elif file.name == OLD_GLOBAL and not with_old_global:
            route.fulfill(body="", content_type="text/css")
        elif file.suffix != ".js" and file.is_file():
            route.fulfill(body=file.read_bytes(), content_type=mimetypes.guess_type(file.name)[0] or "font/woff2",
                          headers={"access-control-allow-origin": "*"})
        else:
            route.abort()

    context = browser.new_context(viewport={"width": width, "height": 900}, reduced_motion=motion)
    page = context.new_page()
    page.route("**/*", answer)
    page.goto("http://list.test/")
    page.evaluate("document.fonts.ready")
    seen: dict[str, list[str]] = {}

    def keep(name: str) -> None:
        page.evaluate(FINISH)
        seen[name] = page.evaluate(SNAPSHOT)

    walk(page, keep)
    context.close()
    return seen


@pytest.mark.parametrize(("width", "motion"), [(1440, "no-preference"), (390, "no-preference"), (1440, "reduce")])
def test_the_list_page_looks_the_same_in_a_browser(width: int, motion: str) -> None:
    """옛 전역 CSS 를 나중에 빼도 모양이 그대로여야 해서, 새 화면은 그것이 있을 때와 없을 때를 모두 본다."""
    sync_api = pytest.importorskip("playwright.sync_api")
    old_html = re.sub(r"<script\b.*?</script>", "", _draw("orders/index.html", "orders/layout.html", ORDERS), flags=re.S)
    new_html = re.sub(r"<script\b.*?</script>", "", _draw("order_list/index.html", "orders/layout.html", ORDERS),
                      flags=re.S)
    with sync_api.sync_playwright() as play:
        try:
            browser = play.chromium.launch()
        except sync_api.Error:
            pytest.skip("크로미움이 없다")
        old = _looks(browser, old_html, width, motion, with_old_global=True)
        for with_old_global in (True, False):
            new = _looks(browser, new_html, width, motion, with_old_global=with_old_global)
            for scene, before in old.items():
                assert len(before) > 100
                different = [(a, b) for a, b in zip(before, new[scene], strict=True) if a != b]
                assert not different, (scene, with_old_global, _first(different[0]))


def _first(pair: tuple[str, str]) -> list[tuple[str, str]]:
    return [(a, b) for a, b in zip(pair[0].split("|"), pair[1].split("|")) if a != b][:5]
