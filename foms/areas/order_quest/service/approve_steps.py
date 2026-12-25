"""승인 뒤에 이어지는 일(단계 넘기기 · 알림 닫기 · 승인 적기)."""

import hashlib
import json
import uuid

from flask import jsonify

from foms.api.notifications import invalidate_badge_cache_for_user_ids
from foms.services.erp_permissions import can_edit_erp
from foms.services.erp_policy import (
    STAGE_NAME_TO_CODE,
    check_quest_approvals_complete,
    get_next_stage_for_completed_quest,
)
from foms.services.error_logging import log_handled_exception
from foms.services.notifications.drawing_handed_to_production import (
    apply_drawing_handed_to_production_alert,
    finalize_drawing_handed_to_production_alert,
)
from foms.services.orders.confirm_drawing_gate import normalize_stage_code
from foms.services.orders.cs_complete_service import complete_order_as_cs, cs_complete_replay, cs_gate_code
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.quest_transition_service import advance_stage_on_quest_completion, stage_advance_target
from foms.services.orders.regional_checklist import mark_checklist_flag
from foms.web.auth import log_access
from models import OrderEvent


def _audit_quest(order, action, user_id, note=None, extra=None) -> None:
    """퀘스트 행위 1건을 구조화 감사로 남긴다(내용은 :func:`build_order_action_audit`)."""
    message, actor, fields = build_order_action_audit(order, action, user_id, note=note, extra=extra)
    log_access(message, actor, **fields)


# 전용 command 로만 진행하는 stage — 단독 quest 승인 거부(409). DRAWING 은 도면 전달·수령확정이
# 실제 전용 경로다. CONFIRM 은 2026-07-26 가드가 들어올 때 짝이 될 ``CUSTOMER_CONFIRM`` command
# 가 끝내 안 들어와 "승인도 못 하고 생산으로도 못 가는" 막다른 골목이었다(운영 #5193) —
# 2026-09-17 부터 CONFIRM 최종 승인은 quest 종결 + ``blueprint.customer_confirmed`` 기록 뒤
# 서비스(quest_transition_service ``CUSTOMER_CONFIRM``)로 CONFIRM→PRODUCTION 을 **전이한다**.
_COMMAND_REQUIRED_STAGES = frozenset({"DRAWING"})

#: 전이 receipt scope 구성용 command 식별자(라우트 단일 진입점 — 실제 stage command 는
#: quest_transition_service 의 _STAGE_ADVANCE 가 고른다).
_QUEST_APPROVE_COMMAND = "QUEST_APPROVE"

#: MEASURE→DRAWING 전이가 함께 켜는 체크리스트 컬럼(STATE-CONTROLS-04 · 2026-09-22).
#: 버튼 확인문이 "실측을 완료하고 도면 단계로 넘길까요?"(quest_approve_cta.py)라고 약속하므로
#: 단계만 옮기고 끝내면 문구와 동작이 어긋난다 — 실측완료 표시를 같은 tx 에서 함께 켠다.
_MEASURE_DONE_FIELD = "measurement_completed"


def _has_measurement_checklist(order) -> bool:
    """지방/자가실측 주문인가 — 실측완료 체크박스가 실제로 있는 주문만 True.

    체크리스트 API(:func:`foms.api.orders.regional._order_or_404`)와 **같은 잣대**를 쓴다.
    일반 ERP 주문에까지 플래그를 켜면 체크박스가 없는 화면에 값만 생겨 두 축이 또 갈라진다.

    Args:
        order: 대상 Order.

    Returns:
        지방 또는 자가실측이면 True.
    """
    return bool(
        getattr(order, "is_regional", False)
        or getattr(order, "is_self_measurement", False)
    )


