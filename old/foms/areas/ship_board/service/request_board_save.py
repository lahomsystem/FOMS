"""시공일을 정하거나 바꾸거나 협력사 희망으로 되돌려 저장한다."""

from __future__ import annotations

from typing import Any

from foms.core.auth import log_access
from foms.services.audit_message_display import describe_field_change
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.orders.construction_schedule import (
    confirm_partner_request,
    one_day_move_applies,
    revert_to_partner_request,
    validate_schedule_input,
    write_construction_schedule,
)
from foms.services.orders.revision import lock_order_row


class OrderNotFound(Exception):
    """주문이 없거나 지워졌거나, 협력사 주문만 받는 주소에 우리 주문이 왔다."""


def _locked_order(db, order_id: int, *, partner_only: bool) -> Any:
    """고칠 주문을 잠가서 읽는다."""
    order = lock_order_row(db, order_id)
    if order is None or getattr(order, "deleted_at", None) is not None:
        raise OrderNotFound
    if partner_only and not getattr(order, "partner_org_id", None):
        raise OrderNotFound
    return order


def _write(db, order: Any, user: Any, body: dict[str, Any], *, partner_only: bool, revert: bool) -> Any:
    """되돌리기 · 협력사 희망 확정 · 시공일 정하기 가운데 맞는 것으로 쓴다."""
    if revert:
        return revert_to_partner_request(db, order, user)
    if partner_only:
        return confirm_partner_request(db, order, user, date=body.get("date"), time=body.get("time"))
    date, time = validate_schedule_input(body.get("date"), body.get("time"))
    # from_date: 시공일이 둘 이상인 주문에서 화면이 고른 옮길 날(스위치가 꺼져 있으면 무시된다).
    # 날짜만 보낸 화면(영업 '내 할 일')이 적어 둔 시공시간을 지우지 않게, time 칸이 없으면 그대로 둔다.
    return write_construction_schedule(db, order, user, date=date, time=time,
                                       keep_existing_time="time" not in body,
                                       from_date=body.get("from_date"))


def _log_change(order: Any, user: Any, result: Any, source: str) -> None:
    """누가 시공일을 무엇에서 무엇으로 바꿨는지 남긴다. 커밋은 저장과 함께 한다."""
    context = order_audit_context(order)
    log_access(
        describe_field_change(order_id=order.id, field="scheduled_date", before=result.before_date,
                              after=result.date, has_before=True, **context),
        getattr(user, "id", None),
        auto_commit=False,
        action="ORDER_FIELD_UPDATED", target_type="order", target_id=int(order.id),
        detail={"field": "scheduled_date", "before": result.before_date, "after": result.date,
                "time": result.time, "source": source, "change_set": result.change_set_id,
                "change_count": result.change_count, **context},
    )


def save_schedule(db, order_id: int, user: Any, body: dict[str, Any], source: str, *, partner_only: bool,
                  revert: bool) -> tuple[Any, Any, str]:
    """시공일을 쓰고 기록을 남긴 뒤 커밋한다. 오류가 나면 부르는 쪽이 되감는다.

    Returns:
        ``(주문, 쓴 결과, 협력사 희망일)``. 희망일이 없으면 ''.
    """
    order = _locked_order(db, order_id, partner_only=partner_only)
    result = _write(db, order, user, body, partner_only=partner_only, revert=revert)
    hope = ((order.structured_data or {}).get("partner_intake") or {}).get("requested_construction") or {}
    _log_change(order, user, result, source)
    db.commit()
    return order, result, str((hope if isinstance(hope, dict) else {}).get("date") or "")


def saved_view(order_id: int, order: Any, result: Any, hope_date: str) -> dict[str, Any]:
    """저장한 뒤 화면이 '어느 날을 옮길까요' 고르기와 달력을 다시 맞추는 데 쓰는 값."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    return {
        "order_id": int(order_id), "date": result.date, "time": result.time,
        "before_date": result.before_date, "moved": bool(hope_date) and hope_date != result.date,
        "change_reason_required": result.reason_required, "change_set": result.change_set_id,
        "from_date": result.from_date, "all_construction_dates": all_construction_dates(sd),
        "split": one_day_move_applies(sd),
    }
