"""생산 보류 토글 API 계약 (POST /api/orders/<id>/production/hold).

STATE-OVERLAY-01: 옛 표시-전용 배지에서 **canonical HOLD_ORDER/RELEASE_HOLD 전이**로 정본화.
active=True→HOLD_ORDER(NONE→HELD), active=False→RELEASE_HOLD(HELD→NONE)를
order_transition_service 로 실행한다. 따라서 이 route 계약은 canonical 로 강화된다:

- hold ON: canonical ``workflow.hold.active=True`` + legacy projection ``order.status='ON_HOLD'``
  + main stage(``erp_stage_code``/``workflow.stage``) 불변 + mutation_version++ + idempotency
  receipt(STATE_HOLD_ORDER) + legacy ``OrderEvent`` ``ORDER_HELD`` + 같은 tx outbox
  ``HOLD_NOTIFICATION``, 그리고 전이기 dual-write 로 ``production.hold`` 배지 미러.
- hold OFF: ``workflow.hold.active=False`` + status 가 main 으로 복귀 + ``ORDER_HOLD_RELEASED``.
- 멱등: **token(idempotency_key) 기반** — same key 재요청은 전이 1회(replay). 같은 방향을
  key 없이 재호출하면 전이 엔진이 409(상태 불변)로 거부한다(옛 state-기반 멱등을 대체).
- 권한: PRODUCTION_EDIT(ADMIN·CS/SALES/PRODUCTION 허용, DRAWING 403).
- 잘못된 payload(active 비-bool) 400, 없는 주문 404.

fixture 패턴은 test_state_prod.py 를 준용한다(SQLite domain lane; PG dev env 도 동일 계약).
"""

from __future__ import annotations

import itertools
import json
import re
from datetime import date
from functools import partial

import pytest

from db import db_session
from foms.api.production import as_done as old_as_done
from foms.api.production import date_done as old_date_done
from foms.api.production import defects as old_defects
from foms.api.production import factory_done as old_factory_done
from foms.api.production import orders as old_api
from foms.areas.production_steps.routes import (
    as_done,
    cancel,
    change_ack,
    complete,
    date_done,
    defect,
    defects,
    factory_done,
    hold,
    rework,
    set_logistics_status,
    start,
    steps,
    uncomplete,
)
from foms.services.production.part_constants import WORK_PART_KEYS
from models import (
    DomainSideEffectOutbox,
    Notification,
    Order,
    OrderEvent,
    OrderMutationReceipt,
    ProductionDefect,
    ProductionRun,
    SecurityLog,
    User,
)
from tests.support.graft_char import fresh_tick
from tests.support.production_factory_seed import put_mark
from tests.support.production_part_claim_seed import Person, Seed
from tests.support.production_steps_seed import with_inspected_steps
from tests.support.session_login import login_user as _login
from tests.support.users import make_user_production_lead

_make_user = partial(make_user_production_lead, role="STAFF", team=None)


def _make_order(order_id: int | None = None) -> Order:
    order = Order(
        id=order_id,
        received_date=date.today().isoformat(),
        customer_name="보류 고객",
        phone="010-0000-0000",
        address="Seoul",
        product="붙박이장",
        status="PRODUCTION",
        manager_name="Bob",
        is_erp_order=True,
        structured_data={"workflow": {"stage": "PRODUCTION"}},
        erp_stage_code="PRODUCTION",
    )
    db_session.add(order)
    db_session.commit()
    return order


