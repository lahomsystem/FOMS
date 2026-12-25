"""출고 배정 시험의 씨앗. 이름은 모두 지어낸 것이다."""

from __future__ import annotations

from typing import Any

from db import db_session
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from models import Order, OrderScheduleDate, SystemSetting, User

DAY = "2026-12-17"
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
