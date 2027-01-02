"""시공 화면의 드문 갈래를 옛 코드와 새 코드에 같은 자료로 물어 같은 화면 · 같은 묶음인지 본다."""

from __future__ import annotations

import datetime
from typing import Any

from db import db_session
from foms.areas.construction_home.queries import list_scope
from foms.areas.construction_home.service import done_photos as new_photos
from foms.services.construction import done_photos as old_photos
from foms.web.construction import dashboard as old_page
from models import Order, OrderAttachment
from tests.areas.test_construction_home_page import _DEVICES, _compare, _open, people  # noqa: F401 — 자료를 심는 fixture
from tests.support.dashboard_cache_reset import reset_dashboard_cache  # noqa: F401 — 시험마다 캐시를 비운다
from tests.support.production_factory_seed import set_cookies
from tests.support.session_pin_login import login_pinned


def test_mine_only_with_no_way_to_tell_mine_shows_nothing(client: Any, people: dict, monkeypatch) -> None:
    for module in (old_page, list_scope):
        monkeypatch.setattr(module, "build_mine_sql_filter", lambda _user: [])
    login_pinned(client, db_session.merge(people["admin"]))
    for device in ("pc", "phone"):
        set_cookies(client, _DEVICES[device])
        _open(client, "", old_page)
        seen, different = _compare(client, "mine=1&view=list")
        assert different == []
        assert seen.values["total_orders"] == 0


def test_phone_detail_of_a_house_without_a_stage(client: Any, people: dict) -> None:
    house = Order(received_date="2026-12-01", customer_name="김철수", phone="010-0000-0000", address="서울 어딘가 2",
                  product="붙박이장", status="", is_erp_order=True, structured_data={})
    db_session.add(house)
    db_session.commit()
    house_id = house.id
    login_pinned(client, db_session.merge(people["admin"]))
    set_cookies(client, _DEVICES["phone"])
    _open(client, "", old_page)
    _seen, different = _compare(client, f"focus_order={house_id}")
    assert different == []


def test_done_photos_leave_out_deleted_and_empty_files(app) -> None:
    house = Order(received_date="2026-12-01", customer_name="이영희", phone="010-0000-0000", address="서울 어딘가 3",
                  product="신발장", status="COMPLETED", is_erp_order=True, structured_data={})
    db_session.add(house)
    db_session.commit()
    seeds = [("seed/a.jpg", None), ("", None), ("seed/c.jpg", datetime.datetime(2026, 12, 15)), ("seed/d.jpg", None)]
    for number, (key, deleted) in enumerate(seeds):
        db_session.add(OrderAttachment(order_id=house.id, category="construction", filename=f"{number}.jpg",
                                       file_type="image/jpeg", storage_key=key, deleted_at=deleted))
    db_session.commit()
    want = old_photos.build_done_photos(db_session, house)
    assert new_photos.build_done_photos(db_session, house) == want
    assert [len(group["photos"]) for group in want] == [2]
