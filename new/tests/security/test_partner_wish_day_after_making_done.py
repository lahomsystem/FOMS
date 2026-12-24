"""협력사 희망일 주문은 [제작 완료] 뒤에도 그 날에 선다(사장님 2026-11-29 답 62 "협력사 주문 사라짐").

우리 시공일 없이 협력사 희망일만 있는 주문이 제작 완료(시공 단계)가 되면 옛 코드는 희망일을 더 세지 않아 출고 화면 그
날에서 사라지고 생산 화면은 '출고일 없음' 장으로 보냈다. 이제 두 규칙을 가른다:

- 날로 세기(출고 화면 · 생산 날짜 · 대시보드 · 협력사 달력): 시공 단계까지 희망일 그 날. 시공을 마친 뒤(CS · 완료)는 뺀다.
- 닫힘(협력사 희망일 고치기 · 출고 판 [확정] · 판 목록): 지금 그대로 시공 단계부터 닫힌다.
- 우리 시공일이 잡히면 시공일이 이긴다(희망일 날에서 빠지고 시공일 날에 한 번).
"""
from __future__ import annotations

import datetime
import re

from sqlalchemy.orm.attributes import flag_modified

import foms.services.orders.dashboard_control_tower as tower
from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.partners.construction_calendar import partner_construction_calendar
from foms.services.partners.schedule_request import pending_request_texts, shipment_pending_requests
from foms.services.production.ship_dates import SHIP_BUILD, SHIP_WISH, order_ship_dates
from foms.services.production_home_days import production_home_days
from foms.services.production_home_read_model import build_production_home
from models import Order, User
from tests.security.partner_fixtures import (  # noqa: F401 — pytest fixture 재노출
    _PAYLOAD,
    _client,
    _create,
    _to_stage,
    world,
)


def _day(n: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _order(app, partner_id, hope: str) -> int:
    body = {**_PAYLOAD, "customer_name": "윤봄", "requested_construction_date": hope,
            "requested_construction_time": "오후"}
    resp = _create(app, partner_id, body)
    assert resp.status_code == 200, resp.get_json()
    order_id = resp.get_json()["data"]["order_id"]
    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    sd["items"] = [{"product_name": "붙박이장", "spec_width": "3000"}]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return order_id


def _panel_count(page: str, iso: str) -> int:
    match = re.search(rf'id="date-{iso}".*?erp-scheduler-count">(\d+)<', page, re.S)
    assert match, iso
    return int(match.group(1))


def _shipment(admin, day: str) -> str:
    return admin.get(f"/erp/shipment?date={day}").get_data(as_text=True)


def _production_pane(user: User, order_id: int) -> tuple[str, str]:
    """생산 첫 화면에서 그 주문이 선 (장 열쇠, 칸 이름) — 날짜 탭과 같은 행 · 장 함수."""
    rows, stats = build_production_home(db_session, user)
    days = production_home_days(rows, get_today_kst(), past_hidden=stats["past_hidden"])
    for pane in days["panes"]:
        for cell in ("wait_rows", "make_rows", "done_rows"):
            if any(r["id"] == order_id for r in pane[cell]):
                return pane["key"], cell
    return "", ""


def _set_stage(order_id: int, stage: str) -> None:
    _to_stage(order_id, stage)
    db_session.expire_all()


def test_shipment_and_production_keep_wish_day_after_making_done(app, world):
    hope = _day(4)
    order_id = _order(app, world["partner_a"], hope)
    admin_user = db_session.get(User, world["admin"])
    admin = _client(app, admin_user)
    _set_stage(order_id, "PRODUCTION")
    page = _shipment(admin, hope)
    assert f'id="shipment-row-{order_id}"' in page and _panel_count(page, hope) == 1
    assert _production_pane(admin_user, order_id) == (hope, "make_rows")

    _set_stage(order_id, "CONSTRUCTION")  # [제작 완료] — 출고 날이 와도 그 날에 그대로
    page = _shipment(admin, hope)
    assert f'id="shipment-row-{order_id}"' in page and "data-shipment-partner-request" in page
    assert _panel_count(page, hope) == 1
    assert f'id="shipment-row-{order_id}"' not in _shipment(admin, _day(5))  # 다른 날엔 없다
    assert _production_pane(admin_user, order_id) == (hope, "done_rows")  # 그 날 장의 제작 완료 칸
    assert order_ship_dates(db_session.get(Order, order_id)) == [(datetime.date.fromisoformat(hope), SHIP_WISH)]
    # 대시보드 그날 목록 · 협력사 달력도 같은 날(같은 술어)
    day = tower.build_field_ops_for_day(db_session, admin_user, hope, today=get_today_kst())
    row = next(r for r in day["rows"] if r["id"] == order_id)
    assert row["time"] == "오후" and row["readiness_label"] == "협력사 희망 · 확정 대기"
    cal = partner_construction_calendar(db_session, world["org_a"], hope[:7], today=get_today_kst())
    cell = next(c for w in cal["weeks"] for c in w if c["iso"] == hope)
    assert cell["count"] == 1

    _set_stage(order_id, "CS")  # 대조군: 시공을 마친 뒤는 희망일로 세지 않는다
    page = _shipment(admin, hope)
    assert f'id="shipment-row-{order_id}"' not in page and _panel_count(page, hope) == 0
    assert order_ship_dates(db_session.get(Order, order_id)) == []


def test_partner_edit_and_board_stay_closed_after_making_done(app, world):
    hope = _day(4)
    order_id = _order(app, world["partner_a"], hope)
    _set_stage(order_id, "CONSTRUCTION")
    partner = _client(app, db_session.get(User, world["partner_a"]))
    late = partner.put(f"/api/partner/orders/{order_id}/info",
                       json={"requested_construction_date": _day(6), "requested_construction_time": "오전"})
    assert late.status_code == 409
    db_session.expire_all()
    assert db_session.get(Order, order_id).structured_data["partner_intake"]["requested_construction"]["date"] == hope
    # 출고 판(확정 대기 목록) · [확정] · 협력사 목록 '희망 시공일' 글은 지금처럼 닫힌다
    assert all(p["id"] != order_id for p in shipment_pending_requests(db_session))
    staff = _client(app, db_session.get(User, world["staff"]))
    confirm = staff.post(f"/api/erp/shipment/partner-requests/{order_id}/confirm", json={"date": hope, "time": ""})
    assert confirm.status_code == 409
    assert pending_request_texts(db_session, {order_id}) == {}


def test_our_build_date_wins_after_making_done(app, world):
    hope, build = _day(4), _day(6)
    order_id = _order(app, world["partner_a"], hope)
    _set_stage(order_id, "CONSTRUCTION")
    staff = _client(app, db_session.get(User, world["staff"]))
    resp = staff.post(f"/api/orders/{order_id}/construction-schedule", json={"date": build, "time": "오전"})
    assert resp.status_code == 200, resp.get_json()
    db_session.expire_all()
    admin_user = db_session.get(User, world["admin"])
    admin = _client(app, admin_user)
    assert f'id="shipment-row-{order_id}"' not in _shipment(admin, hope)
    page = _shipment(admin, build)
    assert page.count(f'id="shipment-row-{order_id}"') == 1 and "data-shipment-partner-request" not in page
    assert order_ship_dates(db_session.get(Order, order_id)) == [(datetime.date.fromisoformat(build), SHIP_BUILD)]
    assert _production_pane(admin_user, order_id) == (build, "done_rows")
