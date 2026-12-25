"""도면 한 장을 빼며 함께 하는 저장과 알림. 저장(commit)은 부른 쪽이 한다."""

from __future__ import annotations

import copy
import hashlib
import json
import logging
from typing import Any, NamedTuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_base.service.file_removed import (
    NOTIFICATION_TYPE as REMOVED_NOTIFICATION_TYPE,
)
from foms.areas.drawing_base.service.file_removed import (
    apply_drawing_file_removed_alert,
    build_message,
    finalize_drawing_file_removed_alert,
    send_drawing_room_message,
)
from foms.areas.drawing_base.service.key_safety import history_referenced_keys
from foms.areas.drawing_confirm.queries.order_records import add_order_records
from foms.areas.drawing_confirm.queries.remove import find_attachment
from foms.areas.drawing_confirm.service.remove_one import (
    MSG_NOT_MY_ORDER,
    DrawingRemoveError,
    apply_remove_one,
    clean_reason,
)
from foms.areas.drawing_wizard.service.pending_delete import _enqueue_attachment_delete, _enqueue_pending_export_delete
from foms.core.notify import invalidate_badge_cache_for_user_ids
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.order_mutation_policy import user_can_read_order
from models import Notification, Order, User

logger = logging.getLogger(__name__)


class RemoveAsked(NamedTuple):
    """화면이 보낸 도면 빼기 요청."""

    key: str
    reason: str


class RemoveSaved(NamedTuple):
    """도면을 빼고 남은 것. 저장한 뒤 답하고 알릴 때 쓴다."""

    filename: str
    remaining_keys: list[str]
    notices: list[Notification]
    room_message: str


def read_remove_request(sent: dict[str, Any]) -> RemoveAsked:
    """보낸 본문에서 뺄 도면과 사유를 다듬어 꺼낸다."""
    return RemoveAsked(str(sent.get("key") or "").strip(), clean_reason(sent.get("reason")))


def remove_hashes(order_id: int, asked: RemoveAsked) -> tuple[str, str]:
    """무엇에 대한 요청인지와 요청 내용을 줄인 값. 같은 열쇠로 다른 요청이 오는 것을 가려낸다."""
    scope = hashlib.sha256(f"DRAWING_REMOVE_ONE:{order_id}:{asked.key}".encode()).hexdigest()
    body = json.dumps({"key": asked.key, "reason": asked.reason}, sort_keys=True, ensure_ascii=False)
    return scope, hashlib.sha256(body.encode()).hexdigest()


def remove_drawing(db: Session, order: Order, asked: RemoveAsked, user: User) -> RemoveSaved:
    """잠근 주문에서 도면 한 장을 빼고, 쓰지 않게 된 파일의 삭제를 예약하고, 기록과 알림 줄을 남긴다.

    Raises:
        DrawingRemoveError: 남의 주문이거나 뺄 수 없는 도면이다.
    """
    # 프리랜서 영업도 영업팀이라 팀만 보면 남의 주문까지 통과한다. 자기 주문인지 한 번 더 본다.
    if not user_can_read_order(user, order):
        raise DrawingRemoveError(MSG_NOT_MY_ORDER, status=403, code="DRAWING_REMOVE_NOT_MY_ORDER")
    sd = copy.deepcopy(order.structured_data if isinstance(order.structured_data, dict) else {})
    # 이력이 가리키는 파일은 지우면 안 된다. 도면을 빼면 이력이 달라지므로 빼기 전에 모아 둔다.
    protected = history_referenced_keys(sd)
    actor_name = user.name or user.username or ""
    result = apply_remove_one(
        sd, asked.key, asked.reason, actor_user_id=user.id, actor_name=actor_name, at_iso=now_utc_naive().isoformat())
    _release_wizard_storage(db, order.id, result, protected, user.id)
    order.structured_data = sd
    flag_modified(order, "structured_data")

    filename = result["filename"]
    payload = {"key": asked.key, "filename": filename, "reason": asked.reason, "sheet_id": result["sheet_id"],
               "remaining_keys": result["remaining_keys"]}
    customer = add_order_records(db, order, kind=REMOVED_NOTIFICATION_TYPE, payload=payload,
                                 note=f"{filename} · {asked.reason}", user_id=user.id)
    message = build_message((customer or "").strip(), filename, asked.reason, actor_name)
    notices = _add_removed_notices(db, order, filename, asked.reason, user.id, actor_name)
    return RemoveSaved(filename, result["remaining_keys"], notices, message)


def _release_wizard_storage(
    db: Session, order_id: int, result: dict[str, Any], protected: frozenset[str], user_id: int,
) -> None:
    """함께 지운 마법사 대기 그림과 첨부의 파일 삭제를 예약한다. ``protected`` 에 든 파일은 건드리지 않는다."""
    entry = result["pending_entry"]
    if entry is not None and str(entry.get("key") or "").strip() not in protected:
        _enqueue_pending_export_delete(db, order_id, entry, user_id)
    sheet = result["sheet"]
    attachment_id = sheet.get("attachment_id") if sheet is not None else None
    if not isinstance(attachment_id, int) or isinstance(attachment_id, bool) or attachment_id <= 0:
        return
    attachment = find_attachment(db, order_id, attachment_id)
    if attachment is not None and (attachment.storage_key or "").strip() not in protected:
        _enqueue_attachment_delete(db, order_id, attachment, sheet, user_id)


def _add_removed_notices(
    db: Session, order: Order, filename: str, reason: str, user_id: int, actor_name: str,
) -> list[Notification]:
    """도면이 빠졌다는 알림 줄을 만든다. 알림을 못 만들어도 빼기는 그대로 한다."""
    try:
        return apply_drawing_file_removed_alert(
            db, order, filename=filename, reason=reason, actor_user_id=user_id, actor_name=actor_name)
    except Exception:
        logger.warning("[DRAWING_FILE_REMOVED] alert rows failed", exc_info=True)
        return []


def tell_removed(db: Session, order_id: int, saved: RemoveSaved | None) -> None:
    """저장한 뒤 알림과 채널톡 글을 보내고 화면을 새로 그리게 한다. 하나가 실패해도 나머지는 그대로 한다.

    같은 열쇠로 이미 저장했던 요청이면 ``saved`` 가 ``None`` 이고, 보낼 알림과 글이 없다.
    """
    try:
        finalize_drawing_file_removed_alert(
            db, saved.notices if saved else None, invalidate_badges=invalidate_badge_cache_for_user_ids)
    except Exception:
        logger.warning("[DRAWING_FILE_REMOVED] finalize failed", exc_info=True)
    order = db.get(Order, order_id)
    if order is None:
        return
    try:
        send_drawing_room_message(db, order, saved.room_message if saved else "")
    except Exception:
        logger.warning("[DRAWING_FILE_REMOVED] room message failed", exc_info=True)
    invalidate_order_dashboard_families(
        order, extra=(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION, DASHBOARD_FAMILY_CONSTRUCTION))
