"""AS 화면의 새 CSS 가 옛 CSS 와 같은 모양을 내는지 진짜 크롬으로 잰다.

옛 화면과 새 화면을 같은 값으로 그려 크롬에 띄우고, 요소마다 계산된 모양을 모두 견준다. 가만히 있을 때뿐 아니라
마우스를 올렸을 때 · 누를 때 · 켜졌을 때도 본다. 스크립트는 돌리지 않는다. 크롬이 없는 곳에서는 건너뛴다.
"""

from __future__ import annotations

import mimetypes
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from flask import render_template, template_rendered

from foms.core.company import current_company
from tests.areas.as_board.test_screens_same import NEW_NAMES, _open
from tools.qa.cdn_shelf import ENV, shelved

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
    "누를 때": "qa-hover qa-active qa-focus qa-focus-visible qa-focus-within",
    "켜졌을 때": "active is-active is-on is-open show",
}
HELPERS = ".text-nowrap{white-space:nowrap!important}.w-100{width:100%!important}.d-none{display:none!important}"
STATE_RULE = re.compile(r":(hover|active|focus-visible|focus-within|focus)(?![\w-])")
#: 두 화면을 같은 크기의 틀에 나란히 띄우고 같은 차례의 요소끼리 견준다. 다른 것만 돌려준다.
COMPARE = """
async (added) => {
  const bodies = ['old', 'new'].map((name) => document.getElementById(name).contentDocument.body);
  const [olds, news] = bodies.map((body) => [...body.querySelectorAll('*')].filter((el) => !el.matches('script, link, style')));
  // 도는 그림은 재는 때마다 각도가 다르고, 색이 바뀌는 데 걸리는 시간도 잰 값을 흔든다. 처음 자리에 세워 둔다.
  bodies.forEach((body) => body.ownerDocument.getAnimations().forEach((moving) => { moving.pause(); moving.currentTime = 0; }));
  const pictures = [...olds, ...news].filter((el) => el.tagName === 'IMG');
  await Promise.all(pictures.map((el) => { el.loading = 'eager'; return el.decode().catch(() => null); }));
  const names = added.split(' ').filter(Boolean);
  const put = (el) => names.filter((name) => !el.classList.contains(name) && (el.classList.add(name), true));
  const before = [...olds, ...news].map((el) => [el, put(el)]);
  bodies.forEach((body) => body.ownerDocument.getAnimations().forEach((moving) => {
    if (moving instanceof body.ownerDocument.defaultView.CSSTransition) moving.finish();
  }));
  const found = [];
  olds.forEach((el, at) => {
    const twin = news[at];
    if (!twin) return;
    [null, '::before', '::after'].forEach((part) => {
      const one = el.ownerDocument.defaultView.getComputedStyle(el, part);
      const two = twin.ownerDocument.defaultView.getComputedStyle(twin, part);
      if (part && one.content === 'none' && two.content === 'none') return;
      const gaps = [...one].filter((name) => one.getPropertyValue(name) !== two.getPropertyValue(name));
      if (gaps.length) {
        const said = gaps.slice(0, 8).map((name) => `${name}: ${one.getPropertyValue(name)} → ${two.getPropertyValue(name)}`);
        found.push(`${twin.tagName.toLowerCase()}#${twin.id}.${twin.getAttribute('class')} ${part || ''} ${said.join(' | ')}`);
      }
    });
  });
  before.forEach(([el, mine]) => mine.forEach((name) => el.classList.remove(name)));
  return {counts: [olds.length, news.length], found};
}
"""


def _bundle() -> str:
    """새 묶음의 CSS 를 빌드하지 않고 싣는 차례대로 이어 준다."""
    folder = ROOT / "frontend/as_board"
    names = re.findall(r"@import\s+['\"](.+?)['\"]", (folder / "main.css").read_text(encoding="utf-8"))
    assert len(names) > 10, "묶음에 CSS 가 없습니다"
    return "\n".join((folder / name).read_text(encoding="utf-8") for name in names)


def _outside(url: str) -> str:
    """바깥 CSS. 선반이 있으면 진짜 파일을, 없으면 옮긴 화면이 기대는 부트스트랩 도우미 몇 개만 준다."""
    if not urlsplit(url).path.endswith(".css"):
        return ""
    folder = os.environ.get(ENV)
    found = shelved(url, Path(folder)) if folder else None
    if found:
        return found[0].decode("utf-8")
    return HELPERS if "/bootstrap" in url else ""


def _serve(pages: dict[str, str], missing: set[str]):
    def answer(route) -> None:
        path = urlsplit(route.request.url).path
        if not route.request.url.startswith(HOST):
            sheet = _outside(route.request.url)
            route.fulfill(body=STATE_RULE.sub(r".qa-\1", sheet), content_type="text/css") if sheet else route.abort()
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
        elif path.startswith("/static/") and file.is_file() and kind.startswith("image/"):
            route.fulfill(path=file, content_type=kind)
        else:
            missing.add(path)
            route.abort()

    return answer


@pytest.fixture
def pages(app, monkeypatch):
    """옛 화면이 그려질 때 새 화면도 같은 값으로 그려 둔다."""
    monkeypatch.delenv("FOMS_NEW_AREAS", raising=False)  # 새 코드를 켜고 돌려도 옛 화면을 열어야 견줄 수 있다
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


@pytest.mark.parametrize("query", ["tab=incomplete", "tab=all&as_pc_table=1&sort=visit"])
@pytest.mark.parametrize("size", list(SIZES))
def test_styles_same(client, pages, chrome, monkeypatch, size, query):
    device = size.split(" 세로")[0]
    _open(client, monkeypatch, device, True)
    assert client.get(f"/erp/as?{query}", follow_redirects=True).status_code == 200
    assert set(pages) == {"/old", "/new"}
    frame = '<iframe id="{0}" src="/{0}" style="border:0;width:100vw;height:100vh"></iframe>'
    head = '<!doctype html><meta name="viewport" content="width=device-width,initial-scale=1"><body style="margin:0">'
    pages["/both"] = head + frame.format("old") + frame.format("new")
    context = chrome.new_context(**SIZES[size], reduced_motion="reduce")
    missing: set[str] = set()
    context.route("**/*", _serve(pages, missing))
    page = context.new_page()
    page.goto(HOST + "/both")
    answers = {state: page.evaluate(COMPARE, added) for state, added in STATES.items()}
    context.close()
    assert not [path for path in missing if path.endswith(".css")], missing
    for state, answer in answers.items():
        old, new = answer["counts"]
        assert old == new > 100, "두 화면의 요소 수가 다르거나 빈 화면입니다"
        assert not answer["found"], f"{state}: {len(answer['found'])}곳\n" + "\n".join(answer["found"][:12])
