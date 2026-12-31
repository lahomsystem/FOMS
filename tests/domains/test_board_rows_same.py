"""현황판의 목록 줄 · 위쪽 숫자 · 첨부 수 · 담당 직원이 옛 코드와 똑같이 나오는지.

값은 차례와 형까지, DB 에 보낸 SQL 은 글과 값과 차례까지 견준다.
"""

from __future__ import annotations

import datetime
import json
import logging
from functools import lru_cache
from itertools import product
from os.path import commonprefix
from typing import Any, Callable, NamedTuple

import pytest
from sqlalchemy import event
from sqlalchemy.dialects import postgresql

from db import db_session, engine
from foms.areas.board.service import rows as new_rows
from foms.areas.board.service import summary as new_summary
from foms.services import erp_display
from foms.services.integrations.naver_commerce.constants import SOURCE_MARKER
from foms.services.orders import dashboard_dto as old_rows
from foms.services.orders import dashboard_read_model as old_summary
from foms.web.orders import dashboard as old_page
from models import Order, OrderAttachment, OrderScheduleDate, PartnerOrg, User

TODAY = datetime.date(2026, 3, 3)
NOW = datetime.datetime(2026, 3, 3, 5, 0)
ALERTS = ["urgent", "measurement_d4", "construction_d3", "production_d2", "drawing_overdue"]
RISKS = ["construction_unready", "drawing_stalled", "measure_unassigned", "balance_due"]
STAGES = ["RECEIVED", "실측", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED",
          "AS_COMPLETED", "AS", "AS_RECEIVED", "이름없는단계", "", None]


class Heard(NamedTuple):
    """한 번 불러 나온 값과 그동안 DB 에 보낸 SQL."""

    value: Any
    sql: list[tuple[str, str]]


@pytest.fixture(autouse=True)
def fixed_time(app, monkeypatch):
    """오늘과 지금을 묶는다. 옛 코드와 새 코드를 부르는 사이에 시각이 달라지면 SQL 값이 갈린다."""
    for module in (old_summary, new_summary, erp_display):
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)


@lru_cache(maxsize=None)
def _live_text(compiled: Any) -> str:
    return str(compiled.statement.compile(dialect=postgresql.dialect()))


def _listen(call: Callable[[], Any]) -> Heard:
    sql: list[tuple[str, str]] = []

    def note(_conn: Any, _cursor: Any, statement: str, parameters: Any, context: Any, _many: bool) -> None:
        sql.append((statement, repr(parameters)))
        if context.compiled is not None:  # 운영 DB 의 글로도 옮겨 본다. 시험 DB 의 글에는 값의 이름이 없다.
            sql.append((_live_text(context.compiled), ""))

    db_session.rollback()  # 읽어 둔 주문을 잊게 해, 두 번 다 DB 에서 새로 읽는 처지로 맞춘다.
    event.listen(engine, "before_cursor_execute", note)
    try:
        return Heard(call(), sql)
    finally:
        event.remove(engine, "before_cursor_execute", note)


def _same(old: Callable[[], Any], new: Callable[[], Any]) -> Heard:
    """옛것과 새것을 차례로 불러 값과 SQL 이 같은지 보고, 새것의 답을 돌려준다."""
    before, after = _listen(old), _listen(new)
    _no_difference("값", repr(before.value), repr(after.value))
    _no_difference("SQL", repr(before.sql), repr(after.sql))
    return after


def _no_difference(what: str, old: str, new: str) -> None:
    """처음 갈리는 곳만 짧게 보여 준다. 긴 글 둘을 assert 로 견주면 pytest 가 차이를 그리느라 끝나지 않는다."""
    if old == new:
        return
    at = len(commonprefix([old, new]))
    around = slice(max(0, at - 120), at + 120)
    pytest.fail(f"{what}이(가) {at}번째 글자부터 다르다.\n옛것: …{old[around]}…\n새것: …{new[around]}…", pytrace=False)


def _day(offset: int) -> str:
    return (TODAY + datetime.timedelta(days=offset)).isoformat()


