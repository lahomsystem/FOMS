"""생산 화면 고침 셋(사장님 2026-11-29 답 78 · 79 · 80) — 그림 되살리기 · 같이 작업 이름 다 보이게 · 큰 글자 품목 줄.

- 답 79 "그림 되살리기": '작업 중'(?tab=crew) 탭 카드도 날짜 판과 같은 그림 카드 — 그림 칸(button.pp-img[data-pp-open])을 숨기는 규칙이
  없고, 크게 보기(보기 JS · 덮개)가 실린다. 11-29 D1(글 카드)만 되돌림.
- 답 80 "이름 다 보이게": 공정 칸 아래 '김재단 외 1' — 칸 폭(--fph-step-w 48px × 배율, 열 맞춤 답 65)은 그대로, 한 줄에 안 들어가면
  꼬리(' 외 1')만 다음 줄로 꺾는다(1280 태블릿 100% 줄 키 그대로 — 76px 로 넓히면 모든 줄 87 → 108px).
- 답 78 '남은 작은 것' — 글자를 키운 가로 태블릿(html[data-foms-fs], 0.x 빼고)만 카드 품목 줄이 세 줄까지. 100% 는 한 줄 그대로(카드 키 그대로),
  순서 "치수 · 색 · 품목 이름"(G3) 그대로.
되돌리면 실패: 작업 중 탭 그림 숨김 규칙 · 꼬리 꺾기 없음(말줄임) · 큰 글자 품목 줄 한 줄. 실화면 숫자는 스크래치패드 sim/w1129c_thumb.
이름은 모두 지어낸 값(김재단 · 오재단 · 박엣지 · 박반장 · 손님 정하늘).
"""
from __future__ import annotations

import re
from pathlib import Path

from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.domains.test_production_flow_screen import HOME_CREW, _crew_seed, _page, _screen

ROOT = Path(__file__).resolve().parents[2]
CSS = ROOT / "static/css/contexts/production"
TPL = ROOT / "templates/production/partials"
TABLET = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse) {"
PIN = "20261201c"  # 12-01 c: '내 공정' 다시 시작 카드 단추 꺾기(답 98)


def _plain(name: str) -> str:
    return re.sub(r"/\*.*?\*/", "", (CSS / name).read_text(encoding="utf-8"), flags=re.S)


def _blocks(css: str, head: str) -> str:
    out, at = [], 0
    while (i := css.find(head, at)) >= 0:
        depth, j = 1, i + len(head)
        while depth:
            depth += {"{": 1, "}": -1}.get(css[j], 0)
            j += 1
        out.append(css[i + len(head):j - 1])
        at = j
    return "\n".join(out)


def _rule(css: str, selector: str) -> str:
    found = [m.group(2) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css) if selector in [x.strip() for x in m.group(1).split(",")]]
    assert found, selector
    return "\n".join(found)


# --------------------------------------------------------------------------- #
# 답 79 — '작업 중' 탭 그림 카드
# --------------------------------------------------------------------------- #
def test_답79_작업_중_탭_카드에_그림_칸이_있고_숨기는_규칙이_없다(client, cohort) -> None:
    _kim, _oh, _edge, lead, order = _crew_seed(client)
    html = _page(client, lead, HOME_CREW)
    scr = _screen(html)
    cards = scr.count("data-pp-card ")
    assert cards == 4
    assert scr.count('<button type="button" class="pp-img" data-pp-open') == cards  # 카드마다 그림 칸(누르면 크게 보기)
    assert "foms-production-parts-viewer.js" in html and "data-pp-viewer" in html  # 크게 보기 JS · 덮개가 이 탭에도 실린다
    for name in ("my-steps.css", "parts.css", "home.css"):
        for sel in re.findall(r"([^{}]+)\{[^{}]*\}", _plain(name)):
            assert not ("fpf-crew" in sel and "pp-img" in sel), (name, sel.strip())  # 작업 중 탭만 그림을 숨기는 규칙 없음
    steps = _plain("my-steps.css")
    assert "contain-intrinsic-size" not in steps  # 자리표시 키 = parts.css 카드 키 일괄(344px) 그대로


