"""시공일이 다가와 밤에 시공 대기로 넘길 생산 단계 주문을 찾는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.date_groups import split_groups
from foms.areas.production_steps.schemas.auto_advance import (
    DATE_PATTERN,
    PRODUCTION_STAGE_CODES,
    logger,
)
from foms.services.erp_display import _ensure_dict
from models import Order


def candidate_ids(db: Any, *, today: datetime.date, days_ahead: int) -> list[int]:
    """생산 단계 주문 가운데 시공일이 ``today + days_ahead`` 까지인 주문 번호. 지난 날짜도 넣고 번호 순으로 준다.

    제품마다 시공일이 다른 주문은 주문에 적힌 날보다 이른 제품이 있을 수 있어, 제품 날짜로 한 번 더 찾는다.
    """
    limit = (today + datetime.timedelta(days=days_ahead)).isoformat()
    base = (
        Order.deleted_at.is_(None),
        Order.status != "DELETED",
        Order.is_erp_order.is_(True),
        Order.erp_stage_code.in_(PRODUCTION_STAGE_CODES),
    )
    rows = (
        db.query(Order.id)
        .filter(*base, Order.erp_construction_date.op("~")(DATE_PATTERN), Order.erp_construction_date <= limit)
        .order_by(Order.id)
        .all()
    )
    ids = {int(r[0]) for r in rows}
    try:
        rows = db.query(Order.id, Order.structured_data, Order.is_regional, Order.shipping_scheduled_date)
        for oid, sd, regional, loading in rows.filter(*base).order_by(Order.id).all():
            if int(oid) in ids:
                continue
            groups = split_groups(_ensure_dict(sd), regional=regional, loading_date=loading)
            if groups and groups[0].day <= limit:
                ids.add(int(oid))
    except Exception:  # noqa: BLE001 — 제품 날짜를 읽다 오류가 나도 주문 날짜로 찾은 주문은 넘긴다.
        logger.exception("[PRODUCTION] auto-advance split candidates failed limit=%s", limit)
        db.rollback()
    return sorted(ids)
