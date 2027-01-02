"""Status mutation handlers for the legacy orders blueprint.

STATE-LEGACY-01: generic status write(단건/벌크)의 **순수 메인 파이프라인 전이**를
canonical 전이 엔진(:func:`transition_order`, command ``SET_MAIN_STAGE``)으로 이관한다.
직접 ``order.status``/``workflow.stage`` 배정 대신 엔진이 row lock + actual-before + expected-from
+ mutation_version++ + idempotency receipt + legacy ``OrderEvent`` parity(``STAGE_CHANGED``)
+ 같은 tx outbox 를 원자 기록하고, ``order.status`` 는 canonical projection 으로 파생된다.

물류 보드 타깃(``COMPLETED``/``SCHEDULED``/``AS_*``/``ON_HOLD``/``DELETED`` 등 물류·AS·삭제
overlay)과 비ERP/overlay 혼재 주문은 **canonical 대상이 아니다** — 그 축은 STATE-OVERLAY-01/
STATE-AS-01/DELETE-CORE-00 소관이라 이 배치는 무접근이고, legacy_status_projection 이 overlay 를
우선 파생하므로 main 축으로 강제 이관하면 status 가 어긋난다. 그런 write 는 기존 legacy 경로
(:func:`_sync_erp_stage`)를 그대로 보존한다. 의도적 단계 역행·건너뛰기는 여전히 403 으로 차단해
「단계 강제 변경」(emergency override, reason+STAGE_OVERRIDE event) 경로로 몰아준다.
"""

from __future__ import annotations

from typing import Any, Callable

from flask import current_app, jsonify, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.web.auth import get_user_by_id, log_access
from foms.services.audit_message_display import describe_field_change
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_fix_marks import release_on_stage_exit
from foms.services.orders.status_constants import (
    BULK_ACTION_STATUS,
    STATUS,
    is_logistics_board_status,
)
from foms.services.orders.state_axes import (
    as_overlay_outranks_status_write,
    open_as_outranks_main_status_write,
)
from foms.services.orders.complete_path_policy import (
    rejects_completed_field_write,
    use_cs_complete_response_body,
)
from foms.services.orders.status_constants import STATUS_WRITE_PRESERVE_WORKFLOW_STAGE
from foms.services.orders.stage_override import (
    AS_OVERLAY_BLOCK_MESSAGE,
    AS_OVERLAY_STATUSES,
    DEDICATED_COMMAND_MESSAGE,
    MAIN_PIPELINE_CODES,
    OVERRIDE_BLOCK_MESSAGE,
    as_overlay_status,
    current_stage_for_order,
    normalize_main_stage,
    requires_dedicated_command,
    requires_privileged_override,
)
from foms.services.production.complete_move import production_complete_move_block
from foms.services.orders.order_transition_service import (
    COMMAND_REGISTRY,
    TransitionCommand,
    TransitionError,
    transition_order,
)
from foms.services.orders.revision import RevisionError, lock_order_row
from foms.api.orders.status_common import (
    _idempotency_key,
    _request_hash,
    _scope_hash,
    _transition_error_response,
)
from foms.api.orders.status_logistics import (
    apply_canonical_logistics,
    close_logistics_or_error,
    completed_logistics_block,
    completed_logistics_response,
    should_canonicalize_logistics_status,
)
from foms.services.orders.admin_override import (
    GATE_STEPS_INCOMPLETE,
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.services.orders.cs_complete_service import complete_order_as_cs
from foms.services.orders.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.services.orders.items_construction_gate import items_gate_blocks_locked, items_open_body
from foms.services.orders.trash_mirror import (
    invalidate_trash_caches,
    soft_delete_with_trash_mirror,
)
from foms.services.order_hold.access import enabled as asks_before_moving
from foms.services.order_hold.ask import held_order, reason_needed_body
from foms.services.order_hold.gate import HOLD_CONFIRM, HoldStop, must_ask, needs_reason, pass_hold_on_write
from foms.services.order_hold.settle import stay_on_hold
from foms.services.orders.order_mutation_policy import user_can
from foms.services.production.part_marks_query import marks_by_order
from foms.services.orders.state_axes import AXIS_MAIN, read_main_stage, read_state_axes
from foms.services.erp_order_flags import is_erp_order_record
from db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import get_today_kst
from foms.services.erp_sync_columns import sync_as_axis_after_status_write, sync_erp_flat_columns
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

COMMAND_REGISTRY.setdefault(
    "SET_MAIN_STAGE",
    TransitionCommand(
        command_id="SET_MAIN_STAGE",
        policy_id=_POLICY_SET_MAIN_STAGE,
        axis=AXIS_MAIN,
        from_values=MAIN_PIPELINE_CODES,
        to_values=MAIN_PIPELINE_CODES,
        event_type="STAGE_CHANGED",
        effect_type="STAGE_NOTIFICATION",
    ),
)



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
        and (axes.hold == "NONE" or asks_before_moving())  # 보류한 주문은 엔진이 묻고 보류도 지킨다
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
        if needs_reason(new_status):
            return jsonify(reason_needed_body()), 409

        # 다른 사람이 저장하는 중이면 끝나기를 기다린다. 먼저 읽으면 그 사람이 적은 것을 옛 문서로 덮어쓴다.
        order = lock_order_row(db, order_id)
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
                db, order_id=order_id, gate=err[0].get_json().get("code", ""),
                route="orders.update_order_status", user=user,
            )
            return err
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
            pass_hold_on_write(db, order, new_status, user_id)
            as_kept = open_as_outranks_main_status_write(order, new_status)
            if not as_kept:
                order.status = new_status
            sync_as_axis_after_status_write(order)
            if new_status == "AS_RECEIVED" and not getattr(order, "as_received_date", None):
                setattr(order, "as_received_date", get_today_kst_func().strftime("%Y-%m-%d"))
            _sync_erp_stage(order, new_status, user_id, db, bulk=False)
            stay_on_hold(order)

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
    except HoldStop:  # 되묻는 답은 보류 주소가 만든다(되돌리기까지)
        raise
    except Exception as exc:
        db.rollback()
        current_app.logger.error(f"주문 상태 업데이트 실패: {str(exc)}", exc_info=True)
        return (
            jsonify({"success": False, "message": "상태를 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요."}),
            500,
        )


