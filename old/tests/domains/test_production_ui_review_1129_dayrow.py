"""생산 화면 UI 평가 고치기 — 날짜 줄 · 레일(사장님 2026-11-29 고르심 — G7 · G8 · D4 · D3).

* G7 · G8 "네모 아래에 사람 이름": 태블릿 · 폰 날짜 줄 공정 네모(34px) 아래 12px 공정 이름('재단 엣지 조립 검수') 자리에 그 공정
  사람 이름(옛 이름 줄과 같은 값 · 같은 판정 — 담당 없으면 '미정', 같은 15px 꼴)이 서고, 따로 있던 이름 줄(.fph-dr__hl)은 없다.
  공정 이름 · 장 수("재단 3/4")는 칸 title · 숨은 글(읽기 프로그램)에 그대로. 폰 · 세로도 같은 매크로라 이름이 보인다(옛 숨김 없음).
* D4 "날짜 탭 네모에도 찾기 탭과 같은 체크": 완료 네모 안 흰 체크 — 찾기 탭 칸(home_all.html)과 같은 그림 · 같은 비율.
* D3 "레일 쪽 꼴을 다르게": 생산 첫 화면에서만 왼쪽 줄 화면 크기 손잡이 맨 위에 '화면 크기' 이름(13px × 배율 > 옛 11px,
  대비 4.5 이상), 상자는 테두리 없는 회색 판 — 머리 줄 '글자 − 100% +'(흰 바탕 테두리 상자)와 다른 꼴. 다른 화면 레일은 그대로.

되돌리면 실패: 네모 아래 공정 이름이 다시 섬 · 이름 줄이 다시 섬 · 폰에서 이름을 숨김 · 완료 네모가 빈 칸 · 레일 손잡이에 이름이
없거나 머리 줄과 같은 흰 테두리 상자. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re
from pathlib import Path

from tests.domains.test_production_selfclaim_screens import _mark
from tests.support.color_contrast import contrast_ratio, hex_rgb
from tests.support.production_factory_seed import TABLET, set_cookies
from tests.support.production_home_step_panel_seed import get_html as _get
from tests.support.production_open_home import HOME, cohort, open_home  # noqa: F401
from tests.support.production_orders import plain_order, worker
from tests.support.production_part_claim_seed import login
from tests.support.source_scan_helpers import css_blocks as _blocks

ROOT = Path(__file__).resolve().parents[2]
CSS = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8").replace("\r\n", "\n")
RAIL_CSS = (ROOT / "static/css/foundation/foms-tablet-rail.css").read_text(encoding="utf-8")
CHECK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 5 5 9-10"/></svg>'
TABLET_LANDSCAPE = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse)"


def _row(html: str, oid: int) -> str:
    return html.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split("</a>", 1)[0]


def _phone(client) -> None:
    client.set_cookie("foms_vw", "narrow", domain="localhost")
    client.set_cookie("foms_scr", "844", domain="localhost")


def _rules(css: str, selector: str) -> str:
    """선택자 목록에 selector 가 그대로 든 규칙 몸통(주석 지움) — 모두 이어 붙인 것."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found = [m.group(2) for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css) if selector in [x.strip() for x in m.group(1).split(",")]]
    assert found, selector
    return "\n".join(found)


