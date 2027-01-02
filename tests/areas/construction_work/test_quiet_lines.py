"""시공 처리의 드문 갈래를 옛 코드와 새 코드에 같은 자료로 물어 같은 답 · 같은 저장인지 본다."""

from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.api.construction import item_done as old_item
from foms.api.construction import visit_fail as old_fail
from foms.areas.construction_work.service import item_visit, visit_fail, visit_parts
from foms.areas.construction_work.service.requests import WorkRequest
from models import Order, OrderConstructionAttempt


def _house(**columns: Any) -> Order:
    order = Order(received_date="2026-12-01", customer_name="홍길동", phone="010-0000-0000", address="서울 어딘가 1",
                  product="붙박이장", status="CONSTRUCTION", is_erp_order=True, structured_data={}, **columns)
    db_session.add(order)
    db_session.commit()
    return order


SEALED = [(["1", "2"], set()), (None, set()), ("3", set()),
          ({"before": ["4", "글"], "after": None, "signature_att_id": 5}, {4, 5}),
          ({"after": [6, None], "signature_att_id": "없음"}, {6})]


@pytest.mark.parametrize("evidence, numbers", SEALED, ids=repr)
def test_sealed_attachment_numbers(app, evidence, numbers):
    order_id = _house().id
    db_session.add(OrderConstructionAttempt(order_id=order_id, status="COMPLETED", evidence=evidence))
    db_session.commit()
    want = old_fail._sealed_attachment_ids(db_session, order_id)
    assert visit_fail._sealed_attachment_ids(db_session, order_id) == want == numbers


@pytest.mark.parametrize("receipt_id", [None, "", "00000000-0000-0000-0000-000000000000"])
def test_remembering_an_answer_without_a_receipt_changes_nothing(app, receipt_id):
    old_item._remember_response(db_session, receipt_id, {"success": True})
    old_changes = (list(db_session.new), list(db_session.dirty))
    visit_parts.remember_response(db_session, receipt_id, {"success": True})
    assert (list(db_session.new), list(db_session.dirty)) == old_changes == ([], [])


@pytest.mark.parametrize("gone", ["missing", "deleted"])
def test_split_complete_of_an_order_that_is_gone(app, gone):
    order_id = 987654 if gone == "missing" else _house(deleted_at=datetime.datetime(2026, 12, 1)).id
    user = SimpleNamespace(id=1, name="홍길동", role="ADMIN", team="CS")
    work = WorkRequest({"completion_note": "끝"}, 1, user, None, "key-1")
    with app.test_request_context(json=work.body, headers={"Idempotency-Key": "key-1"}):
        old_body, old_status = old_item.split_complete_response(
            db_session, order_id, body=work.body, user=user, user_id=1, override=None)
        new_body, new_status = item_visit.split_complete_response(db_session, order_id, work)
        assert (new_status, new_body) == (old_status, old_body.get_json())
    assert new_status == 404