def _parse_expected_versions(data: dict[str, Any]) -> dict[int, int]:
    """요청 body 의 per-order If-Match version 맵을 파싱한다({order_id: expected_version}).

    JSON 객체 키는 문자열이므로 int 로 정규화한다. int 로 해석되지 않는 항목은 건너뛴다
    (해당 주문은 precondition 없이 삭제 — 하위호환: ``versions`` 미지정이면 전부 무검증).

    Args:
        data: 요청 JSON body. ``versions`` 키(dict)를 읽는다.

    Returns:
        order_id(int) → expected ``mutation_version``(int) 매핑(없으면 빈 dict).
    """
    raw = data.get("versions")
    if not isinstance(raw, dict):
        return {}
    parsed: dict[int, int] = {}
    for key, value in raw.items():
        try:
            parsed[int(key)] = int(value)
        except (TypeError, ValueError):
            continue
    return parsed


def _bulk_soft_delete_response(
    db: Any,
    order_ids: list[int],
    expected_versions: dict[int, int],
    *,
    actor_user_id: Any,
    actor_user: Any,
):
    """주문 대량 삭제를 canonical soft-delete + all-or-none 로 처리한다.

    각 주문에 :func:`soft_delete_order` 를 적용해 delete projection(``deleted_at``) set +
    ``mutation_version`` bump + ``ORDER_SOFT_DELETED`` event 를 기록하고(hard delete 없음),
    **하나라도** 권한/version/존재 실패면 전체 롤백한다(부분 삭제 0·단일 tx). 삭제 권한은
    AUTH-01 ``MANAGER_MUTATION`` 정책(ADMIN/MANAGER 전용; STAFF/VIEWER 403)을 재사용한다.

    **전이기(transitional) dual-write**: trash 서브시스템(:mod:`foms.web.orders.trash` 의
    list/restore/purge)이 아직 ``status=='DELETED'`` 술어에 의존하므로, canonical
    ``deleted_at`` 과 함께 legacy ``status='DELETED'`` + ``original_status`` 를 같은 tx 에서
    미러해 trash 가시성·restore 를 무회귀로 보존한다. 완전 canonical화(trash 술어→
    ``deleted_at``, restore→:func:`restore_order`, 이 status 미러 제거)는 DELETE-TRASH-01 소관.

    Args:
        db: 활성 DB 세션(이 함수가 commit/rollback 소유).
        order_ids: 삭제 대상 order id(정규화된 int 목록).
        expected_versions: order_id → If-Match ``mutation_version``(없으면 precondition 없음).
        actor_user_id: 삭제 actor user id(event/receipt 소유자).
        actor_user: 권한 판정용 User 객체(``MANAGER_MUTATION`` 평가; None 이면 거부).

    Returns:
        Flask ``(json, status_code)`` 응답 튜플. 권한 실패 403, version 충돌 409, 미존재 404,
        성공 200.
    """
    if not user_can("MANAGER_MUTATION", actor_user):
        return (
            jsonify({
                "success": False,
                "code": "FORBIDDEN",
                "message": "대량 삭제는 관리자(ADMIN/MANAGER) 권한이 필요합니다.",
            }),
            403,
        )
    try:
        deleted = 0
        for order_id in order_ids:
            if soft_delete_with_trash_mirror(
                db,
                order_id=order_id,
                actor_user_id=actor_user_id,
                expected_version=expected_versions.get(order_id),
                bulk=True,
                # 접근 로그는 api 층 소유다(services 는 foms.web 을 import 하지 않는다).
                audit_sink=log_access,
            ):
                deleted += 1
        db.commit()
        # 삭제 즉시 반영: 대시보드 캐시 무효화는 commit 뒤에만 1회.
        invalidate_trash_caches("order_bulk_delete")
    except RevisionError as exc:
        # version 충돌/미존재 등 → 전체 롤백(부분 삭제 0). exc.status_code 로 HTTP 매핑.
        db.rollback()
        return (
            jsonify({
                "success": False,
                "code": exc.error_code,
                "message": str(exc),
            }),
            exc.status_code,
        )
    return (
        jsonify({
            "success": True,
            "updated": deleted,
            "new_status": "DELETED",
            "status_display": STATUS.get("DELETED", "DELETED"),
        }),
        200,
    )


