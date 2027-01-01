"""보류 시험이 함께 쓰는 가짜 주문과 사람들."""

from __future__ import annotations

import copy
from datetime import timedelta
from typing import Any, Optional

from db import db_session
from foms.core.clock import get_today_kst
from models import Order, OrderEvent, PartnerOrg, User
from tests.support.graft_char import fresh_tick
from tests.support.session_login import login_user
from tests.support.users import create_user

SHOE = "22222222-2222-4222-8222-222222222222"
ITEMS = [{"uid": "11111111-1111-4111-8111-111111111111", "product_name": "붙박이장"},
         {"uid": SHOE, "product_name": "신발장"}]
SECRET = "직원끼리만 보는 메모"
TEAM_CS = {"kind": "team", "id": "CS"}


def day(offset: int) -> str:
    return (get_today_kst() + timedelta(days=offset)).isoformat()


class Scene:
    """가짜 주문 하나와 그 주문을 다루는 사람들."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.orgs = {}
        for name in ("가상가구", "모의가구"):
            org = PartnerOrg(name=name)
            db_session.add(org)
            db_session.commit()
            self.orgs[name] = org.id
        self.who = self.staff = create_user("staff", "가짜직원", team="CS", hash_password=False, returns="id")
        self.partner = self._partner("p1", "가상가구")
        self.other_partner = self._partner("p2", "모의가구")
        self.id = self.make()

    def _partner(self, username: str, org: str) -> int:
        user = User(username=username, password="x", role="PARTNER", name=username, partner_org_id=self.orgs[org])
        db_session.add(user)
        db_session.commit()
        return user.id

    def make(self, stage: str = "PRODUCTION", *, org: Optional[str] = None, status: Optional[str] = None,
             items: Any = None, date: Optional[str] = None, **sd: Any) -> int:
        date = day(10) if date is None else date
        order = Order(received_date=day(0), customer_name="홍길동", phone="010-0000-0000", address="서울", product="붙박이장",
                      status=status or stage, erp_stage_code=stage, is_erp_order=True, erp_construction_date=date or None,
                      partner_org_id=self.orgs[org] if org else None)
        order.structured_data = {
            "parties": {"customer": {"name": "홍길동"}}, "workflow": {"stage": stage},
            "items": copy.deepcopy(ITEMS if items is None else items),
            "schedule": {"construction": {"date": date, "time": "오전"}}, **sd}
        db_session.add(order)
        db_session.commit()
        self.id = order.id
        return order.id

    @property
    def order(self) -> Order:
        db_session.expire_all()
        return db_session.get(Order, self.id)

    @property
    def sd(self) -> dict[str, Any]:
        return self.order.structured_data

    @property
    def saved(self) -> dict[str, Any]:
        return self.sd["workflow"]["hold"]

    def call(self, method: str, path: str = "", **body: Any) -> Any:
        user = db_session.get(User, self.who)
        login_user(self.client, user)
        base = "/api/partner/orders" if user.role == "PARTNER" else "/api/orders"
        if method != "get":
            fresh_tick()  # 앞서 누른 일과 시각이 같으면 어느 것이 나중인지 가릴 수 없다
            body.setdefault("version", self.order.mutation_version)
        return getattr(self.client, method)(f"{base}/{self.id}/hold{path}", json=body or None)

    def show(self) -> dict[str, Any]:
        return self.call("get").get_json()["data"]

    def hold(self, **more: Any) -> Any:
        return self.call("post", **{"reason": "자재가 안 들어옴", "owner": TEAM_CS, "check_date": day(7), **more})

    def wait(self, **more: Any) -> Any:
        return self.call("patch", **{"check_date": day(14), **more})

    def free(self, **more: Any) -> Any:
        return self.call("post", "/release", **more)

    def events(self, kind: str) -> list[dict[str, Any]]:
        rows = db_session.query(OrderEvent).filter_by(order_id=self.id, event_type=kind).order_by(OrderEvent.id)
        return [row.payload for row in rows]


def ok(answer: Any) -> dict[str, Any]:
    assert answer.status_code == 200, answer.get_json()
    return answer.get_json()["data"]
