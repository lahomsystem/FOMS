"""정산 실무 목록이 어떤 주문을 어떤 차례로, 어떤 값으로 보여 주는지 확인한다.

기대하는 값은 모두 손으로 적었다. 코드가 낸 답을 옮겨 오면 틀린 답도 맞다고 하게 된다.
"""
from __future__ import annotations

import datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from foms.services import datetime_kst
from models import ExternalOrderLink, NaverSettleCase, Order, PartnerOrg
from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_settlement_aggregation import _seed_order
from tests.domains.test_settlement_dashboard_api import _SETTLE_ALLOWED_ACTORS, _SETTLE_DENIED_ACTORS
from tests.support.settlement_paths import list_settlement_rows

URL = "/api/settlement/rows"
TODAY = datetime.date(2026, 12, 16)
NOON = datetime.datetime(2026, 12, 16, 3, 0, tzinfo=datetime.timezone.utc)

ROW_KEYS = [
    "order_id", "customer_name", "status", "channel", "channel_label", "completion_date", "shipping_price",
    "deposit", "deposit_confirmed", "balance", "overpaid", "paid", "receivable", "elapsed_days", "aging",
    "aging_label", "cash_receipt_state", "settlement_issued",
]
ANSWER_KEYS = [
    "rows", "page", "per_page", "total_count", "total_pages", "totals", "filters", "aging_options",
    "aging_summary", "as_of",
]
AGING_CODES = ["LE7", "D8_30", "D31_60", "D61_90", "D91_PLUS"]


# --- 준비물 ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _tables(app: Any) -> None:
    """시험마다 빈 DB 로 시작한다."""


@pytest.fixture
def at(monkeypatch: pytest.MonkeyPatch) -> Any:
    """서버 시계를 맞추는 함수. 받는 시각은 UTC 다."""

    def set_clock(moment: datetime.datetime) -> None:
        class Clock(datetime.datetime):
            @classmethod
            def now(cls, tz: datetime.tzinfo | None = None) -> datetime.datetime:
                return moment.astimezone(tz)

        fake = SimpleNamespace(
            datetime=Clock, date=datetime.date, timezone=datetime.timezone, timedelta=datetime.timedelta
        )
        monkeypatch.setattr(datetime_kst, "datetime", fake)

    return set_clock


@pytest.fixture
def ask(at: Any) -> Any:
    """2026-12-16 한낮에 목록을 부르는 함수."""

    def call(**filters: Any) -> dict[str, Any]:
        at(NOON)
        return list_settlement_rows(db_session, **filters)

    return call


def _day(ago: int) -> str:
    return (TODAY - datetime.timedelta(days=ago)).isoformat()


def _order(
    ago: int | None = 10,
    *,
    price: int | None = 1_000_000,
    deposit: int = 300_000,
    paid: bool = False,
    issued: bool = False,
    channel: str | None = None,
    partner: int | None = None,
    **columns: Any,
) -> int:
    """시공한 지 ``ago`` 일 된 주문을 넣고 번호를 준다. None 이면 시공일을 모르는 주문이다."""
    doc: dict[str, Any] = {"payment": {"deposit": deposit, "balance_confirmed": paid}}
    if price is not None:
        doc["totals"] = {"items_total": price}
    if issued:
        doc["settlement"] = {"deductions": [{"department": "SALES", "amount": -1000}]}
    doc.update(columns.pop("doc", {}))
    columns.setdefault("customer_name", "시험손님가")
    completion = columns.pop("completion", None if ago is None else _day(ago))
    order = _seed_order(completion=completion, sd=doc, **columns)
    order.partner_org_id = partner
    if channel:
        db_session.add(ExternalOrderLink(
            channel=channel, external_id=f"T{order.id}", order_id=order.id, external_order_no=f"T{order.id}",
            sync_status="LINKED", relation="NEW",
        ))
    db_session.commit()
    return int(order.id)


def _settle(order_id: int, *, channel: str = "NAVER", **values: Any) -> None:
    """주문에 네이버 정산 줄을 하나 붙인다."""
    db_session.add(NaverSettleCase(
        channel=channel, search_date=TODAY, period_type="시험", foms_order_id=order_id, raw_snapshot={},
        synced_at=datetime.datetime(2026, 12, 1), **values,
    ))
    db_session.commit()