def test_hold_activate_is_canonical_transition(client):
    """hold ON: canonical workflow.hold + status→ON_HOLD 투영, main 불변, version++/receipt/event/outbox."""
    user = _make_user("hold_admin", role="ADMIN")
    user_name = user.name
    _login(client, user)
    order_id = _make_order().id

    resp = client.post(
        f"/api/orders/{order_id}/production/hold",
        json={"active": True, "reason": "자재 입고 지연"},
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["success"] is True
    hold = data["data"]["hold"]
    assert hold["active"] is True
    assert hold["reason"] == "자재 입고 지연"
    assert hold["at"]
    assert hold["by_name"] == user_name

    db_session.expire_all()
    saved = db_session.get(Order, order_id)
    # canonical overlay 축 소유 + main stage 불변.
    assert saved.structured_data["workflow"]["hold"]["active"] is True
    assert saved.structured_data["workflow"]["stage"] == "PRODUCTION"  # main 불변
    assert saved.erp_stage_code == "PRODUCTION"  # main 불변
    # legacy projection(ON_HOLD>logistics>main)상 HELD 동안 status=ON_HOLD.
    assert saved.status == "ON_HOLD"
    # 전이기 dual-write: production.hold 배지 미러(STATE-PROD 게이트·칸반 보존).
    assert saved.structured_data["production"]["hold"]["active"] is True
    # 전이 엔진이 mutation_version 을 1회 bump(1→2).
    assert saved.mutation_version == 2

    # legacy OrderEvent parity: ORDER_HELD 1건(옛 PRODUCTION_HOLD_TOGGLED 대체).
    held = db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="ORDER_HELD").all()
    assert len(held) == 1
    assert held[0].payload["command"] == "HOLD_ORDER"
    assert held[0].payload["to"] == "HELD"
    # receipt(REV-00) 1건 + 같은 tx outbox(HOLD_NOTIFICATION) 1건.
    assert db_session.query(OrderMutationReceipt).filter_by(policy_id="STATE_HOLD_ORDER").count() == 1
    outbox = db_session.query(DomainSideEffectOutbox).filter_by(effect_type="HOLD_NOTIFICATION").all()
    assert len(outbox) == 1 and outbox[0].source_domain == "ORDER_EVENT"
    assert outbox[0].order_event_id == held[0].id


def test_hold_release_returns_status_to_main(client):
    """hold OFF: workflow.hold 해제 + status 가 main 으로 복귀 + ORDER_HOLD_RELEASED, 배지 미러 해제."""
    user = _make_user("hold_admin2", role="ADMIN")
    _login(client, user)
    order_id = _make_order().id

    client.post(f"/api/orders/{order_id}/production/hold", json={"active": True, "reason": "x"})
    resp = client.post(f"/api/orders/{order_id}/production/hold", json={"active": False})
    assert resp.status_code == 200
    hold = resp.get_json()["data"]["hold"]
    assert hold["active"] is False
    assert hold["reason"] == ""
    assert hold["at"] is None
    assert hold["by_name"] is None

    db_session.expire_all()
    saved = db_session.get(Order, order_id)
    assert saved.structured_data["workflow"]["hold"]["active"] is False
    assert saved.structured_data["production"]["hold"]["active"] is False
    assert saved.status == "PRODUCTION"  # HELD 해제 → main 으로 복귀
    assert saved.erp_stage_code == "PRODUCTION"  # main 내내 불변
    released = db_session.query(OrderEvent).filter_by(
        order_id=order_id, event_type="ORDER_HOLD_RELEASED"
    ).all()
    assert len(released) == 1
    assert saved.mutation_version == 3  # hold(1→2) + release(2→3)


def test_hold_same_key_replays_once(client):
    """token 기반 멱등: same idempotency_key 재요청 → 전이 1회(version/event 중복 0)."""
    user = _make_user("hold_admin3", role="ADMIN")
    _login(client, user)
    order_id = _make_order().id
    body = {"active": True, "reason": "a", "idempotency_key": "hold-replay-0001"}

    r1 = client.post(f"/api/orders/{order_id}/production/hold", json=body)
    r2 = client.post(f"/api/orders/{order_id}/production/hold", json=body)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r2.get_json()["data"]["hold"]["active"] is True

    db_session.expire_all()
    saved = db_session.get(Order, order_id)
    assert saved.mutation_version == 2  # 단 1회 bump
    assert db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="ORDER_HELD").count() == 1


def test_hold_reactivate_without_key_conflicts(client):
    """같은 방향(active=True) key 없이 재호출 → 409(이미 HELD, 상태 불변). 옛 state-멱등 대체."""
    user = _make_user("hold_admin3b", role="ADMIN")
    _login(client, user)
    order_id = _make_order().id

    r1 = client.post(f"/api/orders/{order_id}/production/hold", json={"active": True, "reason": "a"})
    assert r1.status_code == 200
    r2 = client.post(f"/api/orders/{order_id}/production/hold", json={"active": True, "reason": "b"})
    assert r2.status_code == 409
    assert r2.get_json()["success"] is False

    db_session.expire_all()
    saved = db_session.get(Order, order_id)
    assert saved.mutation_version == 2  # 두 번째는 전이 없음(불변)
    assert db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="ORDER_HELD").count() == 1


