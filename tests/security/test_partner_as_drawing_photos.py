"""도면팀에 AS 도면을 부탁할 때 붙인 사진은 협력사 화면에 나오지 않는다.

설계서: docs/specs/2026-12-29-partner-as-drawing_SPEC.md §3-1. 접수 사진과 처리 사진은 지금처럼 나와야 한다.
"""
from __future__ import annotations

import copy

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order, OrderAttachment, User
from tests.security.partner_fixtures import (  # noqa: F401 — pytest fixture 재노출
    _client,
    _create,
    _to_stage,
    world,
)
from tests.support.partner_portal_paths import as_progress_for_partner


def _sd(order_id: int) -> dict:
    db_session.expire_all()
    return db_session.get(Order, order_id).structured_data


def _photo(order_id: int, log_id: str, name: str) -> None:
    db_session.add(OrderAttachment(order_id=order_id, filename=name, file_type="image", category="as", as_log_id=log_id,
                                   file_size=10, storage_key=f"orders/{order_id}/as/{name}"))
    db_session.commit()


def _plan_log(order_id: int) -> str:
    """우리가 지금 AS 건에 적은 방안 줄 하나 — 여기 붙은 사진은 협력사 화면의 처리 사진이다."""
    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["as_log"].append({"id": "log-plan", "type": "plan", "text": "경첩을 바꿉니다", "ts": "2026-12-29T01:00:00",
                                     "cycle_id": sd["as_lifecycle"]["current_cycle_id"]})
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return "log-plan"


@pytest.fixture
def requested(app, world) -> tuple[int, object]:
    """시공이 끝나고 AS 를 접수한 뒤 도면팀에 부탁한 협력사 주문. 접수 · 방안 · 부탁 줄마다 사진이 한 장씩 있다."""
    order_id = _create(app, world["partner_a"]).get_json()["data"]["order_id"]
    _to_stage(order_id, "COMPLETED")
    admin = _client(app, db_session.get(User, world["admin"]))
    assert admin.post(f"/api/orders/{order_id}/as/register", json={"as_content": "문 처짐"}).status_code == 200
    reception = next(e for e in _sd(order_id)["shipment"]["as_log"] if e.get("type") == "reception")
    asked = admin.post(f"/api/orders/{order_id}/drawing/as/request", json={"memo": "오른쪽 문짝 1짝"})
    assert asked.status_code == 200, asked.get_json()
    _photo(order_id, reception["id"], "reception.jpg")
    _photo(order_id, _plan_log(order_id), "work.jpg")
    _photo(order_id, asked.get_json()["data"]["request_log_id"], "ask-drawing.jpg")
    return order_id, admin


def _partner_page(app, world, order_id: int) -> str:
    resp = _client(app, db_session.get(User, world["partner_a"])).get(f"/partner/orders/{order_id}")
    assert resp.status_code == 200
    return resp.get_data(as_text=True)


def test_partner_page_hides_photos_attached_to_the_drawing_request(app, world, requested):
    order_id, _admin = requested
    page = _partner_page(app, world, order_id)
    assert "reception.jpg" in page and "work.jpg" in page
    assert "ask-drawing.jpg" not in page and "오른쪽 문짝 1짝" not in page


def test_photos_stay_hidden_after_the_request_is_cancelled(app, world, requested):
    """부탁을 거둬도 그 사진이 처리 사진으로 돌아오지 않는다."""
    order_id, admin = requested
    cancelled = admin.post(f"/api/orders/{order_id}/drawing/as/cancel", json={"reason": "필요 없음"})
    assert cancelled.status_code == 200, cancelled.get_json()
    page = _partner_page(app, world, order_id)
    assert "work.jpg" in page and "ask-drawing.jpg" not in page


def test_photo_lists_behind_the_page_leave_out_the_request(app, world, requested):
    """화면은 두 목록 가운데 하나만 보인다. 뒤에 있는 진행 사진 목록에도 부탁 사진이 없어야 한다."""
    order_id, _admin = requested
    with app.app_context():
        photos = as_progress_for_partner(db_session, db_session.get(Order, order_id))["photos"]
    assert sorted(p["filename"] for p in photos) == ["reception.jpg", "work.jpg"]
