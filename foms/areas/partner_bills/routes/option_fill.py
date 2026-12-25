"""옵션이 빈 주문에 옵션을 채우는 주소."""

from __future__ import annotations

import logging

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.partner_bills.routes.gate import fail as _fail, ok as _ok, staff as _staff
from foms.areas.partner_bills.service.option_fill import fill_options, fill_rows, fill_view
from foms.areas.partner_portal.service.item_options import ItemOptionsError
from foms.core.db import get_db
from models import Order, SecurityLog

logger = logging.getLogger("foms.api.partner_option_fill_staff")


def api_fill_list():
    """옵션 채울 주문 목록."""
    _actor, denied = _staff()
    if denied:
        return denied
    return _ok({"rows": fill_rows(get_db())})


def api_fill_get(order_id: int):
    """한 주문 채우기 화면 값."""
    _actor, denied = _staff()
    if denied:
        return denied
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.partner_org_id.isnot(None)).first()
    if order is None:
        return _fail(404, "주문을 찾을 수 없습니다.")
    try:
        return _ok(fill_view(db, order))
    except ItemOptionsError as exc:
        return _fail(409, str(exc))


def api_fill_save(order_id: int):
    """옵션 채우기 저장 — 생산 뒤 주문은 확정본까지(바로 발행 대기), 그 전은 협력사 도면 확인이 확정한다."""
    actor, denied = _staff()
    if denied:
        return denied
    body = request.get_json(silent=True)
    items = body.get("items") if isinstance(body, dict) else None
    db = get_db()
    exists = db.query(Order.id).filter(Order.id == order_id, Order.active_filter(), Order.partner_org_id.isnot(None)).first()
    if exists is None:
        return _fail(404, "주문을 찾을 수 없습니다.")
    try:
        result = fill_options(db, order_id, items, actor.id)
        order = result.pop("order")
        db.add(SecurityLog(user_id=actor.id, action="PARTNER_OPTIONS_FILLED", target_type="order", target_id=int(order.id),
                           message=f"협력사 주문 옵션을 CS 가 채움: {result['items']}개 품목"
                                   + (" (확정본까지)" if result["confirmed"] else ""),
                           detail={"order_id": order.id, "partner_org_id": order.partner_org_id, **result}))
        db.commit()
    except ItemOptionsError as exc:
        db.rollback()
        return _fail(409, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[PARTNER_OPTION_FILL] 저장 실패 order=%s", order_id)
        return _fail(500, "저장하지 못했습니다. 잠시 뒤 다시 해 주세요.")
    return _ok(result)