def _write_status_text(db: Any, order: Any, new_status: str, user_id: Any) -> Any:
    """전이 엔진을 거치지 않고 상태 글을 쓴다. 보류한 주문이면 먼저 묻는다.

    열린 AS 는 본 흐름 목표 쓰기를 이긴다(단건과 같은 규칙) — 글은 그대로 두고 그 글을 돌려준다. 썼으면 빈 값이다.
    """
    pass_hold_on_write(db, order, new_status, user_id)
    as_kept = open_as_outranks_main_status_write(order, new_status)
    if not as_kept:
        setattr(order, "status", new_status)
    sync_as_axis_after_status_write(order)
    return as_kept


def _tell_held(payload: dict[str, Any], blocked_hold: list[dict[str, Any]]) -> None:
    """보류 중이라 빼고 바꾼 주문을 답에 싣는다. 하나도 바꾸지 못했으면 물음으로 알린다."""
    if not blocked_hold:
        return
    note = f"{len(blocked_hold)}건은 보류 중이라 바꾸지 않았습니다."
    payload["message"] = f"{payload['message']} {note}" if payload.get("message") else note
    payload["blocked_hold"] = blocked_hold
    if not payload["success"]:
        payload["code"] = HOLD_CONFIRM


def _lock_orders(db: Any, order_ids: list[int]) -> list[Order]:
    """주문들을 잠그고 읽는다. 다른 사람이 저장하는 중이면 끝나기를 기다린다.

    번호 차례로 잠가야 여러 주문을 한꺼번에 바꾸는 요청 둘이 겹쳐도 서로 막지 않는다.
    """
    return (
        db.query(Order).filter(Order.id.in_(order_ids)).order_by(Order.id)
        .populate_existing().with_for_update().all()  # perf-ok: request bulk order id batch
    )


