"""도면 카드 키 일괄(사장님 2026-11-27 "도면 카드 높이 일괄로 맞춰") — parts.css 원문 계약 · 판 표시 · 핀.

한 판(전체 도면 · 작업 중 · 완료 칸)의 카드는 모두 같은 키: 판 줄 키 1fr(판 전체 = 가장 큰 카드), 화면 밖 카드 자리표시는 auto 없이
(기억 키가 1fr 로 판을 붙잡지 않게), 그 판에서 나올 수 있는 가장 큰 꼴만큼 단추 칸 빈 몫(단추 한 줄 + "내 작업" 꼬리 한 줄 — 2026-11-28
흐름부터 반장 · 관리자 판도 같다: 미정 칸 [<파트> 완료]가 빠져 두 줄 판 .pp-finrow 가 없어졌다). 가로 터치 덩이 안에만 — PC · 세로 ·
남의 공장 묶음은 그대로. 실화면 잰 값은 커밋 글.
"""
from __future__ import annotations

import re
from pathlib import Path

from tests.support.production_css import mentions, px, value
from tests.support.production_find import buttons, card_of
from tests.support.production_home_render import cohort  # noqa: F401  준비물
from tests.support.production_open_home import open_home
from tests.support.production_orders import plain_order, worker
from tests.support.production_roles import LAST_WORK

ROOT = Path(__file__).resolve().parents[2]
CSS = (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8").replace("\r\n", "\n")
TPL = (ROOT / "templates/production/partials/home_parts.html").read_text(encoding="utf-8")
TABLET = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse) {"


def _block() -> str:
    """'도면 카드 키 일괄' 머리글 바로 뒤 가로 터치 덩이 본문."""
    head = CSS.index("도면 카드 키 일괄")
    start = CSS.index(TABLET, head) + len(TABLET)
    return CSS[start:CSS.index("\n}\n", start)]


def test_판_줄_키는_1fr_이고_가로_터치_덩이_안에만() -> None:
    body = _block()
    assert ".pp-grid[data-pp-grid] { grid-auto-rows: 1fr; }" in body
    # 덩이 밖(PC · 세로)에는 1fr · 빈 몫 규칙이 없다
    outside = CSS.replace(body, "")
    assert "grid-auto-rows" not in outside and "--pp-act-min" not in outside


def test_자리표시는_auto_없이_실제_카드보다_작게() -> None:
    body = _block()
    assert ".pp-grid[data-pp-grid] .pp-card { contain-intrinsic-size: 344px; }" in body
    assert ".pp-grid[data-pp-grid].is-need .pp-card { contain-intrinsic-size: 300px; }" in body
    assert "auto" not in re.findall(r"contain-intrinsic-size:[^;]*;", body)[0]
    # 기본 규칙(덩이 밖 · 남의 공장 묶음)은 그대로 기억 키
    assert ".pp-card { content-visibility: auto; contain-intrinsic-size: auto 344px; }" in CSS


def test_가장_큰_꼴_빈_몫() -> None:
    body = _block()
    assert "--pp-tagline: calc(19.5px * var(--foms-fs, 1) + 2px); --pp-act-min: calc(60px + var(--pp-tagline));" in body
    assert ".pp-grid[data-pp-grid]:not(.is-need) .pp-card:has([data-pp-tag]) { --pp-act-min: 60px; }" in body
    assert ".pp-finrow .pp-grid" not in CSS and "122px" not in body  # 11-28 흐름: 반장 · 관리자 판 두 줄 몫 없음(반장 카드 키 = 파트 카드 키)
    assert ".pp-grid[data-pp-grid]:not(.is-need) .pp-actbox { min-height: var(--pp-act-min); justify-content: flex-end; }" in body


def test_수정_요청은_카드에_없고_말풍선은_막힌_칸_바로_위(client, cohort) -> None:  # noqa: F811
    # [도면 수정 요청]은 크게 보기 아래 줄에 있다 — 카드에는 단추 칸 앞에 보이지 않는 표만 남는다
    order = plain_order(1)
    card = card_of(open_home(client, worker(LAST_WORK), tab="parts"), order)
    before, actbox = card.split("data-pp-actbox", 1)
    assert re.findall(r"<(\w+)[^>]*\sdata-pp-req[\s>]", before) == ["span"] and "data-pp-req" not in actbox
    assert not [b for b in buttons(card) if "수정" in b]
    assert value("parts.css", ".pp-card .pp-req", "display") == "none" and all(r.props.get("display") == "none" for r in mentions("parts.css", "pp-req"))
    # 말풍선은 단추 칸 맨 앞에 숨어 있다가, 그 칸 바닥의 막힌 단추 한 줄 바로 위에 뜬다(단추와 겹치지 않고 떨어지지도 않는다)
    assert re.match(r'>\s*<p [^>]*class="pp-why"[^>]*\shidden[\s>]', actbox)
    grid = ".pp-grid[data-pp-grid]:not(.is-need)"
    tablet = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse)"
    one_line = px(value("parts.css", f"{grid} .pp-card:has([data-pp-tag])", "--pp-act-min", within=tablet))
    assert 0 <= px(value("parts.css", f"{grid} .pp-why", "bottom", within=tablet)) - one_line <= 6
    assert value("parts.css", ".pp-why", "position") == "absolute" and value("parts.css", ".pp-actbox", "position") == "relative"


def test_반장_재단_판_표시와_새_글_없음() -> None:
    assert '<div class="fph-parts" data-pp-pane="{{ d.key }}">' in TPL and "pp-finrow" not in TPL  # 11-28 흐름: 판 꼴 하나
    body = _block()
    assert "font-size" not in body and "::before" not in body and "::after" not in body
