"""생산 불량 ③단계 화면 — 알리기 작은 창(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md``
§2-2 · §2-4 · §3-5 · §4-2 · §8-1 ③, 사장님 답 132 · 139 · 161 · 162). '불량' 탭 줄의 메모 · 사진은 ``test_production_defect_board_extra_screen.py``.

서버가 그린 진짜 화면을 보고, JS 는 그 화면을 Node 가짜 DOM 에 얹어 돌린다(``tests/support/production_defect_report_node_checks.js``).
되돌리면 실패: 스위치가 꺼졌는데 창 · 새 JS · CSS 가 생기거나 칩 두 번이 사라짐 · 켰는데 칩이 남거나 창이 없음 · 사진 칸이 카메라만 엶(capture) · 메모가 100자를 넘게 받음 · 쓰기 단추가 없는 화면(PC [고치기] 꺼짐)에 창이 실림 ·
사진을 못 올렸는데 알림 · 알리기만 실패했는데 사진을 다시 올림 · 다시 누름이 다른 열쇠 · 창의 키가 뒤 화면까지 감.
이름은 모두 지어낸 값이다(박반장 · 정관리).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from foms.services.production.defect_board import EXTRA_ENV, SWITCH_ENV
from tests.domains.test_production_flow_read import cohort  # noqa: F401
from tests.support import production_home_step_panel_seed as sp
from tests.support.production_factory_seed import PC, TABLET, factory_user, set_cookies
from tests.support.production_part_claim_seed import login, make_order, make_user

ROOT = Path(__file__).resolve().parents[2]
HOME = "/erp/production/home"
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}
JS = "js/production/foms-production-defect-report.js?v=20261203s"
CSS = "css/contexts/production/defect-report.css?v=20261201a"
OPEN_SHEET = ('<button type="button" class="foms-prod-page__btn foms-prod-page__btn--bad" data-foms-defect-open data-foms-defect-name="가짜고객"'
              ' aria-haspopup="dialog">')


@pytest.fixture(autouse=True)
def _switches_off(monkeypatch):
    monkeypatch.delenv(EXTRA_ENV, raising=False)
    monkeypatch.delenv(SWITCH_ENV, raising=False)


@pytest.fixture
def extra_on(monkeypatch):
    monkeypatch.setenv(EXTRA_ENV, "on")


def _page(client, who, url: str, cookies: dict = TABLET) -> str:
    login(client, who)
    set_cookies(client, cookies)
    resp = client.get(url)
    assert resp.status_code == 200, (url, resp.status_code)
    return resp.get_data(as_text=True)


def _edit(cookies: dict) -> dict:
    return {**cookies, "foms_prod_edit": str(int(time.time()))}


def _dialog(html: str) -> str:
    start = html.index('<div class="foms-reason-sheet fdr" data-foms-defect-report')
    end = re.compile(r"data-foms-defect-report-send[^>]*>[^<]*</button>\s*</div>\s*</div>\s*</div>").search(html, start).end()
    return html[start:end]


def _node():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    return node


# --------------------------------------------------------------------------- #
# 스위치 꺼짐 = 지금 칩 두 번 그대로(답 161 — 창 · 새 JS · CSS 0)
# --------------------------------------------------------------------------- #
def test_switch_off_keeps_chip_flow_everywhere(client, cohort):
    lead = factory_user("박반장", factory=1, lead=True)
    order = make_order(1)
    sheet = f"/erp/production/sheet/{order.id}"
    pages = [_page(client, lead, sheet), _page(client, lead, sheet, PHONE), _page(client, make_user("정관리", role="ADMIN"), sheet, _edit(PC))]
    sp.login(client)
    sp.seed_cut_queue()
    sp.set_cookies(client, sp.TABLET)
    pages.append(sp.get_html(client, HOME + "?tab=steps"))
    for html in pages:
        assert "data-foms-sheet-defect-toggle" in html and "data-foms-sheet-defect-reason=\"파손\"" in html
        for new in ("data-foms-defect-open", "data-foms-defect-report", "defect-report.js", "defect-report.css"):
            assert new not in html, new


# --------------------------------------------------------------------------- #
# 스위치 켬 — [불량 알리기] = 창 열기, 칩 줄은 없다, 창 한 번(§2-2)
# --------------------------------------------------------------------------- #
def test_switch_on_sheet_opens_dialog_instead_of_chips(client, cohort, extra_on):
    lead = factory_user("박반장", factory=1, lead=True)
    order = make_order(1)
    html = _page(client, lead, f"/erp/production/sheet/{order.id}")
    assert OPEN_SHEET in html
    assert "data-foms-sheet-defect-toggle" not in html and "data-foms-sheet-defect-reasons" not in html
    assert html.count("data-foms-defect-report hidden") == 1 and html.count(JS) == 1 and html.count(CSS) == 1
    box = _dialog(html)
    assert re.findall(r'data-foms-defect-report-reason="([^"]+)"', box) == ["자재 불량", "가공 오류", "파손", "기타"]
    assert '<h2 class="foms-reason-sheet__title" id="foms-defect-report-title">불량 알리기</h2>' in box
    assert ">어떤 불량인가요?</p>" in box and ">사진 넣기</button>" in box and ">빼기</button>" in box
    file_input = re.search(r'<input type="file"[^>]*>', box).group(0)
    assert 'accept="image/*"' in file_input and "data-foms-no-capture" in file_input and "capture=" not in file_input
    memo = re.search(r'<input type="text"[^>]*data-foms-defect-report-memo[^>]*>', box).group(0)
    assert 'maxlength="100"' in memo and 'placeholder="한 줄로 적어 주세요 (안 적어도 돼요)"' in memo
    assert 'data-foms-defect-report-send aria-disabled="true">알리기</button>' in box and ">닫기</button>" in box
    assert "style=" not in box and "<script" not in box


def test_switch_on_phone_pc_edit_and_not_without_write_buttons(client, cohort, extra_on):
    lead = factory_user("박반장", factory=1, lead=True)
    admin = make_user("정관리", role="ADMIN")
    order = make_order(1)
    sheet = f"/erp/production/sheet/{order.id}"
    for html in (_page(client, lead, sheet, PHONE), _page(client, admin, sheet, _edit(PC))):
        assert "data-foms-defect-open" in html and html.count("data-foms-defect-report hidden") == 1 and html.count(JS) == 1
    client.delete_cookie("foms_prod_edit", domain="localhost")
    viewer = _page(client, admin, sheet, PC)  # PC [고치기] 꺼짐 = 쓰기 단추 없음 → 창 · JS · CSS 도 없음
    for new in ("data-foms-defect-open", "data-foms-defect-report", "defect-report.js", "defect-report.css"):
        assert new not in viewer, new


def test_switch_on_home_step_panel(client, cohort, extra_on):
    sp.login(client)
    first, *_rest = sp.seed_cut_queue()
    sp.set_cookies(client, sp.TABLET)
    html = sp.get_html(client, HOME + "?tab=steps")
    assert (f'<button type="button" class="fph-sp__act is-bad" data-foms-defect-open data-foms-defect-name="{first.customer_name}"'
            ' aria-haspopup="dialog">') in html
    assert "data-foms-sheet-defect-toggle" not in html and "fph-sp__chips" not in html
    assert html.count("data-foms-defect-report hidden") == 1 and html.count(JS) == 1 and html.count(CSS) == 1


# --------------------------------------------------------------------------- #
# Node — 창 흐름(§8-1 ③): 열기 요청 0 · 사유 없음 요청 0 · 사유만 = 한 번 · 사진 실패 = 알리기 0 · 알리기 실패 뒤 = 같은 열쇠 · 사진 다시 안 올림
# --------------------------------------------------------------------------- #
def test_dialog_flow_node(client, cohort, extra_on, tmp_path):
    node = _node()
    lead = factory_user("박반장", factory=1, lead=True)
    order = make_order(1)
    page = tmp_path / "sheet.html"
    page.write_text(_page(client, lead, f"/erp/production/sheet/{order.id}"), encoding="utf-8")
    proc = subprocess.run([node, str(ROOT / "tests/support/production_defect_report_node_checks.js"), str(page),
                           json.dumps({"order_id": order.id, "name": "가짜고객"}, ensure_ascii=False)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0 and proc.stdout.strip().endswith("OK"), proc.stdout + proc.stderr
