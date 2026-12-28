"""정산 실무 목록의 줄마다 값 · 합계 · 막대 · 차례 · 채널을 확인한다.

기대하는 값은 모두 손으로 적었다.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from db import db_session
from models import ExternalOrderLink, NaverSettleCase, Order
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_settlement_aggregation import _seed_order
from tests.domains.test_settlement_rows_behavior import (  # noqa: F401 — 뒤의 셋은 fixture 다
    NOON,
    TODAY,
    URL,
    _day,
    _ids,
    _order,
    _settle,
    _tables,
    ask,
    at,
)
from tests.support.settlement_paths import _load_rows


@pytest.fixture
def get(client: Any, at: Any) -> Any:
    """관리자로 들어가 2026-12-16 한낮에 목록 주소를 부르고 `data` 를 주는 함수."""
    _login(client, _make_user(role="ADMIN", team=None))

    def call(**query: str) -> dict[str, Any]:
        at(NOON)
        response = client.get(URL, query_string=query)
        assert response.status_code == 200, response.get_data(as_text=True)
        return response.get_json()["data"]

    return call


def _link(order_id: int, channel: str, serial: int = 1) -> None:
    """주문에 바깥 판매 채널 연결을 하나 더 붙인다."""
    key = f"V{order_id}-{serial}"
    db_session.add(ExternalOrderLink(
        channel=channel, external_id=key, order_id=order_id, external_order_no=key,
        sync_status="LINKED", relation="NEW",
    ))
    db_session.commit()


def test_every_cell_of_a_row(get: Any) -> None:
    """먼저 만든 연결의 채널을 쓰고, 모르는 채널은 저장된 이름 그대로 보인다."""
    order_id = _order(
        40,
        doc={
            "payment": {"deposit": 300_000, "deposit_confirmed": True, "balance_confirmed": True},
            "parties": {"customer": {"name": " 시험손님나 "}},
        },
    )
    _link(order_id, "OTHER", 1)
    _link(order_id, "NAVER", 2)

    row = get()["rows"][0]

    assert row == {
        "order_id": order_id, "customer_name": "시험손님나", "status": "COMPLETED", "channel": "OTHER",
        "channel_label": "OTHER", "completion_date": "2026-11-06", "shipping_price": 1_000_000,
        "deposit": 300_000, "deposit_confirmed": True, "balance": 700_000, "overpaid": 0, "paid": True,
        "receivable": False, "elapsed_days": 40, "aging": "", "aging_label": "",
        "cash_receipt_state": row["cash_receipt_state"], "settlement_issued": False, "naver_settlement": None,
    }


@pytest.mark.parametrize("deposit_ok,balance_ok", [(True, False), (False, True), (False, False), (True, True)])
def test_deposit_and_balance_marks_are_separate_booleans(get: Any, deposit_ok: bool, balance_ok: bool) -> None:
    _order(doc={"payment": {"deposit": 1, "deposit_confirmed": deposit_ok, "balance_confirmed": balance_ok}})

    row = get()["rows"][0]

    assert row["deposit_confirmed"] is deposit_ok
    assert row["paid"] is balance_ok


def test_missing_payment_keeps_deposit_unknown(get: Any) -> None:
    _seed_order(completion=_day(10), sd={"totals": {"items_total": 1_000_000}})

    row = get()["rows"][0]

    assert row["deposit"] is None
    assert row["deposit_confirmed"] is False
    assert row["paid"] is False
    assert row["balance"] == 1_000_000


def test_aging_bar_adds_the_balance_not_the_price(get: Any) -> None:
    _order(40, price=1_000_000, deposit=300_000)

    bars = {bar["code"]: (bar["count"], bar["amount"]) for bar in get()["aging_summary"]}

    assert bars["D31_60"] == (1, 700_000)


def test_empty_list_totals_are_zero(get: Any) -> None:
    assert get()["totals"] == {
        "shipping_price": 0, "deposit": 0, "balance": 0, "overpaid": 0,
        "receivable_count": 0, "unknown_completion_count": 0,
    }


def test_today_comes_after_yesterday(get: Any) -> None:
    """번호가 큰 오늘 시공 주문이 어제 시공 주문보다 위로 올라가면 안 된다."""
    yesterday = _order(1)
    today = _order(0)

    assert _ids(get()) == [yesterday, today]


@pytest.mark.parametrize(
    "stored,channel,label",
    [(" ", "일반", "일반"), (" NAVER ", "NAVER", "네이버"), ("OTHER", "OTHER", "OTHER")],
)
def test_channel_name_is_trimmed_or_general(get: Any, stored: str, channel: str, label: str) -> None:
    _link(_order(), stored)

    row = get()["rows"][0]

    assert (row["channel"], row["channel_label"]) == (channel, label)


@pytest.mark.parametrize(
    "in_doc,column,shown",
    [
        (" 시험손님나 ", "시험손님다", "시험손님나"),
        ("  ", "시험손님다", "시험손님다"),
        ("", "  ", "-"),
        ("", " 시험손님라 ", "시험손님라"),
    ],
)
def test_customer_name_is_trimmed_before_falling_back(get: Any, in_doc: str, column: str, shown: str) -> None:
    order_id = _order(doc={"parties": {"customer": {"name": in_doc}}})
    db_session.query(Order).filter(Order.id == order_id).update({"customer_name": column})
    db_session.commit()

    assert get()["rows"][0]["customer_name"] == shown


def test_channel_in_the_address_narrows_the_list(get: Any) -> None:
    naver = _order(channel="NAVER")
    _order(channel="OTHER")
    _order()

    answer = get(channel="NAVER")

    assert _ids(answer) == [naver]
    assert answer["filters"]["channel"] == "NAVER"


@pytest.mark.parametrize(
    "amount,paid,shown_amount,shown_paid",
    [("10.99", "7.60", 10, 7), ("-1.50", "-1.50", -1, -1)],
)
def test_naver_amounts_drop_what_is_below_one_won(
    get: Any, amount: str, paid: str, shown_amount: int, shown_paid: int
) -> None:
    order_id = _order(channel="NAVER")
    _settle(order_id, settle_expect_amount=Decimal(amount), pay_settle_amount=Decimal(paid))

    cell = get()["rows"][0]["naver_settlement"]

    assert (cell["amount"], cell["pay_settle_amount"]) == (shown_amount, shown_paid)


def test_naver_settlement_is_read_past_five_hundred_orders(app: Any) -> None:
    """읽는 차례가 정해져 있지 않아, 501건 모두에 정산을 붙여 빠지는 줄이 없는지 본다."""
    orders = [_seed_order(completion=_day(10), sd={}, commit=False) for _ in range(501)]
    db_session.flush()
    for order in orders:
        db_session.add(ExternalOrderLink(
            channel="NAVER", external_id=f"B{order.id}", order_id=order.id, external_order_no=f"B{order.id}",
            sync_status="LINKED", relation="NEW",
        ))
        db_session.add(NaverSettleCase(
            channel="NAVER", search_date=TODAY, period_type="시험", foms_order_id=order.id, raw_snapshot={},
            synced_at=NOON.replace(tzinfo=None), settle_complete_date=TODAY,
        ))
    db_session.commit()

    rows = _load_rows(db_session, TODAY, include_naver_settlement=True)

    assert len(rows) == 501
    assert {row["naver_settlement"]["status"] for row in rows} == {"SETTLED"}
