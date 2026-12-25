"""PARTNER-FOMS 18-2: 협력사 시공 달력 — 건수는 우리 회사 전체, 금액은 그 협력사 주문 출고가만.

스펙 docs/specs/2026-10-19-partner-foms-mode_SPEC.md §18.4.
"""
from __future__ import annotations

import datetime

import pytest
from sqlalchemy.orm.attributes import flag_modified

import foms.services.orders.dashboard_control_tower as tower
import foms.services.partners.construction_calendar as construction_calendar
from db import db_session
from foms.services.partners.construction_calendar import partner_construction_calendar
from models import Order, OrderScheduleDate, User
from tests.security.partner_fixtures import _PAYLOAD, _client, _create, world  # noqa: F401 — pytest fixture 재노출
from tests.support.asset_urls import asset_url_call
from tests.support import board_paths

_TODAY = datetime.date(2026, 11, 1)


@pytest.fixture
def priced(monkeypatch):
    """출고가 = sd['_price'](시험용) — 실제 식은 우리 달력 시험이 고정한다."""
    def price(sd):
        return int(sd.get("_price") or 0) or None

    # 협력사 달력은 현황판을 옮기는 동안 옛 코드의 금액 함수를 부른다. 그래서 옛 자리와 표의 자리를 함께 바꾼다.
    monkeypatch.setattr(tower, "erp_shipping_price_from_structured", price)
    monkeypatch.setattr(*board_paths.patch_target("erp_shipping_price_from_structured"), price)
    monkeypatch.setattr(*board_paths.patch_target("erp_shipping_price_in_day_list"), price)
    # 금액 읽기는 얇은 문서(TOWER_PRICE_SD_SPEC)만 싣는다 — 시험용 칸도 그 목록에 넣어 준다.
    spec = {**board_paths.TOWER_PRICE_SD_SPEC, "_price": None}
    monkeypatch.setattr(tower, "TOWER_PRICE_SD_SPEC", spec)
    monkeypatch.setattr(*board_paths.patch_target("TOWER_PRICE_SD_SPEC"), spec)


def _order_on(app, partner_id, dates, price) -> int:
    order_id = _create(app, partner_id).get_json()["data"]["order_id"]
    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    sd["_price"] = price
    order.structured_data = sd
    flag_modified(order, "structured_data")
    for date in dates:
        db_session.add(OrderScheduleDate(order_id=order_id, kind="construction", date=date, source="test"))
    db_session.commit()
    return order_id


def _cell(cal, iso):
    return next(c for w in cal["weeks"] for c in w if c["iso"] == iso)


def test_counts_all_companies_but_amount_only_own(app, world, priced):
    _order_on(app, world["partner_a"], ["2026-11-05"], 3_000_000)
    _order_on(app, world["partner_b"], ["2026-11-05"], 9_990_000)  # 다른 회사 — 건수만
    _order_on(app, world["partner_a"], ["2026-11-10", "2026-11-11"], 2_000_000)  # 이틀 시공은 반씩
    cal = partner_construction_calendar(db_session, world["org_a"], "2026-11", today=_TODAY)
    assert _cell(cal, "2026-11-05")["count"] == 2
    assert _cell(cal, "2026-11-05")["amount_label"] == "300만"
    assert _cell(cal, "2026-11-10")["amount_label"] == "100만" and _cell(cal, "2026-11-11")["count"] == 1
    assert cal["construction_total"] == 4 and cal["own_amount_label"] == "500만"
    other = partner_construction_calendar(db_session, world["org_b"], "2026-11", today=_TODAY)
    assert other["own_amount_label"] == "999만" and _cell(other, "2026-11-05")["count"] == 2


def test_month_range_and_api_carry_no_customer_data(app, world, priced):
    order_id = _order_on(app, world["partner_b"], ["2026-11-05"], 9_990_000)
    far = partner_construction_calendar(db_session, world["org_a"], "2028-01", today=_TODAY)
    assert far["month"] == "2026-11"  # 6개월 밖은 이번 달
    client = _client(app, db_session.get(User, world["partner_a"]))
    body = client.get("/api/partner/construction-calendar?month=2026-11").get_json()
    assert body["success"] is True
    text = str(body)
    customer = db_session.get(Order, order_id).customer_name
    assert customer not in text and "999만" not in text and "다라가구" not in text  # 남의 고객 · 금액 · 회사 이름 없음
    staff = _client(app, db_session.get(User, world["staff"])).get("/api/partner/construction-calendar")
    assert staff.status_code == 403


def test_home_shows_calendar(app, world, priced):
    html = _client(app, db_session.get(User, world["partner_a"])).get("/partner").get_data(as_text=True)
    assert 'class="foms-tower__cal pp-cal"' in html and "내 회사 출고가 합계" in html
    assert "foms-wx-band" in html  # 우리 달력과 같은 주마다 날씨 '시간 줄' 띠
    new = _client(app, db_session.get(User, world["partner_a"])).get("/partner/orders/new").get_data(as_text=True)
    assert 'data-pp-date-counts="/api/partner/construction-calendar"' in new


