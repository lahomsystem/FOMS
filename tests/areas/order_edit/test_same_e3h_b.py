"""폰 주문서가 옛것과 같은지 본다. 같은 주문을 옛 템플릿과 새 템플릿으로 그려 태그 · 속성 · 글을 차례대로 견준다."""

from __future__ import annotations

from typing import Any

import pytest
from flask import render_template, session

from db import db_session
from models import Order, User
from tests.areas.order_edit.test_same_e3h_a import _events, _from_new, _from_old, _order, _person

OLD, NEW = "orders/partials/erp_order_tab_mobile.html", "order_edit/erp_order_tab_mobile.html"

KINDS = ["ERP 주문", "지방 주문", "AS 받은 주문", "네이버 주문", "새 주문"]
#: 처음에 감춰 두고 스크립트가 켜는 자리.
HIDDEN = [
    "erp-draft-banner", "erp-draft-edit-link", "erp-restore-banner", "erp-free-input-section",
    "erp-discount-section", "erp-remaining-section", "erp-cash-receipt-section",
]
MEASURE_DONE = {"visible": True, "enabled": True, "confirm": "실측을 마칠까요?"}


def _draw(app: Any, name: str, order_id: int | None, user_id: int, **more: Any) -> str:
    from foms.areas.order_edit.service.view_context import build_order_edit_get_context

    with app.test_request_context(f"/edit/{order_id}" if order_id else "/add"):
        session["user_id"] = user_id
        user = db_session.get(User, user_id)
        values: dict[str, Any] = {"erp_order_default_stage_received": True, "erp_order_active": True}
        if order_id:
            values = {**build_order_edit_get_context(db_session.get(Order, order_id), user=user), "preserved_args": {}}
        return render_template(name, **{**values, "current_user": user, **more})


def _same(app: Any, order_id: int | None, user_id: int, **more: Any) -> str:
    old, new = (_draw(app, name, order_id, user_id, **more) for name in (OLD, NEW))
    before, after = [_from_old(event) for event in _events(old)], [_from_new(event) for event in _events(new)]
    assert len(before) > 400
    for number, (left, right) in enumerate(zip(before, after, strict=False)):
        assert right == left, number
    assert len(after) == len(before)
    return new


@pytest.mark.parametrize("role", ["ADMIN", "VIEWER"], ids=["관리자", "보기만 하는 사람"])
@pytest.mark.parametrize("kind", KINDS)
def test_phone_sheet_draws_the_same(app: Any, kind: str, role: str) -> None:
    new = _same(app, _order(kind), _person(role))
    assert new.count("data-payment-toggle=") == (2 if role == "ADMIN" else 0)
    assert "onclick=" not in new
    assert ("data-naver-dock-open" in new) == (kind == "네이버 주문")
    hidden = [event[2]["id"] for event in _events(new)
              if event[0] == "열기" and "order-tab-start-hidden" in event[2].get("class", "").split()]
    assert hidden == HIDDEN


@pytest.mark.parametrize("more", [
    {"can_toggle_order_flags": False, "can_toggle_factory2_flag": False},
    {"can_toggle_order_flags": True, "can_toggle_factory2_flag": True},
    {"deposit_last_change": {"by": "이영희", "at": "08-11 10:00"}},
    {"flag_pen_record": True, "can_remove_drawing_file": True},
    {"measure_done_cta": MEASURE_DONE},
], ids=["표시를 못 바꿈", "표시를 바꿈", "예약금 고친 사람", "펜 그림과 도면 지우기", "접힌 단추 묶음"])
def test_every_choice_draws_the_same(app: Any, more: dict[str, Any]) -> None:
    new = _same(app, _order("ERP 주문"), _person("ADMIN"), **more)
    assert ("erp-action-fold" in new) == ("measure_done_cta" in more)


def test_as_workers_are_split_the_same(app: Any) -> None:
    order_id = _order("AS 받은 주문")
    order = db_session.get(Order, order_id)
    order.structured_data = {
        **order.structured_data, "shipment": {"construction_workers": ["김철수"]},
        "as_info": [{"status": "RECEIVED", "content": "문이 안 닫힘"}],
        "as_lifecycle": {"cycles": [{"id": "as-1", "status": "RECEIVED"}]},
    }
    db_session.commit()
    new = _same(app, order_id, _person("ADMIN"))
    assert "data-erp-as-main-names" in new
