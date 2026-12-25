"""칸 하나를 고친 뒤 따라오는 일(AS 완료일 · 알림 · 캐시)."""

from __future__ import annotations

import uuid
from typing import Any

from flask import current_app, jsonify, session

from foms.api.cs.as_orders import (
    _as_error_response,
    _idempotency_key,
    _invalidate_shipment_asrec_caches,
    _request_hash,
    _scope_hash,
)
from foms.areas.order_field.service.field_values import _as_date_changed, _build_order_update_response
from foms.core.auth import log_access
from foms.services.audit_message_display import describe_field_change
from foms.services.construction.as_board import AsCompleteDenied, require_as_completer
from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.notifications.date_change import date_change_fields
from foms.services.orders.admin_override import record_admin_override_event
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
from foms.services.orders.complete_path_policy import use_cs_complete_response_body
from foms.services.orders.cs_complete_service import complete_order_as_cs
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.order_mutation_policy import user_can
from foms.services.orders.state_axes import read_main_stage
from foms.services.orders.status_constants import is_logistics_board_status
from foms.services.shipment_change_alerts import _dates_to_md
from models import Order


def _bridge_as_completed_date(db, order: Order, user: Any, value: Any, body: dict[str, Any]):
    """AS 완료/완료 취소를 canonical AS cycle command 로 위임한다(STATE-AS-01 브리지).

    AS 대시보드·태블릿 비교화면의 완료 버튼은 이 필드를 generic field_update 로 보낸다.
    generic 경로가 ``order.status``/``workflow.stage`` 를 직접 덮던 main stage 복구
    antipattern 을 없애면서 그 버튼을 살리는 방법은, 이 필드만 canonical command 로
    위임하는 것이다. 타임라인 system 이벤트는 command 와 **같은 tx** 안에서 append 된다
    (별도 commit 금지 — 전이 실패 시 기록만 남는 구멍을 막는다).

    Args:
        db: 요청 세션(commit 은 이 함수 소유). order: 대상 주문. user: actor.
        value: 요청 값(빈 값이면 완료 취소). body: 원본 payload(hash·idempotency 계산용).

    Returns:
        Flask 응답. 형식 오류 400, cycle 계약 위반 409, 성공은 generic 응답과 같은 형태.
    """

    trimmed = str(value or "").strip()
    normalized = _normalize_date_to_yyyymmdd(trimmed) if trimmed else None
    if trimmed and not normalized:
        return jsonify(
            {"success": False, "message": "완료일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}
        ), 400
    structured_data = getattr(order, "structured_data", None) or {}
    before_completed = _normalize_date_to_yyyymmdd(getattr(order, "as_completed_date", None))
    if not _as_date_changed(getattr(order, "as_completed_date", None), normalized):
        # 같은 값 재저장은 무기록 — append-only 타임라인이 중복으로 차면 안 된다.
        return jsonify(_build_order_update_response(order, "as_completed_date", value, structured_data))

    actor_user_id = getattr(user, "id", None)

    def _complete_hook(sd: dict[str, Any]) -> None:
        require_as_completer(sd, user)  # 시공팀은 그 건 AS 기사만(사장님 2026-12-23)
        append_system_log(sd, text="AS 완료")

    try:
        if normalized:
            complete_as_cycle(
                db, order_id=order.id, actor_user_id=actor_user_id,
                note=str(body.get("note") or ""), completed_date=normalized,
                # AS 대시보드는 RECEIVED cycle 을 곧바로 완료 처리한다(별도 시작 버튼 없음).
                allow_from=(AS_RECEIVED, AS_IN_PROGRESS),
                sd_hook=_complete_hook,
                legacy_bridge=True,
                scope_hash=_scope_hash("AS_COMPLETE", order.id),
                request_hash=_request_hash(body), idempotency_key=_idempotency_key(body),
            )
        else:
            open_status = cycle_status(current_cycle(getattr(order, "structured_data", None) or {}))
            if open_status in (AS_RECEIVED, AS_IN_PROGRESS):
                # 이미 열린 cycle 인데 완료일만 남은 드리프트(재접수 후 잔존).
                clear_as_completed_date(
                    db, order_id=order.id, actor_user_id=actor_user_id,
                    sd_hook=lambda sd: append_system_log(sd, text="AS 완료 취소"),
                    legacy_bridge=True,
                    scope_hash=_scope_hash("AS_CLEAR_COMPLETED_DATE", order.id),
                    request_hash=_request_hash(body), idempotency_key=_idempotency_key(body),
                )
            else:
                reopen_as_cycle(
                    db, order_id=order.id, actor_user_id=actor_user_id, reason="AS 완료 취소",
                    sd_hook=lambda sd: append_system_log(sd, text="AS 완료 취소"),
                    legacy_bridge=True,
                    scope_hash=_scope_hash("AS_REOPEN", order.id),
                    request_hash=_request_hash(body), idempotency_key=_idempotency_key(body),
                )
    except AsCompleteDenied as exc:
        db.rollback()
        return jsonify({"success": False, "message": str(exc)}), 403
    except Exception as exc:  # noqa: BLE001 — 계약 위반은 409, 그 외 500 으로 분기
        return _as_error_response(db, exc)

    _as_audit = order_audit_context(order)
    # AUDIT-GAP-01: 완료일은 여기까지 오면 반드시 바뀐 것이다(위 무변경 게이트 통과). 원장은
    # 평면 컬럼이라 점 없는 컬럼명으로 싣고, 헤더 detail 은 같은 change_set 으로 잇는다.
    as_change_set = str(uuid.uuid4())
    as_recorded = record_field_changes(
        db,
        [{
            "path": "as_completed_date",
            "before": before_completed,
            "after": normalized,
            "op": "add" if before_completed is None else ("clear" if normalized is None else "set"),
        }],
        order_id=int(order.id),
        actor_user_id=session.get("user_id"),
        change_set_id=as_change_set,
    )
    _as_detail = {
        "field": "as_completed_date",
        # 무엇을 지웠는지가 없으면 되돌릴 수도 따질 수도 없다(운영 97건이 잃어버린 정보).
        "before": before_completed,
        "after": value,
        **_as_audit,
    }
    if as_recorded:
        _as_detail["change_set"] = as_change_set
    log_access(
        describe_field_change(
            order_id=order.id, field="as_completed_date", before=before_completed,
            after=value, has_before=True, **_as_audit
        ),
        session["user_id"], auto_commit=False,
        action="ORDER_FIELD_UPDATED", target_type="order", target_id=order.id,
        detail=_as_detail,
    )
    db.commit()
    _invalidate_shipment_asrec_caches("field_update:as_completed_date")
    return jsonify(_build_order_update_response(
        order, "as_completed_date", value, getattr(order, "structured_data", None) or {}))


def _team_scope_error(user: Any, field: str, value: Any):
    """담당자·상태 칸은 역할표(§2.1)의 팀만 쓴다 — 경로 전체는 STAFF 전 팀이라 칸별로 본다.

    담당자와 main-stage 상태는 주문 form 이라 영업·CS(``ERP_EDIT``)만, 물류 보드 목표
    상태(설치예정·출고대기 등)는 출고팀도 쓰는 일정 축이라 ``SHIPMENT_EDIT`` 로 본다.
    그 밖의 칸(AS 날짜·지방 체크리스트 등)은 지금처럼 통과시킨다.

    Returns:
        거부면 ``(response, 403)``, 통과면 ``None``.
    """
    if field == "manager_name":
        policy_id = "ERP_EDIT"
    elif field == "status":
        policy_id = "SHIPMENT_EDIT" if is_logistics_board_status(value) else "ERP_EDIT"
    else:
        return None
    if user_can(policy_id, user):
        return None
    return jsonify({
        "success": False,
        "code": "FORBIDDEN",
        "message": "이 칸을 바꿀 권한이 없는 팀입니다.",
    }), 403


def _complete_order_by_cs_override(
    db: Any,
    order: Order,
    user: Any,
    user_id: Any,
    data: dict[str, Any],
    override: Any,
    punched: list[str],
):
    """완료 주문 쓰기 거절 갈래 — 뚫기가 없으면 409, 있으면 CS 완료 서비스 한 길로 완료하고 감사행까지 쌓는다.

    ``db.commit()`` 은 부르는 쪽이 한다(감사행은 ``auto_commit=False`` 로 같은 트랜잭션에 실린다).
    ``punched`` 는 부르는 쪽 목록을 그 자리에서 늘린다.

    Returns:
        거절 · 실패 응답이면 그 응답, 끝까지 지나갔으면 ``None``(부르는 쪽이 commit 뒤 성공 응답).
    """
    if override is None:
        return jsonify(use_cs_complete_response_body(order, user)), 409
    # 관리자가 뚫어도 완료는 CS 완료 서비스 한 길만 쓴다(C4) — 시공 attempt
    # 봉인·이력이 함께 일어난다. 이 라우트가 status 를 직접 덤는 일은 없다.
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
    # 평소 필드 변경과 같은 감사행을 남긴다 — 강제 진행 건만 원장에서 빠지면
    # 감사 화면이 실제 변경보다 적게 센다(아래 평소 분기와 같은 action·같은 문장).
    complete_audit_context = order_audit_context(order)
    log_access(
        describe_field_change(
            order_id=order.id, field="status", before=old_status_for_complete,
            after=getattr(order, "status", None), has_before=True,
            **complete_audit_context,
        ),
        user_id,
        auto_commit=False,
        action="ORDER_STATUS_CHANGED", target_type="order", target_id=order.id,
        detail={"field": "status", "before": old_status_for_complete,
                "after": getattr(order, "status", None),
                **complete_audit_context},
    )
    return None


def _apply_field_update_change_alerts(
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
    if field in ("measurement_date", "scheduled_date", "construction_type") or field == "address":
        try:
            from foms.services.notifications.drawing_order_change import (
                apply_drawing_order_change_alert,
            )
            drawing_notif, drawing_notif_created = apply_drawing_order_change_alert(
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
        except Exception:
            current_app.logger.warning(
                "drawing order-change alert failed on field_update",
                exc_info=True,
            )
    if prod_cons_change is not None:
        try:
            from foms.services.notifications.production_change import (
                apply_production_change_alert,
            )

            _pc_from, _pc_to = prod_cons_change
            prod_notif, prod_notif_created = apply_production_change_alert(
                db,
                order,
                "construction_date",
                f"{_dates_to_md(_pc_from)} → {_dates_to_md(_pc_to)}",  # 이틀 시공도 날짜를 다 적는다
                **date_change_fields(_pc_from, _pc_to),  # 옮김 · 늘림 · 줄임을 가려 적는다
                actor_user_id=getattr(user, "id", None),
                actor_name=getattr(user, "name", None) or username or "SYSTEM",
            )
        except Exception:
            current_app.logger.warning(
                "production change alert failed on field_update",
                exc_info=True,
            )
    return drawing_notif, drawing_notif_created, prod_notif, prod_notif_created


def _finalize_field_update_alerts(
    db: Any,
    drawing_notif: Any,
    drawing_notif_created: bool,
    prod_notif: Any,
    prod_notif_created: bool,
) -> None:
    """commit 뒤에 도면팀 · 생산팀 변경 알림을 마무리한다(실패는 경고만 남기고 이어 간다)."""
    try:
        from foms.services.notifications.drawing_order_change import (
            finalize_drawing_order_change_alert,
        )
        finalize_drawing_order_change_alert(
            db, drawing_notif, created_new=drawing_notif_created
        )
    except Exception:
        current_app.logger.warning(
            "drawing order-change finalize failed on field_update",
            exc_info=True,
        )
    try:
        from foms.services.notifications.production_change import (
            finalize_production_change_alert,
        )
        finalize_production_change_alert(
            db, prod_notif, created_new=prod_notif_created
        )
    except Exception:
        current_app.logger.warning(
            "production change finalize failed on field_update",
            exc_info=True,
        )


def _invalidate_field_update_caches(order: Order, field: str, status_snapshot: Any) -> None:
    """칸 하나를 고친 뒤 대시보드 · AS 추천 캐시를 비운다(실패는 경고만 남기고 이어 간다)."""
    inv_fields = {
        "as_visit_date",
        "status",
        "address",
        "manager_name",
        "sales_delivery",
        "construction_workers",
        "construction_type",
        # 날짜 필드: 캐시 DTO가 날짜 기준으로 구성되는 대시보드(실측 main_rows
        # order_ids, 출고/시공 버킷, 히스토리)가 있어 편집 시 무효화 필수.
        "measurement_date",
        "scheduled_date",
        "shipping_scheduled_date",
        "completion_date",
    }
    # AS 관련 상태에서의 편집은 status_snapshot 기준으로도 무효화가 걸린다.
    as_context = status_snapshot in ("AS", "AS_RECEIVED", "AS_COMPLETED")
    if field in inv_fields or as_context:
        try:
            from foms.services.common.dashboard_cache import (
                DASHBOARD_FAMILY_CONSTRUCTION,
                DASHBOARD_FAMILY_HISTORY,
                DASHBOARD_FAMILY_MEASUREMENT,
                DASHBOARD_FAMILY_SHIPMENT,
                invalidate_all_dashboard_slice_caches,
                invalidate_order_dashboard_families,
            )
            from foms.services.shipment_as_recommendation_cache import (
                invalidate_shipment_as_recommendation_cache,
            )

            # Tier C(단일 필드): status 변경/AS 문맥은 탭 이동을 유발할 수 있어 broad.
            # 그 외 필드는 orders + 주문 현재 단계 family + 필드가 캐시 DTO에
            # 등장하는 family(extra)만 무효화한다(근거: 각 read-model DTO 정독).
            if field == "status" or as_context:
                invalidate_all_dashboard_slice_caches()
            else:
                extras_by_field = {
                    # 출고 대시보드 DTO(aggregates·AS 추천 행)가 읽는 필드
                    "as_visit_date": (DASHBOARD_FAMILY_SHIPMENT,),
                    "sales_delivery": (DASHBOARD_FAMILY_SHIPMENT,),
                    "construction_workers": (DASHBOARD_FAMILY_SHIPMENT,),
                    # 날짜 필드 → 날짜 기준 DTO를 가진 family
                    "measurement_date": (DASHBOARD_FAMILY_MEASUREMENT,),
                    "scheduled_date": (
                        DASHBOARD_FAMILY_SHIPMENT,
                        DASHBOARD_FAMILY_CONSTRUCTION,
                    ),
                    "shipping_scheduled_date": (DASHBOARD_FAMILY_SHIPMENT,),
                    "completion_date": (DASHBOARD_FAMILY_HISTORY,),
                }
                extra = extras_by_field.get(field, ())
                invalidate_order_dashboard_families(order, extra=extra)
            invalidate_shipment_as_recommendation_cache(reason=f"field_update:{field}")
        except Exception:
            current_app.logger.warning(
                "[AS-REC] post field_update cache invalidate failed",
                exc_info=True,
            )
