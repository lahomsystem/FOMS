"""새 지도 템플릿이 옛 템플릿과 같은 화면을 그리는지 본다.

뼈대(태그 차례 · 글자 · id · name · value 들)와 함께 숨겨 둔 칸, 누름, 싣는 파일, 미리 받는 스크립트, 모양을 저마다 견준다.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from bs4 import BeautifulSoup
from flask import render_template

from foms.areas.site_map.routes import page
from tests.support.page_bones import bones
from tests.support.session_login import login_new_user

ROOT = Path(__file__).resolve().parents[2]
OLD, NEW = "measurement/map_view.html", "site_map/page.html"
STYLES = ROOT / "frontend/site_map"
#: 옛 onclick 과 새 단추 표시.
PRESSES = {"loadMap()": "reload", "resetMapFilters()": "reset", "closeMap()": "close",
           "clearGeocodePoll()": "stop-poll", "closeOrderDetail()": "close-detail"}
#: dist/site-map.js 와 dist/site-map.css 에 들어간 옛 파일.
BUNDLED = ("map-view-kakao.js", "map-mobile-sheet.js", "map-urgent-bridge.js", "map-mobile.css")


@pytest.fixture
def drawn(client, monkeypatch) -> tuple[BeautifulSoup, BeautifulSoup, str, str]:
    """새 주소가 넘긴 값 그대로 옛 템플릿과 새 템플릿을 그린다."""
    pages: list[str] = []

    def _both(template: str, **context) -> str:
        assert template == NEW
        pages.extend(render_template(name, **context) for name in (OLD, NEW))
        return pages[1]

    login_new_user(client, "qa_map", "STAFF")
    monkeypatch.setattr(page, "KAKAO_JS_API_KEY", "test-key")
    monkeypatch.setattr(page, "render_template", _both)
    monkeypatch.setitem(client.application.view_functions, "erp_map.map_view", page.map_view)
    assert client.get("/map_view").status_code == 200
    was, now = pages
    return BeautifulSoup(was, "html.parser"), BeautifulSoup(now, "html.parser"), was, now


def test_page_has_the_same_bones(drawn):
    _, _, was, now = drawn
    # 예시로 적은 담당자 이름은 지어낸 이름으로 바꿨다.
    assert bones(now, unseen=("placeholder",)) == bones(was, unseen=("placeholder",))


def test_same_parts_start_hidden(drawn):
    was, now, _, _ = drawn
    hidden = [tag["id"] for tag in was.select('[style*="display: none"]')]
    assert len(hidden) == 10
    assert [tag["id"] for tag in now.select(".map-hidden")] == hidden
    assert not now.select("[style]")


def test_same_buttons_do_the_same_work(drawn):
    was, now, _, _ = drawn
    presses = [PRESSES[tag["onclick"]] for tag in was.select("[onclick]")]
    assert presses and [tag["data-map-action"] for tag in now.select("[data-map-action]")] == presses
    assert now.select_one("#map-content")["data-kakao-js-key"] == "test-key"


def test_same_files_are_loaded_in_the_same_order(drawn):
    was, now, _, _ = drawn

    def _files(document: BeautifulSoup) -> list[str]:
        found = [tag.get("src") or tag["href"] for tag in document.select("script[src], link[href]")]
        return [name for name in found if not any(gone in name for gone in (*BUNDLED, "dist/site-map"))]

    assert _files(now) == _files(was)
    assert all(tag.has_attr("defer") for tag in now.select("body script"))


def test_early_request_script_is_the_same(drawn):
    _, _, was, now = drawn

    def _early(html: str) -> list[str]:
        script = next(text for text in re.findall(r"<script>(.*?)</script>", html, re.S) if "__FOMS_MAP_EARLY" in text)
        return [line.strip() for line in script.splitlines() if line.strip() and not line.strip().startswith("//")]

    assert _early(now) == _early(was)


def _rules(css: str) -> list[str]:
    """설명글과 빈칸을 뺀 모양. 나온 차례를 지킨다."""
    plain = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [" ".join(line.split()) for line in plain.replace("}", "}\n").splitlines() if line.strip()]


def _whole(path: Path) -> str:
    """@import 한 파일을 그 자리에 펼친다."""
    return re.sub(r"@import '([^']+)';", lambda found: _whole(path.parent / found[1]), path.read_text(encoding="utf-8"))


def test_same_style_rules_in_the_same_order():
    old = (ROOT / "templates" / OLD).read_text(encoding="utf-8")
    inline = re.search(r"<style>(.*?)</style>", old, re.S)[1]
    phone = (ROOT / "static/css/measurement/map-mobile.css").read_text(encoding="utf-8")
    added = _rules((STYLES / "css/added.css").read_text(encoding="utf-8"))
    gate = next(line for line in _rules(phone) if line.startswith("@media")).split("{")[0]
    # 휴대폰 모양은 길어서 두 파일로 나눴다. 같은 화면 폭 조건을 닫았다가 바로 다시 여는 자리는 이어서 본다.
    now = " ".join(_rules(_whole(STYLES / "main.css")))
    assert now.count(f"}} {gate}{{ ") == 2
    head, first, second = now.split(f"{gate}{{ ")
    joined = f"{head}{gate}{{ {first.removesuffix('} ')}{second}"
    assert joined == " ".join(_rules(inline + "\n" + phone) + added)
