"""도면팀이 수정 요청을 반영했는지 표시하는 일과, 바뀐 주문을 확인하는 일의 규칙."""

from __future__ import annotations

import copy
from typing import Any, NamedTuple

from sqlalchemy.orm import Session

from foms.areas.drawing_base.service.order_change_alert import ack_drawing_order_change, order_change_ack_needed
from foms.areas.drawing_confirm.service.revision import Refusal, put_document
from foms.areas.drawing_handoff.queries.revision_check import add_change_ack_log, add_check_log
from foms.services.datetime_kst import format_datetime_kst, now_utc_naive
from foms.services.erp_display import _ensure_dict
from foms.services.orders.revision import execute_single_order_write
from models import Order, User

DRAWING_REVISION_CHECK_POLICY_ID = 'DRAWING_REVISION_CHECK'
DRAWING_ORDER_CHANGE_ACK_POLICY_ID = 'DRAWING_ORDER_CHANGE_ACK'


class CheckAsk(NamedTuple):
    """어느 수정 요청을 어떻게 표시할지. 요청은 요청한 때와 요청한 사람으로 찾는다."""

    request_at: str
    by_user_id: int | None
    checked: bool


def _number_or_none(value: Any) -> int | None:
    """사람 번호. 못 읽으면 ``None``."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def read_check(data: dict[str, Any]) -> CheckAsk | Refusal:
    """요청 본문을 읽는다. 요청한 사람을 보내지 않았거나 못 읽으면 요청한 때로만 찾는다."""
    request_at = str(data.get('request_at') or '').strip()
    by_user_id = _number_or_none(data.get('by_user_id'))
    checked = bool(data.get('checked'))
    if not request_at:
        return Refusal('요청 식별값(request_at)이 필요합니다.', 400)
    return CheckAsk(request_at, by_user_id, checked)


def _is_asked(entry: Any, ask: CheckAsk) -> bool:
    """이력의 이 줄이 찾는 수정 요청인가."""
    if not isinstance(entry, dict) or (entry.get('action') or '') != 'REQUEST_REVISION':
        return False
    if str(entry.get('at') or entry.get('transferred_at') or '').strip() != ask.request_at:
        return False
    return ask.by_user_id is None or _number_or_none(entry.get('by_user_id')) == ask.by_user_id


def save_check(
    db: Session, order: Order, order_id: int, ask: CheckAsk, data: dict[str, Any], user: User, actor_id: int | None,
) -> Refusal | None:
    """수정 요청에 반영 표시를 적고 기록을 더한다. 저장(commit)은 부른 쪽이 한다."""
    s_data = copy.deepcopy(_ensure_dict(order.structured_data))
    history = list(s_data.get('drawing_transfer_history', []) or [])
    if not history:
        return Refusal('도면 창구 이력이 없습니다.', 404)
    at = next((i for i in range(len(history) - 1, -1, -1) if _is_asked(history[i], ask)), None)
    if at is None:
        return Refusal('해당 수정 요청을 찾을 수 없습니다.', 404)
    now = now_utc_naive().strftime('%Y-%m-%d %H:%M:%S')
    checked = ask.checked
    history[at] = {**history[at], 'review_check': {
        'checked': checked,
        'checked_at': now if checked else None,
        'checked_by_user_id': actor_id if checked else None,
        'checked_by_name': user.name if checked else None,
    }}
    s_data['drawing_transfer_history'] = history
    put_document(
        db, order_id, s_data, user_id=user.id, policy_id=DRAWING_REVISION_CHECK_POLICY_ID, payload=data)
    add_check_log(db, actor_id, order_id, checked)
    return None


def _acked_at(document: Any) -> str:
    """마지막으로 주문 바뀜을 확인한 때(한국 시각). 확인한 적이 없으면 빈 문자열."""
    history = document.get('drawing_transfer_history') if isinstance(document, dict) else None
    for entry in reversed(list(history or [])):
        if isinstance(entry, dict) and entry.get('action') == 'ERP_ORDER_CHANGED' and entry.get('acked_at'):
            return format_datetime_kst(entry.get('acked_at'), '%m-%d %H:%M') or ''
    return ''


def save_change_ack(db: Session, order: Order, order_id: int, user: User, actor_id: int | None) -> tuple[bool, str]:
    """바뀐 주문을 확인했다고 적는다. (바뀐 것이 있는가, 확인한 때)를 돌려준다. 저장(commit)은 부른 쪽이 한다.

    확인할 것이 없으면 쓰지 않고 판 번호도 올리지 않는다. 잠근 주문에 써야 같은 때에 들어온 수정 요청을 지우지 않는다.
    """
    changed = False
    if order_change_ack_needed(order.structured_data):
        def write(locked: Order) -> None:
            """잠근 주문에 확인한 사람과 때를 적는다."""
            nonlocal changed
            changed = bool(ack_drawing_order_change(db, locked, actor_user_id=actor_id, actor_name=user.name or ''))

        execute_single_order_write(
            db, order_id=order_id, actor_user_id=user.id,
            policy_id=DRAWING_ORDER_CHANGE_ACK_POLICY_ID, payload={}, write=write)
    acked_at = _acked_at(order.structured_data)  # 저장한 뒤에는 주문을 다시 읽어야 하므로 먼저 읽어 둔다
    if changed:
        add_change_ack_log(order, order_id, actor_id)
    return changed, acked_at
