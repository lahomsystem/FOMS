"""네이버 정산 탭의 돈 셈: 큰 숫자, 막대, 입금 길, 보류, 수수료, 부가세.

금액은 손으로 셈할 수 있게 작게 심었다. 수수료와 보류와 취소는 네이버가 음수로 준다.
"""
from __future__ import annotations

import pytest

from tests.support.settlement_channel_seed import (
    TODAY,
    add_case,
    add_commission,
    add_daily,
    add_vat,
    ask,  # noqa: F401  pytest 가 이름으로 찾는 준비물이다.
    dashboard_on,
    day,
)


@pytest.mark.parametrize(
    ("paid", "expected"), [(100, 0.1), (0, None), (None, None)], ids=["10%", "0원", "빈 값"]
)
def test_commission_rate_is_commission_size_over_paid_amount(ask, paid, expected):
    """수수료율은 정산액(50)이 아니라 결제액으로 나누고, 나눌 돈이 없으면 비운다."""
    add_daily("03-05", 50, pay_settle_amount=paid, commission_settle_amount=-10)
    assert ask()["kpi"]["commission_rate"] == expected


def test_match_rate_is_blank_when_nothing_can_be_matched(ask):
    """배송비처럼 이을 주문이 없는 행만 있으면 0% 가 아니라 빈 값이다."""
    add_case("03-05", 30, match_status="NA")
    kpi = ask()["kpi"]
    assert (kpi["match_rate"], kpi["case_count"]) == (None, 1)


@pytest.mark.parametrize(
    ("method", "filled"),
    [
        ("ACCOUNT", "account"),
        ("account", "account"),
        ("charge_amt", "charge"),
        ("POINT", "unassigned"),
        (None, "unassigned"),
    ],
)
def test_expected_money_is_split_by_method(ask, method, filled):
    """아직 안 들어온 돈은 방법에 맞는 한 칸에만 들어가고, 모르는 방법은 미정이다."""
    add_daily("03-05", 70, settle_method_type=method)
    kpi = ask()["kpi"]
    amounts = {name: kpi[f"expected_{name}_amount"] for name in ("account", "charge", "unassigned")}
    assert amounts == {**dict.fromkeys(amounts, 0), filled: 70}


def test_reconcile_adds_every_case_row_with_its_sign(ask):
    """취소는 빼고 배송비는 더한다: 200 - 50 + 30 = 180, 일별 130 과 50 차이."""
    add_daily("03-05", pay_settle_amount=130)
    add_case("03-05", 200, match_status="MATCHED")
    add_case("03-06", -50, match_status="UNMATCHED")
    add_case("03-06", 30, match_status="NA")
    assert ask()["reconcile"] == {"daily_total": 130, "case_total": 180, "diff": -50}


def test_amounts_below_one_won_are_kept(ask):
    add_daily("03-05", 1000.5, settle_complete_date=day("03-05"))
    assert ask()["kpi"]["settled_amount"] == 1000.5


@pytest.mark.parametrize(
    ("unit", "first", "last", "previous"),
    [
        ("month", "2026-03-01", "2026-03-31", ("2026-02-01", "2026-02-28")),
        ("month", "2026-03-01", "2026-04-30", ("2026-01-01", "2026-02-28")),
        ("month", "2026-03-01", "2026-03-15", ("2026-02-14", "2026-02-28")),
        ("day", "2026-03-01", "2026-03-31", ("2026-01-29", "2026-02-28")),
        ("week", "2026-03-01", "2026-03-31", ("2026-01-29", "2026-02-28")),
    ],
)
def test_previous_period_goes_back_by_months_only_for_full_months(ask, unit, first, last, previous):
    """꽉 찬 달을 월별로 볼 때만 달 수로 물러나고, 나머지는 같은 일수만큼 물러난다."""
    found = ask(**{"from": first, "to": last, "granularity": unit})["range"]["prev"]
    assert (found["from"], found["to"]) == previous


@pytest.mark.parametrize("unit", ["day", "week"])
def test_last_day_of_the_calendar_can_be_asked(ask, unit):
    found = ask(**{"from": "9999-12-31", "to": "9999-12-31", "granularity": unit})["range"]["prev"]
    assert (found["from"], found["to"]) == ("9999-12-30", "9999-12-30")


def test_week_bars_start_on_monday(ask):
    """3월 1일과 8일은 일요일이라 각각 2월 23일, 3월 2일에 시작한 주에 든다."""
    for when, amount in (("03-01", 5), ("03-02", 30), ("03-08", 70)):
        add_daily(when, amount)
    bars = ask(to="2026-03-08", granularity="week")["daily"]
    assert [(bar["date"], bar["settle_amount"]) for bar in bars] == [
        ("2026-02-23", 5), ("2026-03-02", 100),
    ]


