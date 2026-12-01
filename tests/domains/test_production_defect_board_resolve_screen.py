"""생산 '불량' 탭 ②단계 화면 — 줄 끝 [처리했어요] · 처리된 줄 흐림 · "<이름> 처리" / "M/D HH:MM" · [처리 취소] · 처리 JS
(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §2-1-5 · §2-1-6 · §2-4 · §8-1 ②, 사장님 답 131 · 134 · 140 · 142).

서버가 그린 진짜 화면(템플릿)을 보고, JS 는 그 화면을 Node 가짜 DOM 에 얹어 돌린다(``tests/support/production_defects_node_checks.js``).
되돌리면 실패: 단추가 파트 계정 · 영업 · 파트도 반장도 아닌 생산팀 · PC [고치기] 꺼짐에 보임 · 반장 · 관리자 태블릿 · 폰에 안 보임 ·
처리된 줄이 안 흐림 · 처리 글 · [처리 취소]가 없음 · 처리해도 탭 숫자가 줄어듦 · 처리 JS 가 다른 탭 · 꺼진 스위치에 실림 · JS 가 다시 읽거나
실패를 원래대로 안 돌림. 이름은 모두 지어낸 값이다(박반장 · 박엣지 · 서하나 · 정관리 · 정하늘).
"""
from __future__ import annotations

import datetime
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from foms.services.datetime_kst import get_today_kst
from foms.services.production.defect_board import SWITCH_ENV
from foms.services.production.defect_board_read import kst_day_start_utc
from tests.domains.test_production_defect_board_resolve import _defect
from tests.domains.test_production_flow_read import _order, cohort  # noqa: F401
from tests.support.production_factory_seed import PC, TABLET, factory_user, set_cookies
from tests.support.production_part_claim_seed import login, make_user

ROOT = Path(__file__).resolve().parents[2]
SWITCH = SWITCH_ENV
HOME = "/erp/production/home"
DEFECTS = HOME + "?tab=defects"
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}
JS_PIN = "20261201a"
CSS_PIN = "20261201b"


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch):
    monkeypatch.setenv(SWITCH, "on")


# --------------------------------------------------------------------------- #
# 화면 — 단추는 반장 · 관리자 + 쓰기 단추 기기(§2-1-6), 처리된 줄 흐림 · 처리 글 · [처리 취소](§2-1-5)
# --------------------------------------------------------------------------- #
def _page(client, who, url: str = DEFECTS, cookies: dict = TABLET) -> str:
    login(client, who)
    set_cookies(client, cookies)
    resp = client.get(url)
    assert resp.status_code == 200, (url, resp.status_code)
    return resp.get_data(as_text=True)


def _line(html: str, defect_id: int) -> str:
    here = html.index(f'data-foms-defect="{defect_id}"')
    start = html.rindex("<div", 0, here)
    nxt = html.find('data-foms-defect="', here + 10)
    return html[start:nxt if nxt > 0 else len(html)]


def _world():
    order = _order("정하늘", 2)
    base = kst_day_start_utc(get_today_kst())
    open_id = _defect(order.id, base + datetime.timedelta(hours=2), reason="가공 오류")
    done_id = _defect(order.id, base + datetime.timedelta(hours=1), reason="파손", resolved_by_name="박반장",
                      resolved_at=base + datetime.timedelta(hours=16, minutes=20))  # 한국 시각 오늘 16:20(base = 한국 0시의 UTC)
    return order, open_id, done_id


def test_lead_tablet_sees_buttons_dim_line_and_undo(client, cohort):
    _order_seed, open_id, done_id = _world()
    html = _page(client, factory_user("박반장", factory=1, lead=True))
    today = get_today_kst()
    open_line, done_line = _line(html, open_id), _line(html, done_id)
    assert 'class="fph-dr fdf-r"' in open_line and "is-done" not in open_line.split(">")[0]
    assert ('<button type="button" class="foms-prod-home__btn foms-prod-home__btn--pri" data-foms-defect-act="resolve">'
            '처리했어요</button>') in open_line
    assert 'class="fph-dr fdf-r is-done"' in done_line
    assert f'<span class="fdf-ok"><b>박반장 처리</b><small>{today.month}/{today.day} 16:20</small></span>' in done_line
    assert '<button type="button" class="foms-prod-home__btn" data-foms-defect-act="unresolve">처리 취소</button>' in done_line
    assert "data-foms-defect-act=\"resolve\"" not in done_line
    assert 'data-foms-defect-me="박반장"' in html
    assert f"js/production/foms-production-defects.js?v={JS_PIN}\" defer" in html
    assert f"css/contexts/production/defects.css?v={CSS_PIN}" in html
    listed = html.index("data-foms-defect-list")
    assert ' style="' not in html[listed:html.index("</section>", listed)]


