"""도면 상세 화면의 단추 권한과 주문 변경 · 말풍선 규칙을 옛 함수와 바로 견준다."""

from __future__ import annotations

import copy
import itertools
from types import SimpleNamespace
from typing import Any

import pytest

import foms.web.drawing.workbench as old
from models import Order
from tests.areas.drawing_detail.detail_world import ADDED, COLOR, FIRST_FILL, SIZE, changed, full
from tests.areas.drawing_workbench.board_sides import text
from tests.areas.drawing_workbench.drawer_world import revision

import foms.areas.drawing_detail.service.detail_buttons as buttons  # isort: skip
import foms.areas.drawing_detail.service.detail_order_change as order_change  # isort: skip
from tests.support.drawing_new_names import in_code

import foms.areas.drawing_detail.service.detail_page as page  # isort: skip

STATUSES = ("PENDING", "TRANSFERRED", "RETURNED", "CONFIRMED")
TRANSFERS = (None, {}, {"by_user_id": None}, {"by_user_id": 7}, {"by_user_id": "7"}, {"by_user_id": 8}, {"by_user_id": "글자"}, {"by_user_id": [7]})


def _person(number: int, team: str | None, role: str) -> SimpleNamespace:
    return SimpleNamespace(id=number, username="u", name="홍길동", team=team, role=role, partner_org_id=None, is_active=True)


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION"])
def test_buttons_are_the_same_for_every_mix(app: Any, stage: str) -> None:
    people = [None, *(_person(number, team, role) for number in (7, "7") for team in ("DRAWING", " DRAWING ", "SALES", None, "")
                      for role in ("STAFF", "MANAGER", "ADMIN", "VIEWER"))]
    seen = set()
    with app.app_context():
        for holder, checked in itertools.product((7, 8), (True, False)):
            document = {"workflow": {"stage": stage}, "assignments": {"drawing_assignee_user_ids": [holder]},
                        "drawing_transfer_history": [revision(SimpleNamespace(id=9, name="이영희"), 1, review_check={"checked": checked})]}
            order = Order(id=1, structured_data=document, status=stage, erp_stage_code=stage, manager_name="이영희")
            for who, status, transfer in itertools.product(people, STATUSES, TRANSFERS):
                want = old._detail_button_permissions(who, order, document, status, transfer)
                got = buttons.detail_button_permissions(who, order, document, status, transfer)
                assert text(tuple(got)) == text(want), (who, status, transfer)
                assert list(got.for_page().values()) == list(want[2:])
                seen.add((got.can_cancel_transfer, got.can_transfer))
    # 전달할 수 있는지와 전달을 취소할 수 있는지가 엇갈린 사람까지 모두 나왔는지 본다.
    assert seen == set(itertools.product((True, False), repeat=2))


@pytest.mark.parametrize("events", [
    [], [changed(1, COLOR)], [changed(2, COLOR, acked=True, acked_by_name="홍길동", acked_at="2026-03-08 01:00:00"), changed(1, SIZE)],
    [{"changes": [COLOR, "글자", SIZE, {"label": "", "path": "p"}, {"path": "q"}, {"label": " 항목 2  규격 "}]}], [{"acked": True}, {"changes": None}],
    [{"acked": 1, "changes": [COLOR, COLOR]}]])
def test_one_line_summary_is_the_same(events: list[Any]) -> None:
    assert text(order_change._build_order_change_line(events)) == text(old._build_order_change_line(events))


def test_thread_is_the_same_without_an_order_number(staff: Any) -> None:
    history = full(staff)(3)["drawing_transfer_history"]
    more = [changed(5, ADDED), {"action": "erp_order_changed", "changes": [FIRST_FILL]}, {"action": "erp_order_changed", "changes": [COLOR]},
            {"action": "ERP_ORDER_CHANGED", "changes": []}, {"action": "ERP_ORDER_CHANGED"}, {"action": "TRANSFER", "changes": []},
            {"action": "TRANSFER", "changes": [COLOR, FIRST_FILL]}, {"action": "TRANSFER", "files": "글자"}, {"action": "TRANSFER", "files": None},
            {"action": "request_revision"}, {"action": None, "action_label": "따로 적은 이름"}]
    for rows in (history, history + more, more, []):
        for number in (None, 3, 4):
            want, got = (in_code(code, "_build_handoff_thread")(copy.deepcopy(rows), number) for code in (old, page))
            assert text(got) == text(want)
        assert page._history_file_names(rows) == old._history_file_names(rows)
    odd = [{"files": [{"key": " k ", "filename": "a"}, {"key": "k", "filename": "b"}, {"key": 3, "filename": 4}, {"key": "m"}, "글자"],
            "previous_current_files": "글자"}, "글자", {"previous_current_files": [{"key": "p", "filename": "q"}]}]
    assert page._history_file_names(odd) == old._history_file_names(odd) == {"k": "a", "3": "4", "p": "q"}
