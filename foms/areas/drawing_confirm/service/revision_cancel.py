"""도면 수정 요청을 취소하고 앞 상태로 되돌린다.

취소한 요청은 이력에서 빼고, 끝에 취소 기록을 붙여 요청이 있었다는 것을 남긴다. 빼는 것은 열린 요청을 세는 화면들이
이 요청을 다시 세지 않게 하려는 것이다. 참고 파일은 지우지 않는다. 지우고 나서 저장이 실패하면 파일만 사라진다.
"""

from __future__ import annotations

import copy
import logging
from typing import Any, NamedTuple

from sqlalchemy.orm import Session

from foms.areas.drawing_base.service.gate_followups import (
    invalidate_after_drawing_revision,
    restore_customer_confirmation,
)
from foms.areas.drawing_confirm.queries.revision import add_drawing_team_notice, add_log
from foms.areas.drawing_confirm.service.revision import (
    Refusal,
    is_drawing_team,
    order_customer_name,
    order_label,
    put_document,
    resolve_revision_restore_status,
    written_at,
)
from foms.areas.drawing_confirm.service.revision_notify import (
    KIND_CANCELLED,
    push_to_drawing_team,
    show_to_drawing_team,
)
from foms.core.cache import DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS, invalidate_dashboard_families
from foms.services.erp_display import _can_modify_sales_domain
from models import Notification, Order, User

logger = logging.getLogger(__name__)

DRAWING_REVISION_CANCEL_POLICY_ID = 'DRAWING_REVISION_CANCEL'

#: 취소하는 까닭을 적을 수 있는 글자 수. 넘으면 자른다.
REVISION_CANCEL_REASON_MAX = 200


class SavedCancel(NamedTuple):
    """저장한 취소. 알림 줄을 만들지 못했으면 ``notice`` 가 없다."""

    status: str
    notice: Notification | None


def read_cancel_reason(body: Any) -> str:
    """본문에 적힌 취소 까닭. 적지 않아도 된다."""
    reason = body.get('reason') if isinstance(body, dict) else None
    return (reason.strip() if isinstance(reason, str) else '')[:REVISION_CANCEL_REASON_MAX]


def save_revision_cancel(
    db: Session, order: Order, order_id: int, reason: str, user: User, user_id: int | None,
) -> SavedCancel | Refusal:
    """잠근 주문의 마지막 수정 요청을 취소한다. 저장(commit)은 부른 쪽이 한다.

    도면팀이 이미 고치는 중이어도 취소할 수 있다. 도면팀은 자기에게 온 요청을 스스로 취소하지 못한다.
    """
    document = copy.deepcopy(order.structured_data or {})
    can_sales = _can_modify_sales_domain(user, order, document, False, None)
    if not (user.role == 'ADMIN' or (can_sales and not is_drawing_team(user))):
        return Refusal('수정요청 취소 권한이 없습니다. (지정된 주문 담당자/관리자만 가능)', 403)
    if document.get('drawing_status') != 'RETURNED':
        return Refusal('수정 요청 상태에서만 취소할 수 있습니다.', 400)
    history = list(document.get('drawing_transfer_history', []) or [])
    place = _last_request_place(history)
    if place is None:
        return Refusal('취소할 수정 요청 이력을 찾을 수 없습니다.', 404)

    status = _write_cancel(document, history, place, reason, user, user_id)
    put_document(db, order_id, document, user_id=user.id, policy_id=DRAWING_REVISION_CANCEL_POLICY_ID,
                 payload={'target_idx': place, 'reason': reason})
    add_log(db, user_id, f"주문 #{order_id} 도면 수정요청 취소 → {status} 복귀")
    return SavedCancel(status, _add_notice(db, order_id, document, user, user_id))


def tell_revision_cancel(db: Session, order: Order, order_id: int, saved: SavedCancel, user: User) -> None:
    """저장(commit)한 뒤 목록 화면이 새로 읽게 하고 도면팀에 알린다. 알리지 못해도 취소는 그대로다."""
    invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
    invalidate_after_drawing_revision(order)
    if saved.notice is None:
        return
    try:
        people = push_to_drawing_team(db, saved.notice)
        show_to_drawing_team(people, saved.notice, order_id, KIND_CANCELLED, user, notice=True)
    except Exception as e:
        logger.warning("cancel-revision notification finalize failed: %s", e, exc_info=True)


def _last_request_place(history: list[Any]) -> int | None:
    """이력에서 마지막 수정 요청이 있는 자리."""
    for place in range(len(history) - 1, -1, -1):
        entry = history[place]
        if isinstance(entry, dict) and entry.get('action') == 'REQUEST_REVISION':
            return place
    return None


def _write_cancel(
    document: dict[str, Any], history: list[Any], place: int, reason: str, user: User, user_id: int | None,
) -> str:
    """이력에서 요청을 빼고 취소 기록을 붙인다. 돌아간 도면 상태를 돌려준다."""
    cancelled = copy.deepcopy(history.pop(place))
    status = resolve_revision_restore_status(history)
    history.append({
        'action': 'REVISION_CANCELLED',
        'at': written_at(),
        'by_user_id': user_id,
        'by_user_name': user.name,
        'reason': reason,
        'request': cancelled,
    })
    document['drawing_status'] = status
    document['drawing_transfer_history'] = history
    restore_customer_confirmation(document, cancelled, history)
    return status


def _add_notice(
    db: Session, order_id: int, document: dict[str, Any], user: User, user_id: int | None,
) -> Notification | None:
    """도면팀 알림 줄을 만든다. 만들지 못해도 취소는 저장한다."""
    try:
        return add_drawing_team_notice(
            db, order_id, kind=KIND_CANCELLED, title='도면 수정요청 취소',
            message=order_label(order_id, order_customer_name(document)) + " 도면 수정요청이 취소됐어요.",
            actor_id=user_id, actor_name=user.name)
    except Exception as e:
        logger.warning("cancel-revision notification build failed: %s", e, exc_info=True)
        return None