# --------------------------------------------------------------------------- #
# G7 · G8 — 네모 아래 사람 이름, 이름 줄 없음
# --------------------------------------------------------------------------- #
def test_g7_g8_name_sits_under_each_box_on_tablet_and_phone_and_the_name_line_is_gone(client, cohort) -> None:
    kim, park = worker("cut", name="김재단"), worker("cut", name="박재단")
    order = plain_order(4, day=0, name="한여름")
    for j in range(3):
        _mark(order, j, "DONE", kim)
    _mark(order, 3, "NEED", park)
    idle = plain_order(2, day=0, name="서가을")  # 대조 — 아무도 안 잡은 주문은 네 칸 모두 '미정'
    oid, iid = order.id, idle.id
    login(client, worker(None, name="반장"))
    for phone in (False, True):
        set_cookies(client, TABLET)
        if phone:
            _phone(client)
        html = _get(client, HOME)
        row = _row(html, oid)
        # 네모 바로 뒤에 공정 이름 글이 없다(옛 꼴 `<i></i>재단 3/4<span …>`) — 숨은 글 · title 에만
        assert re.search(r"</i>\s*(재단|엣지|조립|검수)", row) is None, phone
        assert '<i></i><span class="visually-hidden">재단 3/4 · 1장 미완료 · 박재단 작업 중</span>' in row, phone
        assert 'title="재단 3/4 · 1장 미완료 · 박재단 작업 중"' in row, phone
        # 네모 아래 = 옛 이름 줄과 같은 값 · 같은 판정(하는 중 = 담당, 담당 없음 = '미정')
        assert '<small class="fph-dr__hd" aria-hidden="true"><b>박재단</b></small>' in row, phone
        assert row.count('<small class="fph-dr__hd is-none" aria-hidden="true"><b>미정</b></small>') == 2, phone  # 엣지는 보기만이라 네모가 세 칸(재단 · 조립 · 검수)
        assert _row(html, iid).count('<small class="fph-dr__hd is-none" aria-hidden="true"><b>미정</b></small>') == 3, phone
        # 따로 있던 이름 줄은 없다
        assert "fph-dr__hl" not in html and "fph-hl" not in html, phone


def test_g7_g8_css_name_is_15px_always_shown_and_box_widens_instead_of_cutting() -> None:
    hd = _rules(CSS, ".fph-dr__hd")
    assert "font-size: calc(15px * var(--foms-fs, 1))" in hd and "font-weight: 800" in hd  # 옛 이름 줄 15px 꼴(작아지지 않음)
    assert ".fph-dr__hd { display: none; }" not in CSS  # 폰 · 세로 · 한 줄 꼴 문턱 숨김이 없다
    plain = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)  # 주석의 옛 이름은 빼고 본다
    assert "fph-dr__hl" not in plain and ".fph-hl" not in plain
    # 칸 = 네모와 이름 중 넓은 쪽(76px × 배율까지), 줄지 않고 모자라면 다음 줄로 — 말줄임은 76px 넘는 이름만
    cell = _rules(CSS, ".fph-dr__steps.has-hd .fph-dr__st")
    assert "flex-shrink: 0" in cell and "width: var(--fph-step-w)" in cell  # 11-29 R6: 네 칸 폭 같게(옛 34 ~ 76px 칸 넓힘)
    assert "flex-wrap: wrap" in _rules(CSS, ".fph-dr__steps.has-hd")
    assert "--fph-step-w: calc(48px * var(--foms-fs, 1));" in CSS
    # 12px 공정 이름 글은 이름이 없는 줄(공정 칸만 있는 줄)에만 남는다 — 이름이 있는 줄은 네모 아래가 이름뿐
    phone = _blocks(CSS, "@media (max-width: 991.98px)")
    wide_steps = _blocks(phone, "@container fph-pane (max-width: calc(138px + 9.4rem))")  # 11-29 글자 큰 폰 — 칸 자리만 바꿈
    assert "display" not in wide_steps and "font-size" not in wide_steps
    phone = phone.replace(wide_steps, "")
    assert "fph-dr__hd" not in phone and "display: none" not in phone.split(".fph-dr__steps.has-hd, .fph-pane__sl {")[1].split("}")[0]