def _partner(name: str) -> int:
    partner = PartnerOrg(name=name)
    db_session.add(partner)
    db_session.commit()
    return int(partner.id)


def _ids(answer: dict[str, Any]) -> list[int]:
    return [row["order_id"] for row in answer["rows"]]


# --- 줄의 값 --------------------------------------------------------------------------


def test_answer_and_row_keys_keep_their_order(ask: Any) -> None:
    _order()
    answer = ask()
    assert list(answer) == ANSWER_KEYS
    assert list(answer["rows"][0]) == ROW_KEYS
    assert list(answer["filters"]) == ["period", "settlement", "channel", "aging", "date_from", "date_to"]
    assert list(ask(include_naver_settlement=True)["rows"][0]) == [*ROW_KEYS, "naver_settlement"]


def test_row_shows_every_value_of_an_order(ask: Any) -> None:
    order_id = _order(31, price=2_500_000, deposit=400_000, issued=True, channel="NAVER", status="AS_RECEIVED")
    assert ask()["rows"] == [{
        "order_id": order_id, "customer_name": "시험손님가", "status": "AS_RECEIVED", "channel": "NAVER",
        "channel_label": "네이버", "completion_date": "2026-11-15", "shipping_price": 2_500_000,
        "deposit": 400_000, "deposit_confirmed": False, "balance": 2_100_000, "overpaid": 0, "paid": False,
        "receivable": True, "elapsed_days": 31, "aging": "D31_60", "aging_label": "31~60일",
        "cash_receipt_state": "none", "settlement_issued": True,
    }]


@pytest.mark.parametrize(("doc", "column", "shown"), [
    ({"parties": {"customer": {"name": "시험손님나"}}}, "시험손님가", "시험손님나"),
    ({}, "시험손님가", "시험손님가"),
    ({"parties": {"customer": {"name": ""}}}, "시험손님가", "시험손님가"),
    ({}, "", "-"),
])
def test_customer_name_comes_from_document_then_column(ask: Any, doc: dict, column: str, shown: str) -> None:
    _order(doc=doc, customer_name=column)
    assert ask()["rows"][0]["customer_name"] == shown


@pytest.mark.parametrize(("money", "balance", "overpaid", "receivable"), [
    ({"price": 1_000_000, "deposit": 999_999}, 1, 0, True),
    ({"price": 1_000_000, "deposit": 1_000_000}, 0, 0, False),
    ({"price": 1_000_000, "deposit": 1_200_000}, 0, 200_000, False),
    ({"price": None, "deposit": 300_000}, None, 0, False),
    ({"price": 1_000_000, "deposit": 300_000, "paid": True}, 700_000, 0, False),
])
def test_only_unpaid_balance_counts_as_late(
    ask: Any, money: dict, balance: int | None, overpaid: int, receivable: bool
) -> None:
    _order(10, **money)
    row = ask()["rows"][0]
    assert (row["balance"], row["overpaid"], row["receivable"]) == (balance, overpaid, receivable)
    assert (row["aging"], row["aging_label"]) == (("D8_30", "8~30일") if receivable else ("", ""))


@pytest.mark.parametrize(("ago", "code"), [
    (0, "LE7"), (7, "LE7"), (8, "D8_30"), (30, "D8_30"), (31, "D31_60"), (60, "D31_60"), (61, "D61_90"),
    (90, "D61_90"), (91, "D91_PLUS"), (None, ""),
])
def test_late_bucket_edges(ask: Any, ago: int | None, code: str) -> None:
    _order(ago)
    row = ask()["rows"][0]
    assert (row["elapsed_days"], row["aging"]) == (ago, code)


# --- 네이버 정산 칸 ---------------------------------------------------------------------


def test_naver_cell_is_absent_unless_allowed(ask: Any) -> None:
    _settle(_order(channel="NAVER"), settle_expect_amount=Decimal(5))
    assert "naver_settlement" not in ask()["rows"][0]
    assert "naver_settlement" not in ask(include_naver_settlement=False)["rows"][0]


