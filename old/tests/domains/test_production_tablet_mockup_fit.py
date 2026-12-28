"""생산 첫 화면 · 파트 카드 — 시안 맞춤(2026-11-21 사용자 "목업대로", 조사 보고 상위 5 · 6 · 8 · 작은 것).

① 위 탭: 테두리 상자 + 고른 탭 남색 칠(시안 안 3 .seg) ② 글자 손잡이 44px(장갑 D5) — 생산 첫 화면 · 가로 태블릿만
③ [다시 받기] 돌림 그림 — 가로 태블릿만 ④ 파트 카드 이름이 글자 150% 에서 한 글자로 줄지 않게 ⑤ 작업 필요 칸 [재단 완료] 카드 바닥.
세로 · 폰 · PC 는 규칙 밖(미디어쿼리)이라 그대로 — 실화면 대조는 스크래치패드 prod_mockup_fix/sheet.
"""

from __future__ import annotations

import re
from pathlib import Path

from tests.support.production_css import value
from tests.support.production_find import card_of, pieces
from tests.support.production_home_render import cohort, home_pages, seeded  # noqa: F401  틀을 그린 화면(준비물)
from tests.support.production_open_home import open_home
from tests.support.production_orders import plain_order, put_mark, worker
from tests.support.production_roles import ANY_WORK, LAST_WORK

