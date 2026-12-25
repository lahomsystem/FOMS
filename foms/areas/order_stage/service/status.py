"""주문 한 건의 단계를 바꾼다."""

from __future__ import annotations

from typing import Any, Callable

from flask import current_app, jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.api.orders.status_logistics import should_canonicalize_logistics_status
from foms.areas.order_stage.service.admin_override import (
    GATE_STEPS_INCOMPLETE,
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.areas.order_stage.service.status_common import (
    _idempotency_key,
    _request_hash,
    _scope_hash,
    _transition_error_response,
)
from foms.areas.order_stage.service.status_logistics import (
    apply_canonical_logistics,
    close_logistics_or_error,
    completed_logistics_response,
)
from foms.core.auth import get_user_by_id, log_access
from foms.core.db import get_db
from foms.services.audit_message_display import describe_field_change
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import get_today_kst
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.complete_path_policy import rejects_completed_field_write, use_cs_complete_response_body
from foms.services.orders.cs_complete_service import complete_order_as_cs
from foms.services.orders.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from foms.services.orders.items_construction_gate import items_gate_blocks_locked, items_open_body
from foms.services.orders.order_transition_service import TransitionError, transition_order
from foms.services.orders.revision import RevisionError
from foms.services.orders.stage_override import (
    DEDICATED_COMMAND_MESSAGE,
    MAIN_PIPELINE_CODES,
    OVERRIDE_BLOCK_MESSAGE,
    current_stage_for_order,
    normalize_main_stage,
    requires_dedicated_command,
    requires_privileged_override,
)
from foms.services.orders.state_axes import (
    as_overlay_outranks_status_write,
    open_as_outranks_main_status_write,
    read_main_stage,
    read_state_axes,
)
from foms.services.orders.status_constants import (
    STATUS,
    STATUS_WRITE_PRESERVE_WORKFLOW_STAGE,
    is_logistics_board_status,
)
from foms.services.production.complete_move import production_complete_move_block
from models import Order, OrderEvent

# --- STATE-LEGACY-01: generic 메인 파이프라인 전이 canonical command 등록 -------------
# ``SET_MAIN_STAGE`` 는 generic status 라우트(단건 update_order_status / 벌크
# bulk_update_order_status / field_update field=status)의 **순수 메인 파이프라인** 전이를
# 담는 canonical command 다. STATE-PROD-01 과 동일하게 registry 에 additive 로 등록한다
# (엔진 파일은 import 만 — 무편집). event_type=STAGE_CHANGED 로 두어 기존 소비자
# (production_change_alerts / order_timeline_v3 / order_event_display: payload from/to 사용)를
# 무회귀로 보존한다. policy_id 는 REV-00 receipt idempotency scope 문자열일 뿐이며
# POLICY_REGISTRY 와 무관하다(STATE-PROD 관례; auth 게이트는 STAFF_MUTATION before_request).
_POLICY_SET_MAIN_STAGE = "STATE_SET_MAIN_STAGE"


def _bulk_audit(order, old_status, new_status, user_id) -> None:
    """벌크 상태 변경 1건을 구조화 감사로 남긴다(문장은 표시 SSOT 가 만든다).

    벌크 경로는 커밋을 한 번에 하므로 ``auto_commit=False`` 로 같은 트랜잭션에 싣는다.

    :param order: 대상 :class:`~models.Order`.
    :param old_status: 변경 전 상태 코드.
    :param new_status: 변경 후 상태 코드.
    :param user_id: 행위자 user id.
    """
    context = order_audit_context(order)
    log_access(
        describe_field_change(
            order_id=order.id, field="status", before=old_status, after=new_status,
            has_before=True, **context,
        ) + " (일괄 작업)",
        user_id,
        auto_commit=False,
        action="ORDER_STATUS_CHANGED", target_type="order", target_id=int(order.id),
        detail={"field": "status", "before": old_status, "after": new_status,
                "bulk": True, **context},
    )


def _single_audit(order, old_status, new_status, user_id) -> None:
    """단건 상태 변경 1건을 구조화 감사로 남긴다(벌크와 같은 문장 SSOT·같은 action).

    뚫기(관리자 강제 진행)로 완료된 분기도 평소 분기와 **같은 감사행**을 남겨야 한다 —
    한쪽만 남기면 강제 진행 건이 감사 원장에서 통째로 빠진다.

    :param order: 대상 :class:`~models.Order`.
    :param old_status: 변경 전 상태 코드.
    :param new_status: 변경 후 상태 코드.
    :param user_id: 행위자 user id.
    """
    context = order_audit_context(order)
    log_access(
        describe_field_change(
            order_id=order.id, field="status", before=old_status, after=new_status,
            has_before=True, **context,
        ),
        user_id,
        action="ORDER_STATUS_CHANGED", target_type="order", target_id=int(order.id),
        detail={"field": "status", "before": old_status, "after": new_status,
                **context},
    )


def should_canonicalize_main_status(order: Order, new_status: str) -> bool:
    """generic status write 를 canonical ``SET_MAIN_STAGE`` 전이로 보낼지 판정한다.

    canonical 대상은 **순수 메인 파이프라인 전이**뿐이다: ERP 주문이고, 타깃이 물류 보드
    코드(``COMPLETED``/``SCHEDULED``/``AS_*``/``ON_HOLD``/``DELETED``)가 아닌 메인 파이프라인
    코드이며, 주문의 canonical 축이 overlay(logistics/hold/AS/delete) 없이 메인에 깨끗이
    올라와 있어야 한다. overlay 가 있으면 :func:`legacy_status_projection` 이 overlay 를
    우선 파생하므로 main 축으로 이관 시 ``order.status`` 가 타깃과 어긋난다 — 그 경우 legacy
    경로를 보존한다(overlay 축은 STATE-OVERLAY/STATE-AS/DELETE 소관).

    Args:
        order: 대상 주문(ORM).
        new_status: 목표 상태 코드(``STATUS`` 키).

    Returns:
        canonical 전이 대상이면 True.
    """
    if not is_erp_order_record(order):
        return False
    if is_logistics_board_status(new_status):
        return False
    if normalize_main_stage(new_status) not in MAIN_PIPELINE_CODES:
        return False
    axes = read_state_axes(order)
    return (
        axes.main in MAIN_PIPELINE_CODES
        and axes.logistics == "NONE"
        and axes.hold == "NONE"
        and axes.as_status == "NONE"
        and axes.deleted == "NONE"
    )


def apply_canonical_main_stage(
    db: Any,
    order: Order,
    target_main: str,
    *,
    actor_user_id: Any,
    body: dict[str, Any],
    idempotency_key: str | None = None,
):
    """``SET_MAIN_STAGE`` canonical 전이를 실행한다(commit 은 호출부 소유).

    성공 시 ``None`` 을 반환하고, 전이/REV 계약 위반 시 세션을 rollback 하고 오류 JSON
    응답 튜플을 반환한다. ``order.status``/``workflow.stage`` 직접 배정 없이 엔진이 canonical
    write + projection + version++ + receipt + ``STAGE_CHANGED`` event + outbox 를 기록한다.

    Args:
        db: business 트랜잭션 세션(호출부가 commit 소유).
        order: 대상 주문(actual-before 는 엔진이 row lock 아래 재확인).
        target_main: 목표 메인 파이프라인 코드(``SET_MAIN_STAGE.to_values`` 안).
        actor_user_id: 요청 actor(receipt 소유자·event author).
        body: 요청 payload(request_hash 계산).
        idempotency_key: 명시 시 그 값 사용(벌크는 None 강제 — batch 공유 key 는 cross-order
            replay 를 유발). 미지정이면 헤더/body 에서 추출.

    Returns:
        성공이면 ``None``, 실패면 ``(json_response, status_code)`` 튜플.
    """
    key = idempotency_key if idempotency_key is not None else _idempotency_key(body)
    try:
        transition_order(
            db,
            command_id="SET_MAIN_STAGE",
            order_id=order.id,
            actor_user_id=actor_user_id,
            expected_from=read_main_stage(order),
            target_value=target_main,
            scope_hash=_scope_hash("SET_MAIN_STAGE", order.id),
            request_hash=_request_hash(body),
            idempotency_key=key,
        )
    except (TransitionError, RevisionError) as exc:
        db.rollback()
        return _transition_error_response(exc)
    return None


def _sync_erp_stage(order: Order, new_status: str, user_id: Any, db: Any, *, bulk: bool) -> None:
    """ERP 주문의 workflow.stage 동기화 + STAGE_CHANGED 이벤트 기록 (단건/벌크 legacy 공용).

    비ERP 주문이나 structured_data 가 dict 가 아니면 아무것도 하지 않는다.
    STATE-LEGACY-01 이후 이 경로는 물류 보드/overlay 타깃(canonical 대상 아님) 전용이다
    (순수 메인 파이프라인 전이는 :func:`apply_canonical_main_stage` 가 담당). workflow 는
    dict() 셸 복사 패턴을 유지한다(기존 동작 보존).

    :param order: status 가 이미 갱신된 주문 ORM 객체.
    :param new_status: 새 상태 코드(STATUS 키).
    :param user_id: STAGE_CHANGED 기록용 사용자 id(없으면 None).
    :param db: 활성 DB 세션(commit 은 호출부 소관).
    :param bulk: STAGE_CHANGED payload 의 bulk 플래그(단건 False, 벌크 True).
    """
    structured_data = getattr(order, "structured_data", None)
    if not (is_erp_order_record(order) and isinstance(structured_data, dict) and structured_data):
        return
    workflow = structured_data.get("workflow") or {}
    old_stage = (workflow.get("stage") or "").strip()
    # AS overlay 는 본공정 stage 를 덮지 않는다(STATE-AS-01). AS 완료 전이가 stage 를
    # 되돌리지 않아 한 번 덮이면 고착하고, 그 주문이 도면·생산·시공 큐에서 빠진다
    # (2026-09-04 운영 실측 62건). '보류'(11-29) · 물류 넷(12-01 — 생산 · 도면 작업실에서 빠짐)도 같다. 이벤트는 남기고 write 만 건너뛴다.
    stage_write_skipped = new_status in STATUS_WRITE_PRESERVE_WORKFLOW_STAGE
    if new_status in STATUS and not stage_write_skipped:
        workflow = dict(workflow)
        workflow["stage"] = new_status
        workflow["stage_updated_at"] = now_utc_naive().isoformat()
        structured_data["workflow"] = workflow
        # 생산 밖으로 나가면 도면팀 [수정 시작] 표시도 같은 쓰기에서 지운다(설계서 2026-11-25 · 사장님 답 "둘 다").
        release_on_stage_exit(db, order.id, structured_data, from_stage=old_stage, to_stage=new_status, user_id=user_id,
                              at=workflow["stage_updated_at"] + "Z")
        setattr(order, "structured_data", structured_data)
        flag_modified(order, "structured_data")
        sync_erp_flat_columns(order, structured_data)
    db.add(
        OrderEvent(
            order_id=order.id,
            event_type="STAGE_CHANGED",
            payload={
                "from": old_stage,
                "to": new_status,
                "manual": True,
                "bulk": bulk,
                "stage_write_skipped": stage_write_skipped,
            },
            created_by_user_id=user_id,
        )
    )


def update_order_status_response(
    *,
    get_today_kst_func: Callable[[], Any] = get_today_kst,
):
    """Handle the single-order status mutation."""
    db = get_db()
    try:
        data = request.get_json() or {}
        order_id = data.get("order_id")
        new_status = data.get("status")

        if not order_id or not new_status:
            return jsonify({"success": False, "message": "필수 파라미터가 누락되었습니다."}), 400
        if new_status not in STATUS:
            return jsonify({"success": False, "message": "유효하지 않은 상태입니다."}), 400

        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404
        # 승격 전 초안의 status 를 쓰면 표식만 남은 숨은 주문이 된다(draft_guard). 관리자
        # 뚫기 판정보다 먼저 막는다 — 뚫기로도 못 넘는다. 저장(승격)이 유일한 길이다.
        if is_unpromoted_draft(order):
            return jsonify(draft_not_promoted_body(order.id)), 409

        old_status = getattr(order, "status", None) or ""

        # STATE-AS-01: 열린 AS 건이면 물류 축 목표는 status 를 덮지 않는다
        # (field_update 경로와 대칭 — 2026-09-03 운영 #4796·#4816).
        if as_overlay_outranks_status_write(order, new_status):
            return jsonify({
                "success": True,
                "old_status": old_status,
                "new_status": old_status,
                "message": "AS 접수 중인 주문이라 상태를 유지했습니다.",
            })
        from_stage = current_stage_for_order(order)
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        # ADMIN-OVERRIDE-01 C1: 권한 축 판정은 업무 게이트보다 **먼저** 돌린다 — 비관리자가
        # 게이트 코드 대신 ADMIN_ONLY/REASON_REQUIRED 라는 정확한 오답을 받게 한다.
        err = admin_override_error(user, data)
        if err is not None:
            # 거부된 뚫기 시도는 주문 이력이 아니라 감사 원장에만 남는다(C7).
            log_admin_override_denied(
                db, order_id=order_id, gate=err[0].get("code", ""),
                route="orders.update_order_status", user=user,
            )
            return jsonify(err[0]), err[1]
        override = resolve_admin_override(user, data)
        # 삭제된 주문은 권한 축이 아니다(C0) — 뚫기 요청이어도 되살리지 않는다.
        # 복구는 휴지통 경로의 일이다.
        if override is not None and getattr(order, "deleted_at", None) is not None:
            return jsonify({"success": False, "code": "NOT_FOUND",
                            "message": "삭제된 주문입니다. 휴지통에서 먼저 복구하세요."}), 404
        punched: list[str] = []

        # 남은 제품 문지기(제품마다 '시공 끝' 2단계 7절): CS · 완료로 가는 세 갈래(엔진 · 완료 서비스 ·
        # 엔진 밖 옛 쓰기) 모두 여기서 한 번에 막는다. 관리자 뚫기로도 못 넘는다(강제 변경 창이 길이다).
        # 행을 잠근 최신 값 · 지금 단계로 판정한다 — 이미 CS · 완료면 쉰다(검수 E2-1 · E2-5).
        if items_gate_blocks_locked(db, order, new_status):
            return jsonify(items_open_body(order)), 409

        if is_erp_order_record(order) and requires_privileged_override(from_stage, new_status):
            if override is None:
                return jsonify({"success": False, "message": OVERRIDE_BLOCK_MESSAGE}), 403
            punched.append("OVERRIDE_BLOCK")

        # Q1(2a-2): DRAWING→CONFIRM·CONFIRM→PRODUCTION 인접 전진은 전용 버튼만 — 일반 쓰기는
        # 도면·퀘스트 게이트를 통째로 건너뛴다. 관리자 뚫기는 끝의 공통 기록 흐름이 남긴다.
        if is_erp_order_record(order) and requires_dedicated_command(from_stage, new_status):
            if override is None:
                return jsonify({"success": False, "code": "COMMAND_REQUIRED",
                                "message": DEDICATED_COMMAND_MESSAGE}), 409
            punched.append("COMMAND_REQUIRED")

        # 생산 → 시공(= 제작 완료)은 [제작 완료] 단추와 같은 규칙 — 검수까지(공정 4칸) 끝나야 한다(2026-11-21).
        # 관리자 뚫기는 끝의 공통 기록 흐름이 남긴다. 단계 강제 변경 라우트는 이 규칙을 타지 않는다(비상구).
        steps_blocked = production_complete_move_block(order, from_stage, new_status)
        if steps_blocked is not None:
            if override is None:
                return jsonify(steps_blocked), 409
            punched.append(GATE_STEPS_INCOMPLETE)

        # C-B2: 메인 파이프라인 ERP 주문의 최종 완료는 cs/complete 한 길만 쓴다.
        # field_update 와 **같은 술어·같은 문구**를 쓴다(complete_path_policy 한 곳에서 만든다).
        # 다른 축 상태 쓰기(출고·AS)는 술어가 value=='COMPLETED' 에서 끊겨 들어오지 않는다.
        if rejects_completed_field_write(order, new_status):
            if override is None:
                return jsonify(use_cs_complete_response_body(order, user)), 409
            # 관리자가 뚫어도 완료는 한 길만 쓴다(C4) — CS 완료 서비스가 시공 attempt 봉인·
            # 이력까지 함께 한다. "상태만 COMPLETED 이고 뒤가 빈" 주문을 만들지 않는다.
            punched.append("USE_CS_COMPLETE")
            failed = complete_order_as_cs(
                db, order, actor_user=user, actor_user_id=user_id, body=data,
                idempotency_key=_idempotency_key(data), override=override, punched=punched,
            )
            if failed is not None:
                return failed
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="orders.update_order_status", axis="MAIN",
                from_value=from_stage, to_value="COMPLETED",
            )
            db.commit()
            # 평소 분기(:아래 _single_audit)와 같은 감사행을 남긴다 — 강제 진행 건만
            # 감사에서 빠지면 원장이 실제 변경보다 적게 센다.
            _single_audit(order, old_status, new_status, user_id)
            return jsonify({
                "success": True,
                "old_status": old_status,
                "new_status": new_status,
                "status_display": STATUS.get(new_status, new_status),
            })

        # 완료된 주문에 물류 값을 다시 찍지 않는다 — 완료 탭에서 또 빠진다(사장님 답 2026-12-21 ①).
        blocked = completed_logistics_response(order, new_status)
        if blocked is not None:
            return blocked
        # 본 단계 쓰기 앞에서 물류 표시를 닫는다 — 남기면 다음 계산에서 '설치예정'이 되살아난다.
        err = close_logistics_or_error(db, order, new_status, actor_user_id=user_id)
        if err is not None:
            return err

        as_kept = ""
        if should_canonicalize_logistics_status(order, new_status):
            # 물류 값(보드 체크 · 해제) → 정식 전환(주문 기록 · 같은 값이면 아무것도 안 함).
            err = apply_canonical_logistics(
                db, order, new_status, actor_user_id=user_id, body=data,
            )
            if err is not None:
                return err
        elif should_canonicalize_main_status(order, new_status):
            # 순수 메인 파이프라인 전이 → canonical 엔진 경유(direct stage 배정 없음).
            err = apply_canonical_main_stage(
                db, order, normalize_main_stage(new_status),
                actor_user_id=user_id, body=data,
            )
            if err is not None:
                return err
        else:
            # 물류/AS/overlay 타깃 또는 overlay 혼재 주문: legacy writer 보존(무접근 축 소관).
            # 열린 AS 는 본 흐름 목표 쓰기를 이긴다 — 단계(_sync_erp_stage)만 옮기고 status 의 AS 표시는 둔다.
            as_kept = open_as_outranks_main_status_write(order, new_status)
            if not as_kept:
                order.status = new_status
            if new_status == "AS_RECEIVED" and not getattr(order, "as_received_date", None):
                setattr(order, "as_received_date", get_today_kst_func().strftime("%Y-%m-%d"))
            _sync_erp_stage(order, new_status, user_id, db, bulk=False)

        if override is not None and punched:
            record_admin_override_event(
                db, order, override=override, gates=punched,
                route="orders.update_order_status", axis="MAIN",
                from_value=from_stage, to_value=new_status,
            )
        db.commit()

        _single_audit(order, old_status, as_kept or new_status, user_id)

        payload = {
            "success": True,
            "old_status": old_status,
            "new_status": new_status,
            "status_display": STATUS.get(new_status, new_status),
        }
        if as_kept:
            # 실제 저장값을 싣는다 — 단계는 옮겼고 상태 글은 AS 그대로다.
            payload.update(
                new_status=as_kept, status_display=STATUS.get(as_kept, as_kept),
                stage=new_status, as_overlay_kept=as_kept,
                message="단계를 바꿨습니다. AS 표시는 그대로 남습니다.",
            )
        return jsonify(payload)
    except Exception as exc:
        db.rollback()
        current_app.logger.error(f"주문 상태 업데이트 실패: {str(exc)}")
        return (
            jsonify({"success": False, "message": f"오류 발생: {str(exc)}"}),
            500,
        )
