"""작업 시트 · 인쇄 종이의 시공일 = 첫 화면 AS 줄의 날(사장님 2026-12-22 "첫 화면과 똑같이 맞추기").

정인숙 #6640 — 첫 화면은 '시공 내일 12/23'인데 작업 시트는 '시공 미정'이었다.
"""

from __future__ import annotations

import copy
import datetime
import re

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production.as_sheet import as_sheet_day
from foms.services.production.lang import EN
from foms.services.production.revisit_rows import build_revisit_rows
from foms.services.production_sheet_view import build_production_sheet_view
from models import Order, OrderScheduleDate
from tests.domains.test_production_sheet_page import _make_user, _seed_order

T = datetime.date(2026, 12, 22)


def _d(n: int) -> str:
    return (T + datetime.timedelta(days=n)).isoformat()


def _order(*, status="AS_RECEIVED", stage="AS_RECEIVED", builds=(), visits=(), installers=False) -> Order:
    order = Order(id=1, customer_name="가상", product="소파", status=status, erp_stage_code=stage)
    order.structured_data = {"shipment": {"main_installers": ["고동일"]}} if installers else {}
    order.schedule_dates = ([OrderScheduleDate(kind="construction", date=d) for d in builds]
                            + [OrderScheduleDate(kind="as_visit", date=d) for d in visits])
    return order


@pytest.mark.parametrize("order, want", [
    (_order(visits=[_d(1)]), _d(1)),                                                   # 정인숙 꼴
    (_order(visits=[_d(-3), _d(5), _d(2)]), _d(2)),                                    # 여럿 = 다가오는 가장 가까운 날
    (_order(visits=[_d(-9), _d(-3)]), _d(-3)),                                         # 다 지났으면 가장 늦은 날
    (_order(stage="COMPLETED", builds=[_d(-40)], visits=[_d(1)]), _d(1)),              # 옛 시공일이 있어도 AS 방문일
    (_order(stage="COMPLETED", builds=[_d(4)], visits=[_d(-5)], installers=True), None),  # 새로 붙은 시공일이 남았다 — 지금 글
    (_order(stage="PRODUCTION", builds=[_d(3)]), None),                                # AS 방문일 없음
    (_order(status="PRODUCTION", stage="PRODUCTION", builds=[_d(3)], visits=[_d(1)]), None),  # AS 주문이 아니다
    (_order(), None),
])
def test_AS_날_고르기(order, want) -> None:
    got = as_sheet_day(order, T)
    assert (got.isoformat() if got else None) == want


@pytest.mark.parametrize("order", [
    _order(visits=[_d(1)]), _order(visits=[_d(5), _d(2)]), _order(stage="COMPLETED", builds=[_d(-40)], visits=[_d(1)]),
])
def test_첫_화면_AS_줄의_날과_같다(order) -> None:
    days = [r["build_day"] for r in build_revisit_rows([order], T, sep_map={}) if r["home_view"] == "asvisit"]
    assert as_sheet_day(order, T) == min(days)


def _seed_as(visit: datetime.date | None) -> Order:
    order = _seed_order()
    sd = copy.deepcopy(order.structured_data)
    sd["schedule"].pop("construction")
    if visit:
        sd["schedule"]["as_visit"] = {"date": visit.isoformat()}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.status = order.erp_stage_code = "AS_RECEIVED"
    order.erp_construction_date = None
    db_session.commit()
    return order


def _due(html: str) -> str:
    raw = re.search(r'<span class="foms-prod-page__due[^>]*>(.*?)</span>', html, re.S).group(1)
    return " ".join(re.sub(r"<[^>]+>", "", raw).split())


def test_시트_머리_고객_칸_인쇄에_AS_방문일(client) -> None:
    day = get_today_kst() + datetime.timedelta(days=1)
    md = f"{day.month}/{day.day}"
    _make_user(client, "as_day_route", "PRODUCTION")
    order = _seed_as(day)
    url = f"/erp/production/sheet/{order.id}"
    page = client.get(url).get_data(as_text=True)
    assert _due(page).startswith(f"시공 {md} (") and "시공 미정" not in page
    client.set_cookie("foms_ptr", "fine", domain="localhost")
    pc = client.get(url).get_data(as_text=True)
    assert "data-foms-pc-due" in pc
    assert md in _due(pc) and "내일" in _due(pc) and "시공일 없음" not in _due(pc)
    paper = client.get(f"/erp/production/print/{order.id}").get_data(as_text=True)
    assert paper.count(f"{md} (") == 2 and "미정" not in re.search(r"<dl.*?</dl>", paper, re.S).group(0)


def test_AS_방문일이_없으면_지금_글_그대로(client) -> None:
    _make_user(client, "as_day_none", "PRODUCTION")
    order = _seed_as(None)
    assert _due(client.get(f"/erp/production/sheet/{order.id}").get_data(as_text=True)) == "시공 미정"


def test_영어_보기도_날이_나온다(client) -> None:
    day = get_today_kst() + datetime.timedelta(days=1)
    user = _make_user(client, "as_day_en", "PRODUCTION")
    sheet = build_production_sheet_view(db_session, _seed_as(day), user, full=True, lang=EN)
    assert sheet["construction_none"] is False
    assert re.fullmatch(rf"{day.month}/{day.day} \([A-Z][a-z]{{2}}\)", sheet["construction_label"])
