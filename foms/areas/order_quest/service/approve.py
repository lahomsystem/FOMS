"""승인 한 번을 처리한다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.api.partner.channel_push import auto_drawing_push
from foms.areas.order_quest.service.approve_checks import (
    APPROVE_ROUTE,
    STAGE_CODE_TO_NAME,
    Answer,
    Approval,
    refuse_approval,
)
from foms.areas.order_quest.service.approve_steps import (
    MEASURE_DONE_FIELD,
    advance_after_approve,
    approved_next_stage_name,
    audit_quest,
    complete_cs_after_approve,
    complete_quest_record,
    finalize_handed_alert,
    handed_alert_rows,
    mark_measure_done_after_approve,
    record_assignee_approval,
    record_team_approval,
    transition_error_response,
)
from foms.areas.order_rules.service.policy import normalize_team
from foms.areas.order_rules.service.quest_approve_authz import approval_slot_team
from foms.areas.order_rules.service.quest_transition import stage_advance_target
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns
from foms.areas.order_rules.service.team_labels import team_label
from foms.areas.order_rules.service.transition import TransitionResult
from foms.areas.order_rules.service.transition_commands import TransitionError
from foms.areas.order_stage.service.admin_override import record_admin_override_event
from foms.core.auth import log_access
from foms.core.cache import (
    DASHBOARD_FAMILY_ORDERS,
    invalidate_all_dashboard_slice_caches,
    invalidate_dashboard_families,
)
from foms.core.db import get_db
from foms.core.order_doc import RevisionError, lock_order_row
from foms.services.audit_message_display import describe_field_change
from foms.services.auth.partner_scope import is_partner_order
from foms.services.error_logging import log_handled_exception
from foms.services.orders.audit_order_context import order_audit_context
from models import User


@dataclass
class _Moved:
    """승인이 끝난 뒤 단계를 옮긴 결과."""

    transition: Optional[TransitionResult] = None
    auto_transitioned: bool = False
    cs_completed: bool = False
    completion_blocked: Optional[dict[str, str]] = None
    refusal: Optional[Answer] = None


def approve_quest_from_payload(
    order_id: int, payload: dict[str, Any], user_id: Any, username: Optional[str], *,
    idempotency_header: Optional[str] = None,
) -> Answer:
    """팀별 · 담당자 quest 를 승인하고, 승인이 다 모이면 다음 단계로 넘긴다.

    승인 주소와 승인 대기 실행기가 같은 본체를 부른다. 로그인 · 역할 · 주문을 고칠 권한은 부르는 쪽이 먼저 본다.

    Args:
        order_id: 대상 주문 번호.
        payload: 요청 본문(``team`` · ``emergency_override`` · ``admin_override`` …).
        user_id: 승인하는 사용자 번호.
        username: 승인하는 사람 아이디(``approved_by_name`` 등에 남는다).
        idempotency_header: ``Idempotency-Key`` 머리글 값(없으면 본문 ``idempotency_key`` 만 본다).

    Returns:
        ``(본문, 상태 번호)``.
    """
    try:
        return _approve(order_id, payload, user_id, username, idempotency_header)
    except Exception:  # noqa: BLE001 — 무엇이 깨지든 되돌리고 화면이 읽을 수 있는 500 으로 답한다
        answer = undo_after_crash("승인하지 못했습니다. 잠시 뒤 다시 해 주세요.")
        log_handled_exception()
        return answer


def undo_after_crash(failed: str) -> Answer:
    """처리하다 깨졌을 때 쓰던 것을 되돌리고 ``failed`` 를 보일 500 답을 만든다.

    처음 오류는 부른 쪽이 ``except`` 안에서 기록한다.
    """
    db = get_db()
    try:
        db.rollback()
    except Exception:  # noqa: BLE001 — 되돌리기까지 깨져도 처음 오류를 답해야 한다
        log_handled_exception("quest rollback")
    return {'success': False, 'message': failed}, 500


def _approve(
    order_id: int, payload: dict[str, Any], user_id: Any, username: Optional[str], idempotency_header: Optional[str],
) -> Answer:
    """주문을 잠그고 확인한 뒤, 이미 끝난 quest 면 전이만 다시 걸고 아니면 승인한다."""
    db = get_db()
    # 처음 읽을 때부터 잠근다. 잠그기 전에 읽은 것으로 판정하면 그사이 저장된 도면 수정요청을 덮는다.
    order = lock_order_row(db, order_id)
    if not order:
        return {'success': False, 'message': '주문을 찾을 수 없습니다.'}, 404
    team = (payload.get('team') or '').strip()
    emergency_override = payload.get('emergency_override', False)
    override_reason = payload.get('override_reason', '').strip()
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return {'success': False, 'message': '사용자를 찾을 수 없습니다.'}, 401

    approval = Approval(
        db=db, order=order, user=user, user_id=user_id, username=username or '', payload=payload,
        idempotency_header=idempotency_header, team=team, emergency_override=emergency_override,
        override_reason=override_reason,
    )
    refusal = refuse_approval(approval)
    if refusal is not None:
        return refusal
    if str(approval.quest.get('status', 'OPEN')).upper() == 'COMPLETED':
        if approval.stage_code == 'CS':
            return _complete_cs_again(approval)
        if stage_advance_target(approval.stage_code) is not None:
            return _advance_again(approval)
    return _approve_open_quest(approval)


def _complete_cs_again(approval: Approval) -> Answer:
    """승인은 끝났는데 CS 에 남은 주문(보류로 막혔던 것 등)을 같은 버튼으로 최종 완료까지 다시 보낸다."""
    audit_quest(approval.order, 'QUEST_APPROVED', approval.user_id, note='재전이',
                 extra={'team': approval.team, 'retransition': True})
    completed, blocked, refusal = complete_cs_after_approve(
        approval.db, approval.order, approval.user, approval.user_id, approval.payload, approval.idempotency_header)
    if refusal is not None:
        return refusal
    approval.db.commit()
    invalidate_all_dashboard_slice_caches()
    return {
        'success': True,
        'quest': approval.quest,
        'all_approved': True,
        'missing_teams': [],
        'auto_transitioned': completed,
        'retransitioned': True,
        'completion_blocked': blocked,
        'next_stage': STAGE_CODE_TO_NAME.get('COMPLETED', 'COMPLETED') if completed else None,
    }, 200


def _advance_again(approval: Approval) -> Answer:
    """승인은 끝났는데 단계가 그대로인 주문. 승인 기록은 손대지 않고 단계만 넘긴다.

    강제 단계 변경으로 되돌아온 주문이거나, 협력사가 제작을 요청해 최종 도면을 기다리던 주문이다.
    """
    now = datetime.datetime.now()
    audit_quest(approval.order, 'QUEST_APPROVED', approval.user_id, note='재전이',
                 extra={'team': approval.team, 'retransition': True})
    why = '최종 승인(협력사 제작 요청 뒤)' if is_partner_order(approval.order) else '재전이(완료 quest, 강제 단계 변경 뒤)'
    transition, refusal = _advance(approval, f'{approval.stage_name} {why}', now)
    if refusal is not None:
        return refusal
    _record_admin_override(approval)
    _commit_and_notify(approval, transition)
    push_note = _send_to_factory_room(approval, transition)
    next_code = approval.order.erp_stage_code
    return {
        'success': True,
        'quest': approval.quest,
        'all_approved': True,
        'missing_teams': [],
        'auto_transitioned': transition is not None and not transition.replayed,
        'retransitioned': True,
        'next_stage': STAGE_CODE_TO_NAME.get(next_code, next_code),
        **({'push_note': push_note} if push_note else {}),
    }, 200


def _send_to_factory_room(approval: Approval, transition: Optional[TransitionResult]) -> Optional[str]:
    """협력사 주문을 생산으로 넘긴 직후 발주방에 최종 도면을 한 번 보내고, 넘긴 사람에게 보일 한 줄을 돌려준다.

    넘김은 이미 저장됐으므로 보내지 못해도 그대로 둔다. 관리자가 최종 도면 없이 넘겼으면 저절로 보내지 않는다.
    """
    if approval.stage_code != 'CONFIRM' or approval.drawing_gate_waived or transition is None or transition.replayed:
        return None
    return auto_drawing_push(approval.db, approval.user, approval.order.id)


def _approve_open_quest(approval: Approval) -> Answer:
    """승인을 적고, 승인이 다 모였으면 단계를 옮긴다."""
    now = datetime.datetime.now()
    recorded = _record_approval(approval, now)
    if recorded is None:
        return {'success': False, 'message': '팀이 지정되지 않았습니다.'}, 400
    is_complete, missing_teams = recorded
    _put_on_order(approval, is_complete, now)

    moved = _move_on(approval, now) if is_complete else _Moved()
    if moved.refusal is not None:
        return moved.refusal
    _record_admin_override(approval)
    # 실측 → 도면으로 정말 넘어갔을 때만 실측완료도 같은 저장에 켠다(되풀이 요청이면 켜지 않는다).
    measure_change_set = mark_measure_done_after_approve(
        approval.db, approval.order, approval.user_id, moved.auto_transitioned, approval.stage_code)
    _commit_and_notify(approval, moved.transition)
    if measure_change_set:
        _log_measure_done(approval, measure_change_set)
    return {
        'success': True,
        'quest': approval.quest,
        'all_approved': is_complete,
        'missing_teams': missing_teams,
        'missing_team_labels': [team_label(t) for t in missing_teams],
        'auto_transitioned': moved.auto_transitioned,
        'retransitioned': False,
        'completion_blocked': moved.completion_blocked,
        'next_stage': approved_next_stage_name(
            approval.order, approval.stage_name, moved.transition, moved.cs_completed) if is_complete else None,
    }, 200


def _record_approval(approval: Approval, now: datetime.datetime) -> Optional[tuple[bool, list[str]]]:
    """quest 에 승인을 적고 ``(다 모였는지, 남은 팀)`` 을 돌려준다. 적을 팀이 없으면 None.

    승인 칸은 누른 사람의 소속 팀이 아니라 필수 팀 중 그 사람이 자격을 갖는 팀이다. 다 모였는지를
    필수 팀 이름으로만 보기 때문이다. 실제로 누른 팀은 칸 안의 ``by_team`` 에 남는다.
    """
    a = approval
    slot_team = approval_slot_team(
        a.db, a.user, a.order, a.stage_code, a.quest,
        payload_team=a.team, emergency_override=a.emergency_override,
    ) or normalize_team(a.user.team)
    if a.quest.get("approval_mode", "team") == "assignee":
        return record_assignee_approval(
            a.db, a.order, a.quest, a.user_id, a.username, now, a.stage_code,
            a.stage_name, a.stage_norm, a.emergency_override, a.override_reason)
    if not slot_team:
        return None
    return record_team_approval(
        a.db, a.order, a.sd, a.user, a.user_id, a.username, now, a.quest, slot_team,
        a.stage_code, a.stage_name, a.stage_norm, a.emergency_override, a.override_reason)


def _put_on_order(approval: Approval, is_complete: bool, now: datetime.datetime) -> None:
    """승인을 주문에 얹는다. 단계를 옮기기 전에 얹어야 전이가 읽는 문서에 승인이 들어 있다."""
    order, sd = approval.order, approval.sd
    complete_quest_record(
        sd, approval.quest_index, approval.quest, is_complete, approval.stage_norm, approval.username, now)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.updated_at = now
    sync_erp_flat_columns(order, sd)
    audit_quest(order, "QUEST_APPROVED", approval.user_id, note=approval.team, extra={"team": approval.team})


def _advance(
    approval: Approval, reason: str, now: datetime.datetime,
) -> tuple[Optional[TransitionResult], Optional[Answer]]:
    """단계를 옮기고 ``(전이 결과, 거절 답)`` 을 돌려준다. 넘길 단계가 없으면 둘 다 None 이다."""
    try:
        return advance_after_approve(
            approval.db, approval.order, approval.user_id, approval.payload, approval.idempotency_header,
            reason, now, approval.drawing_gate_waived,
        ), None
    except (TransitionError, RevisionError) as error:
        approval.db.rollback()
        return None, transition_error_response(error)


def _move_on(approval: Approval, now: datetime.datetime) -> _Moved:
    """승인이 다 모인 주문을 다음 단계로 옮긴다. CS 면 최종 완료까지 간다."""
    transition, refusal = _advance(approval, f'{approval.stage_name} 최종 승인', now)
    if refusal is not None:
        return _Moved(refusal=refusal)
    moved = _Moved(transition, auto_transitioned=transition is not None and not transition.replayed)
    if approval.stage_code == 'CS':
        moved.cs_completed, moved.completion_blocked, moved.refusal = complete_cs_after_approve(
            approval.db, approval.order, approval.user, approval.user_id, approval.payload, approval.idempotency_header)
        moved.auto_transitioned = moved.auto_transitioned or moved.cs_completed
    return moved


def _record_admin_override(approval: Approval) -> None:
    """관리자가 건너뛴 검사가 있으면 그 사실을 남긴다."""
    if approval.admin_override is not None and approval.punched:
        record_admin_override_event(
            approval.db, approval.order, override=approval.admin_override, gates=approval.punched,
            route=APPROVE_ROUTE, axis='QUEST', from_value='', to_value='')


def _commit_and_notify(approval: Approval, transition: Optional[TransitionResult]) -> None:
    """알림 줄까지 한 번에 저장하고, 저장된 뒤에 알림을 보내고 현황판 캐시를 비운다.

    단계가 옮겨지면 떠난 단계와 도착한 단계의 캐시는 저장 순간에 따로 비워진다. 여기서는 주문 목록만 비운다.
    """
    handed_rows = handed_alert_rows(approval.db, approval.order, approval.stage_code, transition, approval.user)
    approval.db.commit()
    finalize_handed_alert(approval.db, handed_rows)
    invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)


def _log_measure_done(approval: Approval, change_set: str) -> None:
    """실측완료를 켠 것을 감사에 남긴다. 바뀐 기록과 묶음 번호가 같아야 관리자 감사 화면이 둘을 잇는다."""
    order = approval.order
    context = order_audit_context(order)
    log_access(
        describe_field_change(
            order_id=order.id, field=MEASURE_DONE_FIELD, before=False, after=True, has_before=True, **context),
        approval.user_id,
        action="ORDER_CHECKLIST_UPDATED", target_type="order", target_id=order.id,
        detail={"field": MEASURE_DONE_FIELD, "before": False, "after": True, "change_set": change_set, **context},
    )
