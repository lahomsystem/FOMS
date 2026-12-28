"""네이버 정산 탭에 무엇이 들고 무엇이 빠지는지: 기간, 채널, 살펴볼 것, 장부, 동기화 상태."""
from __future__ import annotations

import datetime

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from models import SystemSetting
from tests.domains.test_settlement_aggregation import _money, _seed_order
from tests.support.settlement_channel_seed import (
    TODAY,
    add_case,
    add_commission,
    add_daily,
    add_run,
    ask,  # noqa: F401  pytest 가 이름으로 찾는 준비물이다.
    dashboard_on,
    day,
)


def _items(data: dict, kind: str) -> list[dict]:
    """살펴볼 것 가운데 한 종류만 고른다."""
    return [item for item in data["exceptions"] if item["kind"] == kind]


# --- 기간과 채널 ---


@pytest.mark.parametrize(("days", "status"), [(400, 200), (401, 400)])
def test_period_can_be_400_days_long(ask, client, days, status):
    last = datetime.date(2025, 1, 1) + datetime.timedelta(days=days - 1)
    period = {"from": "2025-01-01", "to": last.isoformat()}
    assert client.get("/api/settlement/channel", query_string=period).status_code == status


def test_period_without_dates_is_30_days_back_to_14_days_ahead(ask, client):
    today = get_today_kst()
    found = client.get("/api/settlement/channel").get_json()["data"]["range"]
    assert found["from"] == (today - datetime.timedelta(days=30)).isoformat()
    assert found["to"] == (today + datetime.timedelta(days=14)).isoformat()


def _add_edges(add) -> None:
    """첫날 1, 끝날 2 만 3월 것이다. 앞날 4, 다음 날 8, 다른 채널 16 은 빠져야 한다."""
    for when, amount in (("03-01", 1), ("03-31", 2), ("02-28", 4), ("04-01", 8)):
        add(when, amount)
    add("03-10", 16, channel="OTHER")


def test_daily_rows_follow_period_and_channel(ask):
    _add_edges(add_daily)
    assert ask()["kpi"]["expected_amount"] == 3


@pytest.mark.parametrize(
    ("add", "read"),
    [
        (add_case, lambda data: data["reconcile"]["case_total"]),
        (add_commission, lambda data: data["commission"]["total"]),
    ],
    ids=["건별", "수수료"],
)
def test_rows_follow_period_and_channel(ask, add, read):
    """예정일이 비어 있는 32 는 조회일이 3월이라 들고, 64 는 조회일이 4월이라 빠진다."""
    _add_edges(add)
    add(None, 32, search="03-15")
    add(None, 64, search="04-15")
    assert read(ask()) == 35


# --- 살펴볼 것 ---


def test_released_limit_is_listed_and_future_age_is_negative(app):
    """풀린 한도(+30)도 알리고, 사흘 뒤 일은 -3일로 적는다. 정산액 0 은 음수 정산이 아니다."""
    add_daily("03-14", 0, settlement_limit_amount=30)
    data = dashboard_on(TODAY, "03-01", "03-31")
    assert [(item["amount"], item["age_days"]) for item in _items(data, "LIMIT")] == [(30, -3)]
    assert data["exception_totals"]["NEGATIVE"] == 0


def test_holdback_item_keeps_its_sign(ask):
    add_daily("03-05", pay_holdback_amount=-20)
    assert [item["amount"] for item in _items(ask(), "HOLDBACK")] == [-20]


@pytest.mark.parametrize(("link_id", "kind"), [(None, "UNLINKED"), (7, "UNMATCHED")])
def test_unmatched_item_shows_expected_amount_and_search_day(ask, link_id, kind):
    """결제액 100 이 아니라 받을 돈 90 을 보이고, 예정일이 없으면 조회일을 적는다."""
    unmatched = {"match_status": "UNMATCHED", "link_id": link_id}
    add_case(None, 100, search="03-05", settle_expect_amount=90, **unmatched)
    found = [(item["amount"], item["date"]) for item in _items(ask(), kind)]
    assert found == [(90, "2026-03-05")]


def test_unmatched_items_come_latest_first(ask):
    for when in ("03-02", "03-09", "03-05"):
        add_case(when, 10, match_status="UNMATCHED")
    dates = [item["date"] for item in _items(ask(), "UNLINKED")]
    assert dates == ["2026-03-09", "2026-03-05", "2026-03-02"]


def test_changed_amounts_skip_broken_entries(ask):
    """모양이 깨진 값은 건너뛰고, 숫자가 아닌 금액은 0 으로 본다: 0 - 100 = -100."""
    change = {"date": "2026-03-05", "old_total": 100, "new_total": "없음"}
    add_run("SUCCESS", stats={"retro_changes": ["깨진 값", None, change]})
    assert [item["amount"] for item in _items(ask(), "RETRO")] == [-100]


def test_failed_run_without_reason_says_unknown(ask):
    add_run("FAILED", error="  ")
    labels = [item["label"] for item in _items(ask(), "SYNC_FAILED")]
    assert labels == ["동기화 실패: 사유 미상"]


def test_last_run_is_the_latest_started_one(ask):
    """나중에 적힌 실행이라도 먼저 시작했으면 마지막 실행이 아니다."""
    add_run("FAILED", hours_ago=1, error="시험 실패")
    add_run("SUCCESS", hours_ago=5)
    assert ask()["exception_totals"]["SYNC_FAILED"] == 1


def test_list_is_cut_at_50_but_count_is_not(ask):
    for _number in range(51):
        add_daily("03-05", settlement_limit_amount=-1)
    data = ask()
    assert (len(_items(data, "LIMIT")), data["exception_totals"]["LIMIT"]) == (50, 51)