def bulk_update_order_status_response(
    *,
    get_today_kst_func: Callable[[], Any] = get_today_kst,
):
    """Handle the bulk order-status mutation and ERP Beta workflow sync."""
    try:
        data = request.get_json() or {}
        order_ids = data.get("order_ids")
        new_status = (data.get("status") or "").strip()

        if not order_ids or not isinstance(order_ids, list):
            return jsonify({"success": False, "message": "order_ids(배열)가 필요합니다."}), 400
        if not new_status:
            return jsonify({"success": False, "message": "status가 필요합니다."}), 400

        is_delete = new_status == "DELETED"
        if not is_delete and new_status not in BULK_ACTION_STATUS:
            return jsonify({"success": False, "message": "유효한 status가 필요합니다."}), 400
        if needs_reason(new_status):
            return jsonify(reason_needed_body()), 409

        db = get_db()
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)
        # ADMIN-OVERRIDE-01 C1: 권한 축 판정은 주문 루프보다 먼저 돌린다(최상위 키 1회).
        err = admin_override_error(user, data)
        if err is not None:
            # 일괄도 단건과 같은 모양으로 거부를 남긴다(주문 id 는 최상위 키라 없다).
            log_admin_override_denied(
                db, order_id=None, gate=err[0].get_json().get("code", ""),
                route="orders.bulk_update_order_status", user=user,
            )
            return err
        override = resolve_admin_override(user, data)
        updated = 0
        blocked_override_required: list[int] = []
        blocked_as_orders: list[dict[str, Any]] = []
        # C-B2: 완료는 cs/complete 한 길만 쓴다 — 일괄 경로는 막고 200 으로 보고한다.
        blocked_use_cs_complete: list[int] = []
        # Q1(2a-2): 전용 버튼만 하는 인접 전진(DRAWING→CONFIRM·CONFIRM→PRODUCTION).
        blocked_command_required: list[int] = []
        # 승격 전 초안(draft_guard) — 뚫기와 무관하게 건너뛴다.
        blocked_unpromoted_draft: list[int] = []
        # 생산 → 시공(= 제작 완료)인데 검수(공정 4칸) 전 — [제작 완료] 단추와 같은 규칙(2026-11-21).
        blocked_steps_incomplete: list[int] = []
        # 열린 AS 라 단계만 옮기고 상태 글(AS 표시)은 그대로 둔 주문.
        as_overlay_kept: list[int] = []
        # 남은 제품 시공이 있어 CS · 완료로 넘기지 않은 주문(2단계 7절 — 뚫기와 무관하게 건너뛴다).
        blocked_items_construction_open: list[int] = []
        # 이미 완료된 주문에 물류 값을 다시 찍으려 한 건(사장님 답 2026-12-21 ① — 그 건만 실패).
        blocked_completed: list[int] = []
        # 보류 중이라 먼저 물어볼 주문. 화면이 이 번호들에 hold_choice 를 붙여 다시 보낸다.
        blocked_hold: list[dict[str, Any]] = []

        valid_ids = []
        for order_id in order_ids:
            try:
                valid_ids.append(int(order_id))
            except (TypeError, ValueError):
                continue
        if not valid_ids:
            return jsonify({"success": False, "message": "유효한 주문 ID가 없습니다."}), 400

        if is_delete:
            # 대량 삭제 = canonical soft-delete + all-or-none(권한/version/존재 실패→전체 롤백).
            # trash route(status='DELETED' 직접 저장·original_status)와 혼합하지 않는다.
            return _bulk_soft_delete_response(
                db,
                valid_ids,
                _parse_expected_versions(data),
                actor_user_id=user_id,
                actor_user=get_user_by_id(user_id),
            )

        include_as = data.get("include_as") is True
        orders = _lock_orders(db, valid_ids)
        # 생산 → 시공 판정이 볼 표시 줄 — 시공으로 옮기는 일괄만 한 번(order_id IN, 주문 수와 무관 · N+1 없음, §4-3)
        to_construction = normalize_main_stage(new_status) == "CONSTRUCTION"
        bulk_marks = marks_by_order(db, [o.id for o in orders]) if to_construction else {}
        for order in orders:
            if is_unpromoted_draft(order):
                blocked_unpromoted_draft.append(int(order.id))
                continue
            old_status = getattr(order, "status", None) or ""
            overlay = as_overlay_status(order)
            if overlay and not include_as and new_status not in AS_OVERLAY_STATUSES:
                # AS 접수/완료를 비AS 상태로 일괄 변경하면 AS 대시보드에서 통째로 사라진다
                # (2026-08-14 사고). 일괄 경로는 기본 제외하고 include_as 로만 명시 포함.
                blocked_as_orders.append({"order_id": int(order.id), "status": overlay})
                continue
            if completed_logistics_block(order, new_status) is not None:
                blocked_completed.append(int(order.id))
                continue
            from_stage = current_stage_for_order(order)
            if items_gate_blocks_locked(db, order, new_status):  # 잠근 최신 값 · 지금 단계로(E2-5)
                blocked_items_construction_open.append(int(order.id))
                continue
            punched: list[str] = []
            if is_erp_order_record(order) and requires_privileged_override(from_stage, new_status):
                if override is None:
                    blocked_override_required.append(int(order.id))
                    continue
                punched.append("OVERRIDE_BLOCK")
            if is_erp_order_record(order) and requires_dedicated_command(from_stage, new_status):
                if override is None:
                    blocked_command_required.append(int(order.id))
                    continue
                punched.append("COMMAND_REQUIRED")
            if production_complete_move_block(order, from_stage, new_status,
                                              marks=bulk_marks.get(order.id)) is not None:
                if override is None:
                    blocked_steps_incomplete.append(int(order.id))
                    continue
                punched.append(GATE_STEPS_INCOMPLETE)

            # 단건 라우트와 같은 술어 — 메인 파이프라인 주문의 COMPLETED 직접 저장만 걸린다.
            to_cs_complete = rejects_completed_field_write(order, new_status)
            if to_cs_complete and override is None:
                blocked_use_cs_complete.append(int(order.id))
                continue
            if must_ask(order, new_status):
                blocked_hold.append(held_order(order, user))
                continue
            if to_cs_complete:
                # 뚫어서 완료할 때도 완료는 CS 완료 서비스 한 길만 쓴다(C4).
                # 한 건이라도 실패하면 **전체 롤백**이다(확장 목표 일괄과 같은 모양) —
                # 전이 실패는 세션 전체를 이미 되감으므로, 여기서 continue 하면 앞 건의
                # 변경이 사라진 채 updated 만 올라가 실제 커밋 건수와 어긋난다.
                punched.append("USE_CS_COMPLETE")
                failed = complete_order_as_cs(
                    db, order, actor_user=user, actor_user_id=user_id,
                    body={"order_id": order.id, "status": new_status},
                    idempotency_key=None, override=override, punched=punched,
                )
                if failed is not None:
                    db.rollback()
                    return failed
                record_admin_override_event(
                    db, order, override=override, gates=punched,
                    route="orders.bulk_update_order_status", axis="MAIN",
                    from_value=from_stage, to_value=new_status, bulk=True,
                )
                _bulk_audit(order, old_status, new_status, user_id)
                updated += 1
                continue

            # 본 단계 쓰기 앞에서 물류 표시를 닫는다(단건과 같은 규칙). 실패는 세션을 되감았다 — 전체 중단.
            err = close_logistics_or_error(db, order, new_status, actor_user_id=user_id)
            if err is not None:
                return err
            if should_canonicalize_logistics_status(order, new_status):
                # 물류 값 → 정식 전환(일괄은 키를 나눠 쓰지 않는다 · 같은 값이면 아무것도 안 함).
                err = apply_canonical_logistics(
                    db, order, new_status, actor_user_id=user_id,
                    body={"order_id": order.id, "status": new_status}, use_request_key=False,
                )
                if err is not None:
                    return err
                _bulk_audit(order, old_status, new_status, user_id)
                updated += 1
                continue

            if should_canonicalize_main_status(order, new_status):
                # 순수 메인 파이프라인 전이 → canonical 엔진 경유(벌크는 batch 공유 key 금지 →
                # idempotency_key=None; scope_hash 는 order_id 별로 distinct).
                err = apply_canonical_main_stage(
                    db, order, normalize_main_stage(new_status),
                    actor_user_id=user_id,
                    body={"order_id": order.id, "status": new_status},
                    idempotency_key=None,
                )
                if err is not None:
                    return err
                if override is not None and punched:
                    record_admin_override_event(
                        db, order, override=override, gates=punched,
                        route="orders.bulk_update_order_status", axis="MAIN",
                        from_value=from_stage, to_value=new_status, bulk=True,
                    )
                _bulk_audit(order, old_status, new_status, user_id)
                updated += 1
                continue

            as_kept = _write_status_text(db, order, new_status, user_id)
            if as_kept:
                as_overlay_kept.append(int(order.id))
            if new_status == "AS_RECEIVED" and not getattr(order, "as_received_date", None):
                setattr(order, "as_received_date", get_today_kst_func().strftime("%Y-%m-%d"))

            # 기존 동작 보존: ERP 주문의 dict 아닌 truthy sd 는 집계/로그 제외(continue).
            structured_data = getattr(order, "structured_data", None)
            if is_erp_order_record(order) and structured_data and not isinstance(structured_data, dict):
                continue
            _sync_erp_stage(order, new_status, user_id, db, bulk=True)
            stay_on_hold(order)

            if override is not None and punched:
                record_admin_override_event(
                    db, order, override=override, gates=punched,
                    route="orders.bulk_update_order_status", axis="MAIN",
                    from_value=from_stage, to_value=new_status, bulk=True,
                )
            _bulk_audit(order, old_status, as_kept or new_status, user_id)
            updated += 1

        db.commit()
        success = updated > 0 or not (
            blocked_override_required or blocked_as_orders or blocked_command_required
            or blocked_unpromoted_draft or blocked_steps_incomplete
            or blocked_items_construction_open or blocked_completed or blocked_hold
        )
        message = None
        if blocked_override_required and updated == 0:
            success = False
            message = OVERRIDE_BLOCK_MESSAGE
        elif blocked_override_required:
            message = (
                f"{len(blocked_override_required)}건은 역행/건너뛰기로 차단됨. "
                "「단계 강제 변경」을 사용하세요."
            )
        if blocked_as_orders:
            as_note = f"AS 상태 {len(blocked_as_orders)}건 제외 — " + AS_OVERLAY_BLOCK_MESSAGE
            message = f"{message} {as_note}" if message else as_note
        if blocked_use_cs_complete:
            cs_note = (
                f"{len(blocked_use_cs_complete)}건은 완료 경로가 달라 제외 — "
                "주문의 [완료] 버튼(CS 완료)으로 처리하세요."
            )
            message = f"{message} {cs_note}" if message else cs_note
        if blocked_command_required:
            cmd_note = (
                f"{len(blocked_command_required)}건은 전용 버튼으로만 넘길 수 있어 바꾸지 않았습니다."
            )
            message = f"{message} {cmd_note}" if message else cmd_note
        if blocked_steps_incomplete:
            steps_note = (
                f"{len(blocked_steps_incomplete)}건은 검수까지 끝나지 않아 바꾸지 않았습니다"
                " — 공정(재단 · 조립 · 검수)을 먼저 체크해 주세요."
            )
            message = f"{message} {steps_note}" if message else steps_note
        if blocked_unpromoted_draft:
            draft_note = (
                f"{len(blocked_unpromoted_draft)}건은 아직 저장하지 않은 초안이라 바꾸지 않았습니다."
            )
            message = f"{message} {draft_note}" if message else draft_note
        if blocked_items_construction_open:
            items_note = (
                f"{len(blocked_items_construction_open)}건은 남은 제품 시공이 있어 바꾸지 않았습니다."
            )
            message = f"{message} {items_note}" if message else items_note
        if blocked_completed:
            done_note = f"{len(blocked_completed)}건은 이미 완료된 주문이라 바꾸지 않았습니다."
            message = f"{message} {done_note}" if message else done_note
        if as_overlay_kept:
            kept_note = f"AS 접수 중인 {len(as_overlay_kept)}건은 단계만 바꿨습니다. AS 표시는 그대로 남습니다."
            message = f"{message} {kept_note}" if message else kept_note
        payload: dict[str, Any] = {
            "success": success,
            "updated": updated,
            "new_status": new_status,
            "status_display": STATUS.get(new_status, new_status),
            "blocked_override_required": blocked_override_required,
            "blocked_as_orders": blocked_as_orders,
            "blocked_use_cs_complete": blocked_use_cs_complete,
            "blocked_command_required": blocked_command_required,
            "blocked_unpromoted_draft": blocked_unpromoted_draft,
            "blocked_steps_incomplete": blocked_steps_incomplete,
            "blocked_items_construction_open": blocked_items_construction_open,
            "blocked_completed": blocked_completed,
            "as_overlay_kept": as_overlay_kept,
        }
        if message:
            payload["message"] = message
        _tell_held(payload, blocked_hold)
        status_code = 200 if success else 403
        if (not success and (blocked_command_required or blocked_unpromoted_draft or blocked_steps_incomplete
                             or blocked_items_construction_open or blocked_completed or blocked_hold)
                and not blocked_override_required):
            status_code = 409  # 경로 충돌 · 업무 전제지 권한 문제가 아니다(전용 버튼·승격 전 초안·검수 전·남은 제품)
        return jsonify(payload), status_code
    except HoldStop:  # 되묻는 답은 보류 주소가 만든다(되돌리기까지)
        raise
    except Exception as exc:
        db = get_db()
        if db:
            db.rollback()
        current_app.logger.error(f"bulk_update_order_status 실패: {str(exc)}", exc_info=True)
        return (
            jsonify({"success": False, "message": "주문 상태를 한꺼번에 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요."}),
            500,
        )


__all__ = [
    "apply_canonical_logistics",
    "apply_canonical_main_stage",
    "bulk_update_order_status_response",
    "should_canonicalize_logistics_status",
    "should_canonicalize_main_status",
    "update_order_status_response",
]
