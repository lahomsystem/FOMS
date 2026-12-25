"""고친 수정 요청을 주문에 적고 도면팀에 알린다."""

from __future__ import annotations

import copy
from typing import Any, NamedTuple

from sqlalchemy.orm import Session

from foms.areas.drawing_confirm.queries.revision import add_drawing_team_notice, add_log
from foms.areas.drawing_confirm.service.revision import (
    _order_customer_name,
    _order_label,
    is_drawing_team,
    put_document,
    written_at,
)
from foms.areas.drawing_confirm.service.revision_edit import EditError, RevisionEditRequest, apply_revision_edit
from foms.areas.drawing_confirm.service.revision_notify import KIND_REVISION, push_to_drawing_team, show_to_drawing_team
from foms.areas.drawing_confirm.service.revision_source import notification_message_prefix, notification_title
from foms.core.cache import DASHBOARD_FAMILY_DRAWING, invalidate_dashboard_families
from foms.services.erp_display import _can_modify_sales_domain
from models import Notification, Order, User

DRAWING_REVISION_EDIT_POLICY_ID = 'DRAWING_REVISION_EDIT'


class SavedEdit(NamedTuple):
    """저장한 고치기. ``entry`` 는 고친 요청이다."""

    entry: dict[str, Any]
    document: dict[str, Any]
    notice: Notification


def save_revision_edit(
    db: Session, order: Order, order_id: int, parsed: RevisionEditRequest, sent: Any, user: User,
) -> SavedEdit | EditError:
    """잠근 주문의 마지막 수정 요청을 고치고 알림 줄과 감사 기록을 만든다. 저장(commit)은 부른 쪽이 한다."""
    document = copy.deepcopy(order.structured_data or {})
    is_admin = user.role == 'ADMIN'
    sales_side = bool(is_admin or (
        _can_modify_sales_domain(user, order, document, False, None) and not is_drawing_team(user)))
    entry, refused = apply_revision_edit(
        document, parsed, user=user, is_admin=is_admin, sales_side=sales_side, now_str=written_at())
    if refused:
        return refused
    put_document(db, order_id, document, user_id=user.id, policy_id=DRAWING_REVISION_EDIT_POLICY_ID, payload=sent)
    notice = add_drawing_team_notice(
        db, order_id, kind=KIND_REVISION, title=notification_title(entry, edited=True),
        message=notification_message_prefix(entry)
        + _order_label(order_id, _order_customer_name(document))
        + f" 수정요청 내용을 고쳤어요. 메모: {entry.get('note') or ''}",
        actor_id=user.id, actor_name=user.name)
    add_log(db, user.id, f"주문 #{order_id} 도면 수정요청 고침")
    return SavedEdit(entry, document, notice)


def tell_revision_edit(db: Session, order_id: int, saved: SavedEdit, user: User) -> None:
    """저장(commit)한 뒤 도면 목록이 새로 읽게 하고 도면팀에 알린다."""
    invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING)
    people = push_to_drawing_team(db, saved.notice)
    show_to_drawing_team(people, saved.notice, order_id, KIND_REVISION, user,
                         customer_name=_order_customer_name(saved.document), interrupt=True)
