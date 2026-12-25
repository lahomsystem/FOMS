"""단계를 건너뛰어 바꾼다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any

from foms.core.auth import log_access
from foms.services.audit_message_display import describe_field_change
from foms.services.orders.audit_order_context import order_audit_context


def _audit_stage_override_status(results: list[dict[str, Any]], user_id: Any) -> None:
    """강제로 단계를 바꿔 달라진 ``status`` 를 감사 줄로 남긴다.

    ``STAGE_OVERRIDE`` 이력에는 앞 단계만 있고 앞 ``status`` 가 없어, 그것만으로는 되돌릴 수 없다.
    커밋은 부르는 쪽 몫이다.

    Args:
        results: :func:`apply_stage_override` 가 준 것에 ``order_id`` · ``order`` 를 더한 목록.
        user_id: 바꾼 사람의 번호.
    """
    for item in results:
        order = item.get("order")
        before = str(item.get("from_status") or "")
        after = str(getattr(order, "status", "") or item.get("to") or "")
        context = order_audit_context(order) if order is not None else {}
        detail = {
            "field": "status", "before": before, "after": after,
            "stage_override": True, "mode": item.get("mode"),
            "reason": item.get("reason"), **context,
        }
        if item.get("as_overlay_kept"):
            detail["as_overlay_kept"] = item["as_overlay_kept"]
        log_access(
            describe_field_change(
                order_id=item["order_id"], field="status", before=before, after=after,
                has_before=True, **context,
            ) + " (단계 강제 변경)",
            user_id,
            auto_commit=False,
            action="ORDER_STATUS_CHANGED", target_type="order",
            target_id=int(item["order_id"]), detail=detail,
        )
