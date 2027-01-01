"""복사해 달라는 요청을 읽고 답한다."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Optional

from foms.areas.order_list.service.copy import OrderCopyError, copy_orders_batch
from foms.core.auth import get_user_by_id, log_access
from foms.core.cache import invalidate_all_dashboard_slice_caches
from foms.core.db import get_db
from foms.services.orders.order_create import OrderCreateError

logger = logging.getLogger("app")  # 운영 기록에 남는 이름을 옛것(current_app.logger)과 같게 둔다


def _valid_order_ids(raw_order_ids) -> list[int]:
    """요청에 담긴 주문 번호를 고른 차례대로 추린다. 같은 번호와 숫자가 아닌 것은 뺀다."""
    valid_ids: list[int] = []
    seen: set[int] = set()
    if not isinstance(raw_order_ids, list):
        return valid_ids
    for raw_order_id in raw_order_ids:
        try:
            order_id = int(raw_order_id)
        except (TypeError, ValueError):
            continue
        if order_id in seen:
            continue
        seen.add(order_id)
        valid_ids.append(order_id)
    return valid_ids


def _requested_owner_user_id(data: dict) -> Optional[int]:
    """요청에 담긴 영업 담당자 번호(``owner_user_id``)를 읽는다.

    직원은 본인이 담당자가 되므로 비워도 된다(None).

    Raises:
        OrderCreateError: 값이 있는데 숫자가 아닐 때.
    """
    raw = data.get("owner_user_id")
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError) as exc:
        raise OrderCreateError("owner_user_id 는 정수여야 합니다.") from exc


def copy_orders_response(read_body: Callable[[], Any], user_id: Any) -> tuple[dict[str, Any], int]:
    """고른 주문을 새 주문으로 복사하고 저장한 뒤 (본문, 상태 번호)를 준다.

    하나라도 복사할 수 없으면 아무것도 저장하지 않는다. 요청 글이 깨져 읽지 못한 것도 여기서 오류로 답한다.
    """
    db = get_db()
    try:
        data = read_body() or {}
        order_ids = _valid_order_ids(data.get("order_ids"))
        if not order_ids:
            return _refused("복사할 주문을 선택하세요."), 400
        actor = get_user_by_id(user_id)
        if actor is None:
            return _refused("로그인이 필요합니다."), 401
        copied = copy_orders_batch(
            db,
            actor=actor,
            order_ids=order_ids,
            requested_owner_user_id=_requested_owner_user_id(data),
        )
        for original_id, new_order in copied:
            log_access(f"주문 #{original_id}를 새 주문 #{new_order.id}로 복사", actor.id, auto_commit=False)
        db.commit()
        _empty_caches()
        orders = [{"original_order_id": original_id, "new_order_id": new_order.id} for original_id, new_order in copied]
        return {"success": True, "copied": len(copied), "orders": orders}, 200
    except (OrderCopyError, OrderCreateError) as exc:
        db.rollback()
        return _refused(str(exc)), exc.status_code
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 기록한 뒤 정한 글로 답한다
        db.rollback()
        logger.error("copy_orders 실패: %s", exc, exc_info=True)
        return _refused("주문을 복사하지 못했습니다. 잠시 뒤 다시 해 주세요."), 500


def _refused(message: str) -> dict[str, Any]:
    """복사하지 못했다는 답."""
    return {"success": False, "message": message}


def _empty_caches() -> None:
    """현황판이 새 주문을 바로 보이게 담아 둔 자료를 비운다. 비우지 못해도 복사한 것은 그대로 저장돼 있다."""
    try:
        invalidate_all_dashboard_slice_caches()
    except Exception as exc:  # noqa: BLE001 — 이미 저장한 뒤라 비우기가 틀어져도 복사했다고 답한다
        logger.warning("copy_orders dashboard cache invalidation failed: %s", exc, exc_info=True)
