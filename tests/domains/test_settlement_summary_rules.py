"""정산 요약이 어떤 주문을 어느 칸에 넣는지 숫자로 못박는다."""

from __future__ import annotations

import datetime

import pytest
import time_machine

from db import db_session
from models import Order, PartnerOrg
from tests.domains.test_settlement_aggregation import _link_channel, _money, _seed_order
from tests.support.session_login import login_new_user
from tests.support.settlement_paths import aggregate_settlement

#: 한국은 2026-07-31 0시 30분, 세계 표준시로는 아직 7월 30일이다.
JUST_AFTER_KOREAN_MIDNIGHT = datetime.datetime(2026, 7, 30, 15, 30, tzinfo=datetime.timezone.utc)
URL = "/api/settlement/aggregates?month_from=2026-07&month_to=2026-07"


def _july(**asked) -> dict:
    """2026년 7월 요약. 앞 기간은 6월이다."""
    return aggregate_settlement(db_session, month_from="2026-07", month_to="2026-07", **asked)


def _finished(price: int | None, *, day: str | None = "2026-07-10", sd: dict | None = None, **order) -> Order:
    """시공을 마친 주문."""
    return _seed_order(completion=day, sd={**_money(price), **(sd or {})}, **order)


def _ongoing(price: int | None, *, stage: str, day: str | None = None, sd: dict | None = None, **order) -> Order:
    """아직 시공을 마치지 않은 주문."""
    return _seed_order(completion=day, sd={**_money(price), **(sd or {})}, status=stage, stage=stage, **order)


def _sales_deduction(amount: int) -> dict:
    return {"settlement": {"deductions": [{"department": "SALES", "amount": -amount}]}}


@time_machine.travel(datetime.datetime(2026, 7, 20, 3, tzinfo=datetime.timezone.utc), tick=False)
def test_only_finished_orders_count_as_earned_money(app):
    """시공 전 주문은 매출 · 받을 돈 · 담당자 · 채널 · 공제 · 앞 기간에 들지 않는다."""
    _finished(1000, sd={"payment": {"deposit": 100}})
    _ongoing(5000, stage="CONSTRUCTION", day="2026-07-11",
             sd={**_sales_deduction(700), "payment": {"cash_receipt": "010-0000-0000"}})
    _ongoing(3000, stage="CONSTRUCTION", day="2026-06-10", sd=_sales_deduction(900))
    _ongoing(4000, stage="CONSTRUCTION")
    _finished(None, day=None)

    totals = _july()

    # 매출은 마친 7월 주문 한 건(1000원, 예약금 100원 → 받을 돈 900원, 시공한 지 10일)뿐이다.
    assert (totals["kpi"]["revenue"], totals["kpi"]["completed_count"]) == (1000, 1)
    assert (totals["kpi"]["receivable_total"], totals["kpi"]["receivable_count"]) == (900, 1)
    assert [(row["manager"], row["revenue"], row["count"]) for row in totals["managers"]] == [("담당자", 1000, 1)]
    assert totals["channels"] == [{"channel": "일반", "revenue": 1000, "count": 1}]
    status = totals["settlement_status"]
    assert (status["issued_count"], status["pending_count"], status["cash_receipt_requested"]) == (0, 1, 0)
    assert [row["count"] for row in status["deductions_by_department"]] == [0, 0, 0, 0, 0]
    assert (totals["prev_totals"]["revenue"], totals["prev_totals"]["deduction_total"]) == (0, 0)
    assert [row["revenue"] for row in totals["prev_buckets"]] == [0]
    assert {row["bucket"]: row["amount"] for row in totals["aging"] if row["count"]} == {"D8_30": 900}
    # 시공일 모름은 마쳤는데 날짜가 없는 주문만 센다. 값이 없는 주문도 한 건이다.
    assert totals["unknown_completion"] == {"count": 1, "amount": 0}


@time_machine.travel(JUST_AFTER_KOREAN_MIDNIGHT, tick=False)
def test_unpaid_age_is_counted_from_the_korean_date(app):
    """한국 날짜로 8일이 지난 주문은 자정 직후에도 '8~30일' 칸이다."""
    _finished(1000, day="2026-07-23")

    aging = _july()["aging"]

    assert {row["bucket"]: row["count"] for row in aging if row["count"]} == {"D8_30": 1}


