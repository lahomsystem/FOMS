"""Field update handlers for the legacy orders blueprint."""

from __future__ import annotations

import copy
import uuid
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from typing import Any, Callable

from flask import current_app, jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.web.auth import get_user_by_id, log_access
from foms.services.construction.as_board import AsCompleteDenied, require_as_completer
from foms.services.audit_message_display import describe_field_change
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.status_constants import STATUS, is_logistics_board_status
from foms.api.orders.status_logistics import (
    apply_canonical_logistics,
    close_logistics_or_error,
    completed_logistics_response,
    should_canonicalize_logistics_status,
)
from foms.services.orders.order_mutation_policy import user_can
from foms.services.production.complete_move import production_complete_move_block
from db import get_db
from foms.services.as_content_safety import (
    load_order_structured_data_for_update as _load_order_structured_data_for_update,
)
from foms.services.orders.structured_data_readers import (
    normalize_construction_workers as _normalize_construction_workers_value,
)
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.orders.state_axes import (
    as_overlay_outranks_status_write,
    open_as_outranks_main_status_write,
    read_main_stage,
)
from foms.services.orders.admin_override import (
    GATE_STEPS_INCOMPLETE,
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.order_hold.ask import reason_needed_body
from foms.services.order_hold.gate import HoldStop, needs_reason, pass_hold_on_write
from foms.services.order_hold.settle import stay_on_hold
from foms.services.orders.construction_schedule import move_first_date_for_field
from foms.services.orders.cs_complete_service import complete_order_as_cs
from foms.services.orders.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.services.orders.items_construction_gate import items_gate_blocks_locked, items_open_body
from foms.services.orders.complete_path_policy import (
    rejects_completed_field_write,
    use_cs_complete_response_body,
)
from foms.services.erp_permissions import can_edit_erp
from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.shipment.item_workers import apply_order_workers, is_split, order_names
from foms.services.shipment.separate_install import separate_map
from foms.services.orders.as_assignees import note_assign_on_change
from foms.services.shipment.main_installers import keep_main_on_change
from foms.services.erp_sync_columns import sync_as_axis_after_status_write, sync_erp_flat_columns
from foms.services.error_logging import words_for_screen
from foms.services.orders.as_log import append_system_log
from foms.services.orders.construction_type import normalize_regional_construction_type
from foms.services.orders.manager_names import normalize_manager_party, normalize_name_list
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.revision import bump_mutation_version, lock_order_row
from foms.services.orders.structured_diff import diff_structured
from foms.services.partners.notify import notify_partner_as_visit
from foms.services.notifications.date_change import date_change_fields
from foms.services.shipment_change_alerts import _dates_to_md
from models import Order

ORDER_UPDATE_ALLOWED_FIELDS = [
    "manager_name",
    "scheduled_date",
    "status",
    "shipping_scheduled_date",
    "completion_date",
    "measurement_completed",
    "regional_sales_order_upload",
    "regional_blueprint_sent",
    "regional_order_upload",
    "regional_cargo_sent",
    "regional_construction_info_sent",
    "as_received_date",
    # STATE-AS-01: as_completed_date 의 generic write(order.status/workflow.stage 를
    # AS_COMPLETED 로 덮던 AS main stage 복구 antipattern)는 제거됐다. 다만 AS 대시보드·
    # 태블릿 비교화면의 완료 버튼은 이 필드를 여기로 보내므로(전용 /as/complete 는 UI
    # 호출자 0), 허용은 유지하되 canonical AS cycle command 로 위임한다
    # (:func:`_bridge_as_completed_date`) — 직접 상태 쓰기는 이 파일에 없다.
    "as_completed_date",
    "as_visit_date",
    # AS 방문 가능시간(평일/주말·시간대) — schedule.as_visit.availability (SSOT:
    # foms/services/orders/as_availability.py)
    "as_visit_availability",
    "as_pending",
    "as_blueprint",
    "sales_delivery",
    "measurement_date",
    "regional_memo",
    "construction_type",
    "is_cabinet",
    # cabinet_status·shipping_fee → STORAGE-WRITER-01 typed adapter(storage.py:
    # update_storage_field)로 이관, generic coercion 경로 제거.
    "construction_workers",
]

# as_content/as_content_2 는 쓰기 퇴역(T12) — 신규 AS 기록은 as_log(POST /as/log)만
# 받는다. 두 필드는 legacy 읽기 전용으로 남아 최초 append 때 as_log 로 영구화된다.
STRUCTURED_SYNC_FIELDS = {
    "as_visit_date",
    "as_visit_availability",
    "as_pending",
    "as_blueprint",
    "sales_delivery",
    "construction_workers",
}

# --------------------------------------------------------------------------- #
# AUDIT-GAP-01 — 이 라우트가 바꾸는 값 → 변경 원장(``order_field_changes``) 경로 매핑
#
# 이 화면의 **필드 이름과 원장 경로는 같지 않다.** 예를 들어 ``as_visit_date`` 는
# ``structured_data`` 의 ``schedule.as_visit.date`` 를 쓴다. 필드 이름 그대로 적으면 같은
# 값의 이력이 화면마다 다른 경로로 흩어져 한 축으로 못 읽는다(운영 실측 2026-08-26:
# ``schedule.as_visit.date`` 원장 7행 vs ``ORDER_FIELD_UPDATED`` 보안로그 126행).
#
# | 필드 | 실제 쓰기 대상 | 원장 path | 출처 |
# |---|---|---|---|
# | as_visit_date | sd ``schedule.as_visit.date`` (+ 표시용 인스턴스 속성) | ``schedule.as_visit.date`` | diff_structured |
# | as_pending | sd ``shipment.as_pending`` | ``shipment.as_pending`` | diff_structured |
# | sales_delivery | sd ``shipment.sales_delivery`` | ``shipment.sales_delivery`` | diff_structured |
# | construction_workers | sd ``shipment.construction_workers`` | ``shipment.construction_workers`` | diff_structured |
# | manager_name | 컬럼 + sd ``parties.manager.name`` | sd 경로(비ERP 는 컬럼명) | diff + 평면 폴백 |
# | measurement_date | 컬럼 + sd ``schedule.measurement.date`` | sd 경로(비ERP 는 컬럼명) | diff + 평면 폴백 |
# | scheduled_date | 컬럼 + sd ``schedule.construction.date`` | sd 경로(비ERP 는 컬럼명) | diff + 평면 폴백 |
# | status | 컬럼 + sd ``workflow.stage``(물류 중간상태는 stage 보존) | sd 경로, 없으면 ``status`` | diff + 평면 폴백 |
# | as_completed_date | AS cycle command(컬럼) | ``as_completed_date`` | 브리지 전용 |
# | shipping_scheduled_date · completion_date · as_received_date · regional_memo
#   · construction_type · is_cabinet · measurement_completed · regional_* 5종
#   | 평면 컬럼만 | 같은 이름(점 없음) | ``_ledger_flat_change`` |
# | as_visit_availability | sd ``schedule.as_visit.availability`` | **미기록** | ``SCALAR_PATHS`` 밖(폼 저장이 ``as_visit`` 를 통째로 지우는 선행 결함 때문에 등재 보류 — AUDIT-GAP-01 원장 '범위 밖') |
# | as_blueprint | sd ``shipment.as_blueprint`` | **미기록** | ``SCALAR_PATHS`` 미등재(화이트리스트는 별도 소유) |
# --------------------------------------------------------------------------- #

#: 평면 컬럼을 바꾸는 필드 → 원장 path. 평면 컬럼은 **점 없는 컬럼명**을 쓴다(ORDER-FLAG-01
#: 확정 규약). ``_LEDGER_SD_TWIN`` 에 있는 필드는 같은 저장에서 sd 쌍둥이가 함께 바뀌므로,
#: 그 sd 경로가 diff 에 실렸으면 평면 행을 만들지 않는다 — 한 번의 변경이 경로 2벌로
#: 쪼개지면 감사 화면의 ``path_template`` 필터가 반쪽만 잡는다.
_LEDGER_FLAT_PATHS: dict[str, str] = {
    "status": "status",
    "manager_name": "manager_name",
    "measurement_date": "measurement_date",
    "scheduled_date": "scheduled_date",
    "shipping_scheduled_date": "shipping_scheduled_date",
    "completion_date": "completion_date",
    "as_received_date": "as_received_date",
    "regional_memo": "regional_memo",
    "construction_type": "construction_type",
    "is_cabinet": "is_cabinet",
    "measurement_completed": "measurement_completed",
    "regional_sales_order_upload": "regional_sales_order_upload",
    "regional_blueprint_sent": "regional_blueprint_sent",
    "regional_order_upload": "regional_order_upload",
    "regional_cargo_sent": "regional_cargo_sent",
    "regional_construction_info_sent": "regional_construction_info_sent",
}

#: 같은 저장에서 함께 쓰이는 sd 쌍둥이 경로(중복 억제용). 비ERP 주문은 sd 를 아예 읽지
#: 않으므로 쌍둥이가 없고, 그때만 평면 경로가 유일한 기록이 된다.
_LEDGER_SD_TWIN: dict[str, str] = {
    # ``status`` 는 여기 **없다**(2026-08-26 CEO 판정). ``order.status`` 와 ``workflow.stage``
    # 는 일부러 분리된 두 축이다 — AS 접수 주문은 status 가 AS 로 바뀌어도 workflow.stage 는
    # MEASURE 로 남는다(``stage_override.as_overlay_status`` docstring 이 SSOT). 쌍둥이로
    # 묶어 평면 행을 억제하면 **한 저장에서 함께 바뀐 두 값 중 하나가 통째로 사라진다.**
    "manager_name": "parties.manager.name",
    "measurement_date": "schedule.measurement.date",
    "scheduled_date": "schedule.construction.date",
}

#: ``structured_data`` 에는 없지만 주문 화면이 저장할 때 함께 보내는 평면 컬럼. 여기서 바꾸면 먼저 열어 둔 주문 화면의
#: 값이 옛것이 되므로 주문 번호를 올린다.
_ORDER_FORM_COLUMNS: frozenset[str] = frozenset({"construction_type", "shipping_scheduled_date"})

#: 불리언 컬럼 — ``None`` 과 ``False`` 는 같은 뜻이라 op 는 항상 ``set`` 이다.
_LEDGER_BOOL_FIELDS: frozenset[str] = frozenset({
    "is_cabinet",
    "measurement_completed",
    "regional_sales_order_upload",
    "regional_blueprint_sent",
    "regional_order_upload",
    "regional_cargo_sent",
    "regional_construction_info_sent",
})


def _ledger_text_value(value: Any) -> str | None:
    """평면 컬럼의 원장 비교값(빈값은 ``None`` 으로 접는다).

    컬럼마다 빈값이 ``None`` 이기도 하고 ``''`` 이기도 하다. 둘을 같은 뜻으로 접어야
    빈값→빈값 저장이 가짜 변경으로 기록되지 않는다.

    Args:
        value: 컬럼에서 읽은 원시 값.

    Returns:
        문자열, 또는 빈값이면 ``None``.
    """
    if value is None:
        return None
    text_value = value if isinstance(value, str) else str(value)
    return text_value or None


def _ledger_flat_change(order: Order, field: str, before_raw: Any) -> dict[str, Any] | None:
    """평면 컬럼 1개의 원장 change dict 를 만든다(변경 없으면 ``None``).

    Args:
        order: setattr 이 끝난 주문(현재값 출처).
        field: 요청 필드명.
        before_raw: 쓰기 **전에** 떠 둔 컬럼 값.

    Returns:
        ``{'path','before','after','op'}`` 또는 값이 그대로면 ``None``.
    """
    path = _LEDGER_FLAT_PATHS.get(field)
    if not path:
        return None
    after_raw = getattr(order, field, None)
    if field in _LEDGER_BOOL_FIELDS:
        # 요청 값은 아직 flush 전이라 "true"/1 같은 원시 표현일 수 있다. 컬럼 타입에 기대지
        # 않고 요청 해석과 같은 규칙으로 접는다(bool("false") 가 True 인 함정 회피).
        before_bool = _coerce_bool_value(before_raw) if before_raw is not None else False
        after_bool = _coerce_bool_value(after_raw) if after_raw is not None else False
        if before_bool == after_bool:
            return None
        return {"path": path, "before": before_bool, "after": after_bool, "op": "set"}
    before_text = _ledger_text_value(before_raw)
    after_text = _ledger_text_value(after_raw)
    if before_text == after_text:
        return None
    op = "add" if before_text is None else ("clear" if after_text is None else "set")
    return {"path": path, "before": before_text, "after": after_text, "op": op}


def ensure_path(parent: dict[str, Any], key: str) -> dict[str, Any]:
    """Return a mutable child mapping, creating it when missing."""
    if key not in parent or not isinstance(parent.get(key), dict):
        parent[key] = {}
    child = parent[key]
    if not isinstance(child, dict):
        parent[key] = {}
        child = parent[key]
    return child


def _clear_as_pending_if_both_as_dates_empty(order: Order, structured_data: dict[str, Any]) -> bool:
    """접수일과 schedule.as_visit.date가 모두 비면 미결 플래그를 끈다.

    미결 버튼이 방문일 기준이지만, 접수·방문이 모두 소거되면 AS 접수 화면으로
    원상복구해야 하므로 JSONB 진실값(shipment.as_pending)을 직접 정리한다.
    """
    shipment = structured_data.get("shipment") or {}
    if not isinstance(shipment, dict) or shipment.get("as_pending") is not True:
        return False
    received = getattr(order, "as_received_date", None)
    if str(received or "").strip():
        return False
    schedule = structured_data.get("schedule")
    visit_raw = ""
    if isinstance(schedule, dict):
        visit_block = schedule.get("as_visit")
        if isinstance(visit_block, dict):
            visit_raw = visit_block.get("date")
    if str(visit_raw or "").strip():
        return False
    if str(getattr(order, "as_visit_date", None) or "").strip():
        return False
    ensure_path(structured_data, "shipment")["as_pending"] = False
    return True


def _as_date_changed(old_value: Any, new_value: Any) -> bool:
    """AS 날짜 두 값이 실제로 다른지 판정(표기 차이는 무시, 빈 값끼리는 같음).

    Args:
        old_value: 변경 전 값(컬럼 또는 structured_data 스냅샷).
        new_value: 요청이 보낸 값.

    Returns:
        정규화 후 다르면 True.
    """
    return (_normalize_date_to_yyyymmdd(old_value) or "") != (
        _normalize_date_to_yyyymmdd(new_value) or ""
    )


def _coerce_bool_value(value: Any) -> bool:
    """Interpret form and JSON boolean values consistently."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip().lower() in ("1", "true", "yes", "y", "on")


def _build_order_update_response(
    order: Order,
    field: str,
    fallback_value: Any,
    structured_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the legacy response payload for update_order_field."""
    shipment = (structured_data.get("shipment") or {}) if structured_data else {}
    schedule = (structured_data.get("schedule") or {}) if structured_data else {}
    as_visit = (schedule.get("as_visit") or {}) if isinstance(schedule, dict) else {}

    if field == "as_pending":
        normalized_value = shipment.get("as_pending") is True
    elif field == "as_blueprint":
        normalized_value = shipment.get("as_blueprint") is True
    elif field == "sales_delivery":
        normalized_value = shipment.get("sales_delivery") is True
    elif field == "construction_workers":
        normalized_value = _normalize_construction_workers_value(
            shipment.get("construction_workers")
        )
    elif field == "as_visit_date":
        normalized_value = as_visit.get("date") or ""
    else:
        normalized_value = getattr(order, field, fallback_value)

    status = getattr(order, "status", None)
    status_label = STATUS.get(status, status) if isinstance(status, str) else status
    return {
        "success": True,
        "message": "정보가 업데이트되었습니다.",
        "normalized_value": normalized_value if normalized_value is not None else "",
        "status": status,
        "status_label": status_label,
        "as_completed_date": getattr(order, "as_completed_date", None) or "",
        "as_visit_date": getattr(order, "as_visit_date", None) or "",
        "as_pending": shipment.get("as_pending") is True,
        "as_blueprint": shipment.get("as_blueprint") is True,
        "sales_delivery": shipment.get("sales_delivery") is True,
        "construction_workers": _normalize_construction_workers_value(
            shipment.get("construction_workers")
        ),
    }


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
    from foms.api.cs.as_orders import (
        _as_error_response,
        _idempotency_key,
        _invalidate_shipment_asrec_caches,
        _request_hash,
        _scope_hash,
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


def update_order_field_response(
    *,
    clean_dict_like_name: Callable[[Any], str],
):
    """Update legacy order fields — 요청 본문 · 세션 사용자를 읽어 본체 :func:`update_order_field_from_payload` 에 넘긴다.

    승인 대기 '방문 옮기기(실측)' 실행기도 같은 본체를 부른다(D206 · 설계서 2026-11-14-foms-graft 3.12).
    """
    return update_order_field_from_payload(
        request.get_json() or {}, session.get("user_id"), session.get("username"),
        clean_dict_like_name=clean_dict_like_name,
    )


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


def _ask_before_status_text(db: Any, order: Any, value: Any, user_id: Any) -> Any:
    """전이 엔진을 거치지 않고 상태 글을 쓰기 앞에서 보류를 묻는다. 보류를 풀 수 있어 주문 내용을 읽기 전에 부른다.

    열린 AS 는 본 흐름 목표 status 쓰기를 이긴다(STATE-AS-01) — 단계만 옮기고 AS 표시는 두므로, 남길 AS 글을 돌려준다.
    """
    pass_hold_on_write(db, order, value, user_id)
    return open_as_outranks_main_status_write(order, value)


def update_order_field_from_payload(
    data: Any,
    user_id: Any,
    username: Any,
    *,
    clean_dict_like_name: Callable[[Any], str],
):
    """Update legacy order fields while keeping the ERP Beta sync contract intact.

    떼어 낼 때 바꾼 것은 요청 본문 · 세션 사용자 번호(``session.get`` · ``session[...]``) · 세션 아이디를 인자로
    받은 것뿐이다 — 판정 · 순서 · 글 · 로그 · 커밋 자리는 그대로다. 로그인(장식자)과 앞 문지기(주문 정책 가드)는
    부르는 쪽 몫이다. ``as_completed_date`` 칸은 지금처럼 요청 맥락(세션 · ``Idempotency-Key``)을 쓰는
    :func:`_bridge_as_completed_date` 로 간다 — 지금 길에서만 오는 칸이다(실행기는 ``measurement_date`` 만 넘긴다).

    Args:
        data: 요청 본문 dict(``order_id`` · ``field``/``field_name`` · ``value``/``new_value`` …).
        user_id: 고치는 사용자 번호(지금 길은 ``session['user_id']``).
        username: 고치는 사람 아이디(지금 길은 ``session['username']`` — 알림의 이름 대신 값).
        clean_dict_like_name: 담당자 이름 정리 함수(``foms.services.erp_display.clean_dict_like_name``).

    Returns:
        Flask 답(지금 길이 그대로 돌려준다).
    """
    db = get_db()

    order_id = data.get("order_id")
    field = data["field"] if "field" in data else data.get("field_name")
    value = data["value"] if "value" in data else data.get("new_value")

    # 다른 사람이 저장하는 중이면 끝나기를 기다린다. 먼저 읽으면 그 사람이 적은 것을 옛 문서로 덮어쓴다.
    order = lock_order_row(db, order_id)
    if not order:
        return jsonify({"success": False, "message": "유효하지 않은 주문입니다."}), 404

    status_snapshot = getattr(order, "status", None)

    user = get_user_by_id(user_id) if user_id else None
    if not user:
        return jsonify({"success": False, "message": "로그인이 필요합니다."}), 401

    date_fields = ("measurement_date", "scheduled_date")
    if field in date_fields:
        if not can_edit_erp(user):
            return (
                jsonify(
                    {
                        "success": False,
                        "message": "실측일/시공일 수정 권한이 없습니다. (영업, 라홈, 하우드, CS팀만 가능)",
                    }
                ),
                403,
            )
    elif user.role not in ("ADMIN", "MANAGER", "STAFF"):
        return jsonify({"success": False, "message": "이 작업을 수행할 권한이 없습니다."}), 403

    if field not in ORDER_UPDATE_ALLOWED_FIELDS:
        return (
            jsonify({"success": False, "message": f"허용되지 않은 필드입니다: {field}"}),
            400,
        )

    team_denied = _team_scope_error(user, field, value)
    if team_denied is not None:
        return team_denied

    # ADMIN-OVERRIDE-01 C1: 권한 축 판정을 업무 게이트보다 먼저 돌린다.
    err = admin_override_error(user, data)
    if err is not None:
        # 거부된 뚫기 시도는 주문 이력이 아니라 감사 원장에만 남는다(C7).
        log_admin_override_denied(
            db, order_id=getattr(order, "id", None),
            gate=err[0].get_json().get("code", ""),
            route="orders.update_order_field", user=user,
        )
        return err
    override = resolve_admin_override(user, data)
    # 삭제된 주문은 권한 축이 아니다(C0) — 뚫기 요청이어도 되살리지 않는다.
    # 복구는 휴지통 경로의 일이다.
    if override is not None and getattr(order, "deleted_at", None) is not None:
        return jsonify({"success": False, "code": "NOT_FOUND",
                        "message": "삭제된 주문입니다. 휴지통에서 먼저 복구하세요."}), 404
    # 승격 전 초안의 status 칸 쓰기는 표식만 남은 숨은 주문을 만든다(draft_guard) — 뚫기로도
    # 못 넘는다. 초안 작성 중 다른 칸(담당자·날짜 등) 수정은 그대로 둔다.
    if field == "status" and is_unpromoted_draft(order):
        return jsonify(draft_not_promoted_body(order.id)), 409
    if field == "status" and needs_reason(value):
        return jsonify(reason_needed_body()), 409
    punched: list[str] = []

    # AS 완료/취소는 상태축 전이라 generic 쓰기 경로로 내려보내지 않는다(STATE-AS-01).
    if field == "as_completed_date":
        return _bridge_as_completed_date(db, order, user, value, data)

    # STATE-AS-01: 열린 AS 건이 있으면 물류 축 status 쓰기가 AS 투영을 못 덮는다.
    # 지방 보드 체크리스트 자동 승격이 SCHEDULED/MEASURED 를 쏴서 AS 접수 건이 지방 AS
    # 섹션과 ERP AS 뱃지에서 통째로 사라졌다(2026-09-03 운영 #4796·#4816).
    # 403 이 아니라 무시다 — 실패 배너는 .alert 자동닫힘에 지워져 무음 실패가 되고,
    # 체크리스트 저장 자체는 정상 업무다. 응답에는 실제 저장값(현재 status)을 싣는다.
    if field == "status" and as_overlay_outranks_status_write(order, value):
        return jsonify(_build_order_update_response(
            order, "status", getattr(order, "status", None),
            getattr(order, "structured_data", None) or {},
        ))

    # 남은 제품 문지기(제품마다 '시공 끝' 2단계 7절): 이 칸 쓰기의 세 갈래(엔진 · CS 완료 서비스 ·
    # 엔진 밖 옛 쓰기 ``workflow.stage = value``) 모두 여기서 한 번에 막는다. 뚫기로도 못 넘는다.
    # 행을 잠근 최신 값 · 지금 단계로 판정한다 — 이미 CS · 완료면 쉰다(검수 E2-1 · E2-5).
    if field == "status" and items_gate_blocks_locked(db, order, value):
        return jsonify(items_open_body(order)), 409

    # C-B2: 메인 파이프라인 ERP 주문의 최종 완료는 cs/complete 한 길만 쓴다. 이 우회로는
    # CS quest·보류·AS 게이트를 통째로 건너뛰고 workflow.stage 까지 COMPLETED 로 덮었다.
    # 다른 축은 막지 않는다 — 술어가 value == 'COMPLETED' 에서 먼저 끊기므로 출고 보드
    # (SCHEDULED·MEASURED·SHIPPED_PENDING)·AS 축 저장은 그대로 지나간다. 비ERP 주문,
    # 삭제 축, stage 판독 불가, 이미 완료도 기존 동작을 유지한다.
    # 403 이 아니라 409 다 — 권한 문제가 아니라 경로·상태 충돌이다.
    if field == "status" and rejects_completed_field_write(order, value):
        resp = _complete_order_by_cs_override(db, order, user, user_id, data, override, punched)
        if resp is not None:
            return resp
        db.commit()
        return jsonify(_build_order_update_response(
            order, "status", getattr(order, "status", None),
            getattr(order, "structured_data", None) or {},
        ))

    try:
        if field == "construction_type":
            normalized_construction_type = normalize_regional_construction_type(value)
            if str(value or "").strip() and not normalized_construction_type:
                raise ValueError("시공 구분은 하우드 시공 또는 협력사 시공만 가능합니다.")
            if not getattr(order, "is_regional", False) and normalized_construction_type:
                raise ValueError("비지방 주문에는 지방주문 구분을 저장할 수 없습니다.")
            if getattr(order, "is_regional", False) and not normalized_construction_type:
                raise ValueError("지방주문 구분(하우드/협력사)을 선택해주세요.")
            value = normalized_construction_type or None

        is_erp_order = is_erp_order_record(order)
        # AUDIT-GAP-01: canonical 전이는 아래 old_sd_snapshot 보다 **먼저** workflow.stage 를
        # 바꾼다. 원장 비교의 기준은 요청 진입 시점 값이어야 하므로 status 경로만 미리 떠 둔다
        # (다른 필드는 전이가 없어 old_sd_snapshot 과 같다 — 헛 deepcopy 를 하지 않는다).
        ledger_base_sd: dict[str, Any] | None = (
            copy.deepcopy(getattr(order, "structured_data", None) or {})
            if field == "status" and is_erp_order else None
        )
        status_transitioned = False
        if field == "status" and is_erp_order:
            from foms.services.orders.status_constants import is_logistics_board_status
            from foms.services.orders.stage_override import (
                DEDICATED_COMMAND_MESSAGE,
                OVERRIDE_BLOCK_MESSAGE,
                current_stage_for_order,
                normalize_main_stage,
                requires_dedicated_command,
                requires_privileged_override,
            )

            # 물류 보드 목표 상태(설치예정·완료·AS 등)는 stage-override 가드 제외.
            if not is_logistics_board_status(value):
                if requires_privileged_override(current_stage_for_order(order), value):
                    if override is None:
                        return jsonify(
                            {"success": False, "message": OVERRIDE_BLOCK_MESSAGE}
                        ), 403
                    punched.append("OVERRIDE_BLOCK")
                    record_admin_override_event(
                        db, order, override=override, gates=list(punched),
                        route="orders.update_order_field", axis="MAIN",
                        from_value=current_stage_for_order(order), to_value=value,
                    )
                # Q1(2a-2): 인접 전진 DRAWING→CONFIRM·CONFIRM→PRODUCTION 은 전용 버튼만.
                # 이 파일에는 끝의 공통 기록 흐름이 없어 뚫기 기록을 분기 안에서 바로 남긴다
                # (역행·건너뛰기 분기와 겹치지 않으므로 이중 기록 없음).
                elif requires_dedicated_command(current_stage_for_order(order), value):
                    if override is None:
                        return jsonify({"success": False, "code": "COMMAND_REQUIRED",
                                        "message": DEDICATED_COMMAND_MESSAGE}), 409
                    punched.append("COMMAND_REQUIRED")
                    record_admin_override_event(
                        db, order, override=override, gates=list(punched),
                        route="orders.update_order_field", axis="MAIN",
                        from_value=current_stage_for_order(order), to_value=value,
                    )
                # 생산 → 시공(= 제작 완료)은 [제작 완료] 단추와 같은 규칙 — 검수까지(공정 4칸) 끝나야 한다
                # (2026-11-21). 위 두 분기와 겹치지 않는 인접 전진이라 뚫기 기록도 여기서 한 번만 남긴다.
                elif (steps_blocked := production_complete_move_block(
                        order, current_stage_for_order(order), value)) is not None:
                    if override is None:
                        return jsonify(steps_blocked), 409
                    punched.append(GATE_STEPS_INCOMPLETE)
                    record_admin_override_event(
                        db, order, override=override, gates=list(punched),
                        route="orders.update_order_field", axis="MAIN",
                        from_value=current_stage_for_order(order), to_value=value,
                    )

            # STATE-LEGACY-01: 순수 메인 파이프라인 전이는 canonical 전이 엔진 경유
            # (direct order.status/workflow.stage 배정 없음). 물류/AS/overlay 타깃과 overlay
            # 혼재 주문은 should_canonicalize_main_status 가 False → 아래 legacy 경로 보존.
            from foms.api.orders.status import (
                apply_canonical_main_stage,
                should_canonicalize_main_status,
            )

            # 보드 체크리스트의 물류 값(설계서 2026-12-21-board-logistics-transition): 완료된 주문은 막고
            # (사장님 답 ①), 그 밖에는 상태 칸에 바로 쓰지 않고 정식 전환으로 남긴다(같은 값이면 아무것도 안 함).
            # 본 단계 쓰기 앞에서는 남은 물류 표시를 먼저 닫는다 — 남기면 '설치예정'이 되살아난다.
            blocked = completed_logistics_response(order, value)
            if blocked is not None:
                return blocked
            err = close_logistics_or_error(db, order, value, actor_user_id=getattr(user, "id", None))
            if err is not None:
                return err
            if should_canonicalize_logistics_status(order, value):
                err = apply_canonical_logistics(
                    db, order, value, actor_user_id=getattr(user, "id", None), body=data,
                )
                if err is not None:
                    return err
                status_transitioned = True
            elif should_canonicalize_main_status(order, value):
                err = apply_canonical_main_stage(
                    db, order, normalize_main_stage(value),
                    actor_user_id=getattr(user, "id", None), body=data,
                )
                if err is not None:
                    return err
                status_transitioned = True

        writes_status = field == "status" and not status_transitioned
        as_overlay_kept = _ask_before_status_text(db, order, value, user_id) if writes_status else ""

        structured_data: dict[str, Any] = {}
        structured_changed = False
        old_sd_snapshot: dict[str, Any] = {}
        if is_erp_order or field in STRUCTURED_SYNC_FIELDS:
            structured_data = _load_order_structured_data_for_update(order)
            old_sd_snapshot = copy.deepcopy(structured_data)

        old_value = getattr(order, field, None)
        # AS 타임라인 system 이벤트 문구(있으면 아래에서 1건 append). AS 방문일·완료일의
        # **정본 쓰기 경로가 여기**다 — 전용 /as/schedule·/as/complete 라우트는 UI 호출자가
        # 없어서, 거기에만 배선하면 실사용 타임라인에는 아무 것도 안 남는다.
        as_system_event = ""
        prod_notif = None
        prod_notif_created = False
        _prod_cons_change: tuple[Any, Any] | None = None
        if field == "as_visit_date":
            pass
        elif field in (
            "as_visit_availability",
            "as_pending",
            "as_blueprint",
            "sales_delivery",
            "construction_workers",
        ):
            pass
        else:
            if not status_transitioned and not as_overlay_kept:
                setattr(order, field, value)

        if (
            field == "status"
            and is_erp_order
            and isinstance(structured_data, dict)
            and not status_transitioned
        ):
            from foms.services.orders.status_constants import (
                should_sync_workflow_stage_on_status,
            )

            # SCHEDULED 등 물류 중간상태는 workflow.stage를 오염시키지 않는다.
            if should_sync_workflow_stage_on_status(value):
                workflow = ensure_path(structured_data, "workflow")
                stage_before = workflow.get("stage")
                workflow["stage"] = value
                workflow["stage_updated_at"] = now_utc_naive().isoformat()
                # 생산 밖으로 나가면 도면팀 [수정 시작] 표시도 같은 쓰기에서 지운다(설계서 2026-11-25 · 사장님 답 "둘 다").
                release_on_stage_exit(db, order.id, structured_data, from_stage=stage_before, to_stage=value,
                                      user_id=getattr(user, "id", None), at=workflow["stage_updated_at"] + "Z")
                structured_changed = True
        if as_overlay_kept:
            value = as_overlay_kept  # 감사 · 접근로그 에코는 실제 저장된 상태 글(AS 표시)로

        if is_erp_order or field in (
            "as_visit_date",
            "as_visit_availability",
            "as_pending",
            "as_blueprint",
            "sales_delivery",
        ):
            if field == "as_pending":
                shipment = ensure_path(structured_data, "shipment")
                shipment["as_pending"] = _coerce_bool_value(value)
                structured_changed = True
            elif field == "as_blueprint":
                shipment = ensure_path(structured_data, "shipment")
                shipment["as_blueprint"] = _coerce_bool_value(value)
                structured_changed = True
            elif field == "sales_delivery":
                shipment = ensure_path(structured_data, "shipment")
                shipment["sales_delivery"] = _coerce_bool_value(value)
                structured_changed = True
            elif field == "construction_workers":
                shipment = ensure_path(structured_data, "shipment")
                workers = _normalize_construction_workers_value(value)
                # 품목마다 나눈 주문이면 품목 칸에 안전 규칙으로 옮긴다(제품별 시공자 §5.4 — 출고 저장 API 와 같은 함수).
                sep = separate_map(load_erp_shipment_settings()) if is_split(structured_data) else None
                if not apply_order_workers(structured_data, workers, sep):
                    shipment["construction_workers"] = workers
                # AS 를 받은 주문에서 시공자를 바꾸면 바꾸기 전 이름을 본 시공자 칸에 남긴다(아직 비었을 때만).
                keep_main_on_change(old_sd_snapshot, structured_data)
                # 접수 뒤 열린 AS 차수가 있으면 새 기사 이름을 그 차수 이력에 이어 붙인다(AS 탭 길).
                note_assign_on_change(
                    old_sd_snapshot, structured_data, at=now_utc_naive().isoformat(),
                    by_id=getattr(user, "id", None), by=str(getattr(user, "name", None) or username or ""),
                    via="as_tab")
                structured_changed = True
            elif field == "manager_name":
                # MULTI-MGR-01: "김의종, 한용희" 처럼 여러 명이 오면 첫 사람이 대표다.
                names = normalize_name_list(value)
                clean_value = clean_dict_like_name(names[0]) if names else ""
                setattr(order, "manager_name", clean_value)
                parties = ensure_path(structured_data, "parties")
                manager = ensure_path(parties, "manager")
                manager["name"] = clean_value
                manager["names"] = [clean_value, *names[1:]] if clean_value else []
                normalize_manager_party(structured_data)
                structured_changed = True
            elif field == "measurement_date":
                schedule = ensure_path(structured_data, "schedule")
                measurement = ensure_path(schedule, "measurement")
                measurement["date"] = value
                structured_changed = True
            elif field == "scheduled_date":
                schedule = ensure_path(structured_data, "schedule")
                construction = ensure_path(schedule, "construction")
                old_cons = (
                    (old_sd_snapshot.get("schedule") or {}).get("construction") or {}
                ).get("date")
                # 스위치가 켜져 있고 새 값이 날 하나면 칸에 보이는 첫 날 하나만 옮긴다(제품 칸도 같이 —
                # 설계서 2026-11-21 8절). 꺼져 있거나 빈 값 · 여러 날이면 지금처럼 통째로 쓴다.

                _moved = move_first_date_for_field(structured_data, value)
                if _moved is None:
                    construction["date"] = value
                structured_changed = True
                # CONSTRUCTION_DATE_CHANGED OrderEvent 는 여기서 남기지 않는다 — 시공일
                # 이벤트 SSOT 는 foms/services/order_date_sync.py 의 전역 before_flush 훅
                # (모든 쓰기 경로가 통과하는 유일 지점). 여기 남은 비교는 생산팀 벨 알림
                # 트리거 전용이다.
                # 날 하나 옮기기에서 날이 그대로면(_moved == "") 생산팀 알림도 없다.
                if old_cons != value and _moved != "":
                    _prod_cons_change = (_moved or old_cons, value)
            elif field == "as_visit_date":
                trimmed = str(value or "").strip()
                normalized_visit = _normalize_date_to_yyyymmdd(trimmed) if trimmed else None
                # 정규화 실패는 여기서 끊는다(쓰기 전). 통과시키면 as_visit_date 컬럼에 None 이
                # 박히고 「방문일 확정: None」 이 append-only as_log 에 영구히 남는다.
                if trimmed and not normalized_visit:
                    return jsonify(
                        {"success": False, "message": "방문일 형식이 올바르지 않습니다. (YYYY-MM-DD)"}
                    ), 400
                schedule = ensure_path(structured_data, "schedule")
                as_visit = ensure_path(schedule, "as_visit")
                # 이전 값의 정본은 structured_data 스냅샷이다 — as_visit_date 는 ORM 컬럼이
                # 아니라(표시 전용 인스턴스 속성) getattr 로는 항상 None 이 잡힌다.
                old_visit = (
                    (old_sd_snapshot.get("schedule") or {}).get("as_visit") or {}
                ).get("date")
                as_visit["date"] = value
                structured_changed = True
                setattr(order, "as_visit_date", normalized_visit)
                if _as_date_changed(old_visit, value):
                    as_system_event = (
                        f"방문일 확정: {normalized_visit}" if trimmed else "방문일 취소"
                    )
            elif field == "as_visit_availability":
                from foms.services.orders.as_availability import (
                    as_availability_label,
                    normalize_as_availability,
                )
                # 값 오류는 ValueError → 409 경로(쓰기 전 차단)
                normalized_avail = normalize_as_availability(value)
                schedule = ensure_path(structured_data, "schedule")
                as_visit = ensure_path(schedule, "as_visit")
                old_avail = (
                    (old_sd_snapshot.get("schedule") or {}).get("as_visit") or {}
                ).get("availability")
                if normalized_avail is None:
                    as_visit.pop("availability", None)
                else:
                    as_visit["availability"] = normalized_avail
                structured_changed = True
                if (old_avail or None) != normalized_avail:
                    as_system_event = (
                        f"가능시간: {as_availability_label(normalized_avail)}"
                        if normalized_avail else "가능시간 초기화"
                    )
                value = normalized_avail  # 응답/접근로그 에코를 정규화 값으로

        if is_erp_order and field in ("as_received_date", "as_visit_date"):
            if _clear_as_pending_if_both_as_dates_empty(order, structured_data):
                structured_changed = True

        # 값이 실제로 바뀐 경우에만 1건. structured_changed 를 켜야 아래 저장 블록이 돈다
        # (as_completed_date 는 비-ERP 주문에서 이 플래그가 꺼진 채로 올 수 있다).
        if as_system_event and isinstance(structured_data, dict):
            append_system_log(structured_data, text=as_system_event)
            structured_changed = True

        if structured_changed:
            (drawing_notif, drawing_notif_created,
             prod_notif, prod_notif_created) = _apply_field_update_change_alerts(
                db, order, field, old_sd_snapshot, structured_data, old_value,
                user, username, _prod_cons_change,
            )
            setattr(order, "structured_data", structured_data)
            flag_modified(order, "structured_data")
            sync_erp_flat_columns(order, structured_data)
        else:
            drawing_notif = None
            drawing_notif_created = False
        if writes_status:
            sync_as_axis_after_status_write(order)
            stay_on_hold(order)

        # AUDIT-GAP-01: 보안로그에만 남던 before/after 를 변경 원장에도 싣는다. sd 를 실제로
        # 바꾼 필드는 diff_structured 를 태워 ERP 폼 저장(PUT)과 **같은 점 경로**로 남기고,
        # 평면 컬럼만 바꾼 필드는 점 없는 컬럼명으로 남긴다(경로 매핑표는 파일 상단).
        # 원장 행은 아래 db.commit() 과 같은 트랜잭션에 실린다.
        ledger_changes: list[dict[str, Any]] = []
        if structured_data:
            ledger_changes.extend(diff_structured(
                ledger_base_sd if ledger_base_sd is not None else old_sd_snapshot,
                structured_data,
                max_changes=-1,
            ).changes)
        flat_change = _ledger_flat_change(
            order, field, status_snapshot if field == "status" else old_value
        )
        if flat_change is not None:
            twin_path = _LEDGER_SD_TWIN.get(field)
            if twin_path is None or twin_path not in {c.get("path") for c in ledger_changes}:
                ledger_changes.append(flat_change)
        # 주문 화면에도 있는 값이 정말 바뀌었을 때만 번호를 올린다(단계 전환은 위에서 엔진이 이미 올렸다).
        if structured_data != old_sd_snapshot or (flat_change is not None and field in _ORDER_FORM_COLUMNS):
            bump_mutation_version(order)
        change_set_id = str(uuid.uuid4())
        recorded_rows = record_field_changes(
            db, ledger_changes,
            order_id=int(order.id),
            actor_user_id=user_id,
            change_set_id=change_set_id,
        )

        # 변경 전 값을 함께 남긴다 — "무엇에서 무엇으로"가 없으면 되돌릴 수도 따질 수도 없다
        # (운영 실측: as_completed_date 를 ''로 바꾼 97건이 '원래 언제였는지' 없이 남았다).
        audit_context = order_audit_context(order)
        audit_detail = {
            "field": field,
            "before": old_value,
            "after": value,
            # 관리자 감사 화면이 detail->>'change_set' 으로 원장과 조인한다. 행이 0건이어도
            # **무조건** 넣는다(2026-08-26 통일) — 조인 키가 있어야 감사 화면에서 원장으로
            # 넘어가는 길이 항상 열리고, "헤더는 있는데 행이 0" 은 변경 없음을 뜻하는
            # 정상 상태다. edit.py·regional.py·settings.py·storage.py 와 같은 규약.
            "change_set": change_set_id,
            "change_count": recorded_rows,
            **audit_context,
        }
        log_access(
            describe_field_change(
                order_id=order.id, field=field, before=old_value, after=value,
                has_before=True, **audit_context,
            ),
            user_id,
            auto_commit=False,
            action="ORDER_STATUS_CHANGED" if field == "status" else "ORDER_FIELD_UPDATED",
            target_type="order", target_id=order.id,
            detail=audit_detail,
        )

        db.commit()

        # 실측 예약 알림톡 자동 발송 — 커밋 성공 이후에만. 여기서 실측 일정을 건드리는
        # 필드는 measurement_date 하나뿐이라 그때만 부른다(다른 필드는 자격 판정이 어차피
        # 거르므로 무해하지만 DB 왕복만 늘린다). 서비스가 내부에서 예외를 흡수한다.
        # import 는 이 파일의 다른 부수효과들과 같은 함수 로컬 방식 — 모듈 상단에 넣으면
        # REV-99 writer 인벤토리가 핀한 EXTERNAL writer 라인번호가 밀린다.
        if field == "measurement_date":
            from foms.services.kakao_alimtalk import maybe_send_measure_alimtalk

            maybe_send_measure_alimtalk(order.id)

        # PARTNER-FOMS 6-2: AS 화면이 방문일을 잡으면 협력사 주문의 협력사 직원에게 웹 푸시(실패는 서비스가 흡수).
        if field == "as_visit_date" and value:
            notify_partner_as_visit(db, order)

        # 시공자 칸에 새로 넣은 시공팀 기사님에게 배정 알림(설계서 2026-12-17 §2 — 커밋 뒤, 실패해도 저장은 그대로).
        if field == "construction_workers" and structured_changed:
            notify_installer_assigned(db, order, added_names(order_names(old_sd_snapshot), order_names(structured_data)),
                                      actor_user_id=user_id)

        if structured_changed:
            _finalize_field_update_alerts(
                db, drawing_notif, drawing_notif_created, prod_notif, prod_notif_created,
            )

        _invalidate_field_update_caches(order, field, status_snapshot)

        return jsonify(_build_order_update_response(order, field, value, structured_data))
    except HoldStop:  # 되묻는 답은 보류 주소가 만든다(되돌리기까지)
        raise
    except ValueError as exc:
        db.rollback()
        current_app.logger.warning(f"주문 #{order_id} 필드 업데이트 중단: {str(exc)}")
        return jsonify({"success": False, "message": words_for_screen(exc, "저장하지 못했습니다. 잠시 뒤 다시 해 주세요.", "order-field")}), 409
    except Exception as exc:
        db.rollback()
        current_app.logger.error(f"주문 #{order_id} 필드 업데이트 실패: {str(exc)}", exc_info=True)
        return (
            jsonify({"success": False, "message": "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}),
            500,
        )


__all__ = [
    "ORDER_UPDATE_ALLOWED_FIELDS",
    "STRUCTURED_SYNC_FIELDS",
    "ensure_path",
    "update_order_field_from_payload",
    "update_order_field_response",
]
