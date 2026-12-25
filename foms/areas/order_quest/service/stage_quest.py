"""지금 단계의 할 일을 읽고, 만들고, 상태를 손으로 바꾼다."""

from __future__ import annotations

import copy
import datetime
from typing import Any, Callable, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_quest.service.approve_checks import STAGE_CODE_TO_NAME, Answer
from foms.areas.order_quest.service.approve_steps import _audit_quest
from foms.areas.order_rules.service.policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.areas.order_rules.service.policy_data import get_stage
from foms.areas.order_rules.service.quest_approve_authz import find_stage_quest
from foms.areas.order_rules.service.quest_approve_cta import display_quest_title
from foms.areas.order_rules.service.quest_policy import create_quest_from_template
from foms.core.cache import DASHBOARD_FAMILY_ORDERS, invalidate_dashboard_families
from foms.core.db import get_db
from models import Order, User


def read_stage_quest(order_id: int, username: Optional[str]) -> Answer:
    """지금 단계의 할 일을 돌려준다. 저장된 것이 없으면 틀로 만들어 보여 주기만 하고 저장하지 않는다."""
    order = _find_order(get_db(), order_id)
    if not order:
        return {'success': False, 'message': '주문을 찾을 수 없습니다.'}, 404
    sd = order.structured_data or {}
    stage_code = get_stage(sd)
    if not stage_code:
        return {'success': True, 'quest': None, 'stage': None}, 200
    stage_label = STAGE_LABELS.get(stage_code, stage_code)
    # 도면 단계는 할 일 승인이 아니라 도면 전달 · 고객 확인으로 넘어간다
    if stage_code == 'DRAWING':
        return {
            'success': True,
            'quest': None,
            'stage': stage_code,
            'stage_label': stage_label,
            'message': '도면 단계 퀘스트는 비활성화되었습니다.',
        }, 200

    quest, _index = _find_quest(sd, stage_code)
    if not quest:
        quest = create_quest_from_template(stage_code, username or '', sd)
    if quest:
        quest = {**quest, "title": display_quest_title(stage_code, quest.get("title"))}
    return {'success': True, 'quest': quest, 'stage': stage_code, 'stage_label': stage_label}, 200


def create_stage_quest(
    order_id: int, read_payload: Callable[[], Any], user_id: Any, username: Optional[str],
) -> Answer:
    """본문에 적힌 단계(없으면 지금 단계)의 할 일을 틀로 만들어 저장한다. 본문은 주문을 찾은 뒤에 읽는다."""
    db = get_db()
    order = _find_order(db, order_id)
    if not order:
        return {'success': False, 'message': '주문을 찾을 수 없습니다.'}, 404
    payload = read_payload()
    stage = payload.get('stage') or get_stage(order.structured_data or {})
    if not stage:
        return {'success': False, 'message': '단계가 지정되지 않았습니다.'}, 400
    stage_code = STAGE_NAME_TO_CODE.get(stage, stage)
    if stage_code == 'DRAWING':
        return {'success': False, 'message': '도면 단계 퀘스트는 비활성화되었습니다.'}, 400

    sd = copy.deepcopy(order.structured_data or {})
    if not sd.get("quests"):
        sd["quests"] = []
    existing, _index = _find_quest(sd, stage_code)
    if existing:
        return {'success': False, 'message': '이미 해당 단계의 Quest가 존재합니다.'}, 400
    owner_person = payload.get('owner_person') or username or ''
    quest = create_quest_from_template(stage, owner_person, sd)
    if not quest:
        return {'success': False, 'message': 'Quest 템플릿을 찾을 수 없습니다.'}, 400

    sd["quests"].append(quest)
    _put_on_order(order, sd, datetime.datetime.now())
    _audit_quest(order, "QUEST_CREATED", user_id, note=stage, extra={"stage": stage, "owner": owner_person})
    _commit(db)
    return {'success': True, 'quest': quest}, 200