# --------------------------------------------------------------------------- #
# D4 — 날짜 줄 완료 네모 체크 = 찾기 탭 체크
# --------------------------------------------------------------------------- #
def test_d4_done_box_has_the_same_check_as_the_search_tab(client, cohort) -> None:
    kim = worker("cut", name="김재단")
    steps = [{"key": k, "label": lb, "done": k == "cut", "at": "2026-11-29T01:00:00+00:00" if k == "cut" else None,
              "by_name": "김재단" if k == "cut" else None, "via": "sheet" if k == "cut" else None}
             for k, lb in (("cut", "재단"), ("edge", "엣지"), ("assemble", "조립"), ("inspect", "검수"))]
    order = plain_order(2, day=0, name="윤봄", extra={"production": {"steps": steps}})
    for j in range(2):
        _mark(order, j, "DONE", kim)
    oid = order.id
    row = _row(open_home(client, worker(None, name="반장"), tab=None), oid)
    assert row.count('<span class="fph-dr__st is-done"') == 1
    assert f"<i>{CHECK}</i>" in row and row.count(CHECK) == 1  # 완료 칸에만
    assert row.count("<i></i>") == 2  # 대조 — 안 끝난 칸은 빈 네모(엣지 칸은 날짜 줄에 없다 — 2026-12-10 보기만)
    found = _get(client, HOME + "?tab=all")
    assert f"<i>{CHECK}</i>" in found  # 찾기 탭 칸과 같은 그림(같은 글자)
    assert CHECK in (ROOT / "templates/production/partials/home_all.html").read_text(encoding="utf-8")


def test_d4_check_css_is_white_and_same_ratio_as_search_tab() -> None:
    box = _rules(CSS, ".fph-dr__st i")
    assert "color: #fff" in box and "display: flex" in box and "align-items: center" in box and "justify-content: center" in box
    assert "font-size: calc(18px * var(--foms-fs, 1))" in box and "width: 34px" in box
    search = _rules(CSS, ".foms-prod-home__st i")
    assert "width: 52px" in search and "font-size: calc(28px * var(--foms-fs, 1))" in search
    assert abs(18 / 34 - 28 / 52) < 0.01  # 같은 비율
    assert "background: var(--fph-dw-ok)" in _rules(CSS, ".fph-dr__st.is-done i")  # 흰 체크는 초록 칸 위


# --------------------------------------------------------------------------- #
# D3 — 레일 화면 크기 손잡이 꼴(생산 첫 화면만)
# --------------------------------------------------------------------------- #
def test_d3_rail_zoom_has_a_clear_name_and_a_different_shape_only_on_production_home() -> None:
    block = _blocks(CSS, TABLET_LANDSCAPE)
    sel = "body:has(.foms-prod-home-page) .foms-tablet-rail .foms-ui-zoom--rail"
    name = _rules(block, sel + "::before")
    assert 'content: "화면 크기"' in name
    size = re.search(r"font-size: calc\((\d+)px \* var\(--foms-fs, 1\)\)", name)
    assert size and int(size.group(1)) >= 13 > 11  # 옛 레일 글 11px 보다 크게
    color = re.search(r"(?<![-\w])color: (#[0-9a-f]{6})", name).group(1)
    panel = _rules(block, sel)
    bg = re.search(r"background: (#[0-9a-f]{6})", panel).group(1)
    assert contrast_ratio(hex_rgb(color), hex_rgb(bg)) >= 4.5
    assert "border-color: transparent" in panel  # 테두리 없는 판
    assert "border-top: 0; border-bottom: 0" in _rules(block, sel + " .foms-ui-zoom__now")  # 칸 사이 줄 없음
    # 머리 줄 글자 손잡이는 흰 바탕 · 테두리 상자 그대로 — 레일 판 바탕과 다르다
    fs = _rules(block, ".foms-prod-home .foms-fs")
    assert "background: var(--fph-surface)" in fs and "border: 1px solid var(--fph-line2)" in fs
    assert bg.lower() != "#ffffff"
    # 다른 화면 레일(공용 꼴)은 그대로 — 이름 글 · 회색 판은 생산 첫 화면 몸통이 있을 때만
    assert "화면 크기\"" not in RAIL_CSS and "::before" not in RAIL_CSS.split(".foms-ui-zoom--rail", 1)[1].split("@media", 1)[0]
    plain = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
    assert all(line.strip().startswith("body:has(.foms-prod-home-page)") for line in plain.splitlines() if ".foms-ui-zoom--rail" in line)
