"""승인해도 되는지 차례로 따진다. 저장은 하지 않는다(거절된 관리자 뚫기 시도만 기록에 남긴다)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from foms.areas.order_quest.service.approve_steps import _COMMAND_REQUIRED_STAGES, _already_transitioned_into
from foms.areas.order_rules.service.draft_guard import draft_not_promoted_body, is_unpromoted_draft
from foms.areas.order_rules.service.policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.areas.order_rules.service.policy_data import get_stage
from foms.areas.order_rules.service.quest_approve_authz import authorize_quest_approve
from foms.areas.order_rules.service.quest_policy import create_quest_from_template
from foms.areas.order_rules.service.quest_transition import find_stage_quest_for_approve
from foms.services.orders.admin_override import (
    AdminOverride,
    admin_override_error,
    log_admin_override_denied,
    resolve_admin_override,
)
from foms.services.orders.confirm_drawing_gate import GateBlock, confirm_exit_block, normalize_stage_code
from foms.services.orders.final_drawing_gate import final_drawing_block
from models import Order, User

#: 화면에 돌려줄 답 — ``(본문, 상태 번호)``. 응답으로 바꾸는 일은 라우트가 한다.
Answer = tuple[dict[str, Any], int]

STAGE_CODE_TO_NAME = {code: name for name, code in STAGE_NAME_TO_CODE.items()}
APPROVE_ROUTE = 'quest.api_order_quest_approve'


@dataclass
class Approval:
    """승인 요청 하나와, 확인하면서 알아낸 것."""

    db: Any
    order: Order
    user: User
    user_id: Any
    username: str
    payload: dict[str, Any]
    idempotency_header: Optional[str]
    team: str
    emergency_override: Any
    override_reason: str
    admin_override: Optional[AdminOverride] = None
    #: 관리자가 사유를 적고 건너뛴 검사 이름.
    punched: list[str] = field(default_factory=list)
    drawing_gate_waived: bool = False
    sd: dict[str, Any] = field(default_factory=dict)
    stage_code: str = ''
    stage_norm: str = ''
    stage_name: str = ''
    quest: dict[str, Any] = field(default_factory=dict)
    quest_index: int = -1


def refuse_approval(approval: Approval) -> Optional[Answer]:
    """승인을 막을 까닭이 있으면 그 답을, 없으면 None 을 돌려준다. ``approval`` 에 단계와 quest 를 채운다.

    차례가 곧 규칙이다. 관리자 뚫기 권한은 업무 게이트보다 먼저 봐서 비관리자가 정확한 거절을 받고,
    최종 도면은 승인 권한 뒤에 봐서 넘길 권한이 없는 사람은 403 을 받는다.
    """
    for check in (
        _check_admin_override, _check_draft, _check_stage, _check_command_stage,
        _check_drawing_confirmed, _pick_quest, _check_permission, _check_final_drawing,
    ):
        refusal = check(approval)
        if refusal is not None:
            return refusal
    return None


def _check_admin_override(approval: Approval) -> Optional[Answer]:
    """관리자 뚫기 요청의 모양 · 권한 · 사유. ``emergency_override``(권한 소유 축)와는 서로 독립이다."""
    refused = admin_override_error(approval.user, approval.payload)
    if refused is not None:
        body = refused[0].get_json()
        log_admin_override_denied(
            approval.db, order_id=approval.order.id, gate=body.get('code'), route=APPROVE_ROUTE, user=approval.user)
        return body, refused[1]
    approval.admin_override = resolve_admin_override(approval.user, approval.payload)
    return None


def _check_draft(approval: Approval) -> Optional[Answer]:
    """저장하지 않은 초안은 관리자도 승인하지 못한다. 승인 기록부터 초안에 쓰므로 여기서 막는다."""
    if is_unpromoted_draft(approval.order):
        return draft_not_promoted_body(approval.order.id), 409
    return None


def _check_stage(approval: Approval) -> Optional[Answer]:
    """주문이 지금 어느 단계인지 읽는다."""
    approval.sd = approval.order.structured_data or {}
    stage_code = get_stage(approval.sd)
    if not stage_code:
        return {'success': False, 'message': '현재 단계가 없습니다.'}, 400
    approval.stage_code = stage_code
    return None


def _check_command_stage(approval: Approval) -> Optional[Answer]:
    """전용 경로로만 넘기는 단계. 관리자가 뚫으면 이 검사만 건너뛰고, 뒤 전이가 거절하면 그대로 답한다."""
    stage_code = approval.stage_code
    if stage_code not in _COMMAND_REQUIRED_STAGES:
        return None
    if approval.admin_override is None:
        return {
            'success': False,
            'code': 'COMMAND_REQUIRED',
            'message': (
                f'{STAGE_LABELS.get(stage_code, stage_code)} 단계는 '
                f'단독 퀘스트 승인이 아니라 전용 command로 진행해야 합니다.'
            ),
        }, 409
    approval.punched.append('COMMAND_REQUIRED')
    return None


def _punch_or_refuse(approval: Approval, block: GateBlock) -> Optional[Answer]:
    """도면 게이트에 걸렸을 때 관리자면 건너뛴 검사로 적고, 아니면 거절한다."""
    if approval.admin_override is None:
        return {
            'success': False, 'code': block.code,
            'message': block.reason, 'drawing_status': block.drawing_status,
        }, 409
    approval.punched.append(block.code)
    return None


def _check_drawing_confirmed(approval: Approval) -> Optional[Answer]:
    """고객컨펌 단계는 도면이 확정(CONFIRMED)이어야 한다. 단계값은 한글로 적혀 있어도 알아본다."""
    approval.stage_norm = normalize_stage_code(approval.stage_code)
    block = confirm_exit_block(approval.sd) if approval.stage_norm == 'CONFIRM' else None
    refusal = _punch_or_refuse(approval, block) if block is not None else None
    approval.drawing_gate_waived = 'DRAWING_STATUS' in approval.punched
    return refusal


def _pick_quest(approval: Approval) -> Optional[Answer]:
    """지금 단계의 quest 를 고른다. 여럿이면 화면과 같은 규칙(활성 최신 → 완료 최신)이고, 없으면 만든다."""
    sd, stage_code = approval.sd, approval.stage_code
    approval.stage_name = STAGE_CODE_TO_NAME.get(stage_code, stage_code)
    quest, quest_index = find_stage_quest_for_approve(sd, approval.stage_name, stage_code)
    if not quest:
        # 최종 승인으로 단계가 넘어간 직후 같은 버튼이 다시 온 것이면 새 단계의 quest 를 만들지 않는다.
        # 만들면 엉뚱한 팀 승인이 남아 다음 단계가 잠긴다.
        if not approval.team and _already_transitioned_into(sd, stage_code):
            return {
                'success': False,
                'code': 'ALREADY_TRANSITIONED',
                'message': (
                    f'이미 {STAGE_LABELS.get(stage_code, stage_code)} '
                    f'단계로 넘어간 주문입니다. 화면을 새로고침하세요.'
                ),
            }, 409
        quest = create_quest_from_template(approval.stage_name, approval.username, sd)
        if not quest:
            return {'success': False, 'message': 'Quest 템플릿을 찾을 수 없습니다.'}, 400
        if not sd.get("quests"):
            sd["quests"] = []
        sd["quests"].append(quest)
        quest_index = len(sd["quests"]) - 1
    approval.quest, approval.quest_index = quest, quest_index
    return None


def _check_permission(approval: Approval) -> Optional[Answer]:
    """이 사람이 이 quest 를 승인할 수 있는지."""
    allowed, status, message = authorize_quest_approve(
        approval.db, approval.user, approval.order, approval.stage_code, approval.quest,
        emergency_override=approval.emergency_override, override_reason=approval.override_reason,
    )
    return None if allowed else ({'success': False, 'message': message}, status)


def _check_final_drawing(approval: Approval) -> Optional[Answer]:
    """고객컨펌에서 생산으로 넘기려면 최종 도면을 다 올려야 한다."""
    block = final_drawing_block(approval.order, sd=approval.sd, stage=approval.stage_norm)
    if block is None:
        return None
    refusal = _punch_or_refuse(approval, block)
    if refusal is None:
        approval.drawing_gate_waived = True
    return refusal
