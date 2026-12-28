"""현황판이 Redis 에 넣어 두는 값 넷의 이름 · 지문 · 담는 모양을 글자 그대로 못 박는다.

옛 코드와 새 코드는 한동안 같은 Redis 를 함께 쓴다. 한쪽이 넣은 값을 다른 쪽이 꺼내 읽으므로, 이름이나 지문이나 모양이
한 글자라도 달라지면 숫자가 틀리거나 화면이 깨진다. 여기 적은 지문은 코드에서 가져오지 않고 손으로 적었다. 일부러 바꿀
때는 지문의 ``v`` 를 올리고 이 시험도 함께 고친다. 손님과 직원 이름은 모두 지어낸 것이다.
"""
from __future__ import annotations

import datetime
import hashlib
import json
from typing import Any

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst
from models import Order, OrderAttachment, SystemSetting
from tests.domains.test_shipment_separate_install_counts import _cache_on, _FakeRedis, _settings
from tests.support.dashboard_cache_reset import reset_dashboard_cache  # noqa: F401
from tests.support.freelancer_designate import designate
from tests.support.session_login import login_new_user

HOME = "/erp/dashboard"
CALENDAR = "/erp/dashboard/field-calendar"

STEPS = ["주문접수", "실측", "도면", "고객컨펌", "생산", "시공", "CS", "완료", "AS처리"]
KPIS = {"urgent_count", "measurement_d4_count", "construction_d3_count", "production_d2_count",
        "drawing_overdue_count", "today_count"}
CALENDAR_SHAPE = {
    "month": str, "label": str, "is_this_month": bool, "prev": str, "next": str, "weeks": list,
    "measure_total": int, "construction_total": int, "as_total": int, "amount_label": str,
    "today_all_amount_label": str, "colors": dict, "company": bool, "photo": dict, "wx_used": list,
    "wx_legend": list, "yellow_label": str, "pink_label": str,
}
CELL_SHAPE = {
    "iso": str, "day": int, "dow": int, "in_month": bool, "is_today": bool, "is_past": bool, "is_holiday": bool,
    "measure": int, "construction": int, "as_count": int, "all_construction": int, "units_left": type(None),
    "load_tone": str, "workers_left": type(None), "worker_tone": str, "amount_label": str, "amount_pill": str,
    "tone": str, "wx": str, "t_max_label": str, "t_min_label": str, "wx_slots": list, "wx_detail": list,
    "unshipped": int, "aria": str,
}
HOME_SHAPE = {
    "calendar": dict, "today_iso": str, "today_label": str, "today_amount_label": str, "today_unshipped": int,
    "today_count": int, "today_measure_count": int, "today_construction_count": int, "today_as_count": int,
    "risk_groups": list, "risk_total": int, "inbound_count": int, "mine_open_count": int,
}
RISK_SHAPE = {"key": str, "icon": str, "tone": str, "title": str, "why": str, "count": int, "filter": dict}
NO_FILTER = {"mine": "", "q": "", "team": "", "today": "", "date": "", "field": "", "risk": "", "status": "",
             "partner_org": ""}
NO_ROW_FILTER = {"stage": "", "urgent": "", "has_alert": "", "alert_type": "", "q": "", "team": "", "mine": ""}


class _TimedRedis(_FakeRedis):
    """몇 초 동안 두는지도 함께 적는 가짜 Redis."""

    def __init__(self) -> None:
        super().__init__()
        self.seconds: dict[str, int] = {}

    def setex(self, key, ttl, value):
        self.seconds[key] = ttl
        super().setex(key, ttl, value)


