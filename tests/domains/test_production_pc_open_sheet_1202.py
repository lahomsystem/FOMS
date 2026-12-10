"""PC '남은 공정' 막힘 칸 → 날짜 탭 + 그 공정 도면 목록 창까지(사장님 2026-12-02 답 247 (가), 글자 그대로 "(가) 바로 창 열기").

질문 창 설명: "PC '남은 공정' 줄의 막힘 칸을 누르면 날짜 탭으로 가서 그 줄에 테두리만 생기고, 도면 목록 창은 공정 칸을 한 번 더 눌러야
열립니다." → "막힘 칸을 누르면 날짜 탭으로 가면서 그 공정의 도면 목록 창까지 엽니다."

막힘 칸 링크(``home_pc_macros.pc_qrow`` — ``?tab=parts&part=<공정>&order=<번호>``, 태블릿 '도면 카드' 화면과 같은 주소)를 PC 는 날짜 탭 +
그 줄 테두리로 그린다(``home_flow.resolve_home_tab`` · ``production_home_days`` 의 focus). 그 응답에만 창 틀(``home_pc_sheet.html``)이 열 공정
``data-foms-pc-sheet-open``(``home_flow.pc_sheet_open_part``)을 싣고, ``foms-production-pc-sheet.js`` 가 테두리 친 줄의 그 공정 칸을 공정 칸을
눌렀을 때와 같은 함수(``open``)로 연다. 한 기록에 한 번(``history.state`` 표 — 닫고 뒤로 · 앞으로 · 새로 고침으로 돌아와도 다시 안 뜬다).
칸이 없으면(줄이 그 장에 없음 · 도면 없음) · 창 틀이 없으면(도면 카드 읽기를 못 하는 사람) 지금처럼 테두리만 — 새 오류 창 없음.

대조군(표지 없음 · 창 안 열림): 보통 날짜 주소(``?day=``) · ``order=`` 만 · 찾기 탭 · 모르는 공정 이름 · 주문 번호 없음 · 태블릿(도면 카드
화면 그대로). 이름은 모두 지어낸 값이다. 되돌리면 실패: 표지가 없어지거나 JS 가 창을 안 열거나, 대조군에서 창이 열림.
"""
from __future__ import annotations

import json
import re
import time
from html import unescape
from pathlib import Path

import pytest

from foms.services.production.pc_view import EDIT_COOKIE, EDIT_COOKIE_PATH
from tests.domains.test_production_step_expand_screens import _RUN, FAKE_DOM, _node
from tests.support.production_factory_seed import PC
from tests.support.production_home_step_panel_seed import HOME, TABLET, add_order, get_html, set_cookies
from tests.support.production_home_step_panel_seed import login as home_login

ROOT = Path(__file__).resolve().parents[2]
VIEW_JS = ROOT / "static/js/production/foms-production-pc-sheet.js"
PIN = "20261203p"  # foms-production-pc-sheet.js — 12-02 x: 막힘 칸에서 온 날짜 탭은 그 공정 창을 바로(이 시험)
SCRIPTS = ["static/js/production/foms-production-sheet-parts.js", "static/js/production/foms-production-pc-sheet.js",
           "static/js/production/foms-production-pc-sheet-write.js"]


@pytest.fixture
def cohort(monkeypatch):
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _pc_lead(client) -> None:
    """PC 반장 + [고치기] 켬(막힘 칸은 [고치기] 켬일 때만 그린다)."""
    home_login(client)
    set_cookies(client, PC)
    client.set_cookie(EDIT_COOKIE, str(int(time.time())), domain="localhost", path=EDIT_COOKIE_PATH)


def _block_href(steps: str, oid: int) -> str:
    row = steps.split(f'data-foms-home-qrow="{oid}"', 1)[1].split('data-foms-home-qrow="', 1)[0]
    return unescape(re.search(r'<a class="fpc-hold is-cards" href="([^"]+)"', row).group(1))


def _box(page: str) -> str:
    return re.search(r"<div [^>]*data-foms-pc-sheet-box[^>]*>", page).group(0)


def _focus_row(page: str) -> str:
    return re.search(r'<div class="fpc-r[^"]*is-focus[^"]*" data-foms-home-dayrow="\d+"(.*?)</div>\n', page, re.S).group(0)


def test_pc_block_link_lands_on_date_tab_with_the_part_to_open(client, cohort):
    cut = add_order("가짜막힘재단", 1, pngs=3).id
    asm = add_order("가짜막힘조립", 2, done=("cut",), pngs=3).id
    _pc_lead(client)
    steps = get_html(client, HOME + "?tab=steps")
    for oid, part in ((cut, "cut"), (asm, "assemble")):
        href = _block_href(steps, oid)
        assert href == f"/erp/production/home?tab=parts&part={part}&order={oid}"  # 링크 주소는 그대로(태블릿 '도면 카드'와 같은 주소)
        page = get_html(client, href)
        assert 'data-foms-home-tab="date"' in page
        assert f'data-foms-pc-sheet-open="{part}"' in _box(page)  # 옛: 표지 없음 → 테두리만
        row = _focus_row(page)
        assert f'data-foms-home-dayrow="{oid}"' in row and f'data-foms-pc-sheet="{part}"' in row