def test_naver_cell_of_other_channels_is_none(ask: Any) -> None:
    _settle(_order(channel="OTHER"), settle_expect_amount=Decimal(5))
    _order()
    rows = ask(include_naver_settlement=True)["rows"]
    assert [row["naver_settlement"] for row in rows] == [None, None]


def test_naver_order_without_settlement_is_unmatched(ask: Any) -> None:
    _settle(_order(channel="NAVER"), channel="OTHER", settle_expect_amount=Decimal(5))
    assert ask(include_naver_settlement=True)["rows"][0]["naver_settlement"] == {
        "status": "UNMATCHED", "settle_expect_date": None, "settle_complete_date": None, "amount": None,
        "pay_settle_amount": None,
    }


def test_one_completed_settlement_makes_it_settled_on_the_last_day(ask: Any) -> None:
    order_id = _order(channel="NAVER")
    november = [datetime.date(2026, 11, day) for day in (3, 5, 9, 20)]
    _settle(order_id, settle_complete_date=november[1], settle_expect_date=november[3],
            settle_expect_amount=Decimal(900_000), pay_settle_amount=Decimal(1_000_000))
    _settle(order_id, settle_complete_date=november[2], settle_expect_amount=Decimal(-100_000))
    _settle(order_id, settle_expect_date=november[0], pay_settle_amount=Decimal(-250_000))
    assert ask(include_naver_settlement=True)["rows"][0]["naver_settlement"] == {
        "status": "SETTLED", "settle_expect_date": "2026-11-03", "settle_complete_date": "2026-11-09",
        "amount": 800_000, "pay_settle_amount": 750_000,
    }


def test_settlement_without_completed_day_is_pending_on_the_first_expected_day(ask: Any) -> None:
    order_id = _order(channel="NAVER")
    for day in (24, 21):
        _settle(order_id, settle_expect_date=datetime.date(2026, 12, day), settle_expect_amount=Decimal(10))
    assert ask(include_naver_settlement=True)["rows"][0]["naver_settlement"] == {
        "status": "PENDING", "settle_expect_date": "2026-12-21", "settle_complete_date": None, "amount": 20,
        "pay_settle_amount": None,
    }


# --- 어떤 주문이 나오는지 -----------------------------------------------------------------


def test_only_finished_live_orders_are_listed(ask: Any) -> None:
    listed = [_order(status=status) for status in ("COMPLETED", "AS_RECEIVED", "AS_COMPLETED")]
    for status in ("RECEIVED", "CONSTRUCTION", "PRODUCTION", "SCHEDULED"):
        _order(status=status)
    _order(is_erp_order=False)
    _order(deleted_at="2026-12-01 10:00:00")
    _order(doc={"meta": {"draft": True}})
    answer = ask()
    assert sorted(_ids(answer)) == listed
    assert (answer["total_count"], answer["totals"]["shipping_price"]) == (3, 3_000_000)


def test_partner_filter_never_mixes_in_other_money(ask: Any) -> None:
    first, second = _partner("시험협력사 가"), _partner("시험협력사 나")
    mine = _order(10, price=1_000_000, deposit=0, partner=first, channel="NAVER")
    other = _order(10, price=20_000_000, deposit=0, partner=second, channel="NAVER")
    _order(10, price=300_000_000, deposit=0)
    for order_id, amount in ((mine, 11), (other, 2_200)):
        _settle(order_id, settle_expect_amount=Decimal(amount))
    answer = ask(partner_org=str(first), include_naver_settlement=True)
    assert (_ids(answer), answer["total_count"]) == ([mine], 1)
    assert answer["totals"] == {
        "shipping_price": 1_000_000, "deposit": 0, "balance": 1_000_000, "overpaid": 0, "receivable_count": 1,
        "unknown_completion_count": 0,
    }
    assert [(cell["count"], cell["amount"]) for cell in answer["aging_summary"]] == [
        (0, 0), (1, 1_000_000), (0, 0), (0, 0), (0, 0),
    ]
    assert answer["rows"][0]["naver_settlement"]["amount"] == 11