def _key(name: str, fingerprint: dict[str, Any]) -> str:
    """캐시 이름을 이 파일에서 따로 만든다. 만드는 함수가 바뀌어도 여기서 걸린다."""
    text = json.dumps(fingerprint, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return f"foms:dashcache:v1:orders:{name}:{hashlib.sha256(text.encode('utf-8')).hexdigest()[:20]}"


def _saved(fake: _TimedRedis, name: str, fingerprint: dict[str, Any], seconds: int) -> Any:
    """그 이름으로 들어간 값이 딱 하나이고 적어 둔 지문 · 시간과 같은지 본 뒤 값을 꺼낸다."""
    found = [key for key in fake.seconds if key.startswith(f"foms:dashcache:v1:orders:{name}:")]
    assert found == [_key(name, fingerprint)]
    assert fake.seconds[found[0]] == seconds
    return json.loads(fake.store[found[0]])


def _assert_shape(value: dict[str, Any], shape: dict[str, type]) -> None:
    assert {key: type(item) for key, item in value.items()} == shape


@pytest.fixture
def redis(monkeypatch) -> _TimedRedis:
    from foms.services.common import dashboard_cache as dc

    _cache_on(monkeypatch)
    fake = _TimedRedis()
    monkeypatch.setattr(dc, "get_dashboard_redis", lambda: fake)
    return fake


def _login(client, monkeypatch, username: str, role: str = "ADMIN") -> dict[str, Any]:
    """새 휴대폰 화면을 쓰는 사람으로 로그인하고 그 사람의 지문을 준다."""
    user = login_new_user(client, username, role, "SALES", name="가짜영업", password="x", returns="user")
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    return {"user_id": user.id, "role": role, "username": username, "name": "가짜영업", "is_admin": role == "ADMIN"}


def _order(assignee: int | None = None) -> int:
    """오늘 실측할 주문. 담당이 없으면 챙길 일에도 오른다."""
    today = get_today_kst().isoformat()
    manager = "가짜영업" if assignee else ""
    sd = {
        "parties": {"customer": {"name": "가짜손님"}, "manager": {"name": manager}},
        "workflow": {"stage": "MEASURE"},
        "schedule": {"measurement": {"date": today}},
        "assignments": {"sales_assignee_user_ids": [assignee] if assignee else []},
    }
    order = Order(received_date=today, customer_name="가짜손님", phone="010-0000-0000", address="가짜시 가짜구 1",
                  product="가짜장", status="MEASURE", manager_name=manager, is_erp_order=True, structured_data=sd,
                  erp_stage_code="MEASURE", erp_measurement_date=today)
    db_session.add(order)
    db_session.commit()
    return order.id


def _weather(updated_at: str) -> None:
    """이번 달 1일 하루치 날씨를 넣는다."""
    first = get_today_kst().replace(day=1).isoformat()
    slot = {"k": "rain", "lv": 2, "pop": 80, "wind": 3}
    day = {"kind": "rain", "t_max": 21, "t_min": 12, "slots": ["rain"] * 4, "slot_detail": [slot] * 4}
    db_session.add(SystemSetting(setting_key="seoul_daily_weather",
                                 setting_value={"updated_at": updated_at, "days": {first: day}}))
    db_session.commit()


def test_summary_counts(client, monkeypatch, redis) -> None:
    """단계별 건수와 숫자판."""
    person = _login(client, monkeypatch, "board_cache_sum")
    _order()
    assert client.get(HOME).status_code == 200
    value = _saved(redis, "summary_counts", {"v": 5, "user": person, "filters": NO_FILTER}, 300)
    assert set(value) == {"kpis", "process_steps"}
    _assert_shape(value["kpis"], dict.fromkeys(KPIS, int))
    assert [step["label"] for step in value["process_steps"]] == STEPS
    for step in value["process_steps"]:
        _assert_shape(step, {"label": str, "count": int, "overdue": int, "imminent": int})
    assert value["process_steps"][1]["count"] == 1 and value["kpis"]["today_count"] == 1


@pytest.mark.parametrize(("query", "changed"), [
    ("mine=1", {"mine": "1"}),
    ("q=가짜손님", {"q": "가짜손님"}),
    ("team=SALES", {"team": "SALES"}),
    ("today=1", {"today": "오늘"}),
    ("date=2026-01-05&field=measure", {"date": "2026-01-05", "field": "measure"}),
    ("field=measure", {}),
    ("risk=balance_due", {"risk": "balance_due"}),
    ("status=ON_HOLD", {"status": "ON_HOLD"}),
    ("partner_org=7", {"partner_org": "7"}),
    ("stage=실측&urgent=1&page=1", {}),
])
def test_summary_counts_fingerprint_follows_filters(client, monkeypatch, redis, query, changed) -> None:
    """거르는 칸마다 지문의 어느 자리가 바뀌는지. 단계 · 긴급 · 쪽은 건수를 바꾸지 않아 지문에 없다."""
    person = _login(client, monkeypatch, "board_cache_filter")
    _order()
    assert client.get(f"{HOME}?{query}").status_code == 200
    changed = {k: get_today_kst().isoformat() if v == "오늘" else v for k, v in changed.items()}
    _saved(redis, "summary_counts", {"v": 5, "user": person, "filters": {**NO_FILTER, **changed}}, 300)


def test_attachment_assignee_maps(client, monkeypatch, redis) -> None:
    """주문마다 붙은 파일 수와 담당자 이름. JSON 이라 번호가 글자로 들어간다."""
    person = _login(client, monkeypatch, "board_cache_att")
    order_id = _order(person["user_id"])
    db_session.add(OrderAttachment(order_id=order_id, filename="가짜.jpg", file_type="image", category="measurement",
                                   storage_key="orders/fake/fake.jpg"))
    db_session.commit()
    assert client.get(HOME).status_code == 200
    value = _saved(redis, "attachment_assignee_maps",
                   {"v": 1, "user": person, "filters": NO_ROW_FILTER, "page": 1, "order_ids": [order_id]}, 120)
    assert value == {"att_counts": {str(order_id): 1}, "user_map": {str(person["user_id"]): "가짜영업"}}


@pytest.mark.parametrize(("query", "changed"), [
    ("stage=실측", {"stage": "실측"}),
    ("urgent=1", {"urgent": "1"}),
    ("has_alert=1", {"has_alert": "1"}),
    ("alert_type=measurement_d4", {"alert_type": "measurement_d4"}),
    ("q=가짜손님", {"q": "가짜손님"}),
    ("team=SALES", {"team": "SALES"}),
    ("mine=1", {"mine": "1"}),
])
def test_attachment_maps_fingerprint_follows_filters(client, monkeypatch, redis, query, changed) -> None:
    """거르는 칸과 화면에 나온 주문 번호가 지문에 들어간다."""
    person = _login(client, monkeypatch, "board_cache_attf")
    order_id = _order(person["user_id"])
    response = client.get(f"{HOME}?{query}")
    assert response.status_code == 200
    shown = [order_id] if f'data-order-id="{order_id}"' in response.get_data(as_text=True) else []
    _saved(redis, "attachment_assignee_maps",
           {"v": 1, "user": person, "filters": {**NO_ROW_FILTER, **changed}, "page": 1, "order_ids": shown}, 120)


@pytest.mark.parametrize("mine", [False, True])
def test_mobile_control_tower(client, monkeypatch, redis, mine) -> None:
    """휴대폰 홈 한 벌."""
    person = _login(client, monkeypatch, "board_cache_home")
    _order()
    _weather("2026-01-01T00:00:00")
    assert client.get(f"{HOME}?tower_mine={int(mine)}").status_code == 200
    today = get_today_kst().isoformat()
    value = _saved(redis, "mobile_control_tower",
                   {"v": 8, "user": person, "separate": "", "date": today, "mine": mine, "colors": 0,
                    "weather": "2026-01-01T00:00:00"}, 300)
    _assert_shape(value, HOME_SHAPE)
    _assert_calendar(value["calendar"], today[:7])
    if not mine:
        assert value["today_iso"] == today and value["today_measure_count"] == value["today_count"] == 1
        assert [group["key"] for group in value["risk_groups"]] == ["measure_unassigned"]
        _assert_shape(value["risk_groups"][0], RISK_SHAPE)
        assert value["risk_groups"][0]["filter"] == {"risk": "measure_unassigned"}


def _assert_calendar(calendar: dict[str, Any], month: str) -> None:
    """달력 한 벌. 날씨는 1일 칸에만 있다."""
    _assert_shape(calendar, CALENDAR_SHAPE)
    assert calendar["month"] == month and calendar["company"] is False
    _assert_shape(calendar["photo"], {"month": int, "credit": str})
    assert calendar["wx_used"] == ["rain"] and calendar["wx_legend"] == [["rain", "비"]]
    for week in calendar["weeks"]:
        assert [cell["dow"] for cell in week] == list(range(7))
        for cell in week:
            first_day = cell["iso"] == f"{month}-01"
            no_slots = {} if first_day else {"wx_slots": type(None), "wx_detail": type(None)}
            _assert_shape(cell, {**CELL_SHAPE, **no_slots})


@pytest.mark.parametrize("mine", [False, True])
def test_mobile_month_calendar(client, monkeypatch, redis, mine) -> None:
    """달을 넘길 때 받는 달력. 홈에 실린 달력과 모양이 같다."""
    person = _login(client, monkeypatch, "board_cache_month")
    _order()
    _weather("2026-01-02T00:00:00")
    today = get_today_kst().isoformat()
    assert client.get(f"{CALENDAR}?month={today[:7]}-15&tower_mine={int(mine)}").get_json()["success"] is True
    value = _saved(redis, "mobile_month_calendar",
                   {"v": 8, "user": person, "separate": "", "date": today, "month": today[:7], "mine": mine,
                    "colors": 0, "weather": "2026-01-02T00:00:00"}, 300)
    _assert_calendar(value, today[:7])


def test_saved_colors_change_both_calendar_keys(client, monkeypatch, redis) -> None:
    """달력 금액 색을 저장한 횟수가 두 지문에 들어간다."""
    person = _login(client, monkeypatch, "board_cache_color")
    saved = client.post("/erp/dashboard/calendar-colors",
                        json={"yellow_from": 100, "pink_from": 200, "settings_version": 0})
    assert saved.status_code == 200, saved.get_data(as_text=True)
    assert client.get(HOME).status_code == 200 and client.get(CALENDAR).status_code == 200
    common = {"v": 8, "user": person, "separate": "", "date": get_today_kst().isoformat(), "mine": False,
              "colors": 1, "weather": ""}
    _saved(redis, "mobile_control_tower", common, 300)
    _saved(redis, "mobile_month_calendar", {**common, "month": ""}, 300)


def test_freelancer_keys_and_company_numbers(client, monkeypatch, redis) -> None:
    """켜진 프리랜서는 지문에 표시 둘이 더 붙고 달력 칸에 회사 전체 숫자가 실린다."""
    person = _login(client, monkeypatch, "board_cache_free", role="STAFF")
    designate(person["user_id"], "가짜프리맞춤")
    person["freelancer"] = True
    _settings()
    today: datetime.date = get_today_kst()
    assert client.get(HOME).status_code == 200 and client.get(CALENDAR).status_code == 200
    separate_box = '[["가짜부산지사", "partner"], ["가짜행거외주", "outsource"]]'
    separate = hashlib.sha256(separate_box.encode("utf-8")).hexdigest()[:20]
    common = {"v": 8, "user": person, "separate": separate, "date": today.isoformat(), "mine": True,
              "colors": 0, "weather": ""}
    home = _saved(redis, "mobile_control_tower", common, 300)
    month = _saved(redis, "mobile_month_calendar", {**common, "month": ""}, 300)
    _saved(redis, "summary_counts", {"v": 5, "user": person, "filters": {**NO_FILTER, "mine": "1"}}, 300)
    for calendar in (home["calendar"], month):
        assert calendar["company"] is True
        cell = next(c for week in calendar["weeks"] for c in week if c["is_today"])
        assert (cell["all_construction"], cell["units_left"], cell["workers_left"]) == (0, 40, 2)
