"""출고 배정 시험의 씨앗. 이름은 모두 지어낸 것이다."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from db import db_session
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.datetime_kst import now_utc_naive
from models import Order, OrderEvent, OrderScheduleDate, PartnerOrg, SystemSetting, User

DAY, NEXT = "2026-12-17", "2026-12-18"
OURS, OURS_2, OUTSOURCE = "가짜우리A", "가짜우리B", "가짜행거외주"
U1, U2, U3 = (f"00000000-0000-4000-8000-00000000000{n}" for n in (1, 2, 3))
SETTINGS = {
    "construction_workers": [{"name": OURS, "capacity": 30, "off_dates": []},
                             {"name": OURS_2, "capacity": 25, "off_dates": []}],
    "separate_installers": [{"name": OUTSOURCE, "kind": "outsource"}],
}


def add_settings() -> None:
    """출고 설정(시공자 목록 · 별도 시공 상자)."""
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    db_session.commit()


def add_user(name: str, *, role: str = "STAFF", team: str | None = "SHIPMENT") -> int:
    """사용자 하나. 아이디는 이름과 같다."""
    user = User(username=name, password="x", role=role, team=team, name=name, is_active=True)
    db_session.add(user)
    db_session.commit()
    return user.id


def item(uid: str | None, width: str = "2400") -> dict[str, Any]:
    """품목 하나. ``uid`` 가 None 이면 번호가 아직 없는 옛 품목이다."""
    out: dict[str, Any] = {"product_name": f"가짜장{width}", "spec_width": width, "quantity": 1}
    return out if uid is None else {**out, "uid": uid}


def add_order(*, workers: list | None = None, items: list | None = None, status: str = "CONSTRUCTION",
              document: Any = None, days: tuple[str, ...] = (DAY,), columns: dict | None = None, **shipment: Any) -> int:
    """출고 표에 서는 주문 하나. ``document`` 를 주면 주문 문서를 그것으로 바꿔 넣는다."""
    stage = "CONSTRUCTION" if status == "CONSTRUCTION" else "CS"
    sd = document if document is not None else {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": "가짜손님", "phone": "010-0000-0000"}},
        "workflow": {"stage": stage},
        "items": items if items is not None else [item(U1, "4410"), item(U2, "2550"), item(U3, "900")],
        "schedule": {"construction": {"date": days[0] if days else None, "time": "오전"}},
        "shipment": {"construction_workers": workers if workers is not None else [OURS], **shipment},
    }
    order = Order(received_date="2026-12-01", customer_name="가짜손님", phone="010-0000-0000", address="가짜시 가짜구 1",
                  product="가짜장", status=status, manager_name="가짜영업", is_erp_order=True, structured_data=sd,
                  erp_stage_code=stage, **(columns or {}))
    db_session.add(order)
    db_session.flush()
    have = {str(day) for (day,) in db_session.query(OrderScheduleDate.date).filter_by(order_id=order.id, kind="construction")}
    for day in days:
        if day not in have:
            db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="test"))
    db_session.commit()
    return order.id


def add_change(order_id: int, before: Any, after: Any, *, hours_ago: int, ack_by: int | None = None) -> None:
    """시공일이 바뀐 기록 하나. ``ack_by`` 를 주면 그 사람이 확인했다는 기록을 대신 넣는다."""
    db_session.add(OrderEvent(
        order_id=order_id, event_type="CONSTRUCTION_DATE_CHANGED" if ack_by is None else "SHIPMENT_CHANGE_ACK",
        payload={"from": before, "to": after} if ack_by is None else {"source": "test"},
        created_by_user_id=ack_by, created_at=now_utc_naive() - timedelta(hours=hours_ago)))
    db_session.commit()


def add_wished(org_id: int, workers: list[str]) -> None:
    """협력사가 바라는 날만 적고 시공일은 아직 없는 주문."""
    add_order(days=(), columns={"partner_org_id": org_id}, document={
        "workflow": {"stage": "DRAWING"}, "items": [item(U1)], "shipment": {"construction_workers": workers},
        "partner_intake": {"requested_construction": {"date": NEXT, "time": "오후"}}})


def add_calendar() -> None:
    """우리 · 별도 · 섞인 주문 · 나눈 주문 · 본 시공자 · 지방 상차 · 희망일 주문."""
    org = PartnerOrg(name="가짜협력사")
    db_session.add(org)
    db_session.commit()
    add_order()
    add_order(workers=[OUTSOURCE])
    add_order(workers=[OUTSOURCE], days=(NEXT,))
    add_order(workers=[OURS, OUTSOURCE])
    add_order(workers=[])
    add_order(workers=[OURS, OUTSOURCE], days=(DAY, NEXT), item_workers={U1: [OURS], U2: [OUTSOURCE]},
              items=[{**item(U1), "construction_date": DAY}, {**item(U2), "construction_date": NEXT}])
    for _ in range(2):
        add_order(workers=[], status="AS_RECEIVED", main_installers=[OUTSOURCE])
    add_order(workers=[OUTSOURCE], status="AS_RECEIVED", main_installers=[OURS])
    add_order(columns={"is_regional": True, "shipping_scheduled_date": "2026-12-16"})
    add_order(workers=[OURS], columns={"is_regional": True, "shipping_scheduled_date": "2026-12-19"})
    add_order(workers=[OUTSOURCE], status="DELETED")
    for workers in ([OUTSOURCE], [OURS]):
        add_wished(org.id, workers)