@pytest.mark.parametrize(("period", "shown"), [
    ("all", [31, 30, 8, 7, 0, -1, None]), ("7", [7, 0, -1]), ("30", [30, 8, 7, 0, -1]), ("31", [31]),
])
def test_period_edges(ask: Any, period: str, shown: list[int | None]) -> None:
    for ago in (0, 7, 8, 30, 31, None, -1):
        _order(ago)
    assert [row["elapsed_days"] for row in ask(period=period)["rows"]] == shown


def test_settlement_and_channel_filters(ask: Any) -> None:
    general, naver = _order(issued=True), _order(channel="NAVER")
    voided = {"settlement": {"deductions": [{"amount": -5, "voided_at": "2026-12-01"}]}}
    other = _order(channel="OTHER", doc=voided)
    assert _ids(ask(settlement="issued")) == [general]
    assert _ids(ask(settlement="pending")) == [other, naver]
    assert _ids(ask(channel="일반")) == [general]
    assert _ids(ask(channel="NAVER")) == [naver]
    assert _ids(ask(channel="네이버")) == []


def test_filters_are_combined(ask: Any) -> None:
    wanted = _order(31, channel="NAVER")
    _order(31)
    _order(31, channel="NAVER", issued=True)
    _order(61, channel="NAVER")
    _order(30, channel="NAVER")
    answer = ask(
        period="31", settlement="pending", channel="NAVER", aging="D31_60", date_from="2026-11-15",
        date_to="2026-11-15",
    )
    assert _ids(answer) == [wanted]
    assert answer["filters"] == {
        "period": "31", "settlement": "pending", "channel": "NAVER", "aging": "D31_60",
        "date_from": "2026-11-15", "date_to": "2026-11-15",
    }


def test_day_span_includes_both_ends_and_drops_unknown_days(ask: Any) -> None:
    orders = {ago: _order(ago) for ago in (9, 10, 12, 13)}
    unknown = _order(None)
    broken = _order(completion="2026-02-30")
    answer = ask(date_from=_day(12), date_to=_day(10))
    assert _ids(answer) == [orders[12], orders[10]]
    assert answer["totals"]["unknown_completion_count"] == 0
    everything = ask()
    assert {unknown, broken} <= set(_ids(everything))
    assert everything["total_count"] == 6


def test_answer_without_filters_names_the_defaults(ask: Any) -> None:
    answer = ask()
    assert answer["filters"] == {
        "period": "all", "settlement": "all", "channel": "all", "aging": "", "date_from": None, "date_to": None,
    }
    assert [option["code"] for option in answer["aging_options"]] == AGING_CODES
    assert (answer["rows"], answer["total_count"], answer["total_pages"], answer["page"]) == ([], 0, 1, 1)
    assert answer["as_of"] == "2026-12-16"


# --- 막대 · 합계 · 차례 · 쪽 --------------------------------------------------------------


def test_bars_ignore_the_chosen_bucket_but_follow_other_filters(ask: Any) -> None:
    _order(5, price=100, deposit=0)
    late = _order(40, price=2_000, deposit=0)
    _order(41, price=30_000, deposit=0, channel="NAVER")
    _order(42, price=9, deposit=9)
    bars = [("LE7", "7일 이하", 1, 100), ("D8_30", "8~30일", 0, 0), ("D31_60", "31~60일", 2, 32_000),
            ("D61_90", "61~90일", 0, 0), ("D91_PLUS", "91일 이상", 0, 0)]
    for aging in ("", "LE7", "D61_90"):
        assert [tuple(bar.values()) for bar in ask(aging=aging)["aging_summary"]] == bars
    narrowed = ask(aging="D31_60", channel="일반")
    assert (_ids(narrowed), narrowed["totals"]["balance"]) == ([late], 2_000)
    assert [bar["count"] for bar in narrowed["aging_summary"]] == [1, 0, 1, 0, 0]


