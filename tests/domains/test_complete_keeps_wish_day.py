"""시공일 없이 협력사 희망일만 있는 주문은 시공을 마칠 때 희망일이 시공일로 남는다(사장님 2026-12-28).

희망일은 시공을 마치면 그 날로 세지 않아서, 기사가 [시공 완료]를 누르는 순간 그 날 목록에서 주문이 사라졌다.
이름 · 주소 · 전화는 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.areas.order_rules.service import construction_finish as new_finish
from foms.services.orders import construction_finish_service as old_finish
from models import Notification, Order, OrderEvent, OrderScheduleDate, PartnerOrg
from tests.domains.test_construction_finish_completed import _attempt, _login, _order, _reload, _user
from tests.domains.test_construction_wish_day_1217 import TODAY, _home, _tablet, _tablet_rows

DAY, OTHER = TODAY.isoformat(), "2026-12-11"


def _wish(*, wish: str = DAY, time: str = "오후", build: str = "", item_day: str = "") -> int:
    oid = _order("CONSTRUCTION")
    org = PartnerOrg(name=f"가짜협력사{oid}")
    db_session.add(org)
    db_session.flush()
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["partner_intake"] = {"requested_construction": {"date": wish, "time": time}}
    sd["items"] = [{"product_name": "가짜장", "quantity": 1, "construction_date": item_day}]
    if build:
        sd["schedule"] = {"construction": {"date": build, "time": "오전"}}
    order.structured_data, order.partner_org_id = sd, org.id
    flag_modified(order, "structured_data")
    db_session.commit()
    _attempt(oid)
    return oid


def _days(oid: int) -> list[str]:
    return [r.date for r in db_session.query(OrderScheduleDate).filter_by(order_id=oid, kind="construction")]


def _construction(oid: int) -> dict:
    return (_reload(oid).structured_data.get("schedule") or {}).get("construction") or {}


def _complete(client, oid: int) -> None:
    resp = client.post(f"/api/orders/{oid}/construction/complete", json={})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def test_completed_wish_order_stays_on_that_day(client) -> None:
    _login(client, _user())
    oid = _wish()
    assert oid in {c["id"] for c in _home(selected=DAY)["cards"]}
    _complete(client, oid)
    assert (_construction(oid)["date"], _construction(oid)["time"]) == (DAY, "오후")
    assert _days(oid) == [DAY] and _reload(oid).erp_construction_date == DAY
    card = next(c for c in _home(selected=DAY)["cards"] if c["id"] == oid)
    assert card["is_wish"] is False
    assert oid in _tablet_rows(_tablet())


def test_no_date_change_alert_for_a_finished_job(client) -> None:
    """이미 끝난 시공이라 '시공일이 정해졌다'는 알림은 만들지 않고, 바뀐 기록은 남긴다."""
    _login(client, _user())
    oid = _wish()
    _complete(client, oid)
    kinds = {n.notification_type for n in db_session.query(Notification).filter_by(order_id=oid)}
    assert not {k for k in kinds if "DATE" in k or "SHIPMENT" in k}, kinds
    assert db_session.query(OrderEvent).filter_by(order_id=oid, event_type="CONSTRUCTION_DATE_CHANGED").count() == 1


def _date_alerts(oid: int) -> list[str]:
    rows = db_session.query(Notification).filter_by(order_id=oid)
    return [n.notification_type for n in rows if "DATE" in n.notification_type or "SHIPMENT" in n.notification_type]


def _undo(client, oid: int) -> None:
    undo_id = _reload(oid).structured_data["construction"]["undo"][-1]["id"]
    resp = client.post(f"/api/orders/{oid}/construction/undo", json={"undo_id": undo_id})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def test_undo_sends_no_date_change_alert(client) -> None:
    """완료를 취소해 채운 날이 빠질 때도 시공일 알림을 보내지 않는다(사장님 2026-12-28)."""
    _login(client, _user())
    oid = _wish()
    _complete(client, oid)
    _undo(client, oid)
    assert not _construction(oid).get("date") and _date_alerts(oid) == []


def test_clearing_our_own_date_still_alerts(app) -> None:
    """직원이 정한 시공일을 지우면 희망일과 같은 날이어도 전처럼 알린다."""
    oid = _wish(build=DAY)
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["schedule"]["construction"]["date"] = ""
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    assert _date_alerts(oid)


@pytest.mark.parametrize("given", [{"build": OTHER}, {"item_day": OTHER}])
def test_our_own_date_wins(client, given) -> None:
    _login(client, _user())
    oid = _wish(**given)
    _complete(client, oid)
    assert _days(oid) == [OTHER]
    assert _construction(oid).get("date", "") == given.get("build", "")


def test_time_only_wish_writes_nothing(client) -> None:
    _login(client, _user())
    oid = _wish(wish="")
    _complete(client, oid)
    assert not _construction(oid).get("date") and _days(oid) == []


def test_undo_takes_the_date_back(client) -> None:
    """[시공 완료 취소]를 하면 시공일이 다시 비고 희망일로 보인다."""
    _login(client, _user())
    oid = _wish()
    _complete(client, oid)
    _undo(client, oid)
    assert not _construction(oid).get("date") and _days(oid) == []
    assert next(c for c in _home(selected=DAY)["cards"] if c["id"] == oid)["is_wish"] is True


@pytest.mark.parametrize("code", [old_finish, new_finish])
def test_every_finish_path_keeps_the_wish_day(app, code) -> None:
    """AS 접수로 시공을 끝낼 때도, 새로 쓴 코드도 똑같이 남긴다."""
    user = _user()
    oid = _wish()
    assert code.close_main_flow(db_session, db_session.get(Order, oid), actor_user=user, actor_user_id=user.id, note="시험")
    db_session.commit()
    assert _days(oid) == [DAY]
