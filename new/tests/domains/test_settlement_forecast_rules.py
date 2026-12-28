"""정산 요약의 기간 칸 이름과 예상 · 실제 매출을 숫자로 못박는다."""

from __future__ import annotations

import pytest

from db import db_session
from foms.services.orders.erp_policy_constants import ORDER_SETTLEMENT_ALERT_TARGET_STATUSES
from models import Order
from tests.domains.test_settlement_aggregation import _link_channel, _money, _seed_order
from tests.support.settlement_paths import aggregate_settlement


def _summary(date_from: str, date_to: str, granularity: str) -> dict:
    return aggregate_settlement(db_session, date_from=date_from, date_to=date_to, granularity=granularity)


def _order(price: int | None, day: str, *, finished: bool) -> Order:
    """시공일이 `day` 인 주문. 마치지 않았으면 시공 단계에 둔다."""
    status = ORDER_SETTLEMENT_ALERT_TARGET_STATUSES[0] if finished else "CONSTRUCTION"
    return _seed_order(completion=day, sd=_money(price), status=status, stage=status)


@pytest.mark.parametrize(
    ("date_from", "date_to", "granularity", "labels"),
    [
        # 한 해 안에서는 해를 적지 않고, 한 자리 월 · 일 앞에 0 을 붙이지 않는다.
        ("2026-02-09", "2026-02-10", "day", ["2/9", "2/10"]),
        ("2026-05-01", "2026-05-31", "week", ["5월 1주", "5월 2주", "5월 3주", "5월 4주", "5월 5주"]),
        ("2026-05-01", "2026-06-30", "month", ["5월", "6월"]),
        # 해를 걸치면 주 · 월 칸에는 해를 붙이고 하루 칸에는 붙이지 않는다.
        ("2025-12-31", "2026-01-01", "day", ["12/31", "1/1"]),
        ("2025-12-29", "2026-01-04", "week", ["25년 12월 5주", "26년 1월 1주"]),
        ("2025-12-01", "2026-01-31", "month", ["25년 12월", "26년 1월"]),
    ],
)
def test_period_box_names(app, date_from, date_to, granularity, labels):
    totals = _summary(date_from, date_to, granularity)

    assert [row["label"] for row in totals["buckets"]] == labels
    assert [row["label"] for row in totals["forecast"]["buckets"]] == labels


def test_each_box_splits_expected_and_earned_money(app):
    """예상은 시공일이 잡힌 모든 주문, 실제는 그 가운데 시공을 마친 주문이다."""
    _order(1000, "2026-07-10", finished=True)
    _order(5000, "2026-07-11", finished=False)
    _order(300, "2026-07-12", finished=False)

    boxes = _summary("2026-06-01", "2026-07-31", "month")["forecast"]["buckets"]

    assert [(box["expected"], box["expected_count"], box["actual"], box["actual_count"]) for box in boxes] == [
        (0, 0, 0, 0), (6300, 3, 1000, 1)]


def test_only_orders_without_a_price_are_counted_as_unpriced(app):
    """0원짜리 주문은 값을 아는 주문이다."""
    _order(0, "2026-07-10", finished=False)
    _order(None, "2026-07-11", finished=False)
    _order(700, "2026-07-12", finished=False)

    forecast = _summary("2026-07-01", "2026-07-31", "month")["forecast"]

    assert (forecast["expected_count"], forecast["expected_revenue"]) == (3, 700)
    assert forecast["expected_unpriced_count"] == 1


def test_naver_share_separates_expected_and_earned(app):
    for number, (price, finished) in enumerate([(1000, True), (2000, False), (4000, False)]):
        _link_channel(_order(price, "2026-07-10", finished=finished), external_id=f"G5F-{number}")

    own_brand = _summary("2026-07-01", "2026-07-31", "month")["brand_channels"][1]

    assert (own_brand["naver_expected_revenue"], own_brand["naver_expected_count"]) == (7000, 3)
    assert (own_brand["naver_actual_revenue"], own_brand["naver_actual_count"]) == (1000, 1)
