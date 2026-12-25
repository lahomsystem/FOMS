"""auto_advance.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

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
    """생산 단계 ERP 주문 중 시공일이 ``today + days_ahead`` 이하인 주문 id(지난 날짜 포함, id 순).

    날짜 나눔 주문(설계서 2026-12-17 §6-1)은 주문 칸 첫 날보다 이른 제품 날이 있을 수 있어, 생산 단계 ERP 주문을 한 번 더 읽어
    :func:`split_groups`(지방 상차일 주문은 한 덩어리)로 거른다(밤에 한 번이라 화면 성능과 무관). 스위치가 꺼졌으면 늘 빈 목록이라 옛 결과와 같다.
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
            groups = split_groups(_ensure_dict(sd), regional=regional, loading_date=loading)  # 지방 상차일 = 한 덩어리
            if groups and groups[0].day <= limit:
                ids.add(int(oid))
    except Exception:  # 날짜 나눔 후보 읽기가 깨져도 주문 칸 날짜로 고른 주문은 그대로 넘긴다
        logger.exception("[PRODUCTION] auto-advance split candidates failed limit=%s", limit)
        db.rollback()
    return sorted(ids)