def change_quest_status(order_id: int, read_payload: Callable[[], Any], user_id: Any) -> Answer:
    """지금 단계 할 일의 상태를 손으로 바꾼다. 단계는 옮기지 않는다. 본문은 주문을 찾은 뒤에 읽는다."""
    db = get_db()
    order = _find_order(db, order_id)
    if not order:
        return {'success': False, 'message': '주문을 찾을 수 없습니다.'}, 404
    payload = read_payload()
    status = payload.get('status')
    owner_person = payload.get('owner_person')
    reason = str(payload.get('reason') or '').strip()
    if status not in ['OPEN', 'IN_PROGRESS', 'COMPLETED']:
        return {'success': False, 'message': '유효하지 않은 상태입니다.'}, 400
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return {'success': False, 'message': '사용자를 찾을 수 없습니다.'}, 401
    refusal = _refuse_manual_completion(user, reason) if status == 'COMPLETED' else None
    if refusal is not None:
        return refusal

    sd = copy.deepcopy(order.structured_data or {})
    stage_code = get_stage(sd)
    if not stage_code:
        return {'success': False, 'message': '현재 단계가 없습니다.'}, 400
    quest, index = _find_quest(sd, stage_code)
    if not quest:
        return {'success': False, 'message': 'Quest를 찾을 수 없습니다.'}, 404

    now = datetime.datetime.now()
    changed = _with_status(quest, status, owner_person, user_id, reason, now)
    sd["quests"] = [*sd["quests"][:index], changed, *sd["quests"][index + 1:]]
    _put_on_order(order, sd, now)
    _audit_quest(order, "QUEST_STATUS_CHANGED", user_id, note=status, extra={"status": status, "reason": reason})
    _commit(db)
    return {'success': True, 'quest': changed}, 200


def _find_order(db: Any, order_id: int) -> Optional[Order]:
    return db.query(Order).filter(Order.id == order_id).first()


def _find_quest(sd: dict[str, Any], stage_code: str) -> tuple[Optional[dict[str, Any]], int]:
    """그 단계의 할 일과 자리. 저장된 단계는 한글 이름일 때도 코드일 때도 있어 둘 다 찾는다."""
    return find_stage_quest(sd, STAGE_CODE_TO_NAME.get(stage_code, stage_code), stage_code)


def _refuse_manual_completion(user: User, reason: str) -> Optional[Answer]:
    """손으로 완료하면 승인 없이 단계를 넘길 수 있게 되므로 관리자만, 사유를 적어야 할 수 있다."""
    if (user.role or '').strip().upper() not in ('ADMIN', 'MANAGER'):
        return {
            'success': False,
            'code': 'ROLE_REQUIRED',
            'message': '퀘스트 수동 완료는 관리자만 할 수 있습니다.',
        }, 403
    if not reason:
        return {'success': False, 'code': 'REASON_REQUIRED', 'message': '사유를 입력하세요.'}, 400
    return None


def _with_status(
    quest: dict[str, Any], status: str, owner_person: Any, user_id: Any, reason: str, now: datetime.datetime,
) -> dict[str, Any]:
    """상태를 바꾼 할 일의 사본. 완료면 누가 왜 손으로 끝냈는지도 적는다."""
    changed = {**quest, "status": status, "updated_at": now.isoformat()}
    if owner_person:
        changed["owner_person"] = owner_person
    if status == "COMPLETED":
        if not changed.get("completed_at"):
            changed["completed_at"] = now.isoformat()
        changed["manual_status"] = {"status": status, "by": user_id, "at": now.isoformat(), "reason": reason}
    return changed


def _put_on_order(order: Order, sd: dict[str, Any], now: datetime.datetime) -> None:
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.updated_at = now


def _commit(db: Any) -> None:
    """저장하고 주문 목록 캐시만 비운다. 단계가 그대로라 다른 현황판의 캐시는 달라지지 않는다."""
    db.commit()
    invalidate_dashboard_families(DASHBOARD_FAMILY_ORDERS)