def test_totals_cover_every_page_and_skip_unknown_money(ask: Any) -> None:
    _order(1, price=1_000, deposit=400)
    _order(2, price=10_000, deposit=30_000)
    _order(None, price=None, deposit=5)
    _order(4, price=500_000, deposit=0, paid=True)
    for page in (1, 2, 4):
        assert ask(page=page, per_page=1)["totals"] == {
            "shipping_price": 511_000, "deposit": 30_405, "balance": 600, "overpaid": 20_000,
            "receivable_count": 1, "unknown_completion_count": 1,
        }


def test_unpaid_sum_adds_only_the_orders_still_owing(ask: Any) -> None:
    _order(1, price=1_000, deposit=400)
    _order(None, price=70_000, deposit=0)
    _order(4, price=500_000, deposit=0, paid=True)
    answer = ask()
    owing = {row["order_id"]: row["balance"] for row in answer["rows"] if row["receivable"]}
    assert sorted(owing.values()) == [600, 70_000]
    assert (answer["totals"]["receivable_count"], answer["totals"]["balance"]) == (2, 70_600)


@pytest.mark.parametrize(("upper", "lower"), [
    pytest.param({"ago": 1}, {"ago": 90, "paid": True}, id="받을 돈이 있으면 위"),
    pytest.param({"ago": None}, {"ago": 90, "paid": True}, id="시공일을 몰라도 받을 돈이 먼저"),
    pytest.param({"ago": 1}, {"ago": None}, id="시공일을 알면 위"),
    pytest.param({"ago": -3}, {"ago": None}, id="앞날이어도 시공일을 알면 위"),
    pytest.param({"ago": 9}, {"ago": 8}, id="오래되었으면 위"),
])
@pytest.mark.parametrize("upper_first", [True, False])
def test_order_of_rows(ask: Any, upper: dict, lower: dict, upper_first: bool) -> None:
    pair = [upper, lower] if upper_first else [lower, upper]
    ids = [_order(**values) for values in pair]
    assert _ids(ask()) == (ids if upper_first else ids[::-1])


@pytest.mark.parametrize("ago", [5, None])
def test_newer_order_comes_first_on_the_same_day(ask: Any, ago: int | None) -> None:
    ids = [_order(ago) for _ in range(3)]
    assert _ids(ask()) == ids[::-1]


@pytest.mark.parametrize(("page", "per_page", "answered", "first", "size"), [
    (1, 60, (1, 60, 2), 61, 60), (2, 60, (2, 60, 2), 1, 1), (3, 60, (2, 60, 2), 1, 1), (0, 60, (1, 60, 2), 61, 60),
    (-1, 60, (1, 60, 2), 61, 60), (1, 61, (1, 60, 2), 61, 60), (1, 0, (1, 60, 2), 61, 60),
    (61, 1, (61, 1, 61), 1, 1), (62, -5, (61, 1, 61), 1, 1), (2, 7, (2, 7, 9), 54, 7),
])
def test_page_edges(ask: Any, page: int, per_page: int, answered: tuple, first: int, size: int) -> None:
    orders = [_seed_order(completion="2026-12-01", commit=False) for _ in range(61)]
    db_session.commit()
    ids = sorted(order.id for order in orders)
    answer = ask(page=page, per_page=per_page)
    assert (answer["page"], answer["per_page"], answer["total_pages"]) == answered
    assert (_ids(answer)[0], len(answer["rows"]), answer["total_count"]) == (ids[first - 1], size, 61)


# --- 주소로 부를 때 ----------------------------------------------------------------------


@pytest.mark.parametrize(("role", "team"), _SETTLE_ALLOWED_ACTORS)
def test_allowed_people_see_the_naver_column(client: Any, role: str, team: str | None) -> None:
    _order(channel="NAVER")
    _login(client, _make_user(role=role, team=team))
    body = client.get(URL).get_json()
    assert (body["success"], body["data"]["channel_settlement_visible"]) == (True, True)
    assert set(body["data"]) == {*ANSWER_KEYS, "channel_settlement_visible"}
    assert body["data"]["rows"][0]["naver_settlement"]["status"] == "UNMATCHED"