# --------------------------------------------------------------------------- #
# 답 80 — 같이 작업 이름 꼬리는 다음 줄로(칸 폭 · 열 그대로)
# --------------------------------------------------------------------------- #
def test_답80_같이_작업_꼬리는_칸을_넓히지_않고_다음_줄로() -> None:
    home = _plain("home.css")
    hd = _rule(home, ".fph-dr__hd")
    assert "flex-wrap: wrap" in hd and "justify-content: center" in hd and "column-gap: .25em" in hd
    assert "white-space: nowrap" in hd  # 이름 · 꼬리 조각 안은 안 꺾인다(낱말 가운데 꺾임 없음)
    span = _rule(home, ".fph-dr__hd span")
    assert "flex-shrink: 0" in span and "margin" not in span  # 꼬리 앞 틈은 column-gap — 꺾인 줄 가운데가 틀어지지 않게
    assert "text-overflow: ellipsis" in _rule(home, ".fph-dr__hd b")  # 네 글자 이름처럼 이름만으로 칸을 넘으면 이름만 말줄임
    # 칸 폭 · 열 맞춤(답 65)은 그대로 — 넓히지 않는다
    assert "--fph-step-w: calc(48px * var(--foms-fs, 1));" in home
    assert ".fph-dr__steps.has-hd .fph-dr__st { flex-shrink: 0; width: var(--fph-step-w); }" in home
    macro = (TPL / "home_date_macros.html").read_text(encoding="utf-8")
    assert '<b>{{ h.name }}</b>{% if h.tail %}<span>{{ h.tail }}</span>{% endif %}' in macro  # 이름(b) · 꼬리(span) 두 조각


# --------------------------------------------------------------------------- #
# 답 78 — 글자를 키운 가로 태블릿 카드 품목 줄 세 줄
# --------------------------------------------------------------------------- #
def test_답78_큰_글자에서만_품목_줄_세_줄_100은_한_줄() -> None:
    parts = _plain("parts.css")
    assert ".pp-card .fph-dr__pr { -webkit-line-clamp: 1; line-clamp: 1; }" in parts  # 100% 는 한 줄 그대로(카드 키 그대로)
    big = 'html[data-foms-fs]:not([data-foms-fs^="0."]) .pp-card .fph-dr__pr'
    assert "-webkit-line-clamp: 3; line-clamp: 3;" in _rule(_blocks(parts, TABLET), big)
    assert parts.count(big) == 1  # 가로 터치 덩이 한 곳만 — PC · 세로 · 작게(0.x)는 그대로
    card = (TPL / "home_parts.html").read_text(encoding="utf-8")
    # 순서 "치수 · 색 · 품목 이름"(G3) 그대로 — 엣지 카드 색은 맨 위 이름표로 가고 품목 줄에는 숨은 칸(사장님 2026-12-02 답 220 ~ 227),
    # 판 카드(pp_card)와 남의 공장 카드(답 234)가 같은 줄
    assert card.count('<span class="fph-dr__pr pp-item">{% if c.item_spec %}{{ c.item_spec }} · {% endif %}{% if c.color %}{% if c.color.text %}'
                      '<span class="pp-item__c" hidden>{{ c.color.text }} · </span>{% endif %}{% elif c.item_color %}{{ c.item_color }} · {% endif %}'
                      "{{ c.item_label or '품목 없음' }}</span>") == 2


def test_핀() -> None:
    styles = (TPL / "home_styles.html").read_text(encoding="utf-8")
    for name, pin in (("home.css", "20261203pi"), ("parts.css", "20261203c"), ("my-steps.css", PIN)):  # home.css u = 지방 '시공만' 알림 줄(뒤 글자)
        assert f"css/contexts/production/{name}') }}}}?v={pin}" in styles, name
