"""네이버 정산 CSV 를 내려받을 때 거절하는 차례, 기록을 남기는 때, 줄의 차례, 칸에 적는 글자를 확인한다."""

from __future__ import annotations

import datetime
from decimal import Decimal

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.services.datetime_kst import get_today_kst
from models import SecurityLog
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_settlement_channel_api import _case
from tests.support.query_count import count_queries_only
from tests.support.settlement_paths import build_export_rows, export_filename, iter_csv_lines

_URL = "/api/settlement/channel/export.csv"
_DAY = datetime.date(2026, 9, 10)
_ONE_DAY = {"date_from": _DAY, "date_to": _DAY}


def _records() -> list[SecurityLog]:
    return db_session.query(SecurityLog).filter_by(action="NAVER_SETTLE_EXPORT_CSV").all()


@pytest.mark.parametrize(
    "team, status", [("CS", 403), ("ACCOUNTING", 400)], ids=["볼 수 없는 직원", "회계팀"]
)
def test_partner_choice_is_checked_after_permission(client, app, team, status):
    """협력사를 골라 두었어도, 볼 수 없는 직원에게는 권한이 없다고 답한다."""
    _login(client, _make_user(role="STAFF", team=team))
    assert client.get(f"{_URL}?kind=NOPE&partner_org=1").status_code == status


@pytest.mark.parametrize(
    "query, reason",
    [
        ("kind=NOPE&channel=X&basis=X&from=X", "kind 는"),
        ("kind=case&channel=X&basis=X&from=X", "channel 은"),
        ("kind=case&channel=NAVER&basis=X&from=X", "basis 는"),
        ("kind=case&from=X&to=Y&type=NOPE", "from "),
        ("kind=case&to=Y&type=NOPE", "to "),
        ("kind=case&from=2026-09-11&to=2026-09-10&type=NOPE", "조회 시작일이"),
        ("kind=case&type=NOPE", "type 은"),
    ],
)
def test_first_wrong_value_is_the_one_reported(client, app, query, reason):
    """여러 값이 틀리면 종류, 채널, 기준일, 기간, 조건 차례로 먼저 걸린 것을 알려 준다."""
    _login(client, _make_user(role="ADMIN"))
    response = client.get(f"{_URL}?{query}")
    assert response.status_code == 400
    assert response.get_json()["error"].startswith(reason)


def test_download_is_recorded_even_when_cut_off(client, app):
    """받다가 끊겨도 받아 갔다는 기록은 남는다."""
    _login(client, _make_user(role="ADMIN"))
    response = client.get(f"{_URL}?kind=settle_case")
    recorded = len(_records())
    response.close()
    assert (response.status_code, recorded) == (200, 1)


def test_record_keeps_empty_conditions_and_the_used_basis(client, app):
    """적지 않은 조건은 None 으로, 기준일은 파일에 실제로 쓰인 것으로 기록한다."""
    _login(client, _make_user(role="ADMIN"))
    day = get_today_kst().isoformat()
    response = client.get(f"{_URL}?kind=settle_daily&basis=pay&from={day}&to={day}")
    assert response.status_code == 200
    detail = _records()[0].detail
    assert {name: detail[name] for name in ("basis", "type", "q")} == {
        "basis": "expect", "type": None, "q": None,
    }


def test_rows_are_ordered_by_day_then_id(app):
    """날짜가 같은 줄은 번호 차례로 싣는다. 차례를 정해 두지 않으면 받을 때마다 줄이 섞일 수 있다."""
    _case(_DAY, order_id="1")
    db_session.commit()
    asked: list[str] = []

    def keep(conn, cursor, statement, *_rest):
        asked.append(statement)

    event.listen(engine, "before_cursor_execute", keep)
    try:
        list(build_export_rows(db_session, kind="settle_case", **_ONE_DAY))
    finally:
        event.remove(engine, "before_cursor_execute", keep)
    order = asked[-1].split("ORDER BY")[1]
    assert order.split()[-2:] == ["naver_settle_case.id", "ASC"]


def test_nothing_is_read_until_the_header_is_out(app):
    """머리글 줄을 내줄 때까지 표를 읽지 않는다."""
    _case(_DAY)
    db_session.commit()

    def take_header():
        next(iter_csv_lines(db_session, kind="settle_case", **_ONE_DAY))

    assert count_queries_only(take_header) == 0


def test_rows_are_read_in_small_batches(app):
    """기간이 길어도 메모리에 다 올리지 않게 500줄씩 끊어 읽는다."""
    batches: list[object] = []

    def keep(state):
        batches.append(state.execution_options.get("yield_per"))

    event.listen(db_session, "do_orm_execute", keep)
    try:
        list(build_export_rows(db_session, kind="settle_case", **_ONE_DAY))
    finally:
        event.remove(db_session, "do_orm_execute", keep)
    assert batches == [500]


@pytest.mark.parametrize("basis, count", [("expect", 1), ("complete", 0), ("basis", 0), ("pay", 0)])
def test_only_expect_day_falls_back_to_search_day(app, basis, count):
    """예정일이 비면 조회일로 본다. 다른 기준일은 비어 있으면 싣지 않는다."""
    _case(_DAY).settle_expect_date = None
    db_session.commit()
    rows = build_export_rows(db_session, kind="settle_case", basis=basis, **_ONE_DAY)
    assert len(list(rows)) == count


@pytest.mark.parametrize("search, found", [("%", 2), ("A_1", 2), ("AX1", 1), ("없는말", 0)])
def test_search_reads_percent_and_underscore_as_any_letter(app, search, found):
    """검색어의 `%` 와 `_` 는 아무 글자로 본다."""
    _case(_DAY, order_id="AX1", product_order_id="1")
    _case(_DAY, order_id="AY1", product_order_id="2")
    db_session.commit()
    rows = build_export_rows(db_session, kind="settle_case", filters={"q": search}, **_ONE_DAY)
    assert len(list(rows)) == found


def test_search_word_never_reaches_the_filename():
    """검색어는 구매자 이름일 수 있어 파일 이름에 적지 않는다."""
    name = export_filename("settle_case", _DAY, _DAY, q="시험손님가")
    assert name == "naver_settle_case_q_20260910_20260910.csv"


@pytest.mark.parametrize(
    "amount, text",
    [
        ("-389000", "-389000"),
        ("1234567890.50", "1234567890.5"),
        ("0.01", "0.01"),
        ("99999999999", "99999999999"),
    ],
)
def test_amount_is_written_in_plain_digits(app, amount, text):
    """금액은 쉼표나 지수 꼴 없이 적고, 부호와 소수점 아래를 버리지 않는다."""
    _case(_DAY, settle_expect_amount=Decimal(amount))
    db_session.commit()
    lines = list(iter_csv_lines(db_session, kind="settle_case", **_ONE_DAY))
    assert f",{text}," in lines[1]
