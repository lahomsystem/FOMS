"""도면 카드 키 일괄(사장님 2026-11-27 "도면 카드 높이 일괄로 맞춰") — parts.css 원문 계약 · 판 표시 · 핀.

한 판(전체 도면 · 작업 중 · 완료 칸)의 카드는 모두 같은 키: 판 줄 키 1fr(판 전체 = 가장 큰 카드), 화면 밖 카드 자리표시는 auto 없이
(기억 키가 1fr 로 판을 붙잡지 않게), 그 판에서 나올 수 있는 가장 큰 꼴만큼 단추 칸 빈 몫(단추 한 줄 + "내 작업" 꼬리 한 줄 — 2026-11-28
흐름부터 반장 · 관리자 판도 같다: 미정 칸 [<파트> 완료]가 빠져 두 줄 판 .pp-finrow 가 없어졌다). 가로 터치 덩이 안에만 — PC · 세로 ·
남의 공장 묶음은 그대로. 실화면 잰 값은 커밋 글.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSS = (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8").replace("\r\n", "\n")
TPL = (ROOT / "templates/production/partials/home_parts.html").read_text(encoding="utf-8")
STYLES = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
TABLET = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse) {"
PIN = "20261223d"  # 12-23 d: 단추 셋 카드 긴 이름 · 12-23 c: 재단 완료 초록 상자 · 12-23 b: 그 날 도면 넘겨 보기 · 기본 옆 같이 작업 · 12-23 a: 최종 검수 사진(.pp-insp) · 12-19 b: 수정 요청 창 큰 그림 칸(.pp-rq__big) · 12-03 c: 영어 카드 시공일 줄 틈(답 262) · 12-02 f: 긴 색 이름 18px(답 250) · 12-02 e: 엣지 카드 색 이름표(답 220 ~ 227) · 12-01 b: 크게 보기 아래 줄 — [크게] 누른 동안 담당 글 세 줄(답 105) · 12-01 a: 아래 가운데 알림 글도 6초 뒤 숨김(답 97) · 11-29 s: 큰 글자 품목 줄 세 줄(답 78) · 11-29 q: [완료 취소] 옆 이름 다음 줄(D6 ⑥) · 11-29 e: [도면 수정 요청] 크게 보기 아래 줄로(G5 — 카드 키 44px 줄음) · 11-27 [<파트> 같이 작업] 짝 폭으로 한 번 더 · 11-28 g: "누구에게 줄까요?" 사람 칸 굴림 · x: 반장 카드 키 = 파트 카드 키 · 11-29 b: 완료 글 칸 글만(D5) · 11-29 g: 카드 b(D5) · 아래 줄 e(G9 · G5) · 창 d(D6 · D7 · D8)를 합친 parts.css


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


def test_수정_요청은_카드에_없고_말풍선은_막힌_칸_바로_위() -> None:
    body = _block()
    # [도면 수정 요청]은 크게 보기 아래 줄(2026-11-29 G5) — 카드엔 보이지 않는 표만이라 단추 칸 위 자리 규칙이 없다(카드 키 44px 줄음)
    assert ".pp-req" not in body and ".pp-card .pp-req { display: none; }" in CSS
    assert ".pp-grid[data-pp-grid]:not(.is-need) .pp-why { bottom: 62px; }" in body
    assert re.search(r'<span class="pp-req" data-pp-req data-pp-req-opts="[^"]*"></span>\s*\{%- endif %\}\s*(?:\{%- if c\.insp %\}.*?</div>\s*\{%- endif %\}\s*)?<div class="pp-actbox" data-pp-actbox>', TPL, re.S)


def test_반장_재단_판_표시와_새_글_없음() -> None:
    assert '<div class="fph-parts" data-pp-pane="{{ d.key }}">' in TPL and "pp-finrow" not in TPL  # 11-28 흐름: 판 꼴 하나
    body = _block()
    assert "font-size" not in body and "::before" not in body and "::after" not in body


def test_핀() -> None:
    assert f"css/contexts/production/parts.css') }}}}?v={PIN}" in STYLES