def test_production_team_allowed(client):
    user = _make_user("hold_prod", role="STAFF", team="PRODUCTION")
    _login(client, user)
    order_id = _make_order().id
    resp = client.post(f"/api/orders/{order_id}/production/hold", json={"active": True})
    assert resp.status_code == 200
    assert resp.get_json()["success"] is True


def test_drawing_team_forbidden(client):
    user = _make_user("hold_draw", role="STAFF", team="DRAWING")
    _login(client, user)
    order_id = _make_order().id
    resp = client.post(f"/api/orders/{order_id}/production/hold", json={"active": True})
    assert resp.status_code == 403
    assert resp.get_json()["success"] is False


def test_invalid_active_returns_400(client):
    user = _make_user("hold_admin4", role="ADMIN")
    _login(client, user)
    order_id = _make_order().id
    # active 누락
    r1 = client.post(f"/api/orders/{order_id}/production/hold", json={"reason": "x"})
    assert r1.status_code == 400
    # active 비-bool
    r2 = client.post(f"/api/orders/{order_id}/production/hold", json={"active": "yes"})
    assert r2.status_code == 400


def test_missing_order_returns_404(client):
    user = _make_user("hold_admin5", role="ADMIN")
    _login(client, user)
    resp = client.post("/api/orders/999999/production/hold", json={"active": True})
    assert resp.status_code == 404
    assert resp.get_json()["success"] is False


def test_canonical_hold_event_recorded(client):
    """canonical ORDER_HELD 이벤트 1건 + payload(axis/reason) 기록, 옛 표시 이벤트는 미emit."""
    user = _make_user("hold_admin6", role="ADMIN")
    user_id = user.id
    _login(client, user)
    order_id = _make_order().id

    client.post(f"/api/orders/{order_id}/production/hold", json={"active": True, "reason": "z"})
    events = (
        db_session.query(OrderEvent)
        .filter(OrderEvent.order_id == order_id, OrderEvent.event_type == "ORDER_HELD")
        .all()
    )
    assert len(events) == 1
    assert events[0].payload["axis"] == "HOLD"
    assert events[0].payload["reason"] == "z"
    assert events[0].created_by_user_id == user_id
    # 옛 표시-전용 이벤트는 이 route 에서 더 이상 emit 하지 않는다(canonical 로 대체).
    assert db_session.query(OrderEvent).filter_by(
        order_id=order_id, event_type="PRODUCTION_HOLD_TOGGLED"
    ).count() == 0


def test_hold_release_appends_history(client):
    """해제(active=False) 시 직전 active hold 를 hold_history 에 보존한다(완료 후 소실 방지, E-a).

    {reason, at(보류 시작), released_at(now), released_by} 1건 append. 해제 응답의 hold 는
    초기화되지만 hold_history 는 별도로 남는다.
    """
    user = _make_user("hold_hist", role="ADMIN")
    user_name = user.name
    _login(client, user)
    order_id = _make_order().id

    client.post(
        f"/api/orders/{order_id}/production/hold",
        json={"active": True, "reason": "자재 입고 지연"},
    )
    resp = client.post(f"/api/orders/{order_id}/production/hold", json={"active": False})
    assert resp.status_code == 200

    db_session.expire_all()
    saved = db_session.get(Order, order_id)
    history = saved.structured_data["production"]["hold_history"]
    assert len(history) == 1
    assert history[0]["reason"] == "자재 입고 지연"
    assert history[0]["at"]  # 보류 시작 시각 보존
    assert history[0]["released_at"]  # 해제 시각 기록
    assert history[0]["released_by"] == user_name


