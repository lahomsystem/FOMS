"""휴지통에 간 주문을 목록용 칸에 맞춘다."""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from foms.areas.order_trash.service.soft_delete import soft_delete_order
from foms.core import cache
from foms.services.audit_message_display import describe_field_change
from foms.services.orders.audit_order_context import order_audit_context
from models import Order

logger = logging.getLogger("app")  # 운영 기록에 남는 이름을 옛것(current_app.logger)과 같게 둔다


def soft_delete_with_trash_mirror(
    db: Any,
    *,
    order_id: int,
    actor_user_id: Any,
    reason: Optional[str] = None,
    expected_version: Optional[int] = None,
    bulk: bool = False,
    audit_sink: Optional[Callable[..., Any]] = None,
) -> bool:
    """주문 한 건을 지우고 휴지통 목록이 읽는 상태 칸과 접근 기록까지 맞춘다.

    커밋하지 않는다. 판 번호가 어긋나 난 ``RevisionError`` 는 그대로 올려, 부르는 쪽이 전부 되감게 한다.

    Args:
        db: 이 요청의 세션.
        order_id: 지울 주문 번호.
        actor_user_id: 지우는 사람의 번호.
        reason: 지우는 이유. 관리자가 단계를 강제로 바꾸며 적은 이유가 들어온다.
        expected_version: 화면이 보던 판 번호. 다르면 ``RevisionError`` 가 난다.
        bulk: 여러 건을 한꺼번에 지우는 중인지. 접근 기록에만 적는다.
        audit_sink: 접근 기록을 남기는 함수(``log_access``). None 이면 접근 기록만 빠지고 주문 이벤트는 남는다.

    Returns:
        이번에 지웠으면 True, 이미 지워진 주문이면 False.
    """
    result = soft_delete_order(
        db,
        order_id=order_id,
        actor_user_id=actor_user_id,
        reason=reason,
        expected_version=expected_version,
    )
    order = db.get(Order, order_id)
    _mark_status_deleted(order)
    if audit_sink is not None:
        _write_access_log(audit_sink, order, order_id=order_id, actor_user_id=actor_user_id, bulk=bulk)
    return result is not None  # 이미 지워진 주문이면 None 이 온다


def _mark_status_deleted(order: Any) -> None:
    """상태를 DELETED 로 바꾸고 바꾸기 전 상태를 ``original_status`` 에 남긴다. 휴지통 목록이 이 두 칸을 읽는다."""
    if order is not None and getattr(order, "status", None) != "DELETED":
        order.original_status = order.status or "RECEIVED"
        order.status = "DELETED"


def _write_access_log(
    audit_sink: Callable[..., Any], order: Any, *, order_id: int, actor_user_id: Any, bulk: bool,
) -> None:
    """상태가 무엇에서 DELETED 로 바뀌었는지 접근 기록에 남긴다. 커밋하지 않는다."""
    trash_context = order_audit_context(order)
    previous_status = getattr(order, "original_status", None)
    audit_sink(
        describe_field_change(
            order_id=order_id, field="status", before=previous_status,
            after="DELETED", has_before=True, **trash_context,
        ),
        actor_user_id,
        auto_commit=False,
        action="ORDER_SOFT_DELETED", target_type="order", target_id=order_id,
        detail={"field": "status", "before": previous_status, "after": "DELETED",
                "bulk": bulk, **trash_context},
    )


def invalidate_trash_caches(source: str) -> None:
    """지운 주문이 대시보드에 남지 않게 담아 둔 자료를 비운다. 실패하면 기록만 남긴다.

    비우지 않으면 지운 주문이 실측 날짜별 집계 같은 곳에 길게는 5분 동안 남는다. 반드시 커밋한 뒤에 부른다.

    Args:
        source: 어디서 지웠는지 적는 글.
    """
    try:
        cache.invalidate_dashboard_caches_after_delete_transition(source)
    except Exception:
        logger.warning(
            "post delete dashboard cache invalidate failed", exc_info=True
        )
