"""단계를 건너뛰어 바꾼다 — DB 를 읽고 쓰는 곳."""

from __future__ import annotations

from typing import Any

from foms.core.auth import log_access
from foms.services.audit_message_display import describe_field_change
from foms.services.orders.audit_order_context import order_audit_context


def _audit_stage_override_status(results: list[dict[str, Any]], user_id: Any) -> None:
    """단계 강제 변경으로 바뀐 status 를 SQL 조회 가능한 감사행으로 남긴다.

    ``STAGE_OVERRIDE`` 이벤트만으로는 ``payload.from`` 이 workflow.stage 라 실제 status
    이전값이 남지 않았다(2026-08-14 사고에서 복구 근거가 부족했던 지점). 호출부의
    ``db.commit()`` 에 함께 실린다(``auto_commit=False``).

    Args:
        results: :func:`apply_stage_override` payload + ``order_id``/``order`` 목록.
        user_id: 행위자 user id.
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