def test_controls_have_no_open_mark(client, cohort):
    oid = add_order("가짜막힘재단", 1, pngs=3).id
    _pc_lead(client)
    for url in (f"?day={_day(1)}", f"?order={oid}", "?tab=all", f"?tab=parts&part=wood&order={oid}", "?tab=parts&part=cut",
                f'?tab=parts&part=cut"&order={oid}', f"?tab=steps&order={oid}"):
        page = get_html(client, HOME + url)
        assert "data-foms-pc-sheet-open" not in page, url
    set_cookies(client, TABLET)  # 태블릿 = '도면 카드' 화면 그대로(PC 창 틀 없음)
    page = get_html(client, HOME + f"?tab=parts&part=cut&order={oid}")
    assert "data-foms-pc-sheet-box" not in page and "data-foms-pc-sheet-open" not in page


def _day(off: int) -> str:
    import datetime

    from foms.services.datetime_kst import get_today_kst
    return (get_today_kst() + datetime.timedelta(days=off)).isoformat()


def _answer(client, oid: int, part: str) -> dict:
    q = f"order_id={oid}&part={part}"
    return {f"/api/production/part-sheet?{q}": client.get(f"/api/production/part-sheet?{q}").get_json(),
            f"/api/production/part-history?{q}": client.get(f"/api/production/part-history?{q}").get_json()}


def _run(tmp_path, page: str, answer: dict, steps: str, pre: str = "") -> None:
    """서버가 그린 진짜 PC 첫 화면 위에서 창 JS 셋을 Node 가짜 DOM 으로 돌린다(``pre`` = 스크립트 싣기 전 한 줄)."""
    (tmp_path / "page.html").write_text(page, encoding="utf-8")
    (tmp_path / "answer.json").write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
    run = _RUN.replace("JSON.parse(process.argv[4]).forEach", "%(pre)s\nJSON.parse(process.argv[4]).forEach")
    script = run % {"dom": json.dumps(FAKE_DOM), "steps": steps, "pre": pre}
    _node(tmp_path, script, str(tmp_path / "page.html"), str(tmp_path / "answer.json"), json.dumps(SCRIPTS))


def test_node_landing_opens_that_rows_window_like_a_cell_click(client, cohort, tmp_path):
    oid = add_order("가짜막힘재단", 1, pngs=3).id
    _pc_lead(client)
    page = get_html(client, _block_href(get_html(client, HOME + "?tab=steps"), oid))
    steps = f"""
  await flush(); await flush(); await flush();
  const box = $('[data-foms-pc-sheet-box]');
  assert.strictEqual(box.hidden, false, '막힘 칸에서 온 날짜 탭 = 창이 바로 열림(옛: 테두리만)');
  assert.strictEqual($('[data-foms-pc-sheet-title]').textContent, '재단 · 도면 3장');
  assert.strictEqual($('[data-foms-pc-sheet-sub]').textContent, '가짜막힘재단 #{oid}');
  const gets = calls.fetch.filter((c) => c.url.indexOf('/api/production/part-sheet?') === 0).map((c) => c.url);
  assert.deepStrictEqual(gets, ['/api/production/part-sheet?order_id={oid}&part=cut'], '그 줄 · 그 공정 한 번');
  assert.strictEqual(box.querySelectorAll('[data-foms-pc-sheet-act="check"]').length, 3, '[완료 처리] 셋 — 칸 누름과 같은 창');
"""
    _run(tmp_path, page, _answer(client, oid, "cut"), steps)


def test_node_controls_keep_the_window_closed(client, cohort, tmp_path):
    """대조군: 보통 날짜 주소 · 같은 기록에 이미 한 번 연 뒤(뒤로 · 앞으로 · 새로 고침) · 칸이 없는 줄(도면 0장) · 그 장에 없는 주문."""
    oid = add_order("가짜막힘재단", 1, pngs=3).id
    bare = add_order("가짜도면없음", 1, pngs=0).id
    _pc_lead(client)
    landing = HOME + f"?tab=parts&part=cut&order={oid}"
    closed = """
  await flush(); await flush();
  assert.strictEqual($('[data-foms-pc-sheet-box]').hidden, true, '창 안 열림');
  assert.strictEqual(calls.fetch.filter((c) => c.url.indexOf('/api/production/part-sheet?') === 0).length, 0);
"""
    cases = (("plain", HOME + f"?day={_day(1)}", ""),
             ("seen", landing, "ctx.history.state = { fomsErpShell: true, fomsPcOpen: 1 };"),
             ("bare", HOME + f"?tab=parts&part=cut&order={bare}", ""),
             ("gone", HOME + "?tab=parts&part=cut&order=987654", ""))
    for name, url, pre in cases:
        page = get_html(client, url)
        (tmp_path / name).mkdir()
        _run(tmp_path / name, page, _answer(client, oid, "cut"), closed, pre)


def test_js_opens_once_per_history_entry_and_pin_bumped():
    js = VIEW_JS.read_text(encoding="utf-8")
    assert len(js.splitlines()) < 300
    assert "box.getAttribute('data-foms-pc-sheet-open')" in js and "'[data-foms-home-dayrow].is-focus'" in js
    assert "fomsPcOpen" in js and "open(" in js
    for rel in ("templates/production/partials/home_scripts.html", "templates/production/sheet.html"):
        assert f"foms-production-pc-sheet.js') }}}}?v={PIN}" in (ROOT / rel).read_text(encoding="utf-8"), rel
