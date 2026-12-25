"""실측 현황에서 DB 를 읽는 함수들이 옛 함수와 같은 답을 내고, DB 에도 같은 글로 묻는지 본다."""
from __future__ import annotations

import itertools
import logging
from datetime import date, datetime

import pytest
import time_machine
from flask import g
from sqlalchemy import event

from db import db_session, engine
from foms.areas.measure.queries import board as new_board
from foms.areas.measure.queries import undated as new_undated_query
from foms.areas.measure.routes.api import with_edit_url
from foms.areas.measure.service import delivery as new_delivery
from foms.areas.measure.service import main_rows as new_rows
from foms.areas.measure.service import naver_strip as new_strip
from foms.areas.measure.service import panel as new_panel
from foms.areas.measure.service import undated as new_undated
from foms.services import measurement_read_model as old_model
from foms.services import measurement_undated as old_undated
from foms.web.measurement import dashboard as old_web
from models import Order, OrderScheduleDate, PartnerOrg
from tests.services.integrations.test_naver_bulk_dispatch_measurement_strip import _naver_measured_today
from tests.support.users import create_user

NOW = datetime.fromisoformat("2026-12-16T14:00:00+09:00")
FIRST, LAST = date(2026, 12, 14), date(2026, 12, 28)
DAYS = (None, "", "추후통보", "2026-12-16", "2026-12-17,2026-12-16", "2026-12-25", "2026-11-01", "2026-12-28, 2027-01-05", "2026-12-16,미정")
STATUSES = ("RECEIVED", "MEASURE", "SELF_MEASUREMENT", "MEASURED", "ON_HOLD", "COMPLETED", "DELETED")
STAGES = ("RECEIVED", "MEASURE", "실측", "DRAWING", "도면", "", None, "모르는 단계")
CHECKS = ("measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent", "regional_order_upload")


@pytest.fixture(autouse=True)
def _stopped_clock(app):
    """옛것과 새것을 같은 시각에 돌린다."""
    with time_machine.travel(NOW, tick=False), app.test_request_context("/"):
        yield


