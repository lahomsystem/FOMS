"""도면 작업실 PC 첫 화면 새 판(B4) — 화면 틀 · 분기 · 싣는 파일 · 인라인 스타일 계약(2026-12-15).

시안 drawing-workbench-mockup.html viewB4(L660-733) · paneB4 의 고정 문구가 판 틀에 그대로 있는지,
스위치가 꺼지면(board_b4 = None) 지금 화면(프로세스 맵 · 옛 PC 카드)이 그대로인지, 새 파일을 싣는 방식 · 300줄 · 이스케이프를 잠근다.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from tests.support.asset_urls import asset_url_call

ROOT = Path(__file__).resolve().parents[2]
BODY = "templates/drawing/partials/workbench_dashboard_body.html"
BOARD = "templates/drawing/partials/workbench_board_b4.html"
CSS = "static/css/contexts/drawing/workbench-board-b4.css"
JS_FILES = (
    "static/js/drawing/workbench-board-data.js",
    "static/js/drawing/workbench-board-render.js",
    "static/js/drawing/workbench-board-actions.js",
)
DASHBOARD_JS = "static/js/drawing/workbench-dashboard.js"


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _render_board(app, rows: list[dict], meta: dict) -> str:
    with app.test_request_context("/erp/drawing-workbench"):
        tpl = app.jinja_env.get_template("drawing/partials/workbench_board_b4.html")
        return tpl.render(board_b4={"rows_json": json.dumps(rows, ensure_ascii=False),
                                    "meta_json": json.dumps(meta, ensure_ascii=False)},
                          erp_mobile_v2_enabled=False)


# --- 분기 -------------------------------------------------------------------


def test_body_branches_on_board_b4() -> None:
    body = _read(BODY)
    assert "{% set _board_b4_on = board_b4 and (wide_viewport_surfaces or not erp_mobile_v2_enabled) %}" in body
    # 켜지면 새 판, 꺼지면 옛 PC 카드 그대로.
    assert ("{% if _board_b4_on %}{% include 'drawing/partials/workbench_board_b4.html' %}"
            "{% elif wide_viewport_surfaces or not erp_mobile_v2_enabled %}") in body
    # 프로세스 맵은 꺼졌을 때만.
    head, rest = body.split("{% if not _board_b4_on %}", 1)
    assert "dw-process-map" not in head
    assert rest.index("dw-process-map") < rest.index("{% endif %}")
    # 휴대폰 분기 · 담당 지정 창은 분기 밖 그대로.
    assert "{% if erp_mobile_v2_enabled and mobile_width_surfaces %}" in body
    assert 'id="singleAssignModal"' in body


def test_body_switch_off_keeps_current_screen(app) -> None:
    """스위치 꺼짐(board_b4 None) — 새 판 틀이 안 나오고 옛 화면 조각이 그대로다."""
    from jinja2 import Environment

    env: Environment = app.jinja_env
    src = _read(BODY)
    # 분기 식만 떼어 그려 본다(전체 본문은 셸 · 하위 메뉴 맥락이 많이 필요하다).
    probe = env.from_string(
        "{% set _board_b4_on = board_b4 and (wide_viewport_surfaces or not erp_mobile_v2_enabled) %}"
        "{% if _board_b4_on %}NEW{% elif wide_viewport_surfaces or not erp_mobile_v2_enabled %}OLD{% endif %}")
    assert "{% set _board_b4_on" in src
    assert probe.render(board_b4=None, wide_viewport_surfaces=True, erp_mobile_v2_enabled=True) == "OLD"
    assert probe.render(board_b4=None, erp_mobile_v2_enabled=False) == "OLD"
    on = {"rows_json": "[]", "meta_json": "{}"}
    assert probe.render(board_b4=on, wide_viewport_surfaces=True, erp_mobile_v2_enabled=True) == "NEW"
    assert probe.render(board_b4=on, wide_viewport_surfaces=False, erp_mobile_v2_enabled=True) == ""


# --- 판 틀 문구(시안과 같게) ---------------------------------------------------


def test_board_frame_text_matches_mockup(app) -> None:
    html = _render_board(app, [], {"list_url": "/erp/drawing-workbench?list=1"})
    for text in (
        '<span class="name">도면 작업실</span>',
        ">내 할 일만</button>",
        'placeholder="고객 · 주문번호 찾기"',
        'aria-label="단계 켜고 끄기"',
        "대기중 <b", "작업중 <b", "수정 요청됨 <b", "확정 대기 <b", "<small>영업 차례</small>",
        "최종 도면 기다림 <b", "생산 중 <b",
        ">도면 마감일로 보기</button>", ">시공일로 보기</button>",
        "칸마다 내 일 먼저 → 마감 빠른 순",
        "이 날에 고를 주문이 없어요. 위 날짜 줄에서 다른 날을 눌러 보세요.",
        "위 날짜 줄에서 날을 누르면 그날 주문이 단계별 칸으로 펼쳐져요. 주문을 누르면 오른쪽에 자세한 내용과 할 일 단추가 나와요.",
    ):
        assert text in html, text
    # 12-20 사장님 "legacy 리스트는 없애" — 판에서 옛 목록으로 가는 단추를 뺐다.
    assert "목록으로 보기" not in html and "data-b4-list" not in html
    # 단계는 처음에 모두 켠다(사장님 2026-12-16 "기본으로 켜져 있어야" — 12-15 확정 대기 끔을 뒤집음).
    assert 'aria-pressed="false"' not in html.split('aria-label="단계 켜고 끄기"')[1].split('</span>')[0]
    for st in ("WAITING", "IN_PROGRESS", "RETURNED", "TRANSFERRED", "FINAL_WAIT", "PRODUCTION"):
        assert f'data-st2="{st}" aria-pressed="true"' in html
    # 2026-12-16 사장님 결정 "준비됨 칸 빼고 '생산 넘어감' 칸": 준비됨 칩이 없고, 생산 중 칩은 칸을 켜고 끄는 단추다(링크 아님).
    assert "생산 넘김 준비됨" not in html and 'data-st2="READY"' not in html
    assert ('<button type="button" class="b2-st st-pro b4-prod" data-st2="PRODUCTION" aria-pressed="true">'
            '생산 중 <b data-b4-n="PRODUCTION">0</b></button>') in html
    assert "data-b4-prod" not in html


def test_board_json_attrs_are_escaped(app) -> None:
    rows = [{"id": 1, "c": '"><script>alert(1)</script>', "st": "WAITING"}]
    html = _render_board(app, rows, {})
    assert "<script>alert(1)</script>" not in html
    assert "data-board-rows=" in html and "data-board-meta=" in html


# --- 규약 ----------------------------------------------------------------------


def test_no_inline_style_in_new_files() -> None:
    for rel in (BOARD, *JS_FILES):
        src = _read(rel)
        assert "style=" not in src, rel
        assert ".style.cssText" not in src, rel


def test_assets_and_defer() -> None:
    board = _read(BOARD)
    assert asset_url_call("css/contexts/drawing/workbench-board-b4.css") in board
    for rel in JS_FILES:
        name = rel.rsplit("/", 1)[1]
        m = re.search(r"<script[^>]*" + re.escape(name) + r"[^>]*>", board)
        assert m, name
        assert asset_url_call(rel.removeprefix("static/")) in m.group(0) and "defer" in m.group(0), name
    # 스크립트 순서: 셈 → 그리기 → 누르기.
    assert board.index("workbench-board-data.js") < board.index("workbench-board-render.js") < board.index(
        "workbench-board-actions.js")
    body = _read(BODY)
    assert asset_url_call(DASHBOARD_JS.removeprefix("static/")) in body


def test_js_files_under_300_lines_and_guarded() -> None:
    guards = ("window.FomsB4Data", "window.FomsB4Render", "window.FomsB4Actions")
    for rel, guard in zip(JS_FILES, guards):
        src = _read(rel)
        assert len(src.splitlines()) <= 300, rel
        assert f"if ({guard}) return;" in src, rel
    assert "data-b4-bound" in _read(JS_FILES[2])


def test_css_font_sizes_follow_zoom_variable() -> None:
    css = _read(CSS)
    sizes = re.findall(r"font-size:\s*([^;}]+)", css)
    assert sizes
    for value in sizes:
        assert value.strip().startswith("calc(") and "var(--foms-fs, 1)" in value, value
    # 시안 판 높이 · 반응형 자리.
    assert "@media (max-width: 1800px)" in css
    assert "@media (max-width: 1400px)" in css
    assert "@media (max-width: 760px)" in css


def test_render_escapes_text_fields() -> None:
    src = _read(JS_FILES[1])
    for field in ("esc(r.c)", "esc(r.dr)", "esc(r.sales)", "esc(r.r)"):
        assert field in src, field
    # 글 칸을 이스케이프 없이 붙이는 자리가 없다.
    assert not re.search(r"\+\s*r\.(c|dr|sales)\s*\+", src)
    assert "safeUrl(r.url)" in src


def test_old_list_keeps_list_flag_through_filter_and_reset() -> None:
    """[목록으로 보기](?list=1)로 온 사람이 조회 · 초기화를 눌러도 새 판으로 튕기지 않는다."""
    body = _read(BODY)
    form_at = body.index('erp-pro-filter-form')
    form_end = body.index('</form>', form_at)
    form = body[form_at:form_end]
    assert "request.args.get('list')" in form
    assert '<input type="hidden" name="list" value="1">' in form
    assert "erp_drawing_workbench_dashboard', list=1)" in form
    # 쪽 · 정렬 · 단계 링크는 지금 주소 인자를 그대로 잇는다(list 를 지우지 않는다).
    js = _read(DASHBOARD_JS)
    assert "params.delete('list')" not in js


def test_dashboard_js_assign_modal_works_on_board() -> None:
    js = _read(DASHBOARD_JS)
    assert ".b4-root[data-board-rows]" in js
    actions = _read(JS_FILES[2])
    assert "window.openSingleAssignModal(id)" in actions


@pytest.mark.parametrize("label", ["대기중", "작업중", "수정 요청됨", "확정 대기", "최종 도면 기다림", "생산 넘김 준비됨"])
def test_stage_labels_match_mockup(label: str) -> None:
    assert f"label: '{label}'" in _read(JS_FILES[0])


def test_default_view_is_construction_day():
    """처음 열면 시공일로 보기가 기본이다(2026-12-15 사장님 '시공일 기준으로 default')."""
    js = (ROOT / "static/js/drawing/workbench-board-data.js").read_text(encoding="utf-8")
    assert "key: 'cd', hide: {}" in js  # 단계 모두 켬(2026-12-16)
    board = (ROOT / "templates/drawing/partials/workbench_board_b4.html").read_text(encoding="utf-8")
    assert 'data-k="cd" aria-pressed="true"' in board
    assert 'data-k="dl" aria-pressed="false"' in board


def test_tablet_keeps_no_blank_room_for_request_handle():
    """12-20 사장님 "테블릿에서도 요청알람서랍 부분 공백제거해" — 손잡이 자리로 상세 칸 오른쪽을 비우지 않는다."""
    css = (Path(__file__).resolve().parents[2] / "static/css/contexts/drawing/workbench-board-b4.css").read_text(encoding="utf-8")
    assert "padding-right: 54px" not in css
    # 12-20 "요청 알람버튼이 최하단근처에 있는데, 중간으로 옮겨" — 태블릿도 PC 와 같은 세로 가운데 자리(서랍 CSS 기본값).
    assert ".dwrd-tab" not in css


def test_ready_pane_has_fix_final_link_besides_handover():
    """12-21 핫픽스: 최종 도면을 다 올린(READY) 칸에도 [최종 도면 고치기] — 작업실의 펜 · 올리기로 간다."""
    js = _read("static/js/drawing/workbench-board-render.js")
    assert "r.st === 'READY'" in js and "최종 도면 고치기" in js and "data-fix-final" in js
    css = _read(CSS)
    assert ".b4-root .b4-pane .act + .act { margin-top: 8px; }" in css
