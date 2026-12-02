"""'바뀐 것'에서 생산으로 넘어온 바로 그 1초 안에 들어온 재전달 · 수정 요청이 빠지던 결함(사장님 답 198 ① "둘 다 고치기", 2026-12-02).

도면 이력(``drawing_transfer_history``)은 시각을 초까지만 적는다(``'%Y-%m-%d %H:%M:%S'`` — 재전달 · 영업 수정 요청 · 협력사 수정 요청 모두).
'바뀐 것' 창 시작(생산에 들어온 때 · 본인이 [확인했어요]를 누른 때)은 이벤트 시각이라 백만분의 1초까지 있다. 옛 판정은 초에서 잘린 시각
(01:00:00)을 창 시작(01:00:00.3)과 그대로 견줘, 생산에 들어오고 0.5초 뒤 들어온 수정 요청(실제 01:00:00.8)을 '들어오기 전'으로 쳐서 버렸다.

고친 뒤: 초까지만 적힌 줄은 창 시작도 초까지 잘라 견준다. 같은 초면 '뒤'(보인다) — 같은 초 안의 앞뒤는 기록으로 가를 수 없어서, 바뀐 것을
놓치기보다 한 번 더 보이는 쪽으로 기울였다. [확인했어요]와 같은 초에 들어온 줄도 같은 까닭으로 다시 알린다.

대조군: 들어오기 1초 전 줄은 그대로 안 보인다(D22 "생산 진입 뒤만"). 이벤트 줄(시공일 변경 등 — 백만분의 1초까지 적힘)은 견줌이 그대로다.
되돌리면 실패: 같은 초 줄이 '바뀐 것' · 날짜 줄 '바뀜' · 탭 숫자 · 받은함에서 빠짐 / 1초 전 줄이 보임 / 이벤트 줄이 초로 뭉개짐.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import uuid

from sqlalchemy import event
from werkzeug.security import generate_password_hash

import foms.api.drawing.erp_orders_revision as revision_api
from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.order_transition_service import transition_order
from foms.services.production.change_tag import REVISION_REQUEST_LABEL, REVISION_TAG, change_tag
from foms.services.production_change_alerts import _build_change_lists, collect_production_change_alerts
from foms.services.production_home_read_model import (
    build_production_home,
    production_home_counts,
    production_home_inbox,
)
from models import Order, OrderEvent, ProductionRun, User

#: 생산에 들어온 때 — 초 안쪽 0.3초(백만분의 1초까지 적히는 이벤트 시각).
ENTRY = datetime.datetime(2026, 11, 20, 1, 0, 0, 300000)
SECOND = "2026-11-20 01:00:00"
_H = "b" * 64


def _stamp(at: datetime.datetime) -> str:
    return at.strftime("%Y-%m-%d %H:%M:%S")  # 도면 이력을 적는 길과 같은 꼴(초까지만)


def _user(name: str, *, role: str, team: str) -> User:
    user = User(username=f"ss_{uuid.uuid4().hex[:8]}", password=generate_password_hash("x"), role=role, team=team,
                name=name, is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _login(client, user: User) -> None:
    with client.session_transaction() as sess:
        sess["user_id"] = user.id
        sess["username"] = user.username
        sess["role"] = user.role


def _confirm_order(manager: str, history: list[dict] | None = None) -> Order:
    """고객 컨펌을 기다리는 주문 — 확정 도면 한 장 · 시공일 내일(생산 첫 화면 날짜 탭 안)."""
    when = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    sd = {
        "workflow": {"stage": "CONFIRM"},
        "parties": {"customer": {"name": "가나다"}, "manager": {"name": manager}},
        "schedule": {"construction": {"date": when}},
        "items": [{"product_name": "거실장", "spec_width": "3100"}],
        "drawing_status": "CONFIRMED",
        "drawing_current_files": [{"key": "orders/1/drawing/a.pdf", "filename": "a.pdf"}],
        "drawing_transfer_history": history or [],
    }
    order = Order(received_date=when, customer_name="가나다", phone="010-0000-0000", address="가짜시", product="거실장",
                  status="CONFIRM", manager_name=manager, is_erp_order=True, structured_data=sd, erp_stage_code="CONFIRM",
                  erp_construction_date=when, erp_stage_updated_at=ENTRY - datetime.timedelta(days=3))
    db_session.add(order)
    db_session.commit()
    return order


def _enter_production(order: Order, actor: User) -> None:
    """정본 엔진(``CUSTOMER_CONFIRM``)으로 컨펌 → 생산, 시각 ``ENTRY`` — 엔진이 남기는 진입 이벤트 그대로."""
    transition_order(
        db_session, command_id="CUSTOMER_CONFIRM", order_id=order.id, actor_user_id=actor.id,
        expected_from="CONFIRM", target_value="PRODUCTION", scope_hash=_H, request_hash=_H,
        drawing_gate_waived=True, now=ENTRY,
    )
    db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()


def _labels(items: list[dict]) -> list[str]:
    return [i["label"] for i in items]


def _details(items: list[dict]) -> list[str]:
    return [i["detail"] for i in items]


# --------------------------------------------------------------------------- #
# 재현 — 실제 쓰기 길: 생산에 들어오고 0.5초 뒤 영업이 낸 수정 요청이 모든 자리에 보인다
# --------------------------------------------------------------------------- #
def test_revision_requested_in_the_entry_second_shows_on_every_surface(client, monkeypatch):
    sales = _user("나영업", role="MANAGER", team="SALES")
    floor_id = _user("김재단", role="STAFF", team="PRODUCTION").id  # 요청이 세션을 닫는다 — 번호만 쥔다
    order = _confirm_order("나영업")
    oid = order.id
    _enter_production(order, sales)

    monkeypatch.setattr(revision_api, "emit_erp_notification_to_users", lambda *a, **k: None)
    monkeypatch.setattr(revision_api, "enqueue_push_for_notification", lambda *a, **k: None, raising=False)
    monkeypatch.setattr(revision_api, "now_utc_naive", lambda: ENTRY + datetime.timedelta(milliseconds=500))
    _login(client, sales)
    res = client.post(f"/api/orders/{oid}/request-revision",
                      json={"note": "문짝 손잡이 위치", "target_drawing_keys": ["orders/1/drawing/a.pdf"]})
    assert res.status_code == 200, res.get_data(as_text=True)

    # 준비물 확인 — 들어온 때는 백만분의 1초까지, 수정 요청은 같은 초를 초까지만 적었다
    db_session.expire_all()
    fresh = db_session.get(Order, oid)
    entry_ev = db_session.query(OrderEvent).filter_by(order_id=oid, event_type="CUSTOMER_CONFIRMED").one()
    assert fresh.erp_stage_code == "PRODUCTION" and entry_ev.created_at == ENTRY
    assert fresh.structured_data["drawing_transfer_history"][-1]["at"] == SECOND

    got = collect_production_change_alerts(db_session, [fresh], None)[oid]
    assert _labels(got["alerts"]) == _labels(got["history"]) == [REVISION_REQUEST_LABEL]
    assert _labels(collect_production_change_alerts(db_session, [fresh], floor_id)[oid]["alerts"]) == [REVISION_REQUEST_LABEL]

    # 생산 첫 화면 — '바뀐 것' 받은함 · 탭 숫자 · 날짜 줄 '바뀜'(has_changes) · 줄 글 · 카드 표가 같은 목록을 쓴다
    rows, _stats = build_production_home(db_session, db_session.get(User, floor_id))
    [row] = [r for r in rows if r["id"] == oid]
    assert row["has_changes"] is True
    assert _labels(row["home_alerts"]) == [REVISION_REQUEST_LABEL]
    assert row["change_line"] == f"{REVISION_REQUEST_LABEL} 문짝 손잡이 위치"
    assert change_tag(row["home_alerts"]) == REVISION_TAG
    assert oid in [item["id"] for item in production_home_inbox(rows)]
    assert production_home_counts(rows)["changed"] == sum(1 for r in rows if r["has_changes"]) >= 1


# --------------------------------------------------------------------------- #
# 경계 — 1초 전은 안 보이고, 같은 초 · 뒤는 보인다(D22 "생산 진입 뒤만" 그대로)
# --------------------------------------------------------------------------- #
def test_one_second_before_entry_stays_hidden_same_second_and_after_show(app):
    actor = _user("다컨펌", role="STAFF", team="CS")
    history = [
        {"action": "TRANSFER", "transferred_at": _stamp(ENTRY - datetime.timedelta(seconds=1)), "note": "1초 전 재전달"},
        {"action": "REQUEST_REVISION", "at": SECOND, "note": "같은 초 수정 요청"},
        {"action": "TRANSFER", "transferred_at": SECOND, "note": "같은 초 재전달"},
        {"action": "TRANSFER", "transferred_at": _stamp(ENTRY + datetime.timedelta(seconds=1)), "note": "1초 뒤 재전달"},
    ]
    order = _confirm_order("라담당", history)
    _enter_production(order, actor)
    db_session.expire_all()
    got = collect_production_change_alerts(db_session, [db_session.get(Order, order.id)], None)[order.id]
    shown = ["같은 초 수정 요청", "같은 초 재전달", "1초 뒤 재전달"]
    assert _details(got["alerts"]) == _details(got["history"]) == shown


def test_window_on_a_whole_second_still_counts_that_second_as_after():
    """창 시작이 꼭 초 머리(.000000)여도 같은 초에 적힌 줄은 '뒤' — 그 초 안 어디서 났는지 모른다."""
    whole = ENTRY.replace(microsecond=0)
    sd = {"drawing_transfer_history": [
        {"action": "TRANSFER", "transferred_at": _stamp(whole - datetime.timedelta(seconds=1)), "note": "앞 초"},
        {"action": "TRANSFER", "transferred_at": _stamp(whole), "note": "같은 초"},
    ]}
    alerts, history = _build_change_lists([], sd, whole, whole)
    assert _details(alerts) == _details(history) == ["같은 초"]


# --------------------------------------------------------------------------- #
# 확인 — [확인했어요]와 같은 초에 들어온 줄은 다시 알린다(한 번 더 보이는 쪽), 앞 초 줄은 확인한 것
# --------------------------------------------------------------------------- #
def test_line_in_the_same_second_as_my_ack_stays_loud():
    acked = ENTRY + datetime.timedelta(minutes=5)  # 01:05:00.3
    sd = {"drawing_transfer_history": [
        {"action": "REQUEST_REVISION", "at": _stamp(acked - datetime.timedelta(seconds=1)), "note": "확인 전 요청"},
        {"action": "REQUEST_REVISION", "at": _stamp(acked), "note": "확인과 같은 초 요청"},
    ]}
    alerts, history = _build_change_lists([], sd, ENTRY, acked, acked)
    assert _details(alerts) == ["확인과 같은 초 요청"]
    assert _details(history) == ["확인 전 요청", "확인과 같은 초 요청"]


# --------------------------------------------------------------------------- #
# 대조군 — 이벤트 줄(백만분의 1초까지 적힘)은 초로 뭉개지 않는다: 같은 초라도 들어오기 전이면 안 보인다
# --------------------------------------------------------------------------- #
def test_event_lines_are_still_judged_to_the_microsecond():
    def date_change(at: datetime.datetime) -> OrderEvent:
        return OrderEvent(order_id=1, event_type="CONSTRUCTION_DATE_CHANGED", payload={"from": "2026-11-25", "to": "2026-11-27"},
                          created_at=at, created_by_user_id=9)

    before_in_second = date_change(ENTRY - datetime.timedelta(milliseconds=200))  # 01:00:00.1 — 같은 초지만 들어오기 전
    tie = date_change(ENTRY)                                                      # 같은 때 = 앞(전과 같다)
    after = date_change(ENTRY + datetime.timedelta(microseconds=1))
    assert _build_change_lists([before_in_second, tie], {}, ENTRY, ENTRY) == ([], [])
    alerts, history = _build_change_lists([after], {}, ENTRY, ENTRY)
    assert _labels(alerts) == _labels(history) == ["시공일 변경"]


def test_reading_changes_stays_one_query(app):
    """고친 견줌은 이미 읽은 값만 쓴다 — 주문 셋이어도 이벤트 한 번만 읽는다(전과 같다)."""
    actor = _user("마컨펌", role="STAFF", team="CS")
    orders = []
    for _ in range(3):
        order = _confirm_order("바담당", [{"action": "REQUEST_REVISION", "at": SECOND, "note": "같은 초"}])
        _enter_production(order, actor)
        orders.append(order.id)
    db_session.expire_all()
    loaded = [db_session.get(Order, oid) for oid in orders]
    for o in loaded:
        _ = o.structured_data, o.erp_stage_code, o.erp_stage_updated_at, o.created_at
    seen: list[str] = []
    bind = db_session.get_bind()

    def _count(_conn, _cursor, statement, *_args) -> None:
        seen.append(statement)

    event.listen(bind, "before_cursor_execute", _count)
    try:
        got = collect_production_change_alerts(db_session, loaded, None)
    finally:
        event.remove(bind, "before_cursor_execute", _count)
    assert len(seen) == 1, seen
    assert all(_labels(got[oid]["alerts"]) == [REVISION_REQUEST_LABEL] for oid in orders)