def test_summary_is_monthly_unless_asked_otherwise(app):
    totals = aggregate_settlement(db_session, month_from="2026-06", month_to="2026-07")

    assert totals["range"]["granularity"] == "month"
    assert [row["key"] for row in totals["buckets"]] == ["2026-06", "2026-07"]


def test_average_price_drops_the_fraction(app):
    for price in (1000, 1001, 1001):
        _finished(price)

    # 3002원 / 3건 = 1000.67원
    assert _july()["kpi"]["avg_shipping_price"] == 1000


def test_collected_money_takes_missing_amounts_as_zero(app):
    """예약금이 없거나 출고가를 모르는 주문이 있어도 받은 돈은 적힌 만큼만 센다."""
    _finished(1000, sd={"payment": {"deposit": 300, "balance_confirmed": True}})
    _finished(None, sd={"payment": {"balance_confirmed": True}})
    _finished(500)

    kpi = _july()["kpi"]

    # 예약금 300원, 다 받았다고 표시한 잔금 700원.
    assert (kpi["collected_deposit"], kpi["collected_balance"], kpi["collected_approx"]) == (300, 700, 1000)


def test_one_won_left_is_still_money_to_collect(app):
    """잔금이 1원만 남아도 받을 돈이다."""
    _finished(1000, sd={"payment": {"deposit": 999}})

    kpi = _july()["kpi"]

    assert (kpi["receivable_total"], kpi["receivable_count"]) == (1, 1)


def test_channels_list_general_first_then_by_name(app):
    """일반 채널이 맨 앞이고 나머지는 글자 차례다. 차례 없는 묶음이 우연히 맞지 않게 채널을 다섯 둔다."""
    for number, channel in enumerate(["SSG", "GMARKET", "COUPANG", "AUCTION", "11ST", None]):
        order = _finished(100)
        if channel:
            _link_channel(order, channel=channel, external_id=f"G5-{number}")

    assert [row["channel"] for row in _july()["channels"]] == ["일반", "11ST", "AUCTION", "COUPANG", "GMARKET", "SSG"]


def test_general_channel_stays_when_it_has_no_orders(app):
    _link_channel(_finished(100), channel="NAVER", external_id="G5-9")

    assert [(row["channel"], row["count"]) for row in _july()["channels"]] == [("일반", 0), ("NAVER", 1)]


def test_managers_are_ranked_by_revenue_then_count_then_name(app):
    for price, manager in [(1000, "가담당"), (500, "나담당"), (500, "나담당"), (200, "라담당"), (200, "다담당")]:
        _finished(price, manager_name=manager)

    assert [(row["manager"], row["revenue"], row["count"]) for row in _july()["managers"]] == [
        ("나담당", 1000, 2), ("가담당", 1000, 1), ("다담당", 200, 1), ("라담당", 200, 1)]


def test_manager_spelled_two_ways_shows_the_usual_spelling(app):
    """많이 적은 꼴을 보여 주고, 수가 같으면 글자 차례로 앞선 꼴을 보여 준다."""
    for price, manager in [(500, "SIHEOM"), (500, "Siheom"), (500, "Siheom"), (100, "Damdang"), (100, "DAMDANG")]:
        _finished(price, manager_name=manager)

    assert [(row["manager"], row["count"]) for row in _july()["managers"]] == [("Siheom", 3), ("DAMDANG", 2)]


def test_deductions_of_an_unlisted_department_are_left_out(app):
    for day, amount in [("2026-07-10", 500), ("2026-06-10", 100)]:
        deductions = [{"department": "SALES", "amount": -amount}, {"department": "UNKNOWN", "amount": -999}]
        _finished(1000, day=day, sd={"settlement": {"deductions": deductions}})

    totals = _july()

    by_department = totals["settlement_status"]["deductions_by_department"]
    assert [(row["department"], row["amount"], row["count"]) for row in by_department if row["count"]] == [
        ("SALES", 500, 1)]
    assert totals["prev_totals"]["deduction_total"] == 100