def test_hold_release_without_active_does_not_append_history(client):
    """active hold 가 없는 상태의 해제(빈 해제)는 hold_history 를 만들지 않는다(중복·빈 append 방지).

    STATE-OVERLAY-01 canonical 전환 후 빈 해제는 **409(RELEASE_HOLD 는 HELD 에서만)** 로
    거부된다 — 옛 표시-전용 구현의 200 no-op 을 대체한다
    (:func:`tests.domains.test_state_overlay.test_release_on_unheld_order_conflicts_db_zero`).
    "빈 해제로 이력이 생기지 않는다"는 원래 보장은 전이가 아예 일어나지 않으므로 그대로 성립하며,
    여기서는 그 사실(상태·이력 불변)을 계속 검증한다.
    """
    user = _make_user("hold_hist2", role="ADMIN")
    _login(client, user)
    order_id = _make_order().id

    # 활성화 없이 곧바로 해제 → 전이 거부(409), 이력 append 없음.
    resp = client.post(f"/api/orders/{order_id}/production/hold", json={"active": False})
    assert resp.status_code == 409

    db_session.expire_all()
    saved = db_session.get(Order, order_id)
    production = saved.structured_data.get("production") or {}
    assert production.get("hold_history", []) == []
    assert saved.mutation_version == 1  # 전이 미발생(상태 불변)


# ── 옛 코드와 새 코드(foms/areas/production_steps)가 같은 요청에 같은 답을 하고 같은 것을 남기는지 ──
_NEW_VIEWS = {
    **hold.NEW_VIEWS, **set_logistics_status.NEW_VIEWS, **cancel.NEW_VIEWS, **complete.NEW_VIEWS, **defect.NEW_VIEWS,
    **defects.NEW_VIEWS, **change_ack.NEW_VIEWS, **as_done.NEW_VIEWS, **date_done.NEW_VIEWS, **factory_done.NEW_VIEWS,
    **{f"erp_orders_production.{view.__name__}": view for view in (
        start.api_production_start, rework.api_production_rework, uncomplete.api_production_uncomplete,
        steps.api_production_steps)},
}
_OLD_MODULES = (old_api, old_defects, old_as_done, old_date_done, old_factory_done)
_OLD_VIEWS = {name: next(getattr(module, name.split(".")[1]) for module in _OLD_MODULES if hasattr(module, name.split(".")[1]))
              for name in _NEW_VIEWS}
_HOLD, _RELEASE = {"active": True, "reason": " 가짜 까닭 "}, {"active": False}
_BAD = [("production/hold", {}), ("production/hold", {"active": "yes"}), ("production/hold", [1]), ("production/hold", _RELEASE),
        ("logistics", {}), ("logistics", {"status": " "}), ("logistics", {"status": 3}), ("logistics", [1]),
        ("logistics", {"status": "없는 상태"})]
_DAYS = ("2026-12-16", "2026-12-17")
_DAY_1, _DAY_2 = ({"date": day, "done": True} for day in _DAYS)
_FIX = "production/defects/{defect}/resolve"  # 이 주문에서 가장 늦게 알린 불량