def test_weather_band_colors_reach_partner_calendar_outside_tower():
    """날씨 띠 색 변수가 .foms-tower 밖(협력사 달력 .pp-cal)에도 걸린다 — 없으면 SVG 멈춤 색이 검정(사용자 2026-10-28)."""
    with open(f"static/{board_paths.PHONE_WEATHER_CSS}", encoding="utf-8") as fh:
        css = fh.read()
    assert ":root, .foms-tower {\n  --wx-sun:" in css.replace("\r\n", "\n")
    assert "[data-theme='dark'], [data-theme='dark'] .foms-tower {" in css
    with open("templates/partials/shared/css_bundles/foms-mobile-surfaces.html", encoding="utf-8") as fh:
        assert asset_url_call(board_paths.PHONE_WEATHER_LINK) in fh.read()
    for path in ("templates/partner/layout.html", "templates/partials/shared/layout_head.html"):
        with open(path, encoding="utf-8") as fh:
            assert "{% include 'partials/shared/css_bundles/foms-mobile-surfaces.html' %}" in fh.read(), path


def test_calendar_only_on_unfiltered_list(app, world):
    """탭(도면 확인 · 완공 · AS) · 칩으로 거르면 달력을 빼 목록이 맨 위에 온다 — 휴대폰에서 탭이 안 바뀌어 보였다."""
    client = _client(app, db_session.get(User, world["partner_a"]))
    assert "data-pp-cal" in client.get("/partner").get_data(as_text=True)
    for query in ("turn=1", "stage=완료", "mine=1", "q=홍"):
        assert "data-pp-cal" not in client.get(f"/partner?{query}").get_data(as_text=True), query


def test_own_orders_marked_per_day_and_listed_without_other_company(app, world, priced, monkeypatch):
    """사용자 2026-10-30: 날짜마다 내 회사 주문을 따로 표시하고, 날짜를 누르면 그날 내 회사 주문 목록(우리 모바일 홈처럼)."""
    # 화면 길은 오늘을 실제 달력에서 읽는다. 달력은 6개월 밖의 달을 이번 달로 바꾸므로, 묶지 않으면 2027-06-01 부터
    # `?cal=2026-11` 이 다른 달을 그린다.
    monkeypatch.setattr(construction_calendar, "get_today_kst", lambda: _TODAY)
    own_id = _order_on(app, world["partner_a"], ["2026-11-05"], 3_000_000)
    other_id = _order_on(app, world["partner_b"], ["2026-11-05"], 9_990_000)
    two_day = _order_on(app, world["partner_a"], ["2026-11-10", "2026-11-11"], 2_000_000)
    cal = partner_construction_calendar(db_session, world["org_a"], "2026-11", today=_TODAY)
    assert _cell(cal, "2026-11-05")["count"] == 2 and _cell(cal, "2026-11-05")["own"] == 1
    assert _cell(cal, "2026-11-11")["own"] == 1 and _cell(cal, "2026-11-06")["own"] == 0
    assert [r["id"] for r in cal["day_orders"]["2026-11-05"]] == [own_id]
    assert [r["id"] for r in cal["day_orders"]["2026-11-10"]] == [two_day] and cal["own_total"] == 2

    html = _client(app, db_session.get(User, world["partner_a"])).get("/partner?cal=2026-11").get_data(as_text=True)
    assert 'data-pp-day-tile data-iso="2026-11-05"' in html and "pp-cal__own" in html
    assert 'data-pp-day-list="2026-11-05"' in html and f"/partner/orders/{own_id}" in html
    assert f"/partner/orders/{other_id}" not in html
    other_name = db_session.get(Order, other_id).customer_name
    assert html.count(other_name) == 0 or other_name == db_session.get(Order, own_id).customer_name
    assert "partner-calendar.js" in html and "data-pp-day-sheet" in html


def test_requested_construction_day_listed_as_requested(app, world, priced):
    """시공일을 아직 안 정한 주문은 희망 시공일 칸에 '희망' 줄로 뜬다(칸 숫자와 같은 모집단)."""
    resp = _create(app, world["partner_a"], {**_PAYLOAD, "requested_construction_date": "2026-11-07",
                                             "requested_construction_time": "오후"})
    order_id = resp.get_json()["data"]["order_id"]
    cal = partner_construction_calendar(db_session, world["org_a"], "2026-11", today=_TODAY)
    rows = cal["day_orders"]["2026-11-07"]
    assert [(r["id"], r["requested"], r["time"]) for r in rows] == [(order_id, True, "오후")]
    assert _cell(cal, "2026-11-07")["own"] == 1 and _cell(cal, "2026-11-07")["count"] == 1


def test_staff_order_screen_construction_day_counts(app, world, priced):
    """주문 화면 시공일 달력도 협력사처럼 날짜 아래 시공 건수(사용자 2026-11-23)."""
    _order_on(app, world["partner_a"], ["2026-11-05"], 1)
    oid = _order_on(app, world["partner_b"], ["2026-11-05", "2026-11-06"], 1)
    db_session.add(OrderScheduleDate(order_id=oid, kind="measurement", date="2026-11-03", source="test"))
    db_session.commit()
    data = board_paths.construction_day_counts(db_session, db_session.get(User, world["staff"]), "2026-11", today=_TODAY)
    assert data["month"] == "2026-11" and data["days"] == {"2026-11-05": 2, "2026-11-06": 1}
    assert data["measure_days"] == {"2026-11-03": 1}
    body = _client(app, db_session.get(User, world["staff"])).get(
        "/erp/dashboard/construction-day-counts?month=2026-11").get_json()
    assert body["success"] is True and set(body["data"]) == {"month", "days", "measure_days"}
