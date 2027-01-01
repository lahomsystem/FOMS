"""
Quest API (단계별 퀘스트 시스템).
GET/POST /api/orders/<id>/quest, POST /approve, PUT /status
"""

import copy
import datetime
import hashlib
import json
import uuid
from foms.services.error_logging import log_handled_exception
from flask import Blueprint, request, jsonify, session
from sqlalchemy.orm.attributes import flag_modified

from db import get_db
from models import Order, User, OrderEvent
from foms.web.auth import log_access, login_required, role_required
from foms.services.audit_message_display import describe_field_change
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.orders.quest_approve_cta import display_quest_title
from foms.services.orders.team_labels import team_label
from foms.services.orders.quest_approve_authz import (
    approval_slot_team as _approval_slot_team,
    authorize_quest_approve as _authorize_quest_approve,
    find_stage_quest as _find_stage_quest,
    required_teams_for_stage as _required_teams_for_stage,  # noqa: F401  # 시험이 모듈 속성으로 꺼내 쓴다
)
from foms.services.erp_policy import (
    get_stage,
    STAGE_LABELS,
    STAGE_NAME_TO_CODE,
    get_quest_template_for_stage,
    create_quest_from_template,
    check_quest_approvals_complete,
    get_next_stage_for_completed_quest,
)
from foms.services.orders.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.services.erp_permissions import can_edit_erp
from foms.services.orders.cs_complete_service import (
    complete_order_as_cs,
    cs_complete_replay,
    cs_gate_code,
)
from foms.services.orders.order_transition_service import TransitionError
from foms.services.orders.quest_transition_service import (
    advance_stage_on_quest_completion,
    find_stage_quest_for_approve,
    stage_advance_target,
)
from foms.services.orders.regional_checklist import mark_checklist_flag
from foms.services.orders.revision import RevisionError, lock_order_row
from foms.services.orders.confirm_drawing_gate import confirm_exit_block, normalize_stage_code
from foms.services.orders.final_drawing_gate import final_drawing_block
from foms.services.notifications.drawing_handed_to_production import (
    apply_drawing_handed_to_production_alert,
    finalize_drawing_handed_to_production_alert,
)
from foms.api.notifications import invalidate_badge_cache_for_user_ids
from foms.api.partner.channel_push import auto_drawing_push
from foms.services.auth.partner_scope import is_partner_order
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)


quest_bp = Blueprint('quest', __name__, url_prefix='/api')



def _audit_quest(order, action, user_id, note=None, extra=None) -> None:
    """퀘스트 행위 1건을 구조화 감사로 남긴다(내용은 :func:`build_order_action_audit`)."""
    message, actor, fields = build_order_action_audit(order, action, user_id, note=note, extra=extra)
    log_access(message, actor, **fields)