ROOT = Path(__file__).resolve().parents[2]
HOME_CSS = ROOT / "static/css/contexts/production/home.css"
ZOOM_CSS = ROOT / "static/css/components/foms-ui-zoom.css"
TABLET = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse) {"


def _tablet_blocks(css: str) -> list[str]:
    return [part.split("\n}\n", 1)[0] for part in css.replace("\r\n", "\n").split(TABLET)[1:]]


def _last_tablet_block() -> str:
    return _tablet_blocks(HOME_CSS.read_text(encoding="utf-8"))[-1]


def test_위_탭은_테두리_상자와_남색_칠_가로_태블릿만() -> None:
    block = _last_tablet_block()
    assert ".foms-prod-home__nav { gap: 0; padding: 0; border: 1px solid var(--fph-line2); border-radius: 10px; background: var(--fph-surface); }" in block
    assert "border-right: 1px solid var(--fph-line2)" in block.split(".foms-prod-home__navtab {", 1)[1].split("}", 1)[0]
    assert re.search(r"\.foms-prod-home__navtab\.is-on, [^{]*\{ background: var\(--fph-brand\); color: #fff; box-shadow: none; \}", block)
    # 밖(PC · 세로)의 탭 꼴은 그대로 — 쟁반 + 흰 알약
    css = HOME_CSS.read_text(encoding="utf-8")
    assert ".foms-prod-home__navtab.is-on { background: var(--fph-surface); color: var(--fph-brand-dark); box-shadow: 0 1px 2px rgba(0, 0, 0, .08); }" in css
    assert ".foms-prod-home__nav { display: flex; gap: 4px; padding: 4px; border-radius: 12px; background: var(--fph-bg); }" in css


def test_글자_손잡이_44px_은_생산_첫_화면_가로_태블릿만() -> None:
    block = _last_tablet_block()
    rules = re.findall(r"^\s*([^{}\n]*\.foms-fs[^{]*)\{", block, re.M)
    assert rules and all(all(sel.strip().startswith(".foms-prod-home ") for sel in r.split(",")) for r in rules), rules
    assert ".foms-prod-home .foms-fs__btn, .foms-prod-home .foms-fs__now { height: 44px; min-width: 44px;" in block
    assert ".foms-prod-home .foms-fs__btn { width: 44px; }" in block and ".foms-prod-home .foms-fs { gap: 0; height: 44px;" in block
    # 손잡이 글자는 배율을 따르지 않는다(공용 조각 규칙) — 여기서 글자 크기를 바꾸지 않는다
    assert not re.search(r"\.foms-fs[^{]*\{[^}]*font-size", block)
    # 공용 조각(다른 화면 손잡이)은 30px 그대로, 생산 CSS 밖에서 44px 손잡이 규칙 없음
    zoom = ZOOM_CSS.read_text(encoding="utf-8")
    assert re.search(r"\.foms-fs__btn,\s*\.foms-fs__now \{\s*height: 30px;", zoom)
    assert re.search(r"\.foms-fs__btn \{\s*width: 30px;", zoom)
    other = [p for p in (ROOT / "static/css").rglob("*.css") if p != HOME_CSS and "foms-fs__btn" in p.read_text(encoding="utf-8", errors="ignore")]
    # (시공 첫 화면은 예전부터 자기 손잡이 꼴이 따로 있다 — 이번에 더한 파일 없음)
    assert sorted(p.relative_to(ROOT).as_posix() for p in other) == [
        "static/css/components/foms-ui-zoom.css", "static/css/contexts/construction/tablet-first.css"]
    # home.css 는 생산 첫 화면(home_styles.html)만 싣는다
    users = [p.relative_to(ROOT).as_posix() for p in (ROOT / "templates").rglob("*.html") if "production/home.css" in p.read_text(encoding="utf-8")]
    assert users == ["templates/production/partials/home_styles.html"]


def test_다시_받기_돌림_그림은_가로_태블릿에서만_보인다(home_pages) -> None:
    body = home_pages["ko"]["date"]  # 그린 화면(틀 원문 X)
    assert '<svg class="foms-prod-home__btn-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 10a9 9 0 1 1 3 7"/><path d="M3 4v6h6"/></svg>다시 받기</a>' in body
    css = HOME_CSS.read_text(encoding="utf-8")
    assert ".foms-prod-home__btn-ic { display: none; }" in css
    assert ".foms-prod-home__btn-ic { display: block;" in _last_tablet_block()


def _pieces(client, who, order) -> list[str]:
    """이 사람이 보는 카드의 조각 이름(첫 pp- 클래스)을 차례대로."""
    found = pieces(card_of(open_home(client, who, tab="parts"), order))
    return [next((name for name in names if name.startswith("pp-")), f"pp- 이름 없는 조각 {names}") for names in found]


def test_파트_카드_이름은_도면_n_N_을_다음_줄로_보내고_재단_완료는_바닥에(client, cohort) -> None:  # noqa: F811
    # 이름이 길거나 글자가 크면 '도면 n/N'이 다음 줄로 내려간다(이름이 한 글자로 줄지 않는다)
    assert value("parts.css", ".pp-card .pp-ln", "flex-wrap") == "wrap"
    assert value("parts.css", ".pp-card .pp-ln .fph-dr__nm", "flex") == "0 1 auto"
    # 카드 조각의 차례 — 시공일 표는 늘 제 줄(.pp-duerow)에, 단추 칸이 맨 끝. [도면 수정 요청] 표(.pp-req)를 숨기는 꾸밈은 card_height_1127 이 본다
    order, me = plain_order(1), worker(ANY_WORK)
    texts = ["pp-ln", "pp-duerow", "pp-item", "pp-by"]
    assert _pieces(client, me, order) == ["pp-img", *texts, "pp-req", "pp-actbox"]
    assert _pieces(client, worker(LAST_WORK), order) == ["pp-img", *texts, "pp-req", "pp-insp", "pp-actbox"]  # 최종 검수 사진 줄은 단추 바로 앞
    folder = order.keys[0].split("/")[0]
    put_mark(order, f"{folder}/old.png", ANY_WORK, "DONE", me, sheet_id=f"{folder}-s0")  # 바뀌기 전 도면을 끝낸 표시 — 바뀐 도면 한 줄이 는다
    assert _pieces(client, me, order) == ["pp-img", *texts[:3], "pp-replaced", texts[3], "pp-req", "pp-actbox"]
    # '작업 필요' 카드는 그림이 왼쪽을 다 쓰고 오른쪽은 글 네 줄 · 남는 자리(1fr) — 단추는 그 끝 줄 바닥에 붙는다
    grid, card = ".pp-grid.is-need", ".pp-grid.is-need .pp-card"

    def at(kind: str, piece: str) -> str | None:
        return value("parts.css", f"{card}{kind} > {piece}", "grid-row") or value("parts.css", f"{grid} {piece}", "grid-row")

    rows = {kind: (value("parts.css", card + kind, "grid-template-rows"), at(kind, ".pp-img"), at(kind, ".pp-actbox"))
            for kind in ("", ":has(> .pp-insp)", ":has(> .pp-colorhd)")}
    assert rows == {"": ("repeat(4, min-content) 1fr", "1 / -1", "5"),
                    ":has(> .pp-insp)": ("repeat(4, min-content) 1fr min-content", "1 / -1", "6"),  # 검수 사진 줄이 5, 단추는 그 아래
                    ":has(> .pp-colorhd)": ("repeat(5, min-content) 1fr", "2 / -1", "6")}  # 색 이름표가 맨 위 한 줄
    assert value("parts.css", f"{card} > .pp-insp", "grid-row") == "5" and value("parts.css", f"{card} > .pp-colorhd", "grid-row") == "1"
    assert value("parts.css", f"{grid} .pp-img", "grid-column") == "1" and value("parts.css", f"{grid} .pp-actbox", "align-self") == "end"