def _idempotency_key(body, header=None):
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 None(중복제거 안 함).

    Args:
        body: 요청 JSON dict.
        header: ``Idempotency-Key`` 머리글 값 — 길 껍데기가 읽어 넘긴다(본체는 요청을 읽지 않는다,
            D206). 승인 대기 실행기는 넘기지 않는다(본문 ``idempotency_key`` 만 쓴다).

    Returns:
        idempotency key 문자열 또는 None.
    """
    key = header or (body or {}).get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _scope_hash(command_id: str, order_id: int) -> str:
    """전이 scope 의 sha256 hex(receipt 저장용).

    Args:
        command_id: 전이 scope 식별자.
        order_id: 대상 주문 id.

    Returns:
        sha256 hex 문자열.
    """
    return hashlib.sha256(f"{command_id}:{order_id}".encode("utf-8")).hexdigest()


def _request_hash(body) -> str:
    """요청 payload 의 sha256 hex(same-key/different-hash 감지용).

    Args:
        body: 요청 JSON dict.

    Returns:
        sha256 hex 문자열.
    """
    canonical = json.dumps(body or {}, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _already_transitioned_into(sd, current_stage_code: str) -> bool:
    """종결(COMPLETED)된 quest 중 다음 단계가 ``current_stage_code`` 인 것이 있는가.

    있으면 이 단계는 그 quest 의 최종 승인으로 이미 들어온 것이고, 현 단계 quest 가 없는
    상태에서 팀 없이 온 승인 요청은 전이 직후의 재요청이다.
    """
    quests = sd.get('quests')
    if not isinstance(quests, list):
        return False
    for quest in quests:
        if not isinstance(quest, dict):
            continue
        if str(quest.get('status', 'OPEN')).upper() != 'COMPLETED':
            continue
        raw = quest.get('stage')
        code = STAGE_NAME_TO_CODE.get(raw, raw)
        if stage_advance_target(code) == current_stage_code:
            return True
    return False


def _complete_cs_after_approve(db, order, user, user_id, payload, idempotency_header=None):
    """CS 최종 승인 뒤 같은 tx 에서 최종 완료(CS_COMPLETE)까지 보낸다(CS-AUTO-COMPLETE-01).

    완료 정본 경로 :func:`complete_order_as_cs` 를 그대로 탄다(attempt 봉인·history·감사).
    보류·진행 중 AS·ERP 수정 권한 없음은 승인을 실패시키지 않는다 — 승인 기록은 유효하고
    단계만 CS 에 남긴다. 화면이 사유를 보여 주도록 ``blocked`` 를 돌려준다.
    ``idempotency_header`` 는 본체가 받은 ``Idempotency-Key`` 머리글 값(:func:`_idempotency_key`).

    Returns:
        ``(completed, blocked, error_response)``. ``error_response`` 가 있으면 전이가
        실패해 rollback 된 것이므로 라우트는 그대로 돌려줘야 한다.
    """
    if not can_edit_erp(user):
        return False, {'code': 'NO_COMPLETE_PERMISSION',
                       'message': 'CS 확인은 기록됐지만 완료 처리 권한이 없어 CS 단계에 남습니다.'}, None
    idem_key = _idempotency_key(payload, idempotency_header)
    if not cs_complete_replay(db, user_id, idem_key):
        hit = cs_gate_code(order, order.structured_data or {})
        if hit is not None:
            return False, {'code': hit[0], 'message': _CS_COMPLETE_BLOCK_MESSAGES.get(hit[0], hit[0])}, None
    failed = complete_order_as_cs(
        db, order, actor_user=user, actor_user_id=user_id, body=payload,
        idempotency_key=idem_key,
    )
    if failed is not None:
        return False, None, failed
    return True, None, None


# 승인은 기록됐는데 완료로 못 넘긴 사유 — 사용자 문구.
_CS_COMPLETE_BLOCK_MESSAGES = {
    'HOLD_ACTIVE': 'CS 확인은 기록됐지만 보류 중이라 완료로 넘기지 못했습니다. 보류를 풀고 다시 눌러 주세요.',
    'AS_ACTIVE': 'CS 확인은 기록됐지만 진행 중인 AS 가 있어 완료로 넘기지 못했습니다.',
    'QUEST_INCOMPLETE': 'CS 확인은 기록됐지만 아직 승인하지 않은 팀이 있습니다.',
    'REMAKE_ACTIVE': 'CS 확인은 기록됐지만 재시공이 아직 끝나지 않아 완료로 넘기지 못했습니다. 재방문을 마친 뒤 다시 눌러 주세요.',
}


def _transition_error_response(exc):
    """전이 엔진/REV helper 예외를 route JSON 오류로 매핑한다.

    Args:
        exc: TransitionError/RevisionError 계열 예외.

    Returns:
        (flask response, status code) 튜플.
    """
    code = getattr(exc, "error_code", "TRANSITION_ERROR")
    status = getattr(exc, "status_code", 409)
    return jsonify({"success": False, "code": code, "message": str(exc)}), status


def _advance_after_approve(db, order, user_id, payload, idempotency_header, reason, now, drawing_gate_waived):
    """quest 완료에 따른 단계 전이를 정본 서비스에 맡긴다. 전이 결과(없으면 None)를 돌려준다."""
    return advance_stage_on_quest_completion(
        db,
        order_id=order.id,
        actor_user_id=user_id,
        scope_hash=_scope_hash(_QUEST_APPROVE_COMMAND, order.id),
        request_hash=_request_hash(payload),
        idempotency_key=_idempotency_key(payload, idempotency_header),
        reason=reason,
        source_screen='erp_dashboard',
        now=now,
        drawing_gate_waived=drawing_gate_waived,
    )


def _handed_alert_rows(db, order, from_stage, transition_result, user) -> list:
    """고객컨펌 → 생산 넘김이 실제로 일어났으면 영업 담당 알림 줄을 같은 트랜잭션에 만든다(2026-12-15).

    다시 보낸 요청(replay)이나 다른 단계 전이는 보내지 않는다. 알림이 깨져도 넘김은 그대로(빈 목록).
    """
    if normalize_stage_code(from_stage) != 'CONFIRM' or transition_result is None or transition_result.replayed:
        return []
    try:
        with db.begin_nested():  # 알림 줄이 DB 오류로 깨져도 넘김 쪽 쓰기는 살린다
            return apply_drawing_handed_to_production_alert(
                db, order, actor_user_id=user.id, actor_name=user.name or '')
    except Exception:  # noqa: BLE001 - 알림 실패가 넘김을 막으면 안 된다
        log_handled_exception("quest approve handed-to-production alert rows")
        return []


def _finalize_handed_alert(db, rows) -> None:
    """커밋 뒤 푸시 · 배지 · 실시간. 실패해도 넘김 결과는 그대로."""
    if not rows:
        return
    try:
        finalize_drawing_handed_to_production_alert(db, rows, invalidate_badges=invalidate_badge_cache_for_user_ids)
    except Exception:  # noqa: BLE001
        log_handled_exception("quest approve handed-to-production alert finalize")


def _record_assignee_approval(db, order, current_quest, user_id, username, now, current_stage_code,
                              current_stage_name, current_stage_norm, emergency_override, override_reason):
    """담당자 승인 기록을 quest 에 쓰고 승인 이벤트를 더한다. ``(is_complete, missing_teams)`` 를 돌려준다."""
    domain = None
    if current_stage_code in ('MEASURE', 'CONFIRM'):
        domain = 'SALES_DOMAIN'
    elif current_stage_code == 'DRAWING':
        domain = 'DRAWING_DOMAIN'

    if "assignee_approval" not in current_quest:
        current_quest["assignee_approval"] = {}

    current_quest["assignee_approval"] = {
        "approved": True,
        "approved_by": user_id,
        "approved_by_name": username,
        "approved_at": now.isoformat(),
    }
    current_quest["updated_at"] = now.isoformat()
    if current_quest.get("status") == "OPEN":
        current_quest["status"] = "IN_PROGRESS"

    is_complete = True
    missing_teams = []

    quest_event_payload = {
        'domain': domain or f'{current_stage_code}_DOMAIN',
        'action': 'QUEST_ASSIGNEE_APPROVED',
        'target': 'quest.assignee_approval',
        'stage': current_stage_norm,
        'before': 'not_approved',
        'after': 'approved',
        'change_method': 'API',
        'source_screen': 'erp_dashboard',
        'reason': f'{current_stage_name} 담당자 승인 완료',
        'is_override': emergency_override,
        'override_reason': override_reason if emergency_override else None,
    }
    quest_approval_event = OrderEvent(
        order_id=order.id,
        event_type='QUEST_APPROVAL_CHANGED',
        payload=quest_event_payload,
        created_by_user_id=user_id
    )
    db.add(quest_approval_event)
    return is_complete, missing_teams


def _record_team_approval(db, order, sd, user, user_id, username, now, current_quest, effective_team,
                          current_stage_code, current_stage_name, current_stage_norm,
                          emergency_override, override_reason):
    """팀 승인 기록을 quest 에 쓰고 승인 이벤트를 더한다. ``(is_complete, missing_teams)`` 를 돌려준다."""
    if not current_quest.get("team_approvals"):
        current_quest["team_approvals"] = {}

    current_quest["team_approvals"][effective_team] = {
        "approved": True,
        "approved_by": user_id,
        "approved_by_name": username,
        "approved_at": now.isoformat(),
        # 슬롯 키는 필수 팀이라 실제로 누른 팀이 지워진다 — 정규화 전 원문을 남긴다.
        "by_team": (user.team or "").strip().upper(),
    }
    current_quest["updated_at"] = now.isoformat()
    if current_quest.get("status") == "OPEN":
        current_quest["status"] = "IN_PROGRESS"

    is_complete, missing_teams = check_quest_approvals_complete(sd, current_stage_name)

    quest_event_payload = {
        'domain': f'{current_stage_code}_DOMAIN',
        'action': 'QUEST_APPROVAL_CHANGED',
        'target': f'quest.team_approvals.{effective_team}',
        'team': effective_team,
        'stage': current_stage_norm,
        'before': 'not_approved',
        'after': 'approved',
        'change_method': 'API',
        'source_screen': 'erp_dashboard',
        'reason': f'{effective_team} 팀 승인 완료',
        'is_override': emergency_override,
        'override_reason': override_reason if emergency_override else None,
    }
    quest_approval_event = OrderEvent(
        order_id=order.id,
        event_type='QUEST_APPROVAL_CHANGED',
        payload=quest_event_payload,
        created_by_user_id=user_id
    )
    db.add(quest_approval_event)
    return is_complete, missing_teams


def _complete_quest_record(sd, quest_index, current_quest, is_complete, current_stage_norm, username, now):
    """승인이 끝났으면 quest 를 COMPLETED 로 마킹하고, 고객컨펌이면 blueprint 에 고객 컨펌 사실을 남긴다."""
    sd["quests"][quest_index] = current_quest

    # 승인 완료 시 quest 를 COMPLETED 로 마킹한다(승인 bookkeeping).
    if is_complete:
        current_quest["status"] = "COMPLETED"
        current_quest["completed_at"] = now.isoformat()
        sd["quests"][quest_index] = current_quest

    # 고객컨펌 최종 승인 = 고객 컨펌 완료 사실. quest 종결과 같은 tx 로 blueprint 에 남긴다
    # (도면 revision 감사가 ``blueprint.customer_confirmed`` 를 고객확인 축으로 읽는다).
    if is_complete and current_stage_norm == 'CONFIRM':
        blueprint = sd.get("blueprint")
        if not isinstance(blueprint, dict):
            blueprint = {}
        blueprint["customer_confirmed"] = True
        blueprint["confirmed_at"] = now.isoformat()
        blueprint["confirmed_by"] = username
        sd["blueprint"] = blueprint


def _mark_measure_done_after_approve(db, order, user_id, auto_transitioned, current_stage_code):
    """실측→도면 전이가 실제로 일어났으면 실측완료 표시를 켠다. 원장 묶음 번호(없으면 None)를 돌려준다."""
    checklist_change_set = None
    if (
        auto_transitioned
        and current_stage_code == "MEASURE"
        and _has_measurement_checklist(order)
    ):
        checklist_change_set = str(uuid.uuid4())
        if not mark_checklist_flag(
            db, order, _MEASURE_DONE_FIELD, True,
            actor_user_id=user_id,
            change_set_id=checklist_change_set,
        ):
            # 이미 켜져 있었다 — 원장 행이 없으므로 감사 헤더도 남기지 않는다.
            checklist_change_set = None
    return checklist_change_set


def _approved_next_stage_name(order, current_stage_name, transition_result, cs_completed):
    """승인 답에 실을 다음 단계 이름을 돌려준다(없으면 None)."""
    next_stage_for_response = None
    CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}
    if transition_result is not None or cs_completed:
        # 전이가 실제로 일어났으면 엔진이 쓴 현재 stage 가 정답(추정값 금지).
        next_stage_code = order.erp_stage_code
    else:
        next_stage_code = get_next_stage_for_completed_quest(current_stage_name)
    if next_stage_code:
        next_stage_for_response = CODE_TO_STAGE_NAME.get(next_stage_code, next_stage_code)
    return next_stage_for_response