@pytest.fixture
def _orders():
    """날짜 · 상태 · 단계 · 지방 · 자가실측을 섞은 주문. 다섯 건마다 하나는 일정표에서 빠져 있다."""
    db_session.add(PartnerOrg(id=1, name="시험협력사"))
    db_session.flush()
    for number, (day, status) in enumerate(itertools.product(DAYS, STATUSES), start=1):
        is_erp, is_self = number % 2 == 0, number % 5 == 1
        document = {
            "workflow": {"stage": STAGES[number // 2 % len(STAGES)]}, "schedule": {"measurement": {"date": day, "time": "오전"}},
            "parties": {"manager": {"name": f"시험담당{number // 2 % 3}"}, "customer": {"name": f"시험손님{number}"}},
            "items": [{"product_name": "붙박이장", "measurement_date": "2026-12-20" if number % 12 == 0 else None}],
        }
        order = Order(
            received_date="2026-12-01", customer_name=f"시험손님{number}", phone=f"010-0000-{number:04}", address=f"서울 시험구 {number}",
            product="붙박이장", manager_name=f"시험담당{number % 3}", status=status, measurement_date=day, is_erp_order=is_erp,
            erp_stage_code=document["workflow"]["stage"] if is_erp else None, structured_data=document if is_erp else {},
            is_regional=number % 3 == 0, is_self_measurement=is_self, partner_org_id=1 if number % 4 == 0 else None,
        )
        for place, check in enumerate(CHECKS):  # 자가실측은 넷을 다 한 것과 하나가 빠진 것이 섞인다.
            setattr(order, check, is_self and number // 5 % 5 != place)
        db_session.add(order)
    # 날짜가 없는데 자가실측을 다 끝낸 것, ERP 가 아닌데 문서에 담당이 적힌 것, 담당 이름이 영문인 것.
    named = {"parties": {"manager": {"name": "문서담당"}}}
    for more in (
        {"is_self_measurement": True, **dict.fromkeys(CHECKS, True)}, {"structured_data": named, "manager_name": "칸담당"},
        {"manager_name": "Tester"}, {"is_erp_order": True, "structured_data": named, "manager_name": "칸담당"},
    ):
        db_session.add(Order(received_date="2026-12-02", customer_name="시험손님", phone="010-0000-9999", address="서울 시험구",
                             product="붙박이장", status="RECEIVED", **more))
    db_session.commit()
    lost = [order_id for order_id, in db_session.query(Order.id).order_by(Order.id) if order_id % 5 == 0]
    db_session.query(OrderScheduleDate).filter(OrderScheduleDate.order_id.in_(lost)).delete()
    db_session.commit()


def _plain(value):
    """주문은 그 자리에 담긴 칸을 모두 풀어 견준다."""
    if isinstance(value, Order):
        held = {key: item for key, item in vars(value).items() if key != "_sa_instance_state"}
        held["schedule_dates"] = [(row.kind, row.date, row.source) for row in held.get("schedule_dates", ())]
        return held
    if isinstance(value, dict):
        return {key: _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _run(function, *args, **kwargs):
    """(답이나 오류, DB 에 물은 글). 앞에 돌린 것이 남지 않게 세션을 비우고 시작한다."""
    db_session.rollback()
    db_session.expunge_all()
    for kept in list(g):  # 요청 안에서 한 번만 읽는 설정이 있어, 먼저 돈 쪽이 읽어 둔 것을 지운다.
        g.pop(kept)
    asked: list = []

    def _keep(_conn, _cursor, statement, params, *_rest):
        asked.append((statement, repr(params)))

    event.listen(engine, "before_cursor_execute", _keep)
    try:
        result = _plain(function(*args, **kwargs))
    except ValueError as error:
        result = repr(error)
    finally:
        event.remove(engine, "before_cursor_execute", _keep)
        db_session.rollback()
    return result, asked


def _same(old, new, *args, **kwargs):
    was, now = _run(old, *args, **kwargs), _run(new, *args, **kwargs)
    assert now[0] == was[0], (args, kwargs)
    assert now[1] == was[1], (args, kwargs)
    return was[0]


def _users() -> list:
    """'내 것만'을 볼 사람. 이름이 주문에 적힌 사람과 어디에도 없는 사람."""
    users = [create_user("qa_mine", "시험담당1", team="SALES"), create_user("qa_other", "없는사람", team="CS")]
    for user in users:
        db_session.refresh(user)
        db_session.expunge(user)
    return users


def _base():
    return db_session.query(Order).filter(Order.active_filter())


# ---------------------------------------------------------------- 실측 날짜가 없는 주문

@pytest.mark.usefixtures("_orders")
def test_undated_orders_are_found_the_same():
    seen = []
    for user, word, manager, mine in itertools.product(
        (None, *_users()), ("", None, "  ", " 시험손님1 ", "없는말"), ("", "시험담당1", " 시험담당2 ", "없는사람", "칸담당", "문서담당", "TESTER"), (True, False),
    ):
        asked = {"search_q": word, "current_user": user, "mine_filter_active": mine}
        if not manager:
            _same(lambda **more: old_undated._build_measurement_undated_query(db_session, **more).all(),
                  lambda **more: new_undated_query._build_measurement_undated_query(db_session, **more).all(), **asked)
        seen.append(_same(old_undated.collect_measurement_undated_orders, new_undated.collect_measurement_undated_orders,
                          db_session, manager_filter=manager, **asked)[0])
    assert len({len(orders) for orders in seen}) > 4


@pytest.mark.usefixtures("_orders")
@pytest.mark.parametrize("batch, limit", [(1, 3), (4, 8), (4, 9), (5, 500), (500, 1)])
def test_undated_scan_stops_the_same(monkeypatch, caplog, batch, limit):
    for module in (old_undated, new_undated):
        monkeypatch.setattr(module, "MEASUREMENT_UNDATED_SCAN_BATCH", batch)
        monkeypatch.setattr(module, "MEASUREMENT_UNDATED_SCAN_LIMIT", limit)
    with caplog.at_level(logging.WARNING):
        _orders_found, capped = _same(
            old_undated.collect_measurement_undated_orders, new_undated.collect_measurement_undated_orders, db_session)
    warned = [record.getMessage() for record in caplog.records if "MEAS_UNDATED" in record.getMessage()]
    assert capped is (limit < 10) or batch == 500
    assert len(warned) == 2 * capped and len(set(warned)) == int(capped)


@pytest.mark.parametrize("word", [None, "", "  ", " 시험손님1 "])
def test_search_word_is_read_the_same(word):
    was, now = (str(module._erp_order_search_filter(_base(), word)) for module in (old_web, new_board))
    assert now == was and (now == str(_base())) is (not word or not word.strip())


@pytest.mark.parametrize("manager", ["시험가", "시험나", " 시험가, 시험나 ", "없는사람"])
@pytest.mark.parametrize("more", [{}, {"is_erp_order": True}, {"structured_data": {"parties": {"manager": {"name": "시험나", "names": ["시험나", "시험다"]}}}}])
def test_undated_order_with_many_managers_is_the_same(manager, more):
    order = Order(id=9004, status="RECEIVED", manager_name="시험가, 시험나", **more)
    was, now = (module._passes_measurement_undated_python_filters(order, manager) for module in (old_undated, new_undated))
    assert now == was


def test_undated_scan_of_nothing_is_the_same():
    assert _same(old_undated.collect_measurement_undated_orders, new_undated.collect_measurement_undated_orders,
                 db_session) == [[], False]


@pytest.mark.usefixtures("_orders")
def test_undated_rows_are_the_same():
    """새 함수는 주문을 여는 주소를 붙이지 않는다. routes 가 붙인 것까지 견준다."""
    rows = [(old_undated.build_measurement_undated_row(order), with_edit_url(new_undated.build_measurement_undated_row(order)))
            for order in (*db_session.query(Order).order_by(Order.id), Order(id=9001), Order(id=9002, is_erp_order=True),
                          # 단계 칸이 비면 문서에 적힌 단계를 본다. 저장하면 칸이 채워져 저장하지 않은 주문으로 본다.
                          Order(id=9003, is_erp_order=True, structured_data={"workflow": {"stage": "MEASURE"}}))]
    assert [now for _was, now in rows] == [was for was, _now in rows]
    assert len({was["status_label"] for was, _now in rows}) > 6


# ---------------------------------------------------------------- 날짜 칸

@pytest.mark.usefixtures("_orders")
def test_date_cards_are_the_same():
    windows = ((FIRST, LAST), (FIRST, FIRST), (date(2026, 12, 20), date(2027, 1, 5)), (LAST, FIRST))
    totals = set()
    for (first, last), user, mine, picked in itertools.product(windows, _users(), (True, False), ("2026-12-16", "")):
        result = _same(old_model.compute_measurement_panel_assembly, new_panel.compute_measurement_panel_assembly,
                       _base(), user, mine, picked, first, last, first.isoformat(), last.isoformat())
        totals.add(sum(card["count"] for card in result["panel_summary_stat_cards"]))
        if (first, mine) == (FIRST, False) and last == LAST:
            assert result["panel_fallback_supplement_ids"]
    assert len(totals) > 4


# ---------------------------------------------------------------- 표의 줄

#: (고른 날, 기간으로 보기, 하루만 보기, 첫날, 끝날)
LOOKS = (
    ("2026-12-16", False, True, "", ""), ("2026-12-16", False, True, "2026-12-20", "2026-12-31"), ("2026-11-01", False, True, "", ""),
    ("", False, True, "", ""), ("", True, False, "2026-12-16", "2026-12-28"), ("2026-12-16", True, False, "2026-12-16", "2026-12-28"),
    ("", True, False, "2026-10-01", "2027-02-01"), ("", True, False, "2026-12-28", "2026-12-16"), ("", True, False, "2026-12-16", ""),
    ("", True, False, "", "2026-12-16"), ("", True, False, "못 읽는 글", "2026-12-28"), ("", False, False, "2026-12-16", "2026-12-28"), ("2026-12-16", True, True, "2026-12-20", "2026-12-28"),
)


def _both_main_rows(look, user, mine, focus, partner=""):
    selected, use_range, use_single_day, first, last = look

    def _with(function):
        # 화면처럼 일정표에 있는 주문만 넣어, 빠진 주문은 함수가 찾게 한다.
        rows = old_model.fetch_measurement_main_seed_rows(_base().filter(Order.schedule_dates.any()))
        return function(db_session, _base(), rows, user, mine, selected, use_range, use_single_day, first, last, focus, partner)

    return _same(lambda: _with(old_model.build_measurement_main_rows), lambda: _with(new_rows.build_measurement_main_rows))


@pytest.mark.usefixtures("_orders")
def test_table_rows_are_the_same():
    numbers = [order_id for order_id, in db_session.query(Order.id).order_by(Order.id)]
    seen = [
        _both_main_rows(look, user, mine, focus)
        for look, user, mine, focus in itertools.product(LOOKS, _users(), (True, False), (None, 1, 2))
    ]
    assert any(isinstance(result, str) for result in seen)
    found = [result for result in seen if not isinstance(result, str)]
    assert any(added for _rows, added in found) and len({len(rows) for rows, _added in found}) > 6
    # 주소에 적힌 주문: 있는 것 모두와 없는 번호, 협력사를 고른 때까지.
    for focus, partner in itertools.product((*numbers, 99999), ("", "1", "all")):
        _both_main_rows(LOOKS[2], None, False, focus, partner)
    # 협력사를 넘기지 않으면 모두 본다.
    asked = (None, False, "2026-11-01", False, True, "", "", 1)
    rows, _added = _same(lambda: old_model.build_measurement_main_rows(db_session, _base(), [], *asked),
                         lambda: new_rows.build_measurement_main_rows(db_session, _base(), [], *asked))
    assert rows[0]["id"] == 1


@pytest.mark.usefixtures("_orders")
def test_kept_numbers_are_the_same():
    """화면이 기억해 두는 줄 번호. 표에 넣을 주문을 DB 에서 읽는 차례까지 견준다."""
    for (selected, use_range, use_single_day, first, last), focus in itertools.product(LOOKS[:7], (None, 1)):
        def _with(function):
            listed = _base().filter(Order.schedule_dates.any())
            return function(db_session, _base(), listed, None, False, selected, use_range, use_single_day, first, last, focus)

        blob = _same(lambda: _with(old_model.compute_measurement_main_rows_blob), lambda: _with(new_rows.compute_measurement_main_rows_blob))
        assert blob["order_ids"] and blob["total_count"] > 30


@pytest.mark.usefixtures("_orders")
@pytest.mark.parametrize("cap", [1, 3, 300])
def test_table_is_cut_the_same(monkeypatch, cap):
    for module in (old_model, new_rows):
        monkeypatch.setattr(module, "MEASUREMENT_MAIN_DISPLAY_CAP", cap)
    rows, _added = _both_main_rows(LOOKS[4], None, False, 1)
    assert rows[0]["id"] == 1 and len(rows) == min(cap, len(rows))


@pytest.mark.usefixtures("_orders")
def test_kept_rows_come_back_the_same():
    numbers = [order_id for order_id, in db_session.query(Order.id).order_by(Order.id)]
    blobs = (
        {}, {"order_ids": None, "row_fallback_added_ids": ["3"]}, {"order_ids": numbers, "row_fallback_added_ids": numbers[:4] + [99999]},
        {"order_ids": [str(numbers[9]), 99999, numbers[3], numbers[3]]}, {"order_ids": [99999], "row_fallback_added_ids": [99999]},
    )
    for blob, (selected, use_range, use_single_day, first, last) in itertools.product(blobs, LOOKS):
        rows, _added = _same(
            old_model.hydrate_measurement_main_rows, new_rows.hydrate_measurement_main_rows, _base().order_by(Order.id), blob,
            selected_date=selected, use_range=use_range, use_single_day=use_single_day, date_from=first, date_to=last)
        assert bool(rows) == (len(blob.get("order_ids") or []) > 1)


# ---------------------------------------------------------------- 함께 전할 물건의 건수

@pytest.mark.usefixtures("_orders")
def test_delivery_counts_are_the_same():
    numbers = [order_id for order_id, in db_session.query(Order.id).order_by(Order.id)]
    db_session.add_all([  # 같은 날이 두 줄이어도 한 번만 센다. 빈 날짜와 다른 일정은 세지 않는다.
        OrderScheduleDate(order_id=order_id, kind=kind, date=day, source="beta_item")
        for order_id, (kind, day) in itertools.product(numbers[20:40], (
            ("measurement", "2026-12-16"), ("measurement", "2026-12-16"), ("measurement", ""), ("construction", "2026-12-18")))
    ])
    db_session.commit()
    by_refs = ({}, {numbers[25]: None}, {order_id: ["물건"] * (order_id % 4) for order_id in numbers}, {99999: ["물건"]})
    windows = (("2026-12-14", "2026-12-28"), ("2026-12-16", "2026-12-16"), ("", "2026-12-31"), ("2026-12-28", "2026-12-14"))
    seen = [
        _same(old_web._build_panel_delivery_counts, new_delivery._build_panel_delivery_counts, db_session, by_ref, *window, partner)
        for by_ref, window, partner in itertools.product(by_refs, windows, ("", "1", "all"))
    ]
    assert {} in seen and len({sum(counts.values()) for counts in seen}) > 3
    _same(old_web._build_panel_delivery_counts, new_delivery._build_panel_delivery_counts, db_session, by_refs[2], *windows[0])


# ---------------------------------------------------------------- 네이버 발송 띠

def test_naver_strip_is_the_same():
    _naver_measured_today("2026-12-16", customer="시험손님가")
    _naver_measured_today("2026-12-15", customer="시험손님나")
    shown = {
        (picked, today): _same(
            old_web._naver_dispatch_preview, lambda *days: new_strip.naver_dispatch_preview(db_session, *days), picked, today)
        for picked, today in itertools.product(("", None, "2026-12-16", "2026-12-15", "2026-12-01"), ("2026-12-16", "2026-12-15"))
    }
    assert shown["", "2026-12-16"]["count"] == 1 and shown["", "2026-12-16"]["is_today"] is True
    assert shown["2026-12-15", "2026-12-16"]["show"] is True and shown["2026-12-15", "2026-12-16"]["is_today"] is False