def _split_order(factory_2: tuple[int, ...] = ()) -> dict:
    """도면 셋짜리 주문 내용. 앞의 둘은 첫 날, 마지막은 다음 날 제품이고 ``factory_2`` 번째 도면은 2공장이 만든다."""
    uids = [f"00000000-0000-4000-8000-{n:012d}" for n in range(3)]
    return {"items": [{"uid": uid, "product_name": "가짜장", "construction_date": _DAYS[n // 2]} for n, uid in enumerate(uids)],
            "drawing_current_files": [{"key": f"same/d{n}.png", "filename": f"d{n}.png", "sheet_id": f"same-s{n}", "item_uids": [uid]}
                                      for n, uid in enumerate(uids)],
            "schedule": {"construction": {"date": _DAYS[0]}},
            "drawing_factory": {"sheets": {f"same-s{n}": 2 for n in factory_2}, "files": {}}}


_FLOWS = {
    "보류": ("PRODUCTION", [
        *_BAD, ("production/hold", _HOLD, "k-h"), ("production/hold", _HOLD, "k-h"),
        ("production/hold", {**_HOLD, "reason": "다른 까닭"}, "k-h"), ("production/hold", _HOLD),
        ("production/hold", _RELEASE, "k-r"), ("production/hold", _RELEASE, "k-r"),
        ("production/hold", {"active": True, "reason": 3}), ("production/hold", _RELEASE)]),
    "출고 상태": ("PRODUCTION", [
        ("logistics", {"status": " SCHEDULED "}, "k-l"), ("logistics", {"status": " SCHEDULED "}, "k-l"),
        ("logistics", {"status": "SHIPPED"}, "k-l"), ("logistics", {"status": "SCHEDULED"}),
        ("logistics", {"status": "SHIPPED"}), ("logistics", {"status": "NONE"})]),
    "시작 · 취소 · 완료 · 되돌리기": ("PRODUCTION", [
        ("production/hold", _HOLD), ("production/start", {}), ("production/start", {"release_hold": True}, "k-s"),
        ("production/start", {"release_hold": True}, "k-s"), ("production/start", {}), ("production/hold", _HOLD),
        ("production/cancel", {"reason": "가짜 취소"}, "k-c"), ("production/cancel", {"reason": "가짜 취소"}, "k-c"),
        ("production/cancel", {}), ("production/start", {}), ("production/steps", {"step": "없음", "done": True}),
        ("production/defect", {"reason": "파손"}, "k-d"), ("production/defect", {"reason": "파손"}, "k-d"),
        ("production/complete", {}), ("production/uncomplete", {}, "k-u"), ("production/uncomplete", {}, "k-u"),
        ("production/uncomplete", {}), ("production/complete", {}), ("production/hold", _HOLD),
        ("production/rework", {"steps": ["inspect"]}), ("production/rework", {"steps": ["inspect"], "release_hold": True}),
        ("production/cancel", {})]),
    "지운 주문": ("DELETED", [
        ("production/hold", _HOLD), ("logistics", {"status": "SCHEDULED"}), ("logistics", {}), ("production/cancel", {}),
        ("production/complete", {}), ("production/defect", {"reason": "파손"}), ("production/change-ack", {}, "k-a"),
        ("production/as-done", {"done": True}), ("production/date-done", {"date": _DAYS[0], "done": True}),
        ("production/factory-done", {"factory": 1, "done": True})]),
    "변경 확인": ("PRODUCTION", [
        ("production/change-ack", {}), ("production/change-ack", {}, "k-a"), ("production/change-ack", {}, "k-a"),
        ("production/change-ack", {"note": "다른 내용"}, "k-a"), ("production/change-ack", [1])]),
    "불량": ("PRODUCTION", [
        ("production/defect", {}), ("production/defect", {"reason": "없는 까닭"}), ("production/defect", [1]),
        ("production/defect", {"reason": "파손", "memo": 3}), ("production/defect", {"reason": "파손", "memo": "가" * 201}),
        ("production/defect", {"reason": "파손", "attachment_id": "x"}),
        ("production/defect", {"reason": "파손", "attachment_id": 999999999}),
        ("production/defect", {"reason": "파손", "memo": " 가짜 메모 "}, "k-d"),
        ("production/defect", {"reason": "파손", "memo": " 가짜 메모 "}, "k-d"),
        ("production/defect", {"reason": "기타", "memo": "다른 내용"}, "k-d"), ("production/defect", {"reason": "파손"}),
        (_FIX, {}), (_FIX, [1]), (_FIX, {"done": "yes"}), (_FIX, {"done": True}), (_FIX, {"done": True}),
        (_FIX, {"done": False}), (_FIX, {"done": False}), ("production/defects/999999999/resolve", {"done": True})]),
    "AS 완료": ("AS_RECEIVED", [
        ("production/as-done", {}), ("production/as-done", {"done": "yes"}), ("production/as-done", {"done": True}, "k-a"),
        ("production/as-done", {"done": True}, "k-a"), ("production/as-done", {"done": False}, "k-a"),
        ("production/as-done", {"done": True}), ("production/as-done", {"done": False}), ("production/as-done", {"done": False})],
        {"workflow": {"stage": ""}, "schedule": {"as_visit": {"date": _DAYS[1]}}}),
    "AS 아닌 주문": ("PRODUCTION", [("production/as-done", {"done": True}), ("production/date-done", _DAY_1),
                                 ("production/factory-done", {"factory": 1, "done": True})]),
    "날짜 완료": ("PRODUCTION", [
        *[("production/date-done", bad) for bad in ({}, {"date": 3, "done": True}, {"date": "없음", "done": True},
                                                    {"date": _DAYS[0]}, {"date": "2026-01-01", "done": True})],
        ("production/date-done", _DAY_1, "k-1"), ("production/date-done", _DAY_1, "k-1"),
        ("production/date-done", {**_DAY_1, "idempotency_key": "본문 키"}, "k-2"),
        ("production/date-done", {**_DAY_1, "done": False}), ("production/date-done", _DAY_1, "k-1"),
        ("production/date-done", _DAY_1), ("production/date-done", _DAY_2, "k-1"), ("production/date-done", _DAY_2, "k-1"),
        ("production/date-done", _DAY_2), ("production/uncomplete", {})],
        _split_order(), 3),
    "덜 끝난 날짜와 공장": ("PRODUCTION", [
        ("production/date-done", _DAY_2), ("production/date-done", _DAY_1), ("production/hold", _HOLD),
        ("production/date-done", {**_DAY_1, "done": False}), ("production/factory-done", {"factory": 2, "done": True})],
        _split_order(factory_2=(2,)), 2),
    "공장 완료": ("PRODUCTION", [
        *[("production/factory-done", bad) for bad in ({}, {"factory": "없음", "done": True}, {"factory": 3, "done": True},
                                                       {"factory": 1}, {"factory": 1, "done": 1})],
        ("production/factory-done", {"factory": 1, "done": True}, "k-1"),
        ("production/factory-done", {"factory": 1, "done": True}, "k-1"),
        ("production/factory-done", {"factory": 1, "done": True}), ("production/factory-done", {"factory": 1, "done": False}),
        ("production/factory-done", {"factory": 1, "done": True}, "k-1"),
        ("production/factory-done", {"factory": 1, "done": True, "idempotency_key": "본문 키"}, "k-2"),
        ("production/factory-done", {"factory": 2, "done": True}, "k-1"),
        ("production/factory-done", {"factory": 2, "done": True}, "k-1"), ("production/factory-done", {"factory": 2, "done": True}),
        ("production/uncomplete", {})],
        {**_split_order(factory_2=(2,)), "items": []}, 3),
}
_QUIET_FLOWS = ("출고 상태", "변경 확인", "AS 완료", "날짜 완료", "덜 끝난 날짜와 공장", "공장 완료")  # 현장 알람을 남기지 않는 흐름
_seq = itertools.count(1)
_KEPT_ROWS = (OrderEvent, ProductionRun, Notification)


def _rows(query) -> list[dict]:
    """줄마다 매긴 번호와 때를 뺀 값."""
    return [{c.name: getattr(row, c.name) for c in row.__table__.columns
             if c.name != "id" and not c.name.endswith(("_at", "_hash")) and c.name != "timestamp"} for row in query]


def _play(client, stage: str, requests: list[tuple], content: dict | None = None, finished: int = 0) -> list:
    """요청을 차례로 보내고 답과 남은 것을 모은다. 시각과 새로 매긴 번호는 가린다.

    ``content`` 는 주문 내용에 얹을 값이고, 앞에서부터 ``finished`` 장의 도면은 모든 작업을 끝낸 채로 시작한다.
    """
    oid = 71000000 + next(_seq)  # 큰 번호라야 답 속의 다른 숫자와 헷갈리지 않게 가릴 수 있다
    order = _make_order(oid)
    order.structured_data = with_inspected_steps({"workflow": {"stage": "PRODUCTION"}, **(content or {})})
    order.status = stage
    order.erp_stage_code = order.structured_data["workflow"]["stage"]
    db_session.commit()
    worker = Person(db_session.query(User.id).filter_by(username="steps_mate").scalar(), "steps_mate", "STAFF", "가짜 작업자")
    drawings = Seed(oid, tuple(f"same/d{n}.png" for n in range(finished)))
    for n, part in itertools.product(range(finished), WORK_PART_KEYS):
        put_mark(drawings, n, part, "DONE", worker)
    last = {table: max([row.id for row in db_session.query(table.id)], default=0)
            for table in (SecurityLog, DomainSideEffectOutbox)}
    receipts = {row.id for row in db_session.query(OrderMutationReceipt.id)}
    seen = []
    for path, sent, *key in requests:
        newest = db_session.query(ProductionDefect.id).filter_by(order_id=oid).order_by(ProductionDefect.id.desc()).first()
        if "idempotency_key" in sent:
            sent = {**sent, "idempotency_key": f"{sent['idempotency_key']}-{oid}"}
        url = f"/api/orders/{oid}/{path}".replace("{defect}", str(newest[0] if newest else 0))
        fresh_tick()  # 앞서 누른 일과 시각이 같으면 어느 것이 나중인지 가릴 수 없다
        answer = client.post(url, json=sent, headers={"Idempotency-Key": f"{k}-{oid}" for k in key})
        db_session.expire_all()
        saved = db_session.get(Order, oid)
        seen.append([path, answer.status_code, answer.get_json(), saved.status, saved.erp_stage_code,
                     saved.mutation_version, saved.structured_data])
    kept = [_rows(db_session.query(table).filter_by(order_id=oid).order_by(table.created_at, table.id)) for table in _KEPT_ROWS]
    kept.append(_rows(db_session.query(ProductionDefect).filter_by(order_id=oid).order_by(ProductionDefect.id)))
    kept += [_rows(db_session.query(table).filter(table.id > first).order_by(table.id)) for table, first in last.items()]
    kept.append([_rows([row]) for row in db_session.query(OrderMutationReceipt).order_by(OrderMutationReceipt.created_at)
                 if row.id not in receipts])
    text = json.dumps([seen, kept], ensure_ascii=False, sort_keys=True, default=str)
    text = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\b[0-9a-f]{32,64}\b", "번호", text)
    text = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:[\d:.]+(\+\d\d:\d\d)?|\b\d{1,2}/\d{1,2} \d\d:\d\d\b", "때", text)
    text = re.sub(r"\bal_\d+_[0-9a-f]+", "AS 기록 번호", text)
    # 이벤트와 불량 번호는 이 주문의 몇 번째인지로 바꿔, 엉뚱한 줄을 가리키면 드러나게 한다.
    events = [row.id for row in db_session.query(OrderEvent.id).filter_by(order_id=oid).order_by(OrderEvent.id)]
    text = re.sub(r'((?:event_id": |NOTIFICATION:))(\d+)', lambda m: f"{m[1]}{events.index(int(m[2])) + 1}", text)
    found = [row.id for row in db_session.query(ProductionDefect.id).filter_by(order_id=oid).order_by(ProductionDefect.id)]
    text = re.sub(r'("defect_id": |"id": (?=\d+, "resolved"))(\d+)', lambda m: f"{m[1]}{found.index(int(m[2])) + 1}", text)
    text = re.sub(r'"(\w*(?:receipt|notification)_id)": \d+', r'"\1": 0', text)
    return json.loads(re.sub(rf"(?<!\d){oid}(?!\d)", "71", text))


@pytest.mark.parametrize("role,team", [("ADMIN", None), ("STAFF", "PRODUCTION"), ("STAFF", "PRODUCTION 파트"),
                                       ("STAFF", "SHIPMENT"), ("STAFF", "DRAWING"), ("STAFF", "SALES"), ("STAFF", None), (None, None)])
@pytest.mark.parametrize("flow", _FLOWS)
def test_new_code_answers_and_stores_the_same(client, monkeypatch, role, team, flow) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_FLOOR_ALARM", "1")
    for switch in ("BOARD", "EXTRA", "NOTIFY") if flow == "불량" else ():
        monkeypatch.setenv(f"FOMS_PRODUCTION_DEFECT_{switch}", "1")
    _make_user("steps_mate", role="STAFF", team="PRODUCTION")  # 현장 알람을 받을 사람
    if role:
        user = _make_user("steps_same", role=role, team=team and team.split()[0])
        user.production_lead = user.production_lead and team == "PRODUCTION"
        db_session.commit()
        _login(client, user)
    results = []
    for views in (_OLD_VIEWS, _NEW_VIEWS):
        for name, view in views.items():
            monkeypatch.setitem(client.application.view_functions, name, view)
        results.append(_play(client, *_FLOWS[flow]))
    assert results[0] == results[1]
    if role == "ADMIN" and flow not in ("지운 주문", "AS 아닌 주문"):
        assert 200 in {step[1] for step in results[0][0]}
        assert results[0][1][2] or flow in _QUIET_FLOWS, "현장 알람이 한 줄도 남지 않았다"