def test_no_bars_when_the_period_has_no_settlement(ask):
    add_daily("04-01", 10)
    assert ask()["daily"] == []


def test_bar_holdback_adds_both_kinds(ask):
    """지급 보류 -30 과 한도 보류 -5 를 더해 -35."""
    add_daily("03-01", pay_holdback_amount=-30, settlement_limit_amount=-5)
    assert ask()["daily"][0]["holdback"] == -35


def test_deposits_are_grouped_and_ordered_by_size(ask):
    """같은 길은 묶어 두 건 60, 충전금으로 돌려준 -100 은 크기가 커서 앞에 온다. 0원은 뺀다."""
    for amount in (40, 20, 0):
        add_daily("03-05", amount, settle_method_type="ACCOUNT", account_no="1234")
    add_daily("03-06", -100, settle_method_type="CHARGE_AMT")
    found = ask()["deposit_channels"]
    assert [(item["method"], item["amount"], item["count"]) for item in found] == [
        ("CHARGE_AMT", -100, 1), ("ACCOUNT", 60, 2),
    ]
    assert found[1]["account_no_masked"] == "****1234"


def _side(hold: int, limit: int) -> dict[str, int]:
    return {"pay_holdback": hold, "settlement_limit": limit, "amount": hold + limit}


def test_holdback_keeps_held_and_released_apart(ask):
    """잡힌 돈과 풀린 돈을 섞지 않는다. 잔액은 기간 밖도 더하고 다른 채널은 뺀다."""
    add_daily("03-02", pay_holdback_amount=-20, settlement_limit_amount=-40)
    add_daily("03-03", pay_holdback_amount=5, settlement_limit_amount=15)
    add_daily("01-10", pay_holdback_amount=-1, settlement_limit_amount=8)
    add_daily("03-04", pay_holdback_amount=-1000, settlement_limit_amount=2000, channel="OTHER")
    found = ask()["holdback"]
    assert found["window"] == {
        "held": _side(-20, -40), "released": _side(5, 15), "net": _side(-15, -25),
    }
    balance = {name: found["balance"][name] for name in ("held", "released", "net")}
    assert balance == {
        "held": _side(-21, -40), "released": _side(5, 23), "net": _side(-16, -17),
    }


def test_commission_types_share_and_total(ask):
    """크기 차례로 세우고 비중은 30/40, 10/40 이며, 합계는 부호대로 -20 이다."""
    add_commission("03-05", 10, commission_type="SALE_COMMISSION")
    add_commission("03-05", -30, commission_type="PAY_COMMISSION")
    found = ask()["commission"]
    assert [(item["type"], item["amount"], item["share"]) for item in found["by_type"]] == [
        ("PAY_COMMISSION", -30, 0.75), ("SALE_COMMISSION", 10, 0.25),
    ]
    assert found["total"] == -20


def test_commission_share_is_blank_when_all_are_zero(ask):
    add_commission("03-05", 0, commission_type="PAY_COMMISSION")
    assert [item["share"] for item in ask()["commission"]["by_type"]] == [None]


@pytest.mark.parametrize(("cap", "expected"), [(None, 0), (20, 20)])
def test_interlock_commission_keeps_its_sign(ask, cap, expected):
    """매출 연동 수수료는 음수 그대로, 상한은 적힌 것이 없으면 0 이다."""
    add_case("03-05", selling_interlock_commission_amount=-7)
    add_commission("03-05", -7, maximum_selling_interlock_commission_amount=cap)
    assert ask()["commission"]["max_interlock"] == {"amount": -7, "cap": expected}


def test_vat_stops_at_last_month_and_adds_same_day_rows(app):
    """오늘이 3월 11일이면 2월 말일까지만 보이고, 같은 날의 100 과 -30 은 70 이 된다."""
    add_vat("02-28", 100, shop="가게가")
    add_vat("02-28", -30, shop="가게나")
    add_vat("03-01", 999)
    vat = dashboard_on(TODAY, "02-20", "03-10")["vat"]
    assert vat["available_to"] == "2026-02-28"
    assert [(row["date"], row["total_sales"]) for row in vat["rows"]] == [("2026-02-28", 70)]
    assert vat["total"]["total_sales"] == 70


@pytest.mark.parametrize(
    ("finals", "expected"), [([True, True], True), ([True, False], False), ([], False)]
)
def test_vat_is_final_only_when_every_row_is(app, finals, expected):
    for number, is_final in enumerate(finals):
        add_vat(f"02-1{number}", 10, is_final=is_final)
    assert dashboard_on(TODAY, "02-01", "02-28")["vat"]["final"] is expected
