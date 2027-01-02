"""금액 · 담당 표시와 권한, 미리보기 수를 새 코드가 옛 코드와 똑같이 정하는지 견준다."""

from __future__ import annotations

import copy
import datetime
import itertools
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.order_rules.service import card_attachments, construction_finish, construction_schedule
from foms.areas.order_rules.service import date_specs, display_fields, permissions
from foms.services import erp_display, erp_mobile_order_display, order_date_sync
from foms.services.orders import construction_finish_service, erp_policy_permissions
from foms.services.orders import construction_schedule as old_schedule
from models import Order, OrderAttachment


def tried(call: Any, *args: Any) -> Any:
    """답이나 오류 이름을 돌려준다."""
    try:
        return call(*args)
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error).__name__, str(error)


@pytest.mark.parametrize("sd", [None, "글", [], {}, {"payment": {"deposit": "x"}}])
def test_money_from_odd_documents(sd: Any) -> None:
    for name in ("erp_deposit_amount_from_structured", "erp_payment_amount_from_structured"):
        assert tried(getattr(display_fields, name), sd) == tried(getattr(erp_display, name), sd)


@pytest.mark.parametrize("saved", ["None", "  ", "{}", "{'name': ''}", "홍길동", "{'name': '홍길동'}", None])
@pytest.mark.parametrize("raw", [None, "", {}, "김철수"])
def test_manager_name_cleanup(saved: Any, raw: Any) -> None:
    rows = []
    for module in (erp_display, display_fields):
        order = SimpleNamespace(customer_name="가", phone="나", manager_name=saved, orderer_name="다")
        parties = {"manager": raw}
        if module is display_fields:
            module._apply_parties(order, parties)
        else:
            order.structured_data = {"parties": parties}
            order.is_erp_order = order.is_erp_beta = True
            order.address = order.product = ""
            order.received_date = order.status = None
            module.apply_erp_display_fields(order)
        rows.append(order.manager_name)
    assert rows[0] == rows[1]


def test_empty_and_repeated_order_lists(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[int]] = [[], []]
    monkeypatch.setattr(erp_display, "apply_erp_display_fields", lambda order: calls[0].append(order.id))
    monkeypatch.setattr(display_fields, "apply_erp_display_fields", lambda order: calls[1].append(order.id))
    one, two = SimpleNamespace(id=1), SimpleNamespace(id=2)
    for orders, done in (([], None), (None, None), ([one, None, two, one], None), ([one, two], {1})):
        old_done, new_done = copy.copy(done), copy.copy(done)
        erp_display.apply_erp_display_fields_to_orders(orders, old_done)
        display_fields.apply_erp_display_fields_to_orders(orders, new_done)
        assert old_done == new_done
    assert calls[0] == calls[1] == [1, 2, 1, 2]


USERS = [SimpleNamespace(id=number, role=role, team=team, name="홍길동", username="quiet")
         for number, role, team in itertools.product((7, "x", None), ("ADMIN", "MANAGER", "STAFF"), ("CS", "DRAWING"))]
ORDERS = [SimpleNamespace(id=1, manager_name="홍길동", structured_data=sd, is_erp_order=True)
          for sd in ({}, {"assignments": {"sales_assignee_user_ids": [7], "drawing_assignee_user_ids": [7]}})]


def test_permissions_with_odd_users() -> None:
    for user, order in itertools.product([None, *USERS], ORDERS):
        for name in ("is_drawing_workbench_participant", "can_transfer_drawing"):
            assert getattr(permissions, name)(user, order) == getattr(erp_policy_permissions, name)(user, order)
        for domain, override in itertools.product(("SALES_DOMAIN", "DRAWING_DOMAIN"), (False, True)):
            args = (user, order, domain, override, "급해서")
            assert tried(permissions.can_modify_domain, *args) == tried(erp_policy_permissions.can_modify_domain, *args)
        args = (user, order, order.structured_data, True, "급해서")
        assert tried(display_fields._can_modify_sales_domain, *args) == tried(erp_display._can_modify_sales_domain, *args)


def test_partner_order_lets_cs_staff_change_sales_fields() -> None:
    user = SimpleNamespace(id=9, role="STAFF", team="CS", name="김철수", partner_org_id=None)
    order = SimpleNamespace(id=1, partner_org_id=3, manager_name=None, structured_data={}, is_erp_order=True)
    args = (user, order, "SALES_DOMAIN")
    assert permissions.can_modify_domain(*args) is erp_policy_permissions.can_modify_domain(*args) is True


@pytest.mark.parametrize("stage", sorted(construction_schedule.REQUEST_CLOSED_STAGES))
def test_revert_is_refused_after_construction_starts(stage: str) -> None:
    order = SimpleNamespace(structured_data={"schedule": {"construction": {"date": "2027-01-20"}}},
                            erp_construction_date="2027-01-20", erp_stage_code=stage.lower())
    old = tried(old_schedule.revert_to_partner_request, None, order, None)
    assert tried(construction_schedule.revert_to_partner_request, None, order, None) == old
    assert old[0] == "ScheduleConflict"


def test_as_register_goes_on_when_closing_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise construction_finish_service.RevisionError("그 사이에 바뀜")

    assert construction_finish.RevisionError is construction_finish_service.RevisionError
    answers = []
    for module in (construction_finish_service, construction_finish):
        monkeypatch.setattr(module, "close_main_flow", refuse)
        steps: list[str] = []
        order = SimpleNamespace(status="RECEIVED", deleted_at=None)
        db = SimpleNamespace(get=lambda *_a: order, rollback=lambda: steps.append("되돌림"))
        answers.append((module.close_before_as_register(db, 1, SimpleNamespace(id=2)), steps))
    assert answers[0] == answers[1] == (False, ["되돌림"])


def test_dates_without_a_session_and_without_change(app: Any) -> None:
    order = Order(structured_data={}, schedule_dates=[])
    with app.app_context():
        assert order_date_sync.sync_order_dates(order) is False
        assert date_specs.sync_order_dates(order) is False


def test_preview_stops_at_the_limit(app: Any) -> None:
    from foms.persistence.main.db import db_session

    with app.app_context():
        db_session.add(Order(id=71, received_date="2027-01-02", customer_name="홍길동", phone="010-0000-0000",
                             address="가짜주소", product="장", structured_data={}))
        for number in range(4):
            db_session.add(OrderAttachment(
                id=710 + number, order_id=71, filename=f"{number}.png", file_type="image", file_size=1,
                storage_key=f"orders/71/{number}.png", category="measurement", item_index=None,
                created_at=datetime.datetime(2027, 1, 2, 9, number)))
        db_session.commit()
        with app.test_request_context("/"):
            old = erp_mobile_order_display.batch_resolve_queue_attachment_preview_items(db_session, [71], limit_per_order=2)
            new = card_attachments.batch_resolve_queue_attachment_preview_items(db_session, [71], limit_per_order=2)
    assert new == old
    assert len(old[71]) == 2
