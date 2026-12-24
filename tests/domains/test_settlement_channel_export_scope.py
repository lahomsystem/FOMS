"""네이버 정산 CSV 내려받기 — 어떤 줄이 어떤 차례로 담기고, 주소 · 연결 · 기록이 어떤지 보는 시험."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import date

import pytest
from sqlalchemy import event

from db import db_session, engine
from models import (
    NaverSettleCase,
    NaverSettleCommission,
    NaverSettleDaily,
    NaverVatCase,
    SecurityLog,
)
from tests.domains.test_auth_finance import _login, _make_user
from tests.support.settlement_paths import build_export_rows, export_filename

EXPORT_URL = "/api/settlement/channel/export.csv"
SCHEDULE = "SETTLE_CASEBYCASE_SETTLE_SCHEDULE_DATE"
NOVEMBER = "from=2026-11-01&to=2026-11-30"


def _d(day: int, month: int = 11) -> date:
    return date(2026, month, day)


def _save(*rows) -> None:
    db_session.add_all(rows)
    db_session.commit()


def _case(mark: str, day: date, **values) -> NaverSettleCase:
    """`mark` 를 상품 ID 칸에 적어 둔 건별 정산 줄."""
    values = {"search_date": day, "settle_expect_date": day, **values}
    return NaverSettleCase(period_type=SCHEDULE, product_id=mark, raw_snapshot={}, **values)


def _commission(mark: str, **values) -> NaverSettleCommission:
    values = {"search_date": _d(7), "settle_expect_date": _d(7), **values}
    return NaverSettleCommission(
        period_type=SCHEDULE, product_id=mark, raw_snapshot={}, **values)


def _vat(mark: str, **values) -> NaverVatCase:
    return NaverVatCase(
        settle_basis_date=_d(7), product_name=mark, raw_snapshot={}, **values)


def _admin(client):
    user = _make_user(role="ADMIN")
    _login(client, user)
    return user


def _get(client, query: str):
    return client.get(f"{EXPORT_URL}?{query}")


def _rows(client, query: str) -> list:
    """관리자로 내려받아 머리글을 뺀 줄을 칸 목록으로 돌려준다."""
    _admin(client)
    resp = _get(client, query)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return [line.split(",") for line in resp.get_data(as_text=True)[:-2].split("\r\n")[1:]]


def _marks(client, kind: str, query: str = NOVEMBER) -> list:
    """담긴 줄의 표시 칸을 파일에 적힌 차례대로 돌려준다."""
    column = {"settle_case": 13, "commission": 7, "vat_case": 9}[kind]
    return [row[column] for row in _rows(client, f"kind={kind}&{query}")]


@contextmanager
def _statements():
    """블록 안에서 DB 로 나간 (문장, 커서) 를 모은다."""
    seen: list = []

    def keep(_conn, cursor, statement, *_rest) -> None:
        seen.append((statement, cursor))

    event.listen(engine, "after_cursor_execute", keep)
    try:
        yield seen
    finally:
        event.remove(engine, "after_cursor_execute", keep)


def _reads_of(seen: list, table: str) -> list:
    return [(text, cursor) for text, cursor in seen if f"FROM {table}" in text]


# --- 담기는 줄과 차례 -------------------------------------------------------

def test_period_includes_both_end_days_and_nothing_outside(client):
    _save(_case("전날", _d(31, 10)), _case("첫날", _d(1)),
          _case("끝날", _d(30)), _case("다음날", _d(1, 12)))
    assert _marks(client, "settle_case") == ["첫날", "끝날"]


def test_rows_come_in_date_order_then_in_saved_order(client):
    _save(_case("다", _d(20)), _case("가", _d(5)),
          _case("나1", _d(10)), _case("나2", _d(10)))
    assert _marks(client, "settle_case") == ["가", "나1", "나2", "다"]


def test_daily_file_follows_expected_date_not_completed_date(client):
    _save(NaverSettleDaily(settle_expect_date=_d(3), settle_complete_date=_d(3, 12),
                           merchant_id="담김", raw_snapshot={}),
          NaverSettleDaily(settle_expect_date=_d(3, 12), settle_complete_date=_d(3),
                           merchant_id="빠짐", raw_snapshot={}))
    assert [row[23] for row in _rows(client, f"kind=settle_daily&{NOVEMBER}")] == ["담김"]


def test_commission_without_expected_date_falls_back_to_search_date(client):
    _save(_commission("예정일 없음", settle_expect_date=None, search_date=_d(9)),
          _commission("예정일 우선", settle_expect_date=_d(8), search_date=_d(9, 12)),
          _commission("예정일 밖", settle_expect_date=_d(9, 12), search_date=_d(9)))
    assert _marks(client, "commission") == ["예정일 우선", "예정일 없음"]


@pytest.mark.parametrize(("code", "expected"), [
    ("DELIVERY", ["상품주문 유형"]), ("QUICK_SETTLE_ORIGINAL", ["정산 유형"])])
def test_case_type_matches_either_type_column(client, code, expected):
    _save(_case("상품주문 유형", _d(7), product_order_type="DELIVERY"),
          _case("정산 유형", _d(7), settle_type="QUICK_SETTLE_ORIGINAL"),
          _case("둘 다 아님", _d(7)))
    assert _marks(client, "settle_case", f"{NOVEMBER}&type={code}") == expected


@pytest.mark.parametrize(("code", "expected"), [
    ("CHNL_COMMISSION", ["수수료 유형"]), ("PAYMEANS_TYPE_BANK", ["결제 수단"])])
def test_commission_type_matches_either_type_column(client, code, expected):
    _save(_commission("수수료 유형", commission_type="CHNL_COMMISSION"),
          _commission("결제 수단", pay_means_type="PAYMEANS_TYPE_BANK"),
          _commission("둘 다 아님"))
    assert _marks(client, "commission", f"{NOVEMBER}&type={code}") == expected


@pytest.mark.parametrize(("code", "expected"), [
    ("VOUCH_DETAIL_PAYMENT_SETL", ["상세 유형"]), ("VOUCH_CANCEL", ["상태"])])
def test_vat_case_type_matches_either_type_column(client, code, expected):
    _save(_vat("상세 유형", detail_type="VOUCH_DETAIL_PAYMENT_SETL"),
          _vat("상태", status="VOUCH_CANCEL"), _vat("둘 다 아님"))
    assert _marks(client, "vat_case", f"{NOVEMBER}&type={code}") == expected


_SEARCHES = (
    ("settle_case", "order_id"), ("settle_case", "product_order_id"),
    ("settle_case", "purchaser_name"), ("commission", "order_no"),
    ("commission", "product_order_id"), ("vat_case", "order_id"),
    ("vat_case", "product_order_id"),
)


@pytest.mark.parametrize(("kind", "column"), _SEARCHES)
def test_search_finds_part_of_the_value_in_each_search_column(client, kind, column):
    """앞 · 뒤에 글자가 더 있어도 가운데 조각으로 찾고, 안 맞는 줄은 뺀다."""
    make = {"settle_case": lambda mark, **v: _case(mark, _d(7), **v),
            "commission": _commission, "vat_case": _vat}[kind]
    _save(make("맞음", **{column: "AB-7788-CD"}), make("아님", **{column: "AB-1111-CD"}))
    assert _marks(client, kind, f"{NOVEMBER}&q=7788") == ["맞음"]


def test_search_ignores_letter_case_on_any_database(client):
    """SQLite 는 LIKE 도 대소문자를 안 가려, PostgreSQL 에서도 같도록 낮춰 견주는지 본다."""
    _save(_case("맞음", _d(7), order_id="ABC-1"))
    with _statements() as seen:
        assert _marks(client, "settle_case", f"{NOVEMBER}&q=abc") == ["맞음"]
    assert "lower(naver_settle_case.order_id)" in _reads_of(seen, "naver_settle_case")[0][0]


def test_spaces_around_conditions_are_dropped_when_called_directly(client):
    _save(_case("맞음", _d(7), order_id="7788", settle_type="QUICK_SETTLE_ORIGINAL"),
          _case("아님", _d(7), order_id="1111"))
    rows = list(build_export_rows(
        db_session, kind="settle_case", date_from=_d(1), date_to=_d(30),
        filters={"type": " QUICK_SETTLE_ORIGINAL ", "q": " 7788 "}))
    assert [row[13] for row in rows] == ["맞음"]


def test_filename_replaces_each_run_of_odd_characters_in_type():
    assert export_filename("settle_case", _d(1), _d(30), "expect", "A./B c") == (
        "naver_settle_case_type-a-b-c_20261101_20261130.csv")


# --- 주소 ------------------------------------------------------------------

@pytest.mark.parametrize("query", [
    "kind=case&from=2026-11-01T10:00&to=2026-11-30T23:59",
    f"kind=case&channel=naver&{NOVEMBER}",
    f"kind=%20case%20&{NOVEMBER}",
])
def test_loosely_written_addresses_are_accepted(client, query):
    _save(_case("첫날", _d(1)), _case("끝날", _d(30)))
    assert [row[13] for row in _rows(client, query)] == ["첫날", "끝날"]


_KINDS = "settle_daily|settle_case|commission|vat_daily|vat_case|settle_case_sheet"
_REFUSALS = (
    ("kind=%20NOPE%20", f"kind 는 {_KINDS} 중 하나여야 합니다: ' NOPE '"),
    ("kind=CASE", f"kind 는 {_KINDS} 중 하나여야 합니다: 'CASE'"),
    ("kind=case&channel=etc", "channel 은 NAVER 중 하나여야 합니다: 'ETC'"),
    ("kind=case&basis=zzz", "basis 는 expect|complete|basis|pay 중 하나여야 합니다: 'zzz'"),
    ("kind=case&from=11-01", "from 는 2026-09-02 형식의 날짜여야 합니다: '11-01'"),
    ("kind=case&from=2026-11-02&to=2026-11-01", "조회 시작일이 종료일보다 뒤입니다."),
    ("kind=case&from=2025-01-01&to=2026-11-01", "내보내기 구간은 최대 400일입니다."),
    ("kind=daily&type=NORMAL", "settle_daily 내보내기는 type 조건을 받지 않습니다."),
    ("kind=daily&type=NORMAL&q=1", "settle_daily 내보내기는 type 조건을 받지 않습니다."),
)


@pytest.mark.parametrize(("query", "message"), _REFUSALS)
def test_refusal_says_exactly_what_was_wrong(client, query, message):
    _admin(client)
    resp = _get(client, query)
    assert (resp.status_code, resp.get_json()["error"]) == (400, message)


def test_download_with_a_partner_selected_is_refused_and_not_recorded(client):
    _admin(client)
    resp = _get(client, f"kind=case&{NOVEMBER}&partner_org=1")
    assert resp.status_code == 400
    assert resp.get_json()["error"] == (
        "네이버 채널 원장은 전체 채널 자료입니다. 협력사 필터를 해제한 뒤 확인해 주세요.")
    assert db_session.query(SecurityLog).filter(
        SecurityLog.action == "NAVER_SETTLE_EXPORT_CSV").count() == 0


@pytest.mark.parametrize(("kind", "slug"), [("daily", "daily"), ("vat_daily", "vat_daily")])
def test_daily_files_are_named_after_their_kind(client, kind, slug):
    _admin(client)
    resp = _get(client, f"kind={kind}&{NOVEMBER}")
    assert resp.headers["Content-Disposition"] == (
        f'attachment; filename="naver_settle_{slug}_20261101_20261130.csv"')


# --- 연결과 기록 -----------------------------------------------------------

def test_rows_are_read_only_while_the_file_is_being_sent(client):
    _save(_case("가", _d(5)))
    _admin(client)
    with _statements() as seen:
        resp = client.get(f"{EXPORT_URL}?kind=case&{NOVEMBER}", buffered=False)
        assert _reads_of(seen, "naver_settle_case") == []
        assert "가" in resp.get_data(as_text=True)
        assert len(_reads_of(seen, "naver_settle_case")) == 1
    resp.close()


def test_every_database_connection_comes_back_after_a_download(client):
    _save(_case("가", _d(5)), _case("나", _d(6)))
    _admin(client)
    db_session.remove()
    held: list = []

    def out(*_args) -> None:
        held.append(1)

    def back(*_args) -> None:
        held.pop()

    event.listen(engine, "checkout", out)
    event.listen(engine, "checkin", back)
    try:
        resp = _get(client, f"kind=case&{NOVEMBER}")
        assert resp.status_code == 200 and "나" in resp.get_data(as_text=True)
        resp.close()
        assert held == []
    finally:
        event.remove(engine, "checkout", out)
        event.remove(engine, "checkin", back)


def test_stopping_partway_closes_the_database_cursor(client):
    _save(*[_case(f"줄{number}", _d(number)) for number in range(1, 6)])
    with _statements() as seen:
        rows = build_export_rows(
            db_session, kind="settle_case", date_from=_d(1), date_to=_d(30))
        assert [next(rows)[13] for _ in range(3)] == ["줄1", "줄2", "줄3"]
        cursor = _reads_of(seen, "naver_settle_case")[0][1]
        rows.close()
    with pytest.raises(Exception, match="closed cursor"):
        cursor.fetchone()


def test_download_leaves_one_record_saying_who_took_what(client):
    user_id = _admin(client).id
    resp = _get(client, "kind=case&from=2026-11-02&to=2026-11-28&q=%207788%20")
    assert resp.status_code == 200
    resp.get_data()
    record = db_session.query(SecurityLog).filter(
        SecurityLog.action == "NAVER_SETTLE_EXPORT_CSV").one()
    assert (record.message, record.user_id, record.target_type, record.target_id) == (
        "네이버 정산 CSV 내보내기", user_id, "naver_settle_export", None)
    assert record.detail == {
        "kind": "settle_case", "channel": "NAVER", "from": "2026-11-02",
        "to": "2026-11-28", "basis": "expect", "type": None, "q": "7788",
        "filename": "naver_settle_case_q_20261102_20261128.csv"}