def _doc(stage: str | None, number: int) -> dict[str, Any]:
    """번호에 따라 발주사 · 담당자 · 날짜 · 금액이 고루 바뀌는 주문 문서."""
    return {
        "workflow": {"stage": stage, "stage_updated_at": (NOW - datetime.timedelta(hours=40 + number)).isoformat()},
        "flags": {"urgent": number % 4 == 0},
        "parties": {
            "customer": {"name": f"가짜고객{number}", "phone": "010-0000-0000"} if number % 5 else None,
            "orderer": [{"name": " 라홈 가짜점 "}, {"name": "다른발주사"}, {"name": None}, None][number % 4],
            "manager": [{"name": "가짜담당", "phone": "010-0000-0001"}, {"name": ""}, "글로적은담당", None][number // 2 % 4],
        },
        "site": [{"address_full": "가짜시 1"}, {"address_main": "가짜시 2"}, None][number % 3],
        "schedule": [
            {"measurement": {"date": _day(number % 9)}, "construction": {"date": _day(number % 7)}},
            {"measurement": {"date": _day(-3)}, "construction": None},
            {"construction": {"date": _day(2)}},
            None,
        ][number % 4],
        "items": [
            [{"product_name": "가짜장", "price": "1,200,000"}, {"amount": 5}, "제품이 아닌 글"],
            [{"price": "값 모름"}, {"price": 0, "amount": " 70 "}, {"price": "1,300,000원"}],
            [{"price": "1.5"}, {"price": " , "}, {"price": 300}],
            None,
        ][number % 4],
        "source": SOURCE_MARKER if number % 6 == 0 else None,
        "partner_intake": {"requested_construction": {"date": _day(20), "time": "오후"}},
        "assignments": {"sales_assignee_user_ids": [1, "2", None, "글"]} if number % 3 else None,
    }


@pytest.fixture()
def orders(app) -> list[Order]:
    """단계마다 넷씩, 그리고 문서가 비었거나 글로 적힌 주문."""
    partner = PartnerOrg(name="가짜협력사")
    db_session.add(partner)
    db_session.flush()
    docs = [(stage, _doc(stage, number)) for number, stage in enumerate(STAGES * 4)]
    docs += [(None, None), (None, {}), ("MEASURE", json.dumps(_doc("MEASURE", 4))), ("MEASURE", "null"), (None, "깨진 글")]
    made = []
    for number, (stage, doc) in enumerate(docs):
        order = Order(
            received_date="2026-03-01" if number % 7 else "", customer_name="가짜고객", phone="010-0000-0000", address="가짜시",
            product="가짜장", status=["RECEIVED", "ON_HOLD", "", None][number % 4], is_erp_order=bool(number % 9),
            is_regional=number % 2 == 0, is_self_measurement=[True, False, None][number % 3], structured_data=doc,
            manager_name="칸에적은담당" if number % 2 else None, partner_org_id=partner.id if number % 3 == 0 else None,
            erp_stage_code=stage, erp_urgent=number % 4 == 0,
            erp_measurement_date=[_day(number % 9), None, "", _day(1)][number % 4],
            erp_construction_date=[_day(0), _day(number % 7), None, ""][number // 2 % 4],
            erp_stage_updated_at=NOW - datetime.timedelta(hours=40 + number % 20) if number % 5 else None,
        )
        order.schedule_dates = [
            OrderScheduleDate(kind=kind, date=_day(offset), source="beta_schedule")
            for kind, offset in (("construction", number % 8), ("construction", 30), ("measurement", number % 5)) if number % 3
        ]
        db_session.add(order)
        made.append(order)
    db_session.commit()
    return made


def _documents(page: list[Order]) -> dict[int, Any]:
    return {o.id: erp_display._ensure_dict(o.structured_data) or {} for o in page}


@pytest.mark.parametrize("with_ids", [False, True])
def test_every_row_is_the_same(orders, with_ids):
    """줄마다 칸의 차례와 값이 같다."""
    user = User(username="viewer", password="x", name="가짜담당", role="ADMIN", team="CS", is_active=True)
    db_session.add(user)
    db_session.commit()
    docs = _documents(orders)
    ids = [o.id for o in orders]
    counts = {order_id: order_id % 3 for order_id in ids[::2]}
    extra = {"unassigned_intake_ids": set(ids[::2]), "production_run_ids": set(ids[::3])} if with_ids else {}
    given = (orders, docs, counts, {1: "첫 직원", 2: "둘째 직원"}, user if with_ids else None)
    old_rows.build_orders_row_dtos(*given, **extra)  # 처음 한 번만 읽는 설정을 미리 채운다.

    rows = _same(lambda: old_rows.build_orders_row_dtos(*given, **extra), lambda: new_rows.build_orders_row_dtos(*given, **extra)).value

    assert len(rows) == len(orders)
    assert {row["owner_team"] for row in rows if row["stage_code"] == "MEASURE"} >= {"CS"}
    assert len({row["owner_team"] for row in rows if row["stage_code"] == "MEASURE"}) > 1
    for key in ("partner_requested_construction", "partner_name", "channel_source", "current_quest", "manager_phone"):
        assert len({bool(row[key]) for row in rows}) == 2, f"{key}: 값이 있는 줄과 없는 줄이 다 있어야 한다"
    assert {row["is_unassigned_intake"] for row in rows} == ({True, False} if with_ids else {False})
    assert {row["is_on_hold"] for row in rows} == {True, False}


def test_no_rows(app):
    """줄이 없어도 설정을 읽는 SQL 까지 같다."""
    old_rows.build_orders_row_dtos([], {}, {}, {}, None)  # 처음 한 번만 읽는 설정을 미리 채운다.
    assert _same(lambda: old_rows.build_orders_row_dtos([], {}, {}, {}, None),
                 lambda: new_rows.build_orders_row_dtos([], {}, {}, {}, None)).value == []


def test_filters_keep_the_same_orders(orders):
    """알림 · 팀 · 눌러 들어온 주문을 어떻게 섞어도 남는 주문이 같다."""
    focus = orders[1].id
    asked = list(product(["", "1", "0"], ["", *ALERTS, "없는알림"], ["", "CS", "SALES", "MEASURE", "DRAWING"], [False, True], [None, focus]))
    answers = _same(lambda: [old_page._filter_dashboard_orders(orders, *given) for given in asked],
                    lambda: [new_rows._filter_dashboard_orders(orders, *given) for given in asked]).value
    sizes = {given: len(kept) for given, kept in zip(asked, answers, strict=True)}
    for given, kept in zip(asked, answers, strict=True):
        assert given[4] is None or focus in {item["_order"].id for item in kept}
    everyone = len(orders)
    for kind in ALERTS:
        assert 0 < sizes["", kind, "", False, None] < everyone
    assert sizes["", "없는알림", "", False, None] == sizes["", "", "CS", True, None] == everyone
    assert 0 < sizes["1", "", "", False, None] < everyone
    assert len({sizes["", "", team, False, None] for team in ("CS", "SALES", "MEASURE", "DRAWING")}) == 4


def test_rows_stand_in_the_same_order(orders):
    """줄 세우는 방법마다 차례가 같다."""
    shuffled = orders[::2] + orders[1::2][::-1]
    items = new_rows._filter_dashboard_orders(shuffled, "", "", "", True, None)
    asked = list(product(["", "measure_date", "construction_date", "schedule", "amount", "없는차례"], ["", "asc", "desc"], ["", *RISKS]))
    answers = _same(lambda: [old_page._sort_dashboard_rows(list(items), *given) for given in asked],
                    lambda: [new_rows._sort_dashboard_rows(list(items), *given) for given in asked]).value
    assert all(len(answer) == len(items) for answer in answers)
    seen = {given: tuple(item["_order"].id for item in answer) for given, answer in zip(asked, answers, strict=True)}
    assert len({seen[sort, "desc", ""] for sort in ("", "measure_date", "construction_date", "schedule", "amount")}) == 5
    assert len({seen["", "", risk] for risk in ("", *RISKS)}) == 4  # 시공 준비와 잔금은 같은 차례다.
    assert seen["measure_date", "asc", ""] != seen["measure_date", "desc", ""]


def test_summary_counts_are_the_same(orders):
    """캐시에 담기는 글과 두 번 보내는 SQL 이 같다."""
    query = db_session.query(Order)
    got = _same(lambda: old_summary.compute_orders_summary_slice(query), lambda: new_summary.compute_orders_summary_slice(query))
    assert len(got.sql) == 4, "보낸 SQL 은 둘이고, 하나마다 두 가지 글로 적는다"
    assert all(got.value["kpis"].values()), "수가 0인 알림은 견준 것이 아니다"
    steps = got.value["process_steps"]
    assert all(step["count"] for step in steps)
    assert any(step["overdue"] for step in steps) and any(step["imminent"] for step in steps)
    old = _listen(lambda: json.dumps(old_summary.compute_orders_summary_slice(query), ensure_ascii=False)).value
    assert json.dumps(got.value, ensure_ascii=False) == old


def test_summary_counts_are_the_same_with_holds(orders, monkeypatch):
    """주문 보류를 켜면 조회를 하나 더 보내고, 두 코드가 여전히 같다."""
    monkeypatch.setenv("FOMS_ORDER_HOLD", "1")
    query = db_session.query(Order)
    got = _same(lambda: old_summary.compute_orders_summary_slice(query), lambda: new_summary.compute_orders_summary_slice(query))
    assert len(got.sql) == 6, "보낸 SQL 은 셋이고, 하나마다 두 가지 글로 적는다"
    assert got.value["kpis"]["all_count"] == query.count() and got.value["kpis"]["alarm_count"]


def test_summary_of_nothing(app, orders):
    """맞는 주문이 하나도 없으면 모두 0이고, 단계 하나만 있으면 나머지가 0이다."""
    for query in (db_session.query(Order).filter(Order.id < 0), db_session.query(Order).filter(Order.erp_stage_code == "CS")):
        got = _same(lambda: old_summary.compute_orders_summary_slice(query), lambda: new_summary.compute_orders_summary_slice(query))
        assert len(got.value["process_steps"]) == 9


@pytest.fixture()
def page(app) -> list[Order]:
    """단계마다 담당 직원이 적힌 자리가 다르고, 첨부와 옛 도면이 있거나 없는 주문."""
    names = ["첫 직원", "둘째 직원", "", "넷째 직원", "다섯째 직원"]
    users = [User(username=f"u{i}", password="x", name=name, role="STAFF", team="SALES", is_active=True) for i, name in enumerate(names)]
    db_session.add_all(users)
    db_session.flush()
    one, two, blank, four, five = (user.id for user in users)
    sales = {"sales_assignee_user_ids": [str(two), one, blank, None, "글", [], 999_999]}
    drawing = {"drawing_assignee_user_ids": [four]}
    listed = {"drawing_assignees": [{"id": five}, {"id": None}, {"name": "번호 없음"}, "글"]}
    docs = [
        {"workflow": {"stage": "MEASURE"}, "assignments": sales},
        {"workflow": {"stage": "CONFIRM"}, "assignments": {**sales, **drawing}},
        {"workflow": {"stage": "DRAWING"}, "assignments": {**sales, **drawing, **listed}},
        {"workflow": {"stage": "DRAWING"}, "assignments": {"drawing_assignee_user_ids": [], **listed}, "drawing_assignees": [{"id": one}]},
        {"workflow": {"stage": "DRAWING"}, "drawing_assignees": [{"id": str(two)}]},
        {"workflow": {"stage": "PRODUCTION"}, "assignments": {**sales, **drawing}},
        {"workflow": {"stage": "MEASURE"}, "assignments": None},
        {},
    ]
    made = []
    for number, doc in enumerate(docs):
        order = Order(received_date="2026-03-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시", product="가짜장",
                      status="RECEIVED", is_erp_order=True)
        db_session.add(order)
        db_session.flush()
        keys = [f"orders/{order.id}/{name}.png" for name in range(number)]
        db_session.add_all(OrderAttachment(order_id=order.id, filename="a.png", file_type="image", category="drawing", storage_key=key)
                           for key in keys)
        if number in (3, 1):  # 하나는 옛 도면을 빼도 남고, 하나는 옛 도면뿐이라 0이 된다.
            replaced = [{"key": key, "filename": "a.png"} for key in (keys[:2] if number == 3 else keys)]
            current = [{"key": f"orders/{order.id}/last.png", "filename": "last.png"}]
            doc = {**doc, "drawing_current_files": current, "drawing_transfer_history": [
                {"action": "TRANSFER", "mode": "REPLACE", "files": current, "previous_current_files": replaced}]}
        order.structured_data = doc
        made.append(order)
    db_session.commit()
    return made


def _same_maps(page: list[Order]) -> dict[str, Any]:
    docs = _documents(page)
    return _same(lambda: old_summary.compute_orders_attachment_assignee_maps(db_session, page, docs),
                 lambda: new_summary.compute_orders_attachment_assignee_maps(db_session, page, docs)).value


def test_attachment_and_assignee_maps_are_the_same(page):
    """한 쪽 전체로도, 주문 하나씩으로도 같다."""
    whole = _same_maps(page)
    assert whole["att_counts"][str(page[3].id)] == 1
    assert str(page[1].id) not in whole["att_counts"]
    assert sorted(whole["user_map"].values()) == ["넷째 직원", "다섯째 직원", "둘째 직원", "첫 직원"]
    found = [len(_same_maps([order])["user_map"]) for order in page]
    assert found == [2, 2, 1, 2, 1, 0, 0, 0]
    assert _same_maps([]) == {"att_counts": {}, "user_map": {}}


def test_maps_survive_a_failed_count(page, monkeypatch, caplog):
    """첨부 수를 세다 넘어져도 직원 이름은 나오고, 같은 경고를 남긴다."""
    def fail(*_given: Any) -> None:
        raise RuntimeError("세지 못함")

    for module in (old_summary, new_summary):
        monkeypatch.setattr(module, "discount_superseded_drawing_rows", fail)
    with caplog.at_level(logging.WARNING):
        got = _same_maps(page)
    assert got["att_counts"] == {} and got["user_map"]
    assert [record.getMessage() for record in caplog.records] == ["att_counts query failed: 세지 못함"] * 2
