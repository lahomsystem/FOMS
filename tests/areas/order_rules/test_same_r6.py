"""담당 정하기 · 영업 직접 배송 · 바로 가는 주소를 옮긴 새 코드가 옛 코드와 같은 답과 기록을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import datetime
import itertools
import re
from typing import Any

from sqlalchemy import event

from foms.areas.order_rules.service import assignment as new_assign
from foms.areas.order_rules.service import deeplink as new_deep
from foms.areas.order_rules.service import sales_delivery_link as new_link
from foms.areas.order_rules.service import sales_delivery_map as new_map
from foms.services import erp_order_deeplink as old_deep
from foms.services.orders import assignment as old_assign
from foms.services.orders import sales_delivery_link as old_link
from foms.services.orders import sales_delivery_map as old_map
from models import Order, OrderAssignment, OrderEvent, OrderMutationReceipt, User
from tests.postgres._helpers import pg_session

ORDER_IDS = itertools.count(770_001)
USER_NOS = itertools.count(1)
NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)
ASKED = {"scope_hash": "a" * 64, "request_hash": "b" * 64, "now": NOW}


def _order(db: Any, **more: Any) -> Order:
    values = {"received_date": "2026-01-01", "customer_name": "손님", "phone": "010-0000-0000", "address": "서울", "product": "장"}
    order = Order(id=next(ORDER_IDS), **{**values, **more})
    db.add(order)
    db.commit()
    return order


def _users(db: Any, *actives: bool) -> list[int]:
    users = []
    for active in actives:
        n = next(USER_NOS)
        users.append(User(username=f"r6_{n}", password="x", name=f"담당 r6 {n}", role="STAFF", is_active=active))
    db.add_all(users)
    db.commit()
    return [user.id for user in users]


# --- 담당 정하기 ------------------------------------------------------------------


def _tried(db: Any, order_id: int, call: Any) -> Any:
    """답이나 오류를 값으로 바꾼다. 주문 번호와 영수증 번호는 두 쪽이 다르므로 지운다."""
    try:
        answer = call()
        db.commit()
    except Exception as error:  # noqa: BLE001 — 어떤 오류든 옛것과 같은지 견준다
        db.rollback()
        return type(error).__name__, str(error).replace(str(order_id), "#")
    return re.sub(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", "영수증", repr(answer)).replace(str(order_id), "#")


def _left(db: Any, order_id: int) -> list[Any]:
    """그 주문에 남은 배정 줄 · 이벤트 · 판 번호 · 영수증에 적힌 정책 이름."""
    db.expire_all()
    rows = db.query(OrderAssignment).filter_by(order_id=order_id).order_by(OrderAssignment.id).all()
    keys = ("domain", "user_id", "source", "active", "assigned_at", "assigned_by_user_id", "released_at", "released_by_user_id",
            "release_reason")
    events = db.query(OrderEvent).filter_by(order_id=order_id).order_by(OrderEvent.id).all()
    receipts = db.query(OrderMutationReceipt).order_by(OrderMutationReceipt.id).all()
    return [
        [[getattr(row, key) for key in keys] for row in rows],
        [(e.event_type, e.payload, e.created_by_user_id, e.created_at) for e in events],
        db.get(Order, order_id).mutation_version,
        [r.policy_id for r in receipts if str(order_id) in r.resulting_versions],
    ]


def _both(pg_engine: Any, story: Any) -> tuple[Any, list[Any]]:
    """같은 사람들로 주문 하나씩을 두 코드에 겪게 하고, 답과 남은 것이 같은지 본다."""
    db = pg_session(pg_engine)
    try:
        users = _users(db, True, True, True, False)
        seen = []
        for code in (old_assign, new_assign):
            order_id = _order(db).id

            def go(name: str, _code: Any = code, _order_id: int = order_id, **more: Any) -> Any:
                call = getattr(_code, name)
                if "idempotency_key" in more:
                    more["idempotency_key"] += str(_order_id)
                return _tried(db, _order_id, lambda: call(db, order_id=_order_id, actor_user_id=users[0], **{**ASKED, **more}))

            seen.append((story(go, users), _left(db, order_id)))
            seen[-1][1].append([code.active_assignee_ids(db, order_id, d) for d in ("SALES", "DRAWING", "CONSTRUCTION")])
        assert seen[0] == seen[1]
        return seen[1]
    finally:
        db.close()


def test_sales_owner(pg_engine: Any) -> None:
    def story(go: Any, users: list[int]) -> list[Any]:
        return [
            go("set_sales_assignee", user_id=users[0]),
            go("set_sales_assignee", user_id=users[0], reason="  "),
            go("set_sales_assignee", user_id=users[1]),
            go("set_sales_assignee", user_id=users[1], reason=" 바꿈 ", expected_version=99),
            go("set_sales_assignee", user_id=users[1], reason=" 바꿈 ", expected_version=3),
            go("set_sales_assignee", user_id=users[3], reason="쉬는 사람"),
            go("set_sales_assignee", user_id=users[2], reason="가" * 501),
        ]

    answers, (rows, events, version, _policies, now_on) = _both(pg_engine, story)
    assert [isinstance(a, tuple) for a in answers] == [False, False, True, True, False, True, True]
    assert [row[3] for row in rows] == [False, True] and rows[0][8] == "바꿈"
    assert len(events) == 3 and version == 4 and len(now_on[0]) == 1


def test_construction_team_and_release(pg_engine: Any) -> None:
    def story(go: Any, users: list[int]) -> list[Any]:
        build = {"domain": "CONSTRUCTION", "reason": "그만둠"}
        return [
            go("set_construction_assignees", user_ids=[users[1], users[0]]),
            go("set_construction_assignees", user_ids=[users[1], users[2]], reason="바꿈", idempotency_key="k"),
            go("set_construction_assignees", user_ids=[users[1], users[2]], reason="바꿈", idempotency_key="k"),
            go("set_construction_assignees", user_ids=[]),
            go("set_construction_assignees", user_ids=[users[1], users[1]]),
            go("release_assignment", user_id=users[1], **build),
            go("release_assignment", user_id=users[1], **build),
            go("release_assignment", user_id=users[2], **{**build, "reason": " "}),
            go("release_assignment", user_id=users[2], **{**build, "domain": "없는 자리"}),
            go("release_assignment", user_id=users[2], expected_version=1, **build),
        ]

    answers, (rows, events, _version, policies, now_on) = _both(pg_engine, story)
    assert answers[6][0] == "AssignmentNotActiveError" and isinstance(answers[9], tuple)
    assert set(policies) == {"SET_CONSTRUCTION_ASSIGNEES", "RELEASE_ASSIGNMENT"}
    assert "ASSIGNMENT_RELEASED" in [e[0] for e in events] and len(now_on[2]) == 1 and len(rows) >= 3


def test_owner_inside_an_open_save(pg_engine: Any) -> None:
    db = pg_session(pg_engine)
    try:
        users = _users(db, True, True)
        seen = []
        for code in (old_assign, new_assign):
            order_id = _order(db).id
            for user_id in users:
                code.replace_sales_owner_in_tx(db, order_id=order_id, user_id=user_id, actor_user_id=users[0], reason=None, now=NOW)
            db.commit()
            seen.append(_left(db, order_id))
        assert seen[0] == seen[1] and seen[1][2] == 1 and len(seen[1][0]) == 2
    finally:
        db.close()


def test_who_may_release() -> None:
    for domain, source, role, team, actor in itertools.product(
        ("SALES", "DRAWING", "CONSTRUCTION", "그 밖"), ("SELF_CLAIM", "TEAM_REPLACE"), ("ADMIN", "MANAGER", "STAFF", "VIEWER"),
        ("CS", "SALES", "DRAWING", "CONSTRUCTION", "", None), (1, 2),
    ):
        row = OrderAssignment(domain=domain, source=source, user_id=1)
        asked = {"actor_user_id": actor, "actor_role": role, "actor_team": team}
        assert new_assign.can_release_assignment(row, **asked) == old_assign.can_release_assignment(row, **asked)


# --- 영업 직접 배송 ----------------------------------------------------------------


def _delivery_orders(db: Any) -> list[Order]:
    """배정 · 전달 끝 · 택배 · 배정 없음 · 분류 꺼짐 · 기준 주문 없음 · AS 끝 · 휴지통."""
    documents = []
    for kind in ("assigned", "delivered", "parcel", "no_link", "flag_off", "no_ref"):
        sd: dict[str, Any] = {"shipment": {"sales_delivery": kind != "flag_off", "as_content": "<p>문짝</p>" + "가 " * 60}}
        if kind != "no_link":
            old_link.write_link(sd, ref_order_id=None if kind == "no_ref" else 9001, ref_date="2026/1/9", ref_manager="실측",
                                actor_user_id=1, actor_name="관리자", now=NOW)
        if kind == "delivered":
            old_link.mark_delivered(sd, at=NOW, by="기사")
        if kind == "parcel":
            sd["shipment"]["sales_delivery_method"] = "parcel"
        documents.append((sd, {}))
    linked = documents[0][0]
    documents += [(linked, {"as_completed_date": "2026-01-03", "status": "AS_COMPLETED"}), (linked, {"status": "DELETED"}),
                  (linked, {"deleted_at": NOW})]
    return [
        _order(db, structured_data=copy.deepcopy(sd), is_erp_order=True, as_received_date="2026-01-01", **{"status": "AS_RECEIVED", **more})
        for sd, more in documents
    ]


def test_delivery_by_measuring_order(pg_engine: Any) -> None:
    db = pg_session(pg_engine)
    try:
        orders = _delivery_orders(db)
        for asked in ({}, {"cap": 2}, {"cap": 5}, {"cap": 6}, {"partner_org": "all"}, {"partner_org": "7"}):
            seen = []
            for code in (old_map, new_map):
                sent: list[str] = []

                def keep(_c: Any, _cur: Any, statement: str, parameters: Any, *_r: Any, _sent: list[str] = sent) -> None:
                    _sent.append(f"{statement} {parameters}")

                event.listen(pg_engine, "before_cursor_execute", keep)
                try:
                    db.expire_all()
                    seen.append((code.build_sales_delivery_by_ref(db, **asked), sent))
                finally:
                    event.remove(pg_engine, "before_cursor_execute", keep)
            assert seen[0] == seen[1]
            answer = seen[1][0]
            if not asked:
                mine = {item["order_id"] for item in answer["by_ref"][9001]}
                assert {orders[0].id, orders[1].id, orders[4].id} == mine & {order.id for order in orders}
            if asked.get("cap") == 2:
                assert answer["truncated"] is True
    finally:
        db.close()


def test_delivery_link_steps() -> None:
    dates = ("2026-1-9", "2026/01/09 14:30", "2026.1.9", "글자", "", None, 7, datetime.date(2026, 1, 9), NOW)
    for start, ref_date in itertools.product(({}, {"shipment": None}, {"shipment": {"sales_delivery": True}}), dates):
        seen = []
        for code in (old_link, new_link):
            sd = copy.deepcopy(start)
            said: list[Any] = [code.read_link(sd), code.derive_display_state(sd), code.clear_link(sd), code.ack_link(sd, ref_date)]
            code.write_link(sd, ref_order_id=3, ref_date=ref_date, ref_manager="가", actor_user_id=1, actor_name="나", now=NOW)
            for today in (ref_date, "2026-01-10", None):
                said += [code.evaluate_drift(sd, today), code.ack_link(sd, today), code.evaluate_drift(sd, today)]
            said += [code.set_ref_manager(sd, "다"), code.mark_delivered(sd, at=NOW, by="라"), code.derive_display_state(sd),
                     code.mark_delivered(sd, at=NOW), code.unmark_delivered(sd), copy.deepcopy(sd)]
            code.set_method(sd, "parcel", parcel={"no": "1"}, actor_name="마", now=NOW)
            said += [code.read_method(sd), code.derive_display_state(sd), sd]
            seen.append(said)
        assert seen[0] == seen[1]


# --- 바로 가는 주소 ----------------------------------------------------------------


def test_queue_address() -> None:
    assert new_deep.STAGE_DASHBOARD_URL == old_deep.STAGE_DASHBOARD_URL
    assert new_deep.RETURN_TO_BACK_ENDPOINT == old_deep.RETURN_TO_BACK_ENDPOINT
    stages = (*old_deep.STAGE_DASHBOARD_URL, "실측", "erpbeta", "모름", "", None)
    for code, status, query in itertools.product(stages, ("RECEIVED", "AS", "ERPORDER"), (None, " ", "가 나&다")):
        order = Order(id=5, erp_stage_code=code, status=status, structured_data={"workflow": {"stage": "DRAWING"}})
        assert (new_deep.build_order_queue_focus_href(order, search_query=query)
                == old_deep.build_order_queue_focus_href(order, search_query=query))
    for token in (*old_deep.RETURN_TO_BACK_ENDPOINT, " erp_history_dashboard ", "", None, "모름"):
        assert new_deep.resolve_edit_return_back_endpoint(token) == old_deep.resolve_edit_return_back_endpoint(token)