def test_as_orders_include_blank_marks_and_zero_won_charges(app):
    """AS 표시가 빈 글자여도 AS 주문이고, 0원으로 확정한 비용도 받기로 한 AS 다."""
    _finished(1000, as_axis_status="")
    _finished(1000, sd={"shipment": {"as_billing": {"type": "paid", "confirmed": True, "amount": 0}}})

    status = _july()["settlement_status"]

    assert (status["as_total_count"], status["as_billing_free_count"]) == (2, 1)
    assert (status["as_billing_paid_count"], status["as_billing_paid_amount"]) == (1, 0)


def test_stages_leave_out_finished_and_removed_orders(app):
    _ongoing(100, stage="CS")
    _ongoing(200, stage="CS", deleted_at="2026-07-01 00:00:00")
    _ongoing(300, stage="CS", is_erp_order=False)
    _ongoing(400, stage="COMPLETED")
    _ongoing(500, stage="AS_COMPLETED")

    assert _july()["stages"] == [{"stage": "CS", "label": "CS", "count": 1, "amount": 100}]


def test_stages_follow_the_order_of_work(app):
    """이름표에 있는 단계는 일하는 차례, 없는 단계는 그 뒤에 코드 글자 차례로 낸다."""
    _ongoing(100, stage="ZETA")
    _ongoing(None, stage="ALPHA")
    _ongoing(300, stage="CS")
    _ongoing(400, stage="CONSTRUCTION")
    _ongoing(200, stage="DRAWING")

    assert [(row["stage"], row["label"], row["amount"]) for row in _july()["stages"]] == [
        ("DRAWING", "도면", 200), ("CONSTRUCTION", "시공", 400), ("CS", "CS", 300),
        ("ALPHA", "ALPHA", 0), ("ZETA", "ZETA", 100)]


@pytest.fixture
def partner_orders(app) -> int:
    """협력사 주문과 우리 주문을 마친 것 · 진행 중인 것으로 하나씩 둔다. 협력사 번호를 돌려준다."""
    partner = PartnerOrg(name="시험협력사")
    db_session.add(partner)
    db_session.commit()
    for price, owner in [(1000, partner.id), (2000, None)]:
        _finished(price, commit=False).partner_org_id = owner
        _ongoing(price + 1, stage="DRAWING", commit=False).partner_org_id = owner
    db_session.commit()
    return partner.id


def test_selected_partner_limits_money_and_stages(partner_orders):
    totals = _july(partner_org=str(partner_orders))

    assert (totals["kpi"]["revenue"], totals["kpi"]["receivable_total"]) == (1000, 1000)
    assert [(row["count"], row["amount"]) for row in totals["stages"]] == [(1, 1001)]


@pytest.mark.parametrize("chosen_by", ["address", "cookie"])
def test_address_hands_the_selected_partner_to_the_summary(client, partner_orders, chosen_by):
    login_new_user(client, "g5-admin")
    if chosen_by == "cookie":
        client.set_cookie("foms_partner_org", str(partner_orders))
    query = f"&partner_org={partner_orders}" if chosen_by == "address" else ""

    data = client.get(URL + query).get_json()["data"]

    assert data["kpi"]["revenue"] == 1000


def test_other_teams_are_refused_in_these_words(client, app):
    login_new_user(client, "g5-cs", role="STAFF", team="CS")

    response = client.get(URL)

    assert response.status_code == 403
    assert response.get_json()["error"] == "정산 대시보드 열람 권한이 없습니다."


def test_bad_bucket_size_is_explained(client, app):
    login_new_user(client, "g5-admin")

    response = client.get(URL + "&granularity=year")

    assert response.status_code == 400
    assert response.get_json()["error"] == "granularity 는 day|week|month 중 하나여야 합니다: 'year'"


def test_blanks_around_address_values_are_ignored(client, app):
    login_new_user(client, "g5-admin")

    response = client.get(
        "/api/settlement/aggregates?month_from=%202026-07%20&month_to=2026-07%20&granularity=%20month%20")

    assert response.status_code == 200
    period = response.get_json()["data"]["range"]
    assert (period["month_from"], period["month_to"], period["granularity"]) == ("2026-07", "2026-07", "month")


@pytest.mark.parametrize(("role", "sees"), [("manager", True), ("STAFF", False)])
def test_manager_ranking_is_shown_to_managers_only(client, app, role, sees):
    login_new_user(client, "g5-accounting", role=role, team="ACCOUNTING")

    data = client.get(URL).get_json()["data"]

    assert ("managers" in data, "managers_total" in data) == (sees, sees)
