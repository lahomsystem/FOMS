"""AS 화면의 새 CSS 가 옛 CSS 와 같은 모양을 내는지 진짜 크롬으로 잰다.

옛 화면과 새 화면을 같은 값으로 그려 크롬에 띄우고, 요소마다 계산된 모양을 모두 견준다. 가만히 있을 때뿐 아니라
마우스를 올렸을 때 · 누를 때 · 켜졌을 때도 본다. 스크립트는 돌리지 않는다. 크롬이 없는 곳에서는 건너뛴다.
"""

from __future__ import annotations

import mimetypes
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from flask import render_template, template_rendered

from foms.core.company import current_company
from tests.areas.as_board.test_screens_same import NEW_NAMES, _open

sync_api = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[3]
HOST = "http://as.test"
SIZES = {
    "마우스 PC": {"viewport": {"width": 1440, "height": 900}},
    "태블릿": {"viewport": {"width": 1194, "height": 834}, "has_touch": True, "is_mobile": True},
    "태블릿 세로": {"viewport": {"width": 834, "height": 1194}, "has_touch": True, "is_mobile": True},
    "휴대폰": {"viewport": {"width": 390, "height": 844}, "has_touch": True, "is_mobile": True},
}
#: 크롬이 한꺼번에 흉내 낼 수 없는 상태는 같은 무게의 클래스로 바꿔 모든 요소에 붙인다.
STATES = {
    "가만히": "",
    "올렸을 때": "qa-hover",
    "누를 때": "qa-hover qa-active",
    "글을 넣을 때": "qa-focus qa-focus-visible qa-focus-within",
    "켜졌을 때": "active is-active is-on is-open show",
}
STATE_RULE = re.compile(r":(hover|active|focus-visible|focus-within|focus)(?![\w-])")
READ_LOOKS = """
(added) => {
  const all = [...document.body.querySelectorAll('*')].filter((el) => !['SCRIPT', 'LINK', 'STYLE'].includes(el.tagName));
  const names = added.split(' ').filter(Boolean);
  all.forEach((el) => names.forEach((name) => { if (!el.classList.contains(name)) { el.classList.add(name); (el.qaAdded ||= []).push(name); } }));
  const read = (el, part) => {
    const style = getComputedStyle(el, part);
    if (part && style.content === 'none') return '';
    return [...style].map((name) => `${name}:${style.getPropertyValue(name)}`).join('\\n');
  };
  const looks = all.map((el) => [
    `${el.tagName.toLowerCase()}#${el.id}.${el.getAttribute('class') || ''}`, read(el, null), read(el, '::before'), read(el, '::after'),
  ]);
  all.forEach((el) => { (el.qaAdded || []).forEach((name) => el.classList.remove(name)); delete el.qaAdded; });
  return looks;
}
"""


def _bundle() -> str:
    """새 묶음의 CSS 를 빌드하지 않고 싣는 차례대로 이어 준다."""
    folder = ROOT / "frontend/as_board"
    names = re.findall(r"@import\s+['\"](.+?)['\"]", (folder / "main.css").read_text(encoding="utf-8"))
    assert len(names) > 10, "묶음에 CSS 가 없습니다"
    return "\n".join((folder / name).read_text(encoding="utf-8") for name in names)


def _serve(pages: dict[str, str], missing: set[str]):
    def answer(route) -> None:
        path = urlsplit(route.request.url).path
        if not route.request.url.startswith(HOST):
            route.abort()
            return
        if path in pages:
            route.fulfill(body=pages[path], content_type="text/html; charset=utf-8")
            return
        file = ROOT / path.lstrip("/")
        kind = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path == "/static/dist/as-board.css":
            route.fulfill(body=STATE_RULE.sub(r".qa-\1", _bundle()), content_type="text/css")
        elif path.startswith("/static/") and file.is_file() and kind == "text/css":
            route.fulfill(body=STATE_RULE.sub(r".qa-\1", file.read_text(encoding="utf-8")), content_type=kind)
        else:
            missing.add(path)
            route.abort()

    return answer


@pytest.fixture
def pages(app):
    """옛 화면이 그려질 때 새 화면도 같은 값으로 그려 둔다."""
    drawn: dict[str, str] = {}

    def redraw(_sender, template, context, **_more) -> None:
        if template.name in NEW_NAMES:
            drawn["/old"] = template.render(context)
            drawn["/new"] = render_template(NEW_NAMES[template.name], **context, brands=current_company().brands)

    with template_rendered.connected_to(redraw, app):
        yield drawn


@pytest.fixture(scope="module")
def chrome():
    with sync_api.sync_playwright() as play:
        try:
            browser = play.chromium.launch()
        except sync_api.Error:
            pytest.skip("크롬이 없습니다")
        yield browser
        browser.close()


def _looks(chrome, pages: dict[str, str], size: dict) -> dict[str, dict[str, list]]:
    """화면마다 상태마다 요소의 모양을 읽는다."""
    context = chrome.new_context(**size, java_script_enabled=True, reduced_motion="reduce")
    missing: set[str] = set()
    context.route("**/*", _serve(pages, missing))
    found = {}
    for address in ("/old", "/new"):
        page = context.new_page()
        page.goto(HOST + address)
        found[address] = {state: page.evaluate(READ_LOOKS, added) for state, added in STATES.items()}
    context.close()
    assert not [path for path in missing if path.endswith(".css")], missing
    return found


def _differences(old: list, new: list) -> list[str]:
    assert len(old) == len(new), "두 화면의 요소 수가 다릅니다"
    found = []
    for before, after in zip(old, new, strict=True):
        for part, (one, two) in enumerate(zip(before[1:], after[1:], strict=True)):
            if one != two:
                gone, come = set(one.split("\n")) - set(two.split("\n")), set(two.split("\n")) - set(one.split("\n"))
                found.append(f"{after[0]} {('', '::before', '::after')[part]}\n  옛 {sorted(gone)}\n  새 {sorted(come)}")
    return found


@pytest.mark.parametrize("query", ["tab=incomplete", "tab=all&as_pc_table=1&sort=visit"])
@pytest.mark.parametrize("size", list(SIZES))
def test_styles_same(client, pages, chrome, monkeypatch, size, query):
    device = size.split(" 세로")[0]
    _open(client, monkeypatch, device, True)
    assert client.get(f"/erp/as?{query}", follow_redirects=True).status_code == 200
    looks = _looks(chrome, pages, SIZES[size])
    assert len(looks["/old"]["가만히"]) > 100, "빈 화면끼리 견주면 안 됩니다"
    for state in STATES:
        different = _differences(looks["/old"][state], looks["/new"][state])
        assert not different, f"{state}: {len(different)}곳\n" + "\n".join(different[:12])