@pytest.mark.parametrize(("role", "team"), _SETTLE_DENIED_ACTORS)
def test_other_people_are_refused_before_values_are_checked(client: Any, role: str, team: str | None) -> None:
    _login(client, _make_user(role=role, team=team))
    response = client.get(f"{URL}?period=5")
    if response.status_code == 302:  # 시공팀은 어느 주소로 가도 시공 화면으로 돌려보낸다
        assert team == "CONSTRUCTION"
        return
    assert response.status_code == 403
    assert response.get_json()["error"] == "정산 대시보드 열람 권한이 없습니다."


PERIOD_ERROR = "period 는 all|7|30|31 중 하나여야 합니다: '5'"
SETTLEMENT_ERROR = "settlement 는 all|pending|issued 중 하나여야 합니다: 'none'"
AGING_ERROR = "aging 은 LE7|D8_30|D31_60|D61_90|D91_PLUS 중 하나여야 합니다: 'D1'"


@pytest.mark.parametrize(("query", "message"), [
    ("period=5&settlement=none&aging=D1&date_from=x", PERIOD_ERROR),
    ("settlement=none&aging=D1&date_from=x", SETTLEMENT_ERROR),
    ("aging=D1&date_from=x", AGING_ERROR),
    ("date_from=x", "date_from 은(는) 'YYYY-MM-DD' 형식의 실제 날짜여야 합니다: 'x'"),
    ("date_from=2026-12-01", "date_to 은(는) 'YYYY-MM-DD' 형식의 실제 날짜여야 합니다: None"),
    ("date_to=2026-12-01", "date_from 은(는) 'YYYY-MM-DD' 형식의 실제 날짜여야 합니다: None"),
    ("date_from=2026-12-02&date_to=2026-12-01", "date_from 이 date_to 보다 뒤입니다: 2026-12-02 > 2026-12-01"),
])
def test_wrong_values_are_refused_in_order(client: Any, query: str, message: str) -> None:
    _login(client, _make_user(role="ADMIN"))
    response = client.get(f"{URL}?{query}")
    assert response.status_code == 400
    assert response.get_json()["error"] == message


@pytest.mark.parametrize("query", [
    "period=%20&settlement=&channel=%20&aging=&date_from=&date_to=%20&page=abc", "page=0", "channel=%20NAVER%20",
])
def test_blank_values_mean_no_filter(client: Any, query: str) -> None:
    order_id = _order(channel="NAVER")
    _login(client, _make_user(role="ADMIN"))
    data = client.get(f"{URL}?{query}").get_json()["data"]
    assert (_ids(data), data["page"], data["filters"]["aging"], data["filters"]["date_to"]) == ([order_id], 1, "", None)


def test_address_can_narrow_to_a_partner_and_a_page(client: Any) -> None:
    partner = _partner("시험협력사 가")
    ids = [_order(partner=partner) for _ in range(61)]
    _order()
    _login(client, _make_user(role="ADMIN"))
    data = client.get(f"{URL}?partner_org={partner}&page=2").get_json()["data"]
    assert (_ids(data), data["total_count"]) == ([ids[0]], 61)


@pytest.mark.parametrize(("moment", "as_of", "late_days", "code"), [
    ("2026-12-16T14:59:59+00:00", "2026-12-16", 7, "LE7"), ("2026-12-16T15:00:00+00:00", "2026-12-17", 8, "D8_30"),
])
def test_day_changes_at_midnight_in_korea(
    client: Any, at: Any, moment: str, as_of: str, late_days: int, code: str
) -> None:
    _order(completion="2026-12-09")
    _login(client, _make_user(role="ADMIN"))
    at(datetime.datetime.fromisoformat(moment))
    data = client.get(URL).get_json()["data"]
    row = data["rows"][0]
    assert (data["as_of"], row["elapsed_days"], row["aging"]) == (as_of, late_days, code)


def test_reading_the_list_changes_no_order(ask: Any) -> None:
    order_id = _order()
    before = db_session.get(Order, order_id).structured_data
    ask(include_naver_settlement=True)
    assert not db_session.dirty
    db_session.expire_all()
    assert db_session.get(Order, order_id).structured_data == before
