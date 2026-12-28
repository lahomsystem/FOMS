"""칸 하나를 고친 뒤 따라오는 일(AS 완료일 · 알림 · 캐시)."""

from __future__ import annotations

import logging
import uuid
from typing import Any

from foms.api.cs.as_orders import (
    _as_error_response,
    _idempotency_key,
    _invalidate_shipment_asrec_caches,
    _request_hash,
    _scope_hash,
)
from foms.areas.order_field.service.field_values import as_date_changed, build_order_update_response
from foms.areas.order_rules.service.complete_path import use_cs_complete_response_body
from foms.areas.order_rules.service.cs_complete import complete_order_as_cs
from foms.areas.order_rules.service.display_names import (
    normalize_date_to_yyyymmdd as _normalize_date_to_yyyymmdd,
)
from foms.areas.order_rules.service.field_change_writer import record_field_changes
from foms.areas.order_rules.service.policy_request import user_can
from foms.areas.order_rules.service.state_axes import read_main_stage
from foms.areas.order_rules.service.status_constants import is_logistics_board_status
from foms.areas.order_stage.service.admin_override import record_admin_override_event
from foms.core.auth import log_access
from foms.core.cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_HISTORY,
    DASHBOARD_FAMILY_MEASUREMENT,
    DASHBOARD_FAMILY_SHIPMENT,
    invalidate_all_dashboard_slice_caches,
    invalidate_order_dashboard_families,
)
from foms.services.audit_message_display import describe_field_change
from foms.services.construction.as_board import AsCompleteDenied, require_as_completer
from foms.services.notifications.date_change import date_change_fields
from foms.services.notifications.drawing_order_change import (
    apply_drawing_order_change_alert,
    finalize_drawing_order_change_alert,
)
from foms.services.notifications.production_change import (
    apply_production_change_alert,
    finalize_production_change_alert,
)
from foms.services.orders.as_cycle_service import (
    AS_IN_PROGRESS,
    AS_RECEIVED,
    clear_as_completed_date,
    complete_as_cycle,
    current_cycle,
    cycle_status,
    reopen_as_cycle,
)
from foms.services.orders.as_log import append_system_log
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.revision import RevisionError
from foms.services.shipment_as_recommendation_cache import (
    invalidate_shipment_as_recommendation_cache,
)
from foms.services.shipment_change_alerts import _dates_to_md
from models import Order

Answer = tuple[dict[str, Any], int]

# 옛 코드가 앱 로거로 남기던 기록이다. 운영 기록에 같은 이름으로 남게 그 이름을 쓴다.
logger = logging.getLogger("app")

#: 고치면 대시보드 캐시를 비워야 하는 칸. 날짜 칸은 대시보드가 날짜로 줄을 고르기 때문에 들어 있다.
_CACHE_FIELDS = frozenset({
    "as_visit_date", "status", "address", "manager_name", "sales_delivery", "construction_workers",
    "construction_type", "measurement_date", "scheduled_date", "shipping_scheduled_date", "completion_date",
})
#: 주문이 지금 있는 단계의 대시보드 말고 더 비울 대시보드(그 칸을 읽어 보여 주는 곳).
_EXTRA_FAMILIES_BY_FIELD: dict[str, tuple[str, ...]] = {
    "as_visit_date": (DASHBOARD_FAMILY_SHIPMENT,),
    "sales_delivery": (DASHBOARD_FAMILY_SHIPMENT,),
    "construction_workers": (DASHBOARD_FAMILY_SHIPMENT,),
    "measurement_date": (DASHBOARD_FAMILY_MEASUREMENT,),
    "scheduled_date": (DASHBOARD_FAMILY_SHIPMENT, DASHBOARD_FAMILY_CONSTRUCTION),
    "shipping_scheduled_date": (DASHBOARD_FAMILY_SHIPMENT,),
    "completion_date": (DASHBOARD_FAMILY_HISTORY,),
}
#: 도면팀에 바뀐 것을 알리는 칸.
_DRAWING_ALERT_FIELDS = frozenset({"measurement_date", "scheduled_date", "construction_type", "address"})


