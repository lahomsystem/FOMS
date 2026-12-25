"""PC 목록에 아직 시공 단계가 아닌 집의 바라는 날을 붙인다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from sqlalchemy import and_, or_

from foms.areas.construction_home.schemas.stages import DRAWING_WAIT_STAGE_CODES
from foms.services.orders.erp_policy_constants import STAGE_NAME_TO_CODE
from foms.services.partners.schedule_request import clean_date, partner_request_after, wish_day_request
from models import Order, OrderScheduleDate

#: 시공일만 잡히면 PC 목록에 더하는 단계 — 생산 전(도면 대기 · 실측 대기) + 생산.
PC_WAIT_STAGE_CODES: tuple[str, ...] = DRAWING_WAIT_STAGE_CODES + ("생산", STAGE_NAME_TO_CODE["생산"])


def scheduled_wait_ids(query: Any, today: datetime.date) -> list[int]:
    """오늘 이후 시공일이 잡혔거나 오늘 이후 협력사 희망일이 있는 생산 전 · 생산 단계 주문 번호(``query`` 범위 안, 쿼리 1번)."""
    today_iso = today.isoformat()
    yesterday_iso = (today - datetime.timedelta(days=1)).isoformat()
    rows = (
        query.order_by(None)
        .filter(
            Order.erp_stage_code.in_(PC_WAIT_STAGE_CODES),
            or_(
                Order.schedule_dates.any(and_(OrderScheduleDate.kind == "construction",
                                              OrderScheduleDate.date >= today_iso)),
                partner_request_after(yesterday_iso),
            ),
        )
        .with_entities(Order.id)
        .all()
    )
    return sorted({int(r[0]) for r in rows})


def wish_dates_for(orders: Iterable[Any]) -> dict[int, str]:
    """목록 줄 가운데 협력사 희망일로만 날이 있는 집(우리 시공일 없음) → 희망일 — 이미 읽은 주문에서 꺼낸다(쿼리 없음).

    판정은 출고 화면 · 달력과 같은 :func:`wish_day_request`(우리 시공일이 잡히면 시공일이 이긴다).
    """
    out: dict[int, str] = {}
    for order in orders:
        if getattr(order, "partner_org_id", None) is None:
            continue
        req = wish_day_request(order.structured_data, str(order.erp_stage_code or ""))
        day = clean_date((req or {}).get("date"))
        if day:
            out[int(order.id)] = day
    return out


def mark_wish_dates(rows: list[dict], wish: dict[int, str]) -> None:
    """줄 DTO 에 ``wish_date`` 를 단다 — 우리 시공일이 없는 줄만(시공일이 생기면 시공일이 이긴다)."""
    for row in rows:
        if not row.get("construction_date") and row["id"] in wish:
            row["wish_date"] = wish[row["id"]]
