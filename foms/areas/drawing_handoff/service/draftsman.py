"""도면 담당 지정의 규칙. 한 주문에 지정할 때와 여러 주문에 한꺼번에 지정할 때가 함께 쓴다."""

from __future__ import annotations

import copy
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_confirm.service.revision import Refusal, is_drawing_team
from foms.areas.drawing_handoff.queries.draftsman import (
    active_users,
    add_assignee_event,
    audit_draftsman_assign,
    lock_orders,
)
from foms.areas.drawing_handoff.service.assignee_write import apply_drawing_assignees
from foms.services.erp_display import _ensure_dict
from foms.services.erp_policy import can_modify_domain
from foms.services.error_logging import log_handled_exception
from models import Order, User


def why_not_assign(user: User, order: Order, override: Any, override_reason: str) -> Refusal | None:
    """이 사람이 이 주문의 도면 담당을 지정할 수 없으면 거절하는 답."""
    if user.role == 'ADMIN' or is_drawing_team(user):
        return None
    if can_modify_domain(user, order, 'DRAWING_DOMAIN', override, override_reason):
        return None
    message = '도면 담당자 지정 권한이 없습니다. (관리자/도면팀/지정 도면담당자만 가능)'
    if user.role == 'MANAGER':
        message += ' (긴급 오버라이드가 필요합니다.)'
    return Refusal(message, 403)


def find_draftsmen(db: Session, user_ids: list[int]) -> list[User] | Refusal:
    """담당으로 지정할 사람들. 도면팀이 아니거나 쓰지 않는 계정이 섞여 있으면 거절한다."""
    users = active_users(db, user_ids)
    outsiders = [u for u in users if (u.team or '').strip() != 'DRAWING']
    if outsiders:
        names = ', '.join([u.name for u in outsiders])
        return Refusal(f'도면 담당자는 도면팀 소속만 지정할 수 있습니다. (도면팀이 아닌 사용자: {names})', 400)
    if len(users) != len(user_ids):
        return Refusal('일부 사용자를 찾을 수 없거나 비활성 계정입니다.', 400)
    return users


def find_batch(db: Session, order_ids: list[int], user_ids: list[int]) -> tuple[list[Order], list[User]] | Refusal:
    """한꺼번에 지정할 주문들과 담당들. 주문은 잠가 둔다. 하나라도 찾지 못하면 거절한다."""
    users = find_draftsmen(db, user_ids)
    if isinstance(users, Refusal):
        return users
    orders = lock_orders(db, order_ids)
    if len(orders) != len(order_ids):
        return Refusal('일부 주문을 찾을 수 없습니다.', 400)
    return orders, users


def _put_assignees(order: Order, users: list[User], user_ids: list[int], actor: User, note: str) -> dict[str, Any]:
    """주문 문서에 담당을 적는다. 바꾸기 전 담당을 돌려준다."""
    s_data = _ensure_dict(order.structured_data)
    before = apply_drawing_assignees(s_data, users, user_ids=user_ids, actor_name=actor.name, note=note)
    order.structured_data = copy.deepcopy(s_data)
    flag_modified(order, "structured_data")
    return before


def assign_one(
    db: Session, order: Order, order_id: int, users: list[User], user_ids: list[int], actor: User, actor_id: int | None,
    *, override: Any, override_reason: str,
) -> str:
    """주문 하나에 담당을 지정하고 담당 이름들을 돌려준다. 저장(commit)은 부른 쪽이 한다."""
    before = _put_assignees(order, users, user_ids, actor, f"도면 담당자 지정: {', '.join([u.name for u in users])}")
    old_names = before['old_names']
    add_assignee_event(db, order_id, actor_id, {
        'before': ', '.join(old_names) if old_names else 'None',
        'after': before['names'],
        'before_ids': before['old_ids'],
        'after_ids': user_ids,
        'assignee_names': [u.name for u in users],
        'assignee_user_ids': user_ids,
        'change_method': 'API',
        'source_screen': 'erp_drawing_dashboard',
        'reason': '도면 담당자 지정',
        'is_override': override,
        'override_reason': override_reason if override else None,
    })
    audit_draftsman_assign(order, user_ids, actor_id)
    return before['names']


def _assign_in_batch(
    db: Session, order: Order, users: list[User], user_ids: list[int], actor: User, actor_id: int | None, names: str,
) -> None:
    """한꺼번에 지정하는 주문 가운데 하나."""
    _put_assignees(order, users, user_ids, actor, f'도면 담당자 일괄 지정: {names}')
    add_assignee_event(db, order.id, actor_id, {
        'after': names,
        'after_ids': user_ids,
        'assignee_names': [u.name for u in users],
        'assignee_user_ids': user_ids,
        'change_method': 'BATCH_API',
        'source_screen': 'drawing_workbench_dashboard',
        'reason': '도면 담당자 일괄 지정',
    })
    audit_draftsman_assign(order, user_ids, actor_id, bulk=True)


def assign_batch(
    db: Session, orders: list[Order], users: list[User], user_ids: list[int], actor: User, actor_id: int | None, names: str,
) -> tuple[int, list[str]]:
    """여러 주문에 같은 담당을 지정한다. 된 건수와 막힌 주문의 까닭을 돌려준다. 저장(commit)은 부른 쪽이 한다."""
    done = 0
    failed = []
    for order in orders:
        try:
            _assign_in_batch(db, order, users, user_ids, actor, actor_id, names)
            done += 1
        except Exception:  # noqa: BLE001 — 한 건이 막혀도 나머지는 이어 간다
            log_handled_exception("batch-assign-draftsman")
            failed.append(f"#{order.id}: 도면 담당자를 지정하지 못했습니다.")
    return done, failed