def bridge_as_completed_date(db, order: Order, user: Any, value: Any, body: dict[str, Any], user_id: Any) -> Answer:
    """AS 완료일 칸을 AS 건의 완료 · 완료 취소 명령으로 바꿔 처리한다.

    AS 대시보드와 태블릿 비교 화면의 완료 버튼이 이 칸을 보낸다. 값을 바로 쓰면 주문 상태까지
    덮게 되므로 AS 건 명령에 맡긴다. AS 기록의 시스템 줄은 명령과 같은 거래 안에서 붙는다.

    Args:
        db: 요청 세션(커밋은 이 함수가 한다). order: 대상 주문. user: 고치는 사람.
        value: 요청 값(빈 값이면 완료 취소). body: 요청 본문(같은 요청인지 가리는 데 쓴다).
        user_id: 로그인한 사용자 번호(감사 줄과 바뀐 칸 기록에 적는다).

    Returns:
        ``(본문, 상태 번호)``. 날짜 꼴이 틀리면 400, AS 건 규칙에 어긋나면 409.
    """
    trimmed = str(value or "").strip()
    normalized = _normalize_date_to_yyyymmdd(trimmed) if trimmed else None
    if trimmed and not normalized:
        return {"success": False, "message": "완료일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}, 400
    structured_data = getattr(order, "structured_data", None) or {}
    before_completed = _normalize_date_to_yyyymmdd(getattr(order, "as_completed_date", None))
    if not as_date_changed(getattr(order, "as_completed_date", None), normalized):
        # 같은 값을 다시 저장하면 아무것도 남기지 않는다. 덧붙이기만 하는 기록이 겹쳐 쌓이면 안 된다.
        return build_order_update_response(order, "as_completed_date", value, structured_data), 200
    refused = _run_as_cycle_command(db, order, user, normalized, body)
    if refused is not None:
        return refused
    _record_as_completed_change(db, order, before_completed, normalized, value, user_id)
    db.commit()
    _invalidate_shipment_asrec_caches("field_update:as_completed_date")
    return build_order_update_response(
        order, "as_completed_date", value, getattr(order, "structured_data", None) or {}), 200


def _run_as_cycle_command(db, order: Order, user: Any, normalized: str | None, body: dict[str, Any]) -> Answer | None:
    """완료일이 있으면 AS 건을 완료하고, 없으면 완료를 취소한다. 거절되면 그 답을, 지나가면 ``None`` 을 준다."""
    try:
        if normalized:
            _complete_as(db, order, user, normalized, body)
        else:
            _cancel_as_complete(db, order, user, body)
    except AsCompleteDenied as exc:
        db.rollback()
        return {"success": False, "message": str(exc)}, 403
    except (ValueError, RevisionError) as exc:  # AS 건 규칙에 어긋난 거절(409)은 고장으로 적지 않는다
        response, status = _as_error_response(db, exc)
        return response.get_json(), status
    except Exception as exc:  # noqa: BLE001 — 그 밖은 고장이라 기록하고 500 으로 답한다
        db.rollback()
        logging.getLogger("foms.api.cs.as_orders").error("AS command failed", exc_info=True)  # 옛 기록과 같은 이름으로 남긴다
        return {"success": False, "message": str(exc)}, 500
    return None


def _complete_as(db, order: Order, user: Any, normalized: str, body: dict[str, Any]) -> None:
    def _complete_hook(sd: dict[str, Any]) -> None:
        require_as_completer(sd, user)  # 시공팀은 그 건을 맡은 AS 기사만 완료할 수 있다
        append_system_log(sd, text="AS 완료")

    complete_as_cycle(
        db, order_id=order.id, actor_user_id=getattr(user, "id", None),
        note=str(body.get("note") or ""), completed_date=normalized,
        # AS 대시보드에는 시작 버튼이 따로 없어 접수된 건을 곧바로 완료한다.
        allow_from=(AS_RECEIVED, AS_IN_PROGRESS),
        sd_hook=_complete_hook,
        legacy_bridge=True,
        scope_hash=_scope_hash("AS_COMPLETE", order.id),
        request_hash=_request_hash(body), idempotency_key=_idempotency_key(body),
    )


def _cancel_as_complete(db, order: Order, user: Any, body: dict[str, Any]) -> None:
    actor_user_id = getattr(user, "id", None)
    open_status = cycle_status(current_cycle(getattr(order, "structured_data", None) or {}))
    if open_status in (AS_RECEIVED, AS_IN_PROGRESS):
        # 건은 이미 열려 있는데 완료일만 남은 주문이다(다시 접수한 뒤 남은 값).
        clear_as_completed_date(
            db, order_id=order.id, actor_user_id=actor_user_id,
            sd_hook=lambda sd: append_system_log(sd, text="AS 완료 취소"),
            legacy_bridge=True,
            scope_hash=_scope_hash("AS_CLEAR_COMPLETED_DATE", order.id),
            request_hash=_request_hash(body), idempotency_key=_idempotency_key(body),
        )
        return
    reopen_as_cycle(
        db, order_id=order.id, actor_user_id=actor_user_id, reason="AS 완료 취소",
        sd_hook=lambda sd: append_system_log(sd, text="AS 완료 취소"),
        legacy_bridge=True,
        scope_hash=_scope_hash("AS_REOPEN", order.id),
        request_hash=_request_hash(body), idempotency_key=_idempotency_key(body),
    )


def _record_as_completed_change(
    db, order: Order, before_completed: str | None, normalized: str | None, value: Any, user_id: Any,
) -> None:
    """완료일이 바뀐 것을 바뀐 칸 기록과 감사 줄에 남긴다(커밋은 부르는 쪽)."""
    audit_context = order_audit_context(order)
    # 여기까지 왔으면 완료일은 반드시 바뀌었다. 평면 컬럼이라 점 없는 컬럼 이름으로 적고,
    # 감사 줄은 같은 묶음 번호로 잇는다.
    change_set = str(uuid.uuid4())
    recorded = record_field_changes(
        db,
        [{
            "path": "as_completed_date",
            "before": before_completed,
            "after": normalized,
            "op": "add" if before_completed is None else ("clear" if normalized is None else "set"),
        }],
        order_id=int(order.id),
        actor_user_id=user_id,
        change_set_id=change_set,
    )
    detail = {
        "field": "as_completed_date",
        # 무엇을 지웠는지가 없으면 되돌릴 수도 따질 수도 없다.
        "before": before_completed,
        "after": value,
        **audit_context,
    }
    if recorded:
        detail["change_set"] = change_set
    log_access(
        describe_field_change(
            order_id=order.id, field="as_completed_date", before=before_completed,
            after=value, has_before=True, **audit_context
        ),
        user_id, auto_commit=False,
        action="ORDER_FIELD_UPDATED", target_type="order", target_id=order.id,
        detail=detail,
    )


def team_scope_error(user: Any, field: str, value: Any) -> Answer | None:
    """담당자 · 상태 칸은 그 칸을 맡은 팀만 고친다. 이 주소는 직원 모두에게 열려 있어 칸마다 따로 본다.

    담당자와 주문 단계 상태는 주문서의 칸이라 영업 · CS(``ERP_EDIT``)만, 물류 보드의 상태
    (설치예정 · 출고대기 등)는 출고팀도 쓰는 일정이라 ``SHIPMENT_EDIT`` 로 본다.
    그 밖의 칸(AS 날짜 · 지방 체크리스트 등)은 그대로 지나간다.

    Returns:
        거절이면 ``(본문, 403)``, 지나가면 ``None``.
    """
    if field == "manager_name":
        policy_id = "ERP_EDIT"
    elif field == "status":
        policy_id = "SHIPMENT_EDIT" if is_logistics_board_status(value) else "ERP_EDIT"
    else:
        return None
    if user_can(policy_id, user):
        return None
    return {
        "success": False,
        "code": "FORBIDDEN",
        "message": "이 칸을 바꿀 권한이 없는 팀입니다.",
    }, 403


def complete_order_by_cs_override(
    db: Any,
    order: Order,
    user: Any,
    user_id: Any,
    data: dict[str, Any],
    override: Any,
    punched: list[str],
) -> Answer | None:
    """완료 칸을 바로 쓰려는 요청 — 관리자 뚫기가 없으면 409, 있으면 CS 완료와 같은 길로 완료하고 감사 줄까지 쌓는다.

    ``db.commit()`` 은 부르는 쪽이 한다(감사 줄은 ``auto_commit=False`` 로 같은 거래에 실린다).
    ``punched`` 는 부르는 쪽 목록을 그 자리에서 늘린다.

    Returns:
        거절 · 실패면 ``(본문, 상태 번호)``, 끝까지 지나갔으면 ``None``(부르는 쪽이 커밋한 뒤 성공으로 답한다).
    """
    if override is None:
        return use_cs_complete_response_body(order, user), 409
    # 관리자가 뚫어도 완료는 CS 완료와 같은 길만 쓴다. 시공 기록 닫기와 이력이 함께 일어난다.
    from_stage_for_complete = read_main_stage(order)
    old_status_for_complete = getattr(order, "status", None)
    punched.append("USE_CS_COMPLETE")
    failed = complete_order_as_cs(
        db, order, actor_user=user, actor_user_id=getattr(user, "id", None), body=data,
        override=override, punched=punched,
    )
    if failed is not None:
        return failed
    record_admin_override_event(
        db, order, override=override, gates=punched,
        route="orders.update_order_field", axis="MAIN",
        from_value=from_stage_for_complete, to_value="COMPLETED",
    )
    _log_forced_complete(order, user_id, old_status_for_complete)
    return None


def _log_forced_complete(order: Order, user_id: Any, old_status: Any) -> None:
    """뚫고 완료한 주문에도 평소 상태 변경과 같은 감사 줄을 남긴다. 빠지면 감사 화면이 실제보다 적게 센다."""
    audit_context = order_audit_context(order)
    log_access(
        describe_field_change(
            order_id=order.id, field="status", before=old_status,
            after=getattr(order, "status", None), has_before=True,
            **audit_context,
        ),
        user_id,
        auto_commit=False,
        action="ORDER_STATUS_CHANGED", target_type="order", target_id=order.id,
        detail={"field": "status", "before": old_status,
                "after": getattr(order, "status", None),
                **audit_context},
    )


def apply_field_update_change_alerts(
    db: Any,
    order: Order,
    field: str,
    old_sd_snapshot: dict[str, Any],
    structured_data: dict[str, Any],
    old_value: Any,
    user: Any,
    username: Any,
    prod_cons_change: tuple[Any, Any] | None,
):
    """저장 직전 도면팀 · 생산팀 변경 알림을 만든다(실패는 경고만 남기고 이어 간다).

    Returns:
        ``(drawing_notif, drawing_notif_created, prod_notif, prod_notif_created)`` —
        commit 뒤 마무리 호출에 그대로 넘긴다.
    """
    prod_notif = None
    prod_notif_created = False
    drawing_notif = None
    drawing_notif_created = False
    if field in _DRAWING_ALERT_FIELDS:
        try:
            drawing_notif, drawing_notif_created = _drawing_change_alert(
                db, order, field, old_sd_snapshot, structured_data, old_value, user, username)
        except Exception:  # noqa: BLE001 — 알림이 실패해도 저장은 이어 간다
            logger.warning(
                "drawing order-change alert failed on field_update",
                exc_info=True,
            )
    if prod_cons_change is not None:
        try:
            prod_notif, prod_notif_created = _production_date_alert(db, order, prod_cons_change, user, username)
        except Exception:  # noqa: BLE001 — 알림이 실패해도 저장은 이어 간다
            logger.warning(
                "production change alert failed on field_update",
                exc_info=True,
            )
    return drawing_notif, drawing_notif_created, prod_notif, prod_notif_created


def _drawing_change_alert(
    db: Any, order: Order, field: str, old_sd_snapshot: dict[str, Any], structured_data: dict[str, Any],
    old_value: Any, user: Any, username: Any,
):
    return apply_drawing_order_change_alert(
        db,
        order,
        old_sd_snapshot,
        structured_data,
        actor_user_id=getattr(user, "id", None),
        actor_name=getattr(user, "name", None) or username or "SYSTEM",
        old_notes=getattr(order, "notes", None),
        new_notes=getattr(order, "notes", None),
        old_is_regional=getattr(order, "is_regional", None),
        new_is_regional=getattr(order, "is_regional", None),
        old_construction_type=(
            old_value if field == "construction_type" else getattr(order, "construction_type", None)
        ),
        new_construction_type=getattr(order, "construction_type", None),
    )


def _production_date_alert(db: Any, order: Order, prod_cons_change: tuple[Any, Any], user: Any, username: Any):
    moved_from, moved_to = prod_cons_change
    return apply_production_change_alert(
        db,
        order,
        "construction_date",
        f"{_dates_to_md(moved_from)} → {_dates_to_md(moved_to)}",  # 이틀 시공도 날짜를 다 적는다
        **date_change_fields(moved_from, moved_to),  # 옮김 · 늘림 · 줄임을 가려 적는다
        actor_user_id=getattr(user, "id", None),
        actor_name=getattr(user, "name", None) or username or "SYSTEM",
    )


def finalize_field_update_alerts(
    db: Any,
    drawing_notif: Any,
    drawing_notif_created: bool,
    prod_notif: Any,
    prod_notif_created: bool,
) -> None:
    """commit 뒤에 도면팀 · 생산팀 변경 알림을 마무리한다(실패는 경고만 남기고 이어 간다)."""
    try:
        finalize_drawing_order_change_alert(
            db, drawing_notif, created_new=drawing_notif_created
        )
    except Exception:  # noqa: BLE001 — 알림이 실패해도 답은 성공으로 나간다
        logger.warning(
            "drawing order-change finalize failed on field_update",
            exc_info=True,
        )
    try:
        finalize_production_change_alert(
            db, prod_notif, created_new=prod_notif_created
        )
    except Exception:  # noqa: BLE001 — 알림이 실패해도 답은 성공으로 나간다
        logger.warning(
            "production change finalize failed on field_update",
            exc_info=True,
        )


def invalidate_field_update_caches(order: Order, field: str, status_snapshot: Any) -> None:
    """칸 하나를 고친 뒤 대시보드 · AS 추천 캐시를 비운다(실패는 경고만 남기고 이어 간다)."""
    # AS 상태인 주문은 어느 칸을 고쳐도 비운다.
    as_context = status_snapshot in ("AS", "AS_RECEIVED", "AS_COMPLETED")
    if field not in _CACHE_FIELDS and not as_context:
        return
    try:
        # 상태를 바꾸거나 AS 주문이면 탭을 옮겨 갈 수 있어 모두 비운다. 그 밖의 칸은 주문 목록,
        # 주문이 지금 있는 단계, 그 칸을 보여 주는 대시보드만 비운다.
        if field == "status" or as_context:
            invalidate_all_dashboard_slice_caches()
        else:
            invalidate_order_dashboard_families(order, extra=_EXTRA_FAMILIES_BY_FIELD.get(field, ()))
        invalidate_shipment_as_recommendation_cache(reason=f"field_update:{field}")
    except Exception:  # noqa: BLE001 — 캐시를 못 비워도 저장은 이미 끝났다
        logger.warning(
            "[AS-REC] post field_update cache invalidate failed",
            exc_info=True,
        )
