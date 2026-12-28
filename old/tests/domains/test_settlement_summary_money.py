"""정산 요약이 주문 한 건의 돈을 1원까지 맞게 읽는지 본다. DB 는 쓰지 않는다."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.support.settlement_paths import aggregation_row


def _row(document: dict) -> dict:
    order = SimpleNamespace(
        id=1, status="COMPLETED", manager_name="시험담당", as_axis_status=None, structured_data=document
    )
    return aggregation_row(order, "일반")


@pytest.mark.parametrize(
    ("price", "deposit", "balance", "overpaid"),
    [
        (1_000_000, 300_000, 700_000, 0),
        (1_000_000, 1_000_000, 0, 0),
        (1_000_000, 1_000_001, 0, 1),
        (1_000_000, None, 1_000_000, 0),
        (None, 300_000, None, 0),
    ],
)
def test_balance_and_overpaid(price, deposit, balance, overpaid):
    """잔금은 0원 아래로 내려가지 않고, 넘친 돈은 더 받은 돈으로 따로 센다."""
    row = _row({"totals": {"items_total": price}, "payment": {"deposit": deposit}})

    assert (row["shipping_price"], row["deposit"]) == (price, deposit)
    assert (row["balance"], row["overpaid"]) == (balance, overpaid)


def test_deduction_is_counted_as_a_positive_amount():
    """공제는 음수로 적혀 있어도 양수로 세고, 취소한 공제는 세지 않는다."""
    deductions = [
        {"department": "SALES", "amount": -30_000},
        {"department": "DRAWING", "amount": 5_000},
        {"department": "SALES", "amount": -7_000, "voided_at": "2026-07-02T09:00:00"},
    ]

    assert _row({"settlement": {"deductions": deductions}})["deductions"] == [("SALES", 30_000), ("DRAWING", 5_000)]


@pytest.mark.parametrize(
    ("document", "state", "issued"),
    [
        ({}, "none", False),
        ({"payment": {"cash_receipt": "010-0000-0000"}}, "requested", False),
        (
            {"payment": {"cash_receipt": "010-0000-0000"}, "settlement": {"cash_receipt": {"issued": True}}},
            "issued",
            True,
        ),
    ],
)
def test_cash_receipt_state(document, state, issued):
    """요청받은 현금영수증과 이미 발행한 현금영수증을 가른다."""
    row = _row(document)

    assert (row["cash_receipt_state"], row["cash_receipt_issued"]) == (state, issued)
