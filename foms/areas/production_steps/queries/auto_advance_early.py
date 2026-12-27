"""시공일이 됐는데 아직 도면이나 컨펌 단계인 주문을 찾는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_steps.schemas.auto_advance_early import (
    DATE_PATTERN,
    EARLY_STAGE_CODES,
)
from models import Order


def early_candidate_ids(db: Any, *, today: datetime.date, days_ahead: int) -> list[int]:
    """도면 · 컨펌 단계 주문 가운데 시공일이 ``today + days_ahead`` 까지인 주문 번호. 지난 날짜도 넣고 번호 순으로 준다."""
    limit = (today + datetime.timedelta(days=days_ahead)).isoformat()
    rows = (
        db.query(Order.id)
        .filter(
            Order.deleted_at.is_(None),
            Order.status != "DELETED",
            Order.is_erp_order.is_(True),
            Order.erp_stage_code.in_(EARLY_STAGE_CODES),
            Order.erp_construction_date.op("~")(DATE_PATTERN),
            Order.erp_construction_date <= limit,
        )
        .order_by(Order.id)
        .all()
    )
    return [int(r[0]) for r in rows]
