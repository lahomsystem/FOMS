"""실측 현황이 Redis 에 담는 세 조각의 이름 · 지문 · 담아 두는 시간을 못 박는다.

옛 서버와 새 서버가 같은 Redis 를 함께 쓰는 동안 이름이나 지문이 한 글자라도 다르면 서로의 자료를 못 본다.
주소를 불러 보고 재므로 옛 코드와 새 코드에 똑같이 쓴다.
"""
from __future__ import annotations

import datetime
import json
from typing import Any

import pytest

from db import db_session
from foms.services.auth.freelancer_lists import list_user_visibility_fingerprint
from foms.services.common import dashboard_cache
from foms.services.datetime_kst import get_today_kst
from models import Order, OrderScheduleDate, User

PC = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}
PANEL, ROWS, PRODUCTS = "measurement_panel_assembly", "main_rows", "measurement_product_items_build"


class FakeRedis:
    """담은 이름과 시간을 적어 두는 가짜 Redis."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.seconds: dict[str, int] = {}
        self.on = False

    def get(self, name: str) -> str | None:
        return self.values.get(name)

    def set(self, name: str, value: str, **_options: Any) -> bool:
        if name in self.values:
            return False
        self.values[name] = value
        return True

    def setex(self, name: str, seconds: int, value: str) -> None:
        self.values[name], self.seconds[name] = value, seconds

    def delete(self, *names: str) -> None:
        for name in names:
            self.values.pop(name, None)

    def slices(self) -> dict[str, tuple[str, int]]:
        """실측 조각마다 (온 이름, 담아 두는 초)."""
        found = {}
        for name, seconds in self.seconds.items():
            if ":measurement:" in name:
                found[name.split(":")[-2]] = (name, seconds)
        return found


@pytest.fixture()
def redis(monkeypatch: pytest.MonkeyPatch) -> FakeRedis:
    fake = FakeRedis()
    monkeypatch.setattr(dashboard_cache, "is_dashboard_micro_cache_enabled", lambda: True)
    monkeypatch.setattr(dashboard_cache, "get_dashboard_redis", lambda: fake if fake.on else None)
    return fake


def _day(offset: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=offset)).strftime("%Y-%m-%d")


def _boss(client: Any) -> User:
    user = User(username="measure_cache_boss", password="x", role="ADMIN", team="CS", name="가짜관리", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _order(day: str) -> int:
    data = {
        "workflow": {"stage": "MEASURE"},
        "parties": {"customer": {"name": "시험손님캐시"}, "manager": {"name": "가짜담당"}},
        "site": {"address_full": "서울 강남구 1"},
        "schedule": {"measurement": {"date": day, "time": "10시"}},
        "items": [{"product_name": "붙박이장"}],
    }
    order = Order(received_date=day, customer_name="시험손님캐시", phone="010-0000-0000", address="서울 강남구 1",
                  product="붙박이장", status="MEASURE", manager_name="가짜담당", is_erp_order=True,
                  erp_stage_code="MEASURE", measurement_date=day, structured_data=data)
    db_session.add(order)
    db_session.flush()
    if not db_session.query(OrderScheduleDate).filter_by(order_id=order.id, kind="measurement", date=day).count():
        db_session.add(OrderScheduleDate(order_id=order.id, kind="measurement", date=day, source="structured"))
    db_session.commit()
    return order.id


def _name(piece: str, fingerprint: dict[str, Any]) -> str:
    return dashboard_cache.build_dashboard_cache_key("measurement", piece, fingerprint)


#: (주소 뒤, 기본에서 달라지는 거르는 값, 짚은 주문, 만든 주문이 목록에 나오는가)
CASES = [
    ("", {}, None, True),
    ("?date={next}", {"selected_date": "{next}"}, None, False),
    ("?q=시험손님&date={today}", {"q": "시험손님"}, None, True),
    ("?mine=1", {"mine": "1"}, None, False),
    ("?date_from={before}&date_to={next}",
     {"date_from": "{before}", "date_to": "{next}", "use_range": True, "use_single_day": False}, None, True),
    ("?focus_order=7", {}, 7, True),
    ("?view=fragment", {}, None, True),
]


@pytest.mark.parametrize(("query", "changed", "focus", "shown"), CASES)
def test_three_pieces_keep_their_names(client: Any, redis: FakeRedis, query: str, changed: dict,
                                       focus: int | None, shown: bool) -> None:
    user = _boss(client)
    order_id = _order(_day())
    days = {"today": _day(), "next": _day(1), "before": _day(-70)}
    # 기간 조회에서 날짜를 안 적으면 고른 날짜가 빈 글로 남는다.
    filters = {"q": "", "mine": "", "date_from": "", "date_to": "", "selected_date": _day(),
               "use_range": False, "use_single_day": True}
    filters |= {key: value.format(**days) if isinstance(value, str) else value for key, value in changed.items()}
    if filters["use_range"]:
        filters["selected_date"] = ""
    who = {"partner_org": "", "user": list_user_visibility_fingerprint(user)}

    redis.on = True
    answer = client.get("/erp/measurement" + query.format(**days), headers=PC)

    assert answer.status_code == 200
    panel = {"v": 4, **who, "filters": {"q": filters["q"], "mine": filters["mine"], "range_start": _day(),
                                        "range_end": _day(14), "panel_anchor": _day()}}
    assert redis.slices() == {
        PANEL: (_name(PANEL, panel), 300),
        ROWS: (_name(ROWS, {"v": 3, **who, "filters": filters, "focus_order": focus}), 300),
        PRODUCTS: (_name(PRODUCTS, {"v": 3, **who, "filters": filters, "order_ids": [order_id] if shown else []}), 90),
    }


def test_values_keep_their_shape_and_hold_no_chosen_day(client: Any, redis: FakeRedis) -> None:
    _boss(client)
    order_id = _order(_day())
    redis.on = True
    client.get(f"/erp/measurement?date={_day()}", headers=PC)
    values = {piece: json.loads(redis.values[name]) for piece, (name, _) in redis.slices().items()}

    assert values[PANEL].keys() == {"panel_fallback_supplement_ids", "panel_row_ids", "panel_summary_stat_cards"}
    assert [card["is_selected"] for card in values[PANEL]["panel_summary_stat_cards"]] == [False] * 15
    assert values[ROWS].keys() == {"order_ids", "row_fallback_added_ids", "total_count"}
    assert values[PRODUCTS].keys() == {"main_table_fallback_row_ids", "product_items_by_id"}
    assert list(values[PRODUCTS]["product_items_by_id"]) == [str(order_id)]


def test_full_cache_answers_the_same_page(client: Any, redis: FakeRedis) -> None:
    _boss(client)
    _order(_day())
    redis.on = True
    first = client.get("/erp/measurement?view=fragment", headers=PC).get_data(as_text=True)
    stored = dict(redis.values)
    second = client.get("/erp/measurement?view=fragment", headers=PC).get_data(as_text=True)
    assert second == first
    assert redis.values == stored
