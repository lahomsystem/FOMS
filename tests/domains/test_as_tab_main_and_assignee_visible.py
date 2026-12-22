"""AS 탭 카드 · 자세히 · 재접수 시트가 같은 '본 시공자 · AS 기사 · 이력 한 줄'을 보인다 — 설계서 2026-12-22-as-main-installer-visible U5."""
from __future__ import annotations

import re
from pathlib import Path

from tests.domains.test_as_assignees import _complete
from tests.domains.test_as_cancel import _login, _order, _register

_ROOT = Path(__file__).resolve().parents[2]
_LINE = "최초 가짜기사 › AS 가짜이기복 › AS 가짜김대수"


def _make_two_cycles(client) -> int:
    oid = _order(stage="COMPLETED")
    _register(client, oid, "첫 접수", as_worker_names=["가짜이기복"])
    _complete(client, oid)
    _register(client, oid, "둘째 접수", as_worker_names=["가짜김대수"])
    _complete(client, oid)
    return oid


def _card_html(client, monkeypatch) -> tuple[str, int]:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    user = _login(client)
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    oid = _make_two_cycles(client)
    resp = client.get("/erp/as?tab=completed&view=fragment", headers={"X-FOMS-ERP-SHELL": "1"})
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    start = body.index(f'id="as-card-{oid}"')
    return body[start:body.index("</article>", start)], oid


def test_card_shows_main_and_assignee_and_passes_all_three_to_sheet(client, monkeypatch) -> None:
    card, oid = _card_html(client, monkeypatch)
    assert "본 시공자" in card and "AS 기사" in card
    assert re.search(r'class="erp-as-main-installer">가짜기사<', card)
    assert "가짜김대수" in card
    # 재접수 시트로 넘기는 값(시트가 같은 글을 그린다)
    assert 'data-as-main-names="가짜기사"' in card
    assert 'data-as-assignee-names="가짜김대수"' in card
    assert f'data-as-history-line="{_LINE}"' in card


def test_detail_shows_same_values_and_history_line(client, monkeypatch) -> None:
    _card, oid = _card_html(client, monkeypatch)
    resp = client.get(f"/erp/as/card-detail/{oid}")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert re.search(r'class="erp-as-main-installer">가짜기사<', html)
    assert "AS 기사" in html and "가짜김대수" in html
    assert "시공자 이력" in html and _LINE in html


def test_sheet_script_draws_the_same_lines() -> None:
    js = (_ROOT / "static/js/cs/as-reintake-sheet.js").read_text(encoding="utf-8")
    assert "data.asMainNames" in js and "data.asAssigneeNames" in js and "data.asHistoryLine" in js
    assert "'본 시공자 '" in js and "' · AS 기사 '" in js and "'시공자 이력 '" in js


def test_pc_table_names_both_people_in_one_cell(client, monkeypatch) -> None:
    """PC 표의 'AS 기사' 칸 아래에 본 시공자와 이력이 함께 보인다(사장님 "메인 시공자는 as 접수를 해도 빠지면 안 돼")."""
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "false")
    _login(client)
    oid = _make_two_cycles(client)
    body = client.get("/erp/as?tab=completed").get_data(as_text=True)
    assert '<th data-col-key="workers">AS 기사<' in body
    start = body.index('data-field="construction_workers"', body.index("<tbody"))
    cell = body[start:body.index("</td>", start)]
    assert "가짜김대수" in cell and "본 시공자" in cell and _LINE in cell
    assert re.search(r'class="erp-as-main-installer">가짜기사<', cell), oid


def test_reintake_sheet_lets_office_pick_the_as_installer() -> None:
    html = (_ROOT / "templates/cs/partials/as_reintake_sheet.html").read_text(encoding="utf-8")
    field = html[html.index("data-as-reintake-worker") - 300:html.index("data-as-reintake-worker") + 300]
    assert "AS 기사" in field and 'list="datalist-construction-workers"' in field
    assert "안 고르면 미정으로 둡니다." in field
