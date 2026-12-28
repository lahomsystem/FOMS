"""수정 요청이 저장된 뒤 도면팀에 폰 알림 · 배지 · 실시간 알림을 보낸다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.core.notify import (
    emit_erp_notification_to_users,
    enqueue_push_for_notification,
    invalidate_badge_cache_for_user_ids,
    resolve_notification_recipient_user_ids,
)
from models import Notification, User

#: 수정 요청과 고치기 알림의 종류. 휴대폰에도 알린다.
KIND_REVISION = "DRAWING_REVISION"
#: 수정 요청 취소 알림의 종류.
KIND_CANCELLED = "DRAWING_REVISION_CANCELLED"


def push_to_drawing_team(db: Session, notice: Notification) -> set[int]:
    """폰 알림을 줄 세우고 배지를 비운다. 받을 사람 번호를 돌려준다. 저장(commit)한 뒤에 부른다."""
    enqueue_push_for_notification(notice.id, db=db)
    people = resolve_notification_recipient_user_ids(
        db, target_team="DRAWING", target_manager_name=None, include_admin=True)
    invalidate_badge_cache_for_user_ids(people)
    return people


def show_to_drawing_team(
    people: set[int], saved: Notification, order_id: int, kind: str, user: User, **shown: Any,
) -> None:
    """열려 있는 화면에 바로 띄운다.

    ``shown`` 에 ``interrupt=True`` 를 주면 확인을 눌러야 닫히는 가운데 창이 뜬다(화면을 다 덮는 긴급 호출과 다르다).
    ``notice=True`` 를 주면 오른쪽 아래 쪽지로 남고, 닫으면 읽은 것이 된다.
    """
    emit_erp_notification_to_users(people, {
        "notification_id": saved.id,
        "order_id": order_id,
        "notification_type": kind,
        "title": saved.title,
        "message": saved.message,
        "created_by_name": user.name,
        **shown,
    })