@quest_bp.route('/orders/<int:order_id>/quest', methods=['GET'])
@login_required
def api_order_quest_get(order_id):
    """현재 단계의 Quest 조회"""
    try:
        db = get_db()
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        sd = order.structured_data or {}
        current_stage_code = get_stage(sd)  # 영문 코드 (예: 'RECEIVED')

        if not current_stage_code:
            return jsonify({'success': True, 'quest': None, 'stage': None})

        # 도면 단계는 퀘스트 승인 흐름을 사용하지 않음 (도면 전달/고객컨펌 완료 흐름으로 관리)
        if current_stage_code == 'DRAWING':
            return jsonify({
                'success': True,
                'quest': None,
                'stage': current_stage_code,
                'stage_label': STAGE_LABELS.get(current_stage_code, current_stage_code),
                'message': '도면 단계 퀘스트는 비활성화되었습니다.'
            })

        # 영문 코드를 한글 단계명으로 변환 (quest의 stage는 한글 단계명으로 저장될 수 있음)
        CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}
        current_stage_name = CODE_TO_STAGE_NAME.get(current_stage_code, current_stage_code)

        # 현재 단계의 quest 찾기 (한글 단계명 또는 영문 코드 모두 확인)
        quests = sd.get("quests") or []
        current_quest = None
        for q in quests:
            if isinstance(q, dict):
                quest_stage = q.get("stage")
                if quest_stage == current_stage_name or quest_stage == current_stage_code:
                    current_quest = q
                    break

        # quest가 없으면 템플릿에서 표시용으로 합성만 한다 (비영속).
        # GET은 순수 read — 저장/생성은 기존 mutation(POST/PUT) 경로에서만 수행한다.
        if not current_quest:
            quest_tpl = get_quest_template_for_stage(current_stage_code)
            if quest_tpl:
                owner_person = session.get('username') or ''
                current_quest = create_quest_from_template(current_stage_code, owner_person, sd)
        if current_quest:
            current_quest = {**current_quest, "title": display_quest_title(current_stage_code, current_quest.get("title"))}

        return jsonify({
            'success': True,
            'quest': current_quest,
            'stage': current_stage_code,
            'stage_label': STAGE_LABELS.get(current_stage_code, current_stage_code),
        })
    except Exception:
        log_handled_exception()
        return jsonify({'success': False, 'message': '승인 상태를 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@quest_bp.route('/orders/<int:order_id>/quest', methods=['POST'])
@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_order_quest_create(order_id):
    """Quest 생성 (현재 단계 기준)"""
    try:
        db = get_db()
        order = lock_order_row(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        payload = request.get_json(silent=True) or {}
        stage = payload.get('stage') or get_stage(order.structured_data or {})

        if not stage:
            return jsonify({'success': False, 'message': '단계가 지정되지 않았습니다.'}), 400

        # 도면 단계는 퀘스트 생성 비활성화
        stage_code = STAGE_NAME_TO_CODE.get(stage, stage)
        if stage_code == 'DRAWING':
            return jsonify({'success': False, 'message': '도면 단계 퀘스트는 비활성화되었습니다.'}), 400

        # 이미 해당 단계의 quest가 있는지 확인 — quest.stage 는 한글명('실측')으로도, 코드('MEASURE')로도
        # 저장돼 있어 별칭 두 가지를 모두 본다(정확 일치만 보면 한글 저장형이 있는데 하나 더 만든다).
        sd = copy.deepcopy(order.structured_data or {})
        if not sd.get("quests"):
            sd["quests"] = []

        CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}
        stage_name = CODE_TO_STAGE_NAME.get(stage_code, stage_code)
        existing, _existing_index = _find_stage_quest(sd, stage_name, stage_code)

        if existing:
            return jsonify({'success': False, 'message': '이미 해당 단계의 Quest가 존재합니다.'}), 400

        # Quest 생성
        owner_person = payload.get('owner_person') or session.get('username') or ''
        new_quest = create_quest_from_template(stage, owner_person, sd)

        if not new_quest:
            return jsonify({'success': False, 'message': 'Quest 템플릿을 찾을 수 없습니다.'}), 400

        sd["quests"].append(new_quest)
        # 프로젝트 규약(deepcopy → 수정 → 재대입 → flag_modified)을 따른다. 예전 버그는 로드된 dict 를
        # 제자리에서 고쳐 같은 객체를 재대입해 dirty 가 안 잡힌 것.
        order.structured_data = sd
        flag_modified(order, "structured_data")
        order.updated_at = datetime.datetime.now()
        _audit_quest(order, "QUEST_CREATED", session.get('user_id'), note=stage,
                     extra={"stage": stage, "owner": owner_person})
        db.commit()
        # P1-2: quest 생성은 structured_data.quests 에 한 줄을 더할 뿐 단계를 바꾸지 않는다.
        # quests 는 7 family 캐시 DTO 어디에도 없다(퀘스트 배지는 캐시 밖 행 DTO 가 만든다).
        # broad 대신 orders 만 여유로 비운다.
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_ORDERS,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)

        return jsonify({'success': True, 'quest': new_quest})
    except Exception:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("quest rollback")
        log_handled_exception()
        return jsonify({'success': False, 'message': '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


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


@quest_bp.route('/orders/<int:order_id>/quest/approve', methods=['POST'])
@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_order_quest_approve(order_id):
    """팀별/담당자 Quest 승인 — 요청 본문 · 세션 사용자 · ``Idempotency-Key`` 머리글을 읽어 본체에 넘긴다.

    본체는 :func:`approve_quest_from_payload`(승인 대기 '단계 넘기기' 실행기와 같은 본체 — D206).
    """
    return approve_quest_from_payload(
        order_id, request.get_json(silent=True) or {}, session.get('user_id'), session.get('username'),
        idempotency_header=request.headers.get("Idempotency-Key"),
    )


def approve_quest_from_payload(order_id, payload, user_id, username, *, idempotency_header=None):
    """팀별/담당자 Quest 승인 (권한 게이트 + 승인 기록). 상태 전이는 STATE-QUEST-01 하류.

    지금 길(:func:`api_order_quest_approve`)과 승인 대기 실행기(``foms/api/erp_action_runners.py``)가 같은
    본체를 부른다(설계서 2026-11-14-foms-graft 3.12). 떼어 낼 때 바꾼 것은 요청 본문 · 세션 사용자 번호 ·
    세션 아이디 · ``Idempotency-Key`` 머리글을 인자로 받은 것뿐이다 — 판정 · 순서 · 글 · 로그 · 커밋 자리는
    그대로다. 로그인 · 역할(장식자)과 앞 문지기(주문 정책 가드)는 부르는 쪽 몫이다.

    Args:
        order_id: 대상 주문 번호.
        payload: 요청 본문 dict(``team`` · ``emergency_override`` · ``admin_override`` …).
        user_id: 승인하는 사용자 번호(지금 길은 ``session['user_id']``).
        username: 승인하는 사람 아이디(지금 길은 ``session['username']`` — ``approved_by_name`` 등에 남는다).
        idempotency_header: ``Idempotency-Key`` 머리글 값(없으면 본문 ``idempotency_key`` 만 본다).

    Returns:
        Flask 답(지금 길이 그대로 돌려준다).
    """
    try:
        db = get_db()
        # 첫 조회부터 행 잠금 — 판정(도면 게이트 포함)·승인 기록·전이가 모두 같은 잠금 아래다.
        # 잠그기 전에 읽은 sd 로 판정하면 승인 도중 커밋된 수정요청(RETURNED)을 덮는다(2a-2).
        order = lock_order_row(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        team = (payload.get('team') or '').strip()
        emergency_override = payload.get('emergency_override', False)
        override_reason = payload.get('override_reason', '').strip()

        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        actor_team = normalize_team(user.team)

        # 권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
        # admin_override(업무 게이트 축)와 emergency_override(권한 소유 축)는 서로 독립이다.
        admin_err = admin_override_error(user, payload)
        if admin_err is not None:
            log_admin_override_denied(
                db, order_id=order_id, gate=admin_err[0].get_json().get('code'),
                route='quest.api_order_quest_approve', user=user)
            return admin_err
        admin_override = resolve_admin_override(user, payload)
        # 승격 전 초안: 승인 기록부터 초안 sd 에 쓰므로 전이 백스톱만으로는 늦다(draft_guard).
        # 관리자 뚫기로도 못 넘는다 — 저장(승격)이 먼저다.
        if is_unpromoted_draft(order):
            return jsonify(draft_not_promoted_body(order_id)), 409
        punched: list = []

        sd = order.structured_data or {}
        current_stage_code = get_stage(sd)

        if not current_stage_code:
            return jsonify({'success': False, 'message': '현재 단계가 없습니다.'}), 400
        # DRAWING 단독 승인은 전용 경로(도면 전달·수령확정)로만 — command-required 거부.
        # 관리자가 admin_override 를 켜면 이 게이트만 건너뛴다. 하류 전이가 409 를 내면
        # 그대로 돌려준다(그 계층에는 override 를 넘기지 않는다).
        if current_stage_code in _COMMAND_REQUIRED_STAGES:
            if admin_override is None:
                return jsonify({
                    'success': False,
                    'code': 'COMMAND_REQUIRED',
                    'message': (
                        f'{STAGE_LABELS.get(current_stage_code, current_stage_code)} 단계는 '
                        f'단독 퀘스트 승인이 아니라 전용 command로 진행해야 합니다.'
                    ),
                }), 409
            punched.append('COMMAND_REQUIRED')

        # 고객컨펌 → 생산 도면 게이트(C21·M3, 2a-2): 도면이 고객컨펌 완료(CONFIRMED)이 아니면
        # 일반 승인·재전이 모두 막는다. 단계값은 한글('고객컨펌')도 정규화해 본다. 관리자는
        # admin_override(사유)로만 뚫고, 그때만 전이 엔진 방어선을 waive 한다.
        current_stage_norm = normalize_stage_code(current_stage_code)
        drawing_block = confirm_exit_block(sd) if current_stage_norm == 'CONFIRM' else None
        if drawing_block is not None:
            if admin_override is None:
                return jsonify({
                    'success': False, 'code': drawing_block.code,
                    'message': drawing_block.reason, 'drawing_status': drawing_block.drawing_status,
                }), 409
            punched.append(drawing_block.code)
        drawing_gate_waived = 'DRAWING_STATUS' in punched

        CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}
        current_stage_name = CODE_TO_STAGE_NAME.get(current_stage_code, current_stage_code)

        # 같은 단계 quest 가 여럿이면 표시 SSOT 와 같은 규칙(활성 최신 → 완료 최신)으로 고른다.
        current_quest, quest_index = find_stage_quest_for_approve(sd, current_stage_name, current_stage_code)

        if not current_quest:
            # 전이 직후의 stale 재요청(연타·같은 키·옛 화면) 방어. 예: 고객 컨펌 최종 승인으로
            # stage 가 PRODUCTION 이 된 뒤 같은 버튼이 다시 오면 현 단계 quest 가 없어
            # 템플릿으로 PRODUCTION quest 를 만들고 무관한 팀 승인을 남겨 제작 완료 게이트를
            # 잠갔다(2026-09-20 CEO 판정 P1). 팀을 명시하지 않은 요청이고, 이미 종결된 quest 의
            # 다음 단계가 지금 단계면 그 요청은 이미 처리된 것이다.
            if not team and _already_transitioned_into(sd, current_stage_code):
                return jsonify({
                    'success': False,
                    'code': 'ALREADY_TRANSITIONED',
                    'message': (
                        f'이미 {STAGE_LABELS.get(current_stage_code, current_stage_code)} '
                        f'단계로 넘어간 주문입니다. 화면을 새로고침하세요.'
                    ),
                }), 409
            owner_person = username or ''
            current_quest = create_quest_from_template(current_stage_name, owner_person, sd)
            if not current_quest:
                return jsonify({'success': False, 'message': 'Quest 템플릿을 찾을 수 없습니다.'}), 400
            if not sd.get("quests"):
                sd["quests"] = []
            sd["quests"].append(current_quest)
            quest_index = len(sd["quests"]) - 1

        # ── 권한 게이트 (AUTH-QUEST-01): 권한만 판정. 상태 전이·기록은 하지 않는다. ──
        allowed, deny_status, deny_msg = _authorize_quest_approve(
            db, user, order, current_stage_code, current_quest,
            emergency_override=emergency_override, override_reason=override_reason,
        )
        if not allowed:
            return jsonify({'success': False, 'message': deny_msg}), deny_status

        # 고객컨펌 → 생산: 최종 도면을 다 올려야 넘긴다(2026-12-15). 권한 판정 뒤에 둬서
        # 넘길 권한이 없는 사람(영업 등)은 지금처럼 403 을 받는다. 관리자는 사유로만 뚫는다.
        final_block = final_drawing_block(order, sd=sd, stage=current_stage_norm)
        if final_block is not None:
            if admin_override is None:
                return jsonify({
                    'success': False, 'code': final_block.code,
                    'message': final_block.reason, 'drawing_status': final_block.drawing_status,
                }), 409
            punched.append(final_block.code)
            drawing_gate_waived = True

        username = username or ''
        now = datetime.datetime.now()

        # ── 재전이: 강제 단계 변경(regress)으로 되돌아온 뒤 완료 quest 가 그대로 남아 있으면
        # 승인 기록(assignee_approval·team_approvals·completed_at)은 손대지 않고 전이만 다시 건다.
        # 예전엔 이 경로가 승인 기록을 actor 로 덮어쓰고 가짜 QUEST_APPROVAL_CHANGED 를 남겼다
        # (2026-09-20 스테이징 #4382). 다음 단계가 없는 COMPLETED(PRODUCTION/CS 등)는 대상이 아니다.
        # 활성 quest 가 있으면 그 quest 를 잡아 정상 승인 경로를 탄다(2026-09-20 리뷰 P2).
        quest_done = str(current_quest.get('status', 'OPEN')).upper() == 'COMPLETED'
        # CS 는 _STAGE_ADVANCE 밖이지만 완료 quest 인데 CS 에 남은 주문(CS-AUTO-COMPLETE-01 전
        # 승인분·보류로 막혔던 건)을 같은 버튼으로 최종 완료까지 다시 보낸다.
        if quest_done and current_stage_code == 'CS':
            _audit_quest(order, 'QUEST_APPROVED', user_id, note='재전이',
                         extra={'team': team, 'retransition': True})
            completed, blocked, failed = _complete_cs_after_approve(
                db, order, user, user_id, payload, idempotency_header)
            if failed is not None:
                return failed
            db.commit()
            from foms.services.common.dashboard_cache import invalidate_all_dashboard_slice_caches

            invalidate_all_dashboard_slice_caches()
            return jsonify({
                'success': True,
                'quest': current_quest,
                'all_approved': True,
                'missing_teams': [],
                'auto_transitioned': completed,
                'retransitioned': True,
                'completion_blocked': blocked,
                'next_stage': CODE_TO_STAGE_NAME.get('COMPLETED', 'COMPLETED') if completed else None,
            })

        is_retransition = (
            quest_done
            and stage_advance_target(current_stage_code) is not None
        )
        if is_retransition:
            _audit_quest(order, 'QUEST_APPROVED', user_id, note='재전이',
                         extra={'team': team, 'retransition': True})
            try:
                transition_result = _advance_after_approve(
                    db, order, user_id, payload, idempotency_header,
                    f'{current_stage_name} 최종 승인(협력사 제작 요청 뒤)' if is_partner_order(order)
                    else f'{current_stage_name} 재전이(완료 quest, 강제 단계 변경 뒤)', now, drawing_gate_waived,
                )
            except (TransitionError, RevisionError) as exc:
                db.rollback()
                return _transition_error_response(exc)
            if admin_override is not None and punched:
                record_admin_override_event(
                    db, order, override=admin_override, gates=punched,
                    route='quest.api_order_quest_approve', axis='QUEST',
                    from_value='', to_value='')
            handed_rows = _handed_alert_rows(db, order, current_stage_code, transition_result, user)
            db.commit()
            _finalize_handed_alert(db, handed_rows)
            # P1-2: 재전이는 transition_order → execute_order_mutation 이라 MUT-CACHE-01 리스너가
            # 커밋 직후 떠난/도착한 단계 family 를 비운다(도메인 탭 없는 단계가 끼면 broad).
            # 승인 기록은 건드리지 않으므로 여기서는 orders 만 여유로 비운다.
            from foms.services.common.dashboard_cache import (
                DASHBOARD_FAMILY_ORDERS,
                invalidate_dashboard_families,
            )

            invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)
            push_note = None
            if (current_stage_code == 'CONFIRM' and not drawing_gate_waived
                    and transition_result is not None and not transition_result.replayed):
                # 협력사 주문이면 방금 넘긴 최종 도면을 발주방에 한 번 보낸다(2026-12-29 사장님 "생산으로 넘길 때").
                # 넘김은 이미 커밋됐다. 못 보내도 넘김은 그대로고, 넘긴 사람에게 한 줄로 알린다.
                push_note = auto_drawing_push(db, user, order_id)
            next_code = order.erp_stage_code
            return jsonify({
                'success': True,
                'quest': current_quest,
                'all_approved': True,
                'missing_teams': [],
                'auto_transitioned': transition_result is not None and not transition_result.replayed,
                'retransitioned': True,
                'next_stage': CODE_TO_STAGE_NAME.get(next_code, next_code),
                **({'push_note': push_note} if push_note else {}),
            })

        # 승인 슬롯 팀: actor 의 소속 팀이 아니라 **필수 팀 중 actor 가 자격을 갖는 팀**이다.
        # 완료 판정(check_quest_approvals_complete)이 필수 팀 이름으로 정확 일치만 보기 때문에,
        # 경리팀(ACCOUNTING)이 CS 필수 quest 를 승인하면 슬롯 키는 CS 여야 그 칸이 채워진다.
        # 실제로 누른 팀은 아래 슬롯 값의 by_team 에 원문 그대로 남긴다.
        effective_team = _approval_slot_team(
            db, user, order, current_stage_code, current_quest,
            payload_team=team, emergency_override=emergency_override,
        ) or actor_team

        approval_mode = current_quest.get("approval_mode", "team")

        if approval_mode == "assignee":
            is_complete, missing_teams = _record_assignee_approval(
                db, order, current_quest, user_id, username, now, current_stage_code,
                current_stage_name, current_stage_norm, emergency_override, override_reason)

        else:
            if not effective_team:
                return jsonify({'success': False, 'message': '팀이 지정되지 않았습니다.'}), 400

            is_complete, missing_teams = _record_team_approval(
                db, order, sd, user, user_id, username, now, current_quest, effective_team,
                current_stage_code, current_stage_name, current_stage_norm,
                emergency_override, override_reason)

        _complete_quest_record(
            sd, quest_index, current_quest, is_complete, current_stage_norm, username, now)

        order.structured_data = sd
        flag_modified(order, "structured_data")
        order.updated_at = now
        sync_erp_flat_columns(order, sd)
        _audit_quest(order, "QUEST_APPROVED", user_id, note=team, extra={"team": team})

        # 최종 승인 → stage 전이(STATE-QUEST-01). 라우트는 stage 를 직접 쓰지 않고 정본 서비스에
        # 위임한다. 승인 기록을 먼저 order 에 반영해 두어야 전이 엔진의 structured_data 스냅샷에
        # 승인이 포함된다(승인·전이가 한 tx·한 commit 에 원자적으로 남는다).
        # RECEIVED→MEASURE, MEASURE→DRAWING, CONFIRM→PRODUCTION 만 advance 하고 그 밖의 stage 는
        # None(no-op).
        auto_transitioned = False
        transition_result = None
        if is_complete:
            try:
                transition_result = _advance_after_approve(
                    db, order, user_id, payload, idempotency_header,
                    f'{current_stage_name} 최종 승인', now, drawing_gate_waived,
                )
            except (TransitionError, RevisionError) as exc:
                db.rollback()
                return _transition_error_response(exc)
            auto_transitioned = transition_result is not None and not transition_result.replayed

        # CS 최종 승인 = 최종 완료(CS-AUTO-COMPLETE-01). 완료 정본 서비스를 같은 tx 로 탄다.
        cs_completed = False
        completion_blocked = None
        if is_complete and current_stage_code == 'CS':
            cs_completed, completion_blocked, failed = _complete_cs_after_approve(
                db, order, user, user_id, payload, idempotency_header)
            if failed is not None:
                return failed
            auto_transitioned = auto_transitioned or cs_completed

        if admin_override is not None and punched:
            record_admin_override_event(
                db, order, override=admin_override, gates=punched,
                route='quest.api_order_quest_approve', axis='QUEST',
                from_value='', to_value='')

        # MEASURE→DRAWING 이 실제로 일어났으면 실측완료 표시도 같은 tx 에서 켠다.
        # 체크박스 경로와 **같은 공용 writer** 를 써서 원장 path·OrderEvent 타입이 갈라지지
        # 않게 한다(감사 화면이 한 축으로 읽는다). replay 는 side effect 가 없어야 하므로
        # auto_transitioned(=전이 발생, replay 아님)만 통과시킨다.
        checklist_change_set = _mark_measure_done_after_approve(
            db, order, user_id, auto_transitioned, current_stage_code)
        handed_rows = _handed_alert_rows(db, order, current_stage_code, transition_result, user)

        db.commit()
        _finalize_handed_alert(db, handed_rows)
        # P1-2: 승인 기록(quests·blueprint.customer_confirmed)은 7 family 캐시 DTO 에 없다 —
        # 승인 배지·고객확인 표시는 캐시 밖 행 DTO 가 만든다. 최종 승인이 단계를 옮기면 그 전이는
        # transition_order → execute_order_mutation 이라 MUT-CACHE-01 리스너가 떠난/도착한 단계
        # family 를 비우고(실측→도면이면 실측완료 체크도 떠난 실측 family 로 함께 비워진다),
        # 도메인 탭 없는 단계가 끼면 broad 로 비운다. 그래서 여기서는 orders 만 여유로 비운다.
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_ORDERS,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)

        if checklist_change_set:
            # 원장과 같은 change_set 으로 묶어야 관리자 감사 화면이 조인한다(AUDIT-GAP-01).
            checklist_audit_context = order_audit_context(order)
            log_access(
                describe_field_change(
                    order_id=order.id, field=_MEASURE_DONE_FIELD,
                    before=False, after=True, has_before=True, **checklist_audit_context,
                ),
                user_id,
                action="ORDER_CHECKLIST_UPDATED", target_type="order", target_id=order.id,
                detail={"field": _MEASURE_DONE_FIELD, "before": False, "after": True,
                        "change_set": checklist_change_set, **checklist_audit_context},
            )

        next_stage_for_response = None
        if is_complete:
            next_stage_for_response = _approved_next_stage_name(
                order, current_stage_name, transition_result, cs_completed)

        return jsonify({
            'success': True,
            'quest': current_quest,
            'all_approved': is_complete,
            'missing_teams': missing_teams,
            'missing_team_labels': [team_label(t) for t in missing_teams],
            'auto_transitioned': auto_transitioned,
            'retransitioned': False,
            'completion_blocked': completion_blocked,
            'next_stage': next_stage_for_response,
        })
    except Exception:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("quest rollback")
        log_handled_exception()
        return jsonify({'success': False, 'message': '승인하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500


@quest_bp.route('/orders/<int:order_id>/quest/status', methods=['PUT'])
@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_order_quest_update_status(order_id):
    """Quest 상태 수동 업데이트 (OPEN, IN_PROGRESS, COMPLETED)"""
    try:
        db = get_db()
        order = lock_order_row(db, order_id)
        if not order:
            return jsonify({'success': False, 'message': '주문을 찾을 수 없습니다.'}), 404

        payload = request.get_json(silent=True) or {}
        status = payload.get('status')
        owner_person = payload.get('owner_person')
        reason = str(payload.get('reason') or '').strip()

        if status not in ['OPEN', 'IN_PROGRESS', 'COMPLETED']:
            return jsonify({'success': False, 'message': '유효하지 않은 상태입니다.'}), 400

        user_id = session.get('user_id')
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            return jsonify({'success': False, 'message': '사용자를 찾을 수 없습니다.'}), 401

        # 수동 COMPLETED 는 승인 없이 단계 게이트를 여는 행위라 관리자만, 사유 필수.
        if status == 'COMPLETED':
            role = (user.role or '').strip().upper()
            if role not in ('ADMIN', 'MANAGER'):
                return jsonify({
                    'success': False,
                    'code': 'ROLE_REQUIRED',
                    'message': '퀘스트 수동 완료는 관리자만 할 수 있습니다.',
                }), 403
            if not reason:
                return jsonify({
                    'success': False,
                    'code': 'REASON_REQUIRED',
                    'message': '사유를 입력하세요.',
                }), 400

        sd = copy.deepcopy(order.structured_data or {})
        current_stage_code = get_stage(sd)

        if not current_stage_code:
            return jsonify({'success': False, 'message': '현재 단계가 없습니다.'}), 400

        # quest.stage 는 한글명 또는 코드 — approve 라우트와 같은 별칭 매칭(정확 일치만 보면
        # '고객컨펌' 저장형을 stage CONFIRM 에서 못 찾아 404 였다).
        CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}
        current_stage_name = CODE_TO_STAGE_NAME.get(current_stage_code, current_stage_code)
        quest, quest_index = _find_stage_quest(sd, current_stage_name, current_stage_code)

        if not quest:
            return jsonify({'success': False, 'message': 'Quest를 찾을 수 없습니다.'}), 404

        now = datetime.datetime.now()
        new_q = dict(quest)
        new_q["status"] = status
        new_q["updated_at"] = now.isoformat()

        if owner_person:
            new_q["owner_person"] = owner_person

        if status == "COMPLETED":
            if not new_q.get("completed_at"):
                new_q["completed_at"] = now.isoformat()
            new_q["manual_status"] = {
                "status": status, "by": user_id, "at": now.isoformat(), "reason": reason,
            }

        quests = list(sd.get("quests") or [])
        quests[quest_index] = new_q
        sd["quests"] = quests
        order.structured_data = sd
        flag_modified(order, "structured_data")
        order.updated_at = now
        _audit_quest(order, "QUEST_STATUS_CHANGED", user_id, note=status,
                     extra={"status": status, "reason": reason})
        db.commit()
        # P1-2: 이 경로는 quests[i] 의 status·owner_person 만 바꾸고 단계는 그대로다(전이는
        # approve 라우트 몫). quests 는 7 family 캐시 DTO 에 없으므로 orders 만 여유로 비운다.
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_ORDERS,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)

        return jsonify({'success': True, 'quest': new_q})
    except Exception:
        db = get_db()
        try:
            db.rollback()
        except Exception:
            log_handled_exception("quest rollback")
        log_handled_exception()
        return jsonify({'success': False, 'message': '처리하지 못했습니다. 잠시 뒤 다시 해 주세요.'}), 500
