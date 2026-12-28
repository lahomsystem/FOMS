"""정산이 주문에 적힌 값을 돈 · 날짜 · 담당 · 브랜드로 읽는 규칙. DB 는 쓰지 않는다."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.support.settlement_paths import aggregation_row, brand_channel_of, completion_day_key


def _row(document: dict, *, manager_name: str | None = "시험담당") -> dict:
    """주문 한 건을 정산이 읽은 모양으로 돌려준다."""
    order = SimpleNamespace(
        id=1, status="COMPLETED", manager_name=manager_name, as_axis_status=None, structured_data=document
    )
    return aggregation_row(order, "일반")


def test_order_without_price_has_no_balance_and_no_overpayment():
    """출고가를 모르면 예약금을 받았어도 잔금은 비우고 더 받은 돈은 0원이다."""
    row = _row({"payment": {"deposit": 300_000}})

    assert (row["shipping_price"], row["balance"], row["overpaid"]) == (None, None, 0)


@pytest.mark.parametrize("cash_receipt", [{}, {"issued": False}, {"memo": "나중에"}])
def test_cash_receipt_is_issued_only_when_marked_issued(cash_receipt):
    """발행 칸이 있어도 '발행했다'고 적혀 있지 않으면 요청만 받은 것으로 센다."""
    row = _row({"payment": {"cash_receipt": "010-0000-0000"}, "settlement": {"cash_receipt": cash_receipt}})

    assert (row["cash_receipt_state"], row["cash_receipt_issued"]) == ("requested", False)


def test_deduction_department_is_read_regardless_of_case_and_spaces():
    """공제 부서는 소문자로 적거나 앞뒤에 빈칸이 있어도 같은 부서로 센다."""
    deductions = [{"department": " sales ", "amount": -1_000}]

    assert _row({"settlement": {"deductions": deductions}})["deductions"] == [("SALES", 1_000)]


@pytest.mark.parametrize("amount", ["3000", None, 1500.5])
def test_deduction_without_whole_number_amount_adds_nothing(amount):
    """공제 금액이 정수가 아니면 건은 남기고 금액은 0원으로 센다."""
    deductions = [{"department": "SALES", "amount": amount}]

    assert _row({"settlement": {"deductions": deductions}})["deductions"] == [("SALES", 0)]


@pytest.mark.parametrize(
    ("billing", "paid_amount"),
    [
        ({"type": "paid", "confirmed": True, "amount": 1}, 1),
        ({"type": "PAID", "confirmed": True, "amount": 50_000}, 50_000),
        ({"type": "Paid", "confirmed": True, "amount": 40_000}, 40_000),
        ({"type": "paid", "confirmed": True, "amount": 0}, 0),
        ({"type": "paid", "confirmed": True, "amount": -5}, 0),
        ({"type": "paid", "confirmed": True, "amount": "3000"}, 0),
        ({"type": "paid", "confirmed": True}, 0),
    ],
)
def test_confirmed_as_charge_counts_only_a_positive_whole_amount(billing, paid_amount):
    """확정한 유상 AS 는 0원보다 큰 정수 금액만 돈으로 센다."""
    row = _row({"shipment": {"as_billing": billing}})

    assert row["as_billing_paid"] == paid_amount


@pytest.mark.parametrize(
    ("document_name", "column_name", "shown"),
    [("시험담당 ", None, "시험담당"), (" ", " 시험담당 ", "시험담당"), (None, "  ", "-")],
)
def test_manager_name_is_trimmed(document_name, column_name, shown):
    """담당자 이름 앞뒤 빈칸은 버리고, 주문서에 없으면 주문 칸의 이름을 쓴다."""
    row = _row({"parties": {"manager": {"name": document_name}}}, manager_name=column_name)

    assert row["manager"] == shown


@pytest.mark.parametrize("channel", ["NAVER", "naver", " Naver "])
def test_naver_channel_is_own_brand_however_it_is_written(channel):
    """네이버 주문은 채널 글자의 대소문자와 빈칸에 상관없이 라홈 매출이다."""
    assert brand_channel_of({}, channel) == "LAHOM"


@pytest.mark.parametrize(
    ("written", "day"),
    [
        ("2026-07-01", "2026-07-01"),
        ("2026-07-01 오전", "2026-07-01"),
        ("2026-07-01, 2026-07-03", "2026-07-01"),
        ("2026-10/01", ""),
        ("2026-02-30", ""),
        ("2026-7-1", ""),
    ],
)
def test_completion_day_is_read_from_the_first_real_date(written, day):
    """시공일은 첫 날짜의 앞 열 글자만 읽고, 달력에 없는 날이면 모르는 것으로 둔다."""
    assert completion_day_key(written) == day
