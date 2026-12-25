"""목록 줄의 칸 하나를 고친다."""

from __future__ import annotations

import copy
import uuid
from typing import Any, Callable

from flask import current_app, jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.api.orders.status_logistics import (
    apply_canonical_logistics,
    close_logistics_or_error,
    completed_logistics_response,
    should_canonicalize_logistics_status,
)
from foms.areas.order_field.service.field_effects import (
    _apply_field_update_change_alerts,
    _bridge_as_completed_date,
    _complete_order_by_cs_override,
    _finalize_field_update_alerts,
    _invalidate_field_update_caches,
    _team_scope_error,
)
from foms.areas.order_field.service.field_values import (
    ORDER_UPDATE_ALLOWED_FIELDS,
    STRUCTURED_SYNC_FIELDS,
    _LEDGER_SD_TWIN,
    _ORDER_FORM_COLUMNS,
    _as_date_changed,
    _build_order_update_response,
    _clear_as_pending_if_both_as_dates_empty,
    _coerce_bool_value,
    _ledger_flat_change,
    ensure_path,
)
from foms.core.auth import get_user_by_id, log_access
from foms.core.db import get_db
from foms.services.as_content_safety import (
    load_order_structured_data_for_update as _load_order_structured_data_for_update,
)
from foms.services.audit_message_display import describe_field_change
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_permissions import can_edit_erp
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.orders.admin_override import (
    GATE_STEPS_INCOMPLETE,
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.as_assignees import note_assign_on_change
from foms.services.orders.as_log import append_system_log
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.complete_path_policy import rejects_completed_field_write
from foms.services.orders.construction_schedule import move_first_date_for_field
from foms.services.orders.construction_type import normalize_regional_construction_type
from foms.services.orders.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from foms.services.orders.items_construction_gate import items_gate_blocks_locked, items_open_body
from foms.services.orders.manager_names import normalize_manager_party, normalize_name_list
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.revision import bump_mutation_version
from foms.services.orders.state_axes import as_overlay_outranks_status_write, open_as_outranks_main_status_write
from foms.services.orders.structured_data_readers import (
    normalize_construction_workers as _normalize_construction_workers_value,
)
from foms.services.orders.structured_diff import diff_structured
from foms.services.partners.notify import notify_partner_as_visit
from foms.services.production.complete_move import production_complete_move_block
from foms.services.shipment.item_workers import apply_order_workers, is_split, order_names
from foms.services.shipment.main_installers import keep_main_on_change
from foms.services.shipment.separate_install import separate_map
from models import Order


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

    order = db.query(Order).filter_by(id=order_id).first()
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
        return jsonify(team_denied[0]), team_denied[1]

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
    punched: list[str] = []

    # AS 완료/취소는 상태축 전이라 generic 쓰기 경로로 내려보내지 않는다(STATE-AS-01).
    if field == "as_completed_date":
        bridged, bridged_status = _bridge_as_completed_date(db, order, user, value, data, user_id)
        return jsonify(bridged), bridged_status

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
            return jsonify(resp[0]), resp[1]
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

        # 열린 AS 는 본 흐름 목표 status 쓰기를 이긴다(STATE-AS-01) — 단계만 옮기고 AS 표시는 둔다.
        as_overlay_kept = (
            open_as_outranks_main_status_write(order, value)
            if field == "status" and not status_transitioned else ""
        )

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
                # "홍길동, 김철수" 처럼 여러 명이 오면 첫 사람이 대표다.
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
    except ValueError as exc:
        db.rollback()
        current_app.logger.warning(f"주문 #{order_id} 필드 업데이트 중단: {str(exc)}")
        return jsonify({"success": False, "message": str(exc)}), 409
    except Exception as exc:
        db.rollback()
        current_app.logger.error(f"주문 #{order_id} 필드 업데이트 실패: {str(exc)}")
        return (
            jsonify({"success": False, "message": f"오류 발생: {str(exc)}"}),
            500,
        )