@pytest.mark.parametrize(
    ("price", "paid", "shown"),
    [
        (1000, 1000, []),
        (1000, 1000.5, [(1000.5, 1000)]),
        (1000, None, [(None, 1000)]),
        (None, 0, [(0, None)]),
    ],
    ids=["같음", "50전 다름", "정산액 없음", "출고가 없음"],
)
def test_order_is_listed_unless_both_amounts_exist_and_match(ask, price, paid, shown):
    order = _seed_order(sd=_money(price), customer_name="시험손님가")
    add_case("03-05", paid, match_status="MATCHED", foms_order_id=order.id)
    refs = [item["ref"] for item in _items(ask(), "AMOUNT_DIFF")]
    assert [(ref["pay_settle_total"], ref["shipping_price"]) for ref in refs] == shown


@pytest.mark.parametrize("status", ["UNMATCHED", "NA"])
def test_only_matched_rows_bring_an_order_in(ask, status):
    order = _seed_order(sd=_money(1000), customer_name="시험손님가")
    add_case("03-05", 1, match_status=status, foms_order_id=order.id)
    assert _items(ask(), "AMOUNT_DIFF") == []


# --- 장부 ---


@pytest.mark.parametrize(
    ("add", "kind", "column"),
    [
        (add_case, "case", "settle_expect_amount"),
        (add_commission, "commission", "commission_amount"),
    ],
)
def test_ledger_follows_period_and_channel(ask, add, kind, column):
    """날짜는 늦은 것부터 묶고, 취소는 음수로 더한다: 2 + 1 - 5 = -2."""
    def _row(when, amount, **values):
        # 수수료 상세는 두 번째 자리가 곧 장부의 금액이고, 건별은 받을 돈 칸이 따로 있다.
        add(when, amount, **({column: amount} if kind == "case" else {}), **values)

    _add_edges(_row)
    _row("03-05", -5)
    ledger = ask(ledger=kind)["ledger"]
    assert [(group["date"], group["amount"]) for group in ledger["groups"]] == [
        ("2026-03-31", 2), ("2026-03-05", -5), ("2026-03-01", 1),
    ]
    assert (ledger["totals"]["count"], ledger["totals"]["amount"]) == (3, -2)


def test_ledger_day_without_amounts_is_zero(ask):
    add_case("03-05")
    assert [group["amount"] for group in ask()["ledger"]["groups"]] == [0]


def test_ledger_rows_of_a_day_come_newest_first_with_order_number(ask):
    for name, order_id in (("상품가", 11), ("상품나", 12)):
        add_case("03-05", 1, product_order_id=name, foms_order_id=order_id)
    rows = ask()["ledger"]["rows"]
    assert [(row["product_order_id"], row["foms_order_id"]) for row in rows] == [
        ("상품나", 12), ("상품가", 11),
    ]


def test_ledger_counts_rows_moved_out_by_the_chosen_day(ask):
    """정산 완료일로 보면 앞뒤 달로 간 두 줄은 옮겨 간 것, 날짜가 빈 한 줄은 빠진 것이다."""
    for complete in ("04-02", "02-27", "03-20", None):
        add_case("03-15", 1, settle_complete_date=day(complete) if complete else None)
    ledger = ask(basis="complete")["ledger"]
    assert ledger["totals"]["count"] == 1
    assert (ledger["axis"]["shifted_out"], ledger["axis"]["excluded"]) == (2, 1)


@pytest.mark.parametrize(("size", "used"), [(-5, 1), (0, 60)])
def test_ledger_page_size_is_never_below_one(ask, size, used):
    """음수는 한 줄로 보고, 0 은 안 적은 것과 같아서 기본값 60 을 쓴다."""
    add_case("03-05", 1)
    assert ask(per_page=size)["ledger"]["pagination"]["per_page"] == used


# --- 동기화 상태 ---


def _hours_ago(hours: int) -> str:
    return (now_utc_naive() - datetime.timedelta(hours=hours)).isoformat()


def _seoul_hours_ago(hours: int) -> str:
    """같은 순간을 한국 시각으로 적은 글. 뒤에 +09:00 이 붙는다."""
    seoul = datetime.timezone(datetime.timedelta(hours=9))
    moment = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=hours)
    return moment.astimezone(seoul).isoformat()


@pytest.mark.parametrize(
    ("state", "stale", "failed", "never"),
    [
        ({"last_run_at": "가", "last_ok_at": _seoul_hours_ago(30)}, True, False, False),
        ({"last_run_at": "가", "last_ok_at": _seoul_hours_ago(26)}, False, False, False),
        ({"last_run_at": "가", "last_ok_at": _hours_ago(27)}, False, False, False),
        ({"last_run_at": "가", "last_ok_at": "읽을 수 없음"}, True, False, False),
        ({"last_run_at": "가", "last_status": "SUCCESS"}, True, False, False),
        ({"last_status": "FAILED"}, False, False, True),
        ({"last_run_at": "가", "status": "FAILED"}, False, True, False),
    ],
    ids=["한국 시각 30시간", "한국 시각 26시간", "27시간", "못 읽는 시각", "성공 시각 없음",
         "돈 적 없음", "옛 상태 칸"],
)
def test_sync_state_tells_old_failed_and_never_apart(ask, state, stale, failed, never):
    db_session.add(SystemSetting(setting_key="naver_settle_sync_state", setting_value=state))
    db_session.commit()
    sync = ask()["sync"]
    assert (sync["stale"], sync["failed"], sync["never"]) == (stale, failed, never)
