"""폰 시공 탭 AS 방문 카드에서 AS 를 끝낸다(사장님 2026-12-22 "이런 AS 건도 시공탭에서 완료 및 처리 할 수 있게 해").

- 열린 AS 방문 카드(시공 권한) → 큰 단추 [AS 처리 완료] = 현장 상세 '완료' 탭(tab=done) 링크.
- 대조군: 권한 없음 → 단추 없음 · AS 가 끝난 카드 → 단추 없이 초록 'AS 완료' 배지 · 보통 시공 카드엔 이 단추가 없다.
- 카드 값 as_completed 는 AS 건 상태가 COMPLETED 일 때만 참(건이 없거나 열려 있으면 거짓).
"""
from __future__ import annotations

from tests.support import construction_home_paths as home_code

TEMPLATE = "construction/partials/mobile_site_card.html"
AS_CARD = {"id": 5674, "customer": "가나다", "day": "2026-12-17", "phase": "wait", "phase_label": "AS 방문",
           "as_visit": True, "address": "어느 시 어느 길 1", "map_query": "어느 시 어느 길 1"}


def _card(app, card: dict, *, can: bool = True) -> str:
    with app.test_request_context():
        mod = app.jinja_env.get_template(TEMPLATE).make_module({"flag_remake": True})
        return str(mod.site_card(card, can=can))


def test_open_as_visit_card_has_done_button(app) -> None:
    html = _card(app, {**AS_CARD, "as_open": True, "as_label": "AS 접수", "as_completed": False})
    assert "data-fld-as-done-go" in html and "AS 처리 완료" in html
    assert "focus_order=5674" in html and "tab=done" in html
    assert "fld-card--alert" in html and "AS 방문" in html
    # AS 건이 아예 없는 AS 방문도 열린 것으로 본다(현장 상세와 같은 기준)
    assert "data-fld-as-done-go" in _card(app, {**AS_CARD, "as_open": False, "as_completed": False})


def test_no_button_without_permission_or_when_finished(app) -> None:
    assert "data-fld-as-done-go" not in _card(app, {**AS_CARD, "as_open": True, "as_completed": False}, can=False)
    fin = _card(app, {**AS_CARD, "as_open": False, "as_completed": True})
    assert "data-fld-as-done-go" not in fin
    assert "AS 완료" in fin and "fld-badge--done" in fin and "fld-card--done" in fin and "fld-card--alert" not in fin
    normal = _card(app, {**AS_CARD, "as_visit": False, "phase": "doing", "phase_label": "시공중", "as_completed": True})
    assert "data-fld-as-done-go" not in normal and "완료 준비" in normal and "AS 완료" not in normal


def _sd(*tos: str) -> dict:
    return {"as_lifecycle": {"current_cycle_id": "c1", "cycles": [
        {"cycle_id": "c1", "transitions": [{"to": t} for t in tos]}]}}


def test_as_cycle_completed_flag() -> None:
    assert home_code.as_cycle_completed(_sd("RECEIVED", "IN_PROGRESS", "COMPLETED")) is True
    assert home_code.as_cycle_completed(_sd("RECEIVED")) is False      # 대조군: 열린 건
    assert home_code.as_cycle_completed(_sd()) is False                 # 대조군: 옮김 없음 = 접수
    assert home_code.as_cycle_completed({}) is False                    # 대조군: AS 건 없음
