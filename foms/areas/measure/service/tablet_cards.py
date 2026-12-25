"""태블릿 왼쪽 목록의 카드마다 단계 색과 남은 날을 정하고, 날짜 구간별 건수를 센다."""

from __future__ import annotations

import datetime

from foms.services.erp_display import _erp_get_stage
from foms.services.erp_mobile_order_display import stage_badge_label, stage_badge_modifier


def _build_tablet_card_view(rows, today_kst) -> tuple:
    """(주문 번호마다의 카드, 구간별 건수)를 준다."""
    cards: dict[int, dict] = {}
    buckets = {"all": 0, "today": 0, "week": 0, "undated": 0}
    for order in rows:
        stage = _erp_get_stage(order, order.structured_data or {})
        days = _days_left(getattr(order, "measurement_date", None), today_kst)
        cards[order.id] = {
            "stage_modifier": stage_badge_modifier(stage),
            "stage_label": stage_badge_label(stage),
            "days": days,
            "completed": bool(
                getattr(order, "measurement_completed", False)
                or getattr(order, "status", "") in ("COMPLETED", "AS_COMPLETED")
            ),
        }
        buckets["all"] += 1
        if days is None:
            buckets["undated"] += 1
            continue
        if days == 0:
            buckets["today"] += 1
        if 0 <= days <= 6:
            buckets["week"] += 1
    return cards, buckets


def _days_left(raw_date, today: datetime.date) -> int | None:
    """첫 실측일까지 남은 날. 날짜로 읽을 수 없으면 None."""
    if not raw_date:
        return None
    try:
        day = datetime.datetime.strptime(str(raw_date).split(",")[0].strip(), "%Y-%m-%d").date()
        return (day - today).days
    except (ValueError, TypeError):
        return None