def test_tab_count_keeps_resolved_lines(client, cohort):
    """탭 숫자 = 오늘 알린 수 — 처리해도 그대로(답 134)."""
    _world()
    html = _page(client, factory_user("박반장", factory=1, lead=True))
    assert re.search(r'href="/erp/production/home\?tab=defects"[^>]*>불량 <small class="is-hot">2</small></a>', html)


def test_part_account_sees_resolved_text_but_no_buttons(client, cohort):
    _order_seed, open_id, done_id = _world()
    html = _page(client, factory_user("박엣지", factory=1, part="edge"))
    assert "data-foms-defect-act" not in html and "foms-production-defects.js" not in html
    assert "data-foms-defect-me" not in html
    assert '<span class="fdf-ok"><b>박반장 처리</b>' in _line(html, done_id)
    assert "fdf-end" not in _line(html, open_id)  # 처리 전 줄 끝 칸 없음 — 지금(①) 줄 그대로


@pytest.mark.parametrize("who", ["sales", "plain"])
def test_viewers_without_resolve_right_get_no_buttons(client, cohort, who):
    _world()
    person = make_user("서하나", team="SALES") if who == "sales" else make_user("생산팀")
    html = _page(client, person, cookies=TABLET)
    assert "data-foms-defect-act" not in html and "foms-production-defects.js" not in html
    assert "박반장 처리" in html


def test_pc_admin_needs_edit_switch(client, cohort):
    _order_seed, open_id, done_id = _world()
    admin = make_user("정관리", role="ADMIN")
    html = _page(client, admin, cookies=PC)
    assert "data-foms-defect-act" not in html and "foms-production-defects.js" not in html  # [고치기] 꺼짐
    assert '<span class="fdf-ok"><b>박반장 처리</b>' in _line(html, done_id) and 'class="fpc-r fpc-r--mini fdf-pr is-done"' in html
    on = _page(client, admin, cookies={**PC, "foms_prod_edit": str(int(time.time()))})
    assert 'data-foms-defect-act="resolve"' in _line(on, open_id) and 'data-foms-defect-act="unresolve"' in _line(on, done_id)
    assert "foms-production-defects.js" in on


def test_end_cell_sits_above_pc_row_link_and_undo_is_not_dimmed():
    """PC 줄은 이름 링크가 줄 전체를 덮는다(pc.css .fpc-nm::after) — 끝 칸이 그 위가 아니면 [처리했어요]를 눌러도 작업 시트로 간다
    (2026-12-01 실화면 Playwright 가 잡음). 흐림은 끝 칸 밖 칸과 처리 글에만 — [처리 취소] 단추는 흐리지 않는다(§2-1-5)."""
    css = (ROOT / "static/css/contexts/production/defects.css").read_text(encoding="utf-8")
    assert ".fdf-end { position: relative; z-index: 1;" in css
    assert ".fdf-r.is-done > :not(.fdf-end), .fdf-pr.is-done > :not(.fdf-end), .is-done > .fdf-end > .fdf-ok { opacity: .55; }" in css
    assert ".fpc-nm::after { content: \"\"; position: absolute; inset: 0;" in (ROOT / "static/css/contexts/production/pc.css").read_text(
        encoding="utf-8")  # 덮는 링크가 사라지면 이 시험도 고칠 때다


def test_phone_lead_gets_buttons(client, cohort):
    _order_seed, open_id, _done = _world()
    html = _page(client, make_user("박반장", lead=True), cookies=PHONE)
    assert 'data-foms-defect-act="resolve"' in _line(html, open_id)


def test_other_tabs_and_switch_off_have_no_resolve_markup(client, cohort, monkeypatch):
    _world()
    lead = make_user("박반장", lead=True)
    for url in (HOME, HOME + "?tab=changes"):
        assert "foms-production-defects.js" not in _page(client, lead, url)
    monkeypatch.setenv(SWITCH, "off")
    html = _page(client, lead, DEFECTS)
    assert "data-foms-defect" not in html and "foms-production-defects.js" not in html


def test_resolve_js_passes_node_check(client, cohort, tmp_path):
    """JS 는 서버가 그린 진짜 화면 위에서 돈다 — 누르면 그 자리에서 바뀌고(요청 한 번) · 실패하면 원래대로 + 상태 줄 글 · 탭 숫자 그대로."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    js = ROOT / "static/js/production/foms-production-defects.js"
    assert len(js.read_text(encoding="utf-8").splitlines()) < 300
    syntax = subprocess.run([node, "--check", str(js)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert syntax.returncode == 0, syntax.stderr
    _world()
    html = _page(client, factory_user("박반장", factory=1, lead=True))
    start = html.index('<section class="foms-prod-home')
    section = html[start:html.index("</section>", start) + len("</section>")]
    page = tmp_path / "defects.html"
    page.write_text(section, encoding="utf-8")
    proc = subprocess.run([node, str(ROOT / "tests/support/production_defects_node_checks.js"), str(page)], capture_output=True,
                          text=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0 and proc.stdout.strip().endswith("OK"), proc.stdout + proc.stderr
