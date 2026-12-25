"""전달 취소를 저장하고, 저장한 뒤에 영업과 열려 있는 화면에 알린다."""

from __future__ import annotations

import logging
from typing import Any, NamedTuple

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_base.service.gate_followups import invalidate_after_drawing_transfer
from foms.areas.drawing_base.service.key_safety import history_referenced_keys, split_deletable_keys
from foms.areas.drawing_base.service.notice_target import drawing_notice_target
from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_handoff.queries.cancel_transfer import (
    add_cancel_log,
    add_cancel_notice,
    attachments_by_key,
    reserve_file_removal,
)
from foms.areas.drawing_handoff.service.cancel_transfer import CancelPlan
from foms.core.cache import DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS, invalidate_dashboard_families
from foms.core.notify import (
    emit_erp_notification_to_users,
    enqueue_push_for_notification,
    invalidate_badge_cache_for_user_ids,
    resolve_notification_recipient_user_ids,
)
from foms.services.auth.partner_scope import is_partner_sd
from foms.services.notifications.realtime_notifications import emit_production_drawing_changed
from foms.services.orders.manager_names import order_manager_label
from foms.services.production.part_steps_sync import TRIGGER_TRANSFER_CANCEL, sync_steps_in_drawing_write
from models import Notification, Order, User

logger = logging.getLogger(__name__)


class CancelNotice(NamedTuple):
    """만들어 둔 알림 줄과 받을 팀 · 담당자 이름."""

    row: Notification
    team: str | None
    manager_name: str | None


class SavedCancel(NamedTuple):
    """저장한 취소. ``deleted`` 는 이번 전달이 올렸다가 거둬들인 파일 수다."""

    deleted: int
    notice: CancelNotice | None


def _restore_drawing(s_data: dict[str, Any], plan: CancelPlan) -> None:
    """문서의 도면 칸을 취소한 뒤의 모습으로 바꾼다."""
    if not plan.final:
        s_data['drawing_status'] = plan.status
        s_data['drawing_transferred'] = plan.status == 'TRANSFERRED'
    s_data['drawing_current_files'] = plan.files
    s_data['last_drawing_transfer'] = plan.last_transfer
    s_data['drawing_transfer_history'] = plan.history


def _drop_attachments(db: Session, order_id: int, s_data: dict[str, Any], new_keys: set[str]) -> set[str]:
    """새로 올린 파일의 첨부 줄을 지우고, 지워도 되는 파일을 돌려준다.

    줄은 되돌린 도면과 남은 이력이 가리키지 않으면 지워 고객 링크와 생산 화면에서 숨긴다.
    파일은 마법사나 다른 첨부가 아직 쓰면 남긴다. 이번에 지우는 줄은 쓰는 것으로 치지 않는다.
    """
    still_used = history_referenced_keys(s_data)
    rows = attachments_by_key(db, order_id, {k for k in new_keys if k not in still_used})
    candidates = new_keys | {row.thumbnail_key for row in rows if row.thumbnail_key}
    deletable, _retained = split_deletable_keys(
        db, order_id, s_data, candidates, scope='drawing', exclude_attachment_ids=[row.id for row in rows])
    for row in rows:
        db.delete(row)
    return deletable


def _add_notice(
    db: Session, order_id: int, s_data: dict[str, Any], user: User, actor_id: int | None,
) -> CancelNotice | None:
    """영업에 갈 알림을 만든다. 만들다 넘어져도 취소는 그대로 이어 간다."""
    try:
        manager = order_manager_label(s_data)
        customer = (((s_data.get('parties') or {}).get('customer') or {}).get('name') or '').strip()
        target = drawing_notice_target(db, manager, partner=is_partner_sd(s_data), order_id=order_id)
        message = f"주문 #{order_id}" + (f" ({customer})" if customer else "") + " 도면 전달이 취소되었습니다."
        row = add_cancel_notice(db, order_id, target, message, actor_id=actor_id, actor_name=user.name)
        return CancelNotice(row, target[0], target[1])
    except Exception as e:  # noqa: BLE001 — 알림이 막혀도 취소는 저장한다
        logger.warning("cancel-transfer notification build failed: %s", e, exc_info=True)
        return None


def save_cancel(
    db: Session, order: Order, order_id: int, s_data: dict[str, Any], plan: CancelPlan, user: User, actor_id: int | None,
) -> SavedCancel:
    """취소한 모습을 주문에 넣고 기록 · 파일 지우기 예약 · 알림 줄을 더한다. 저장(commit)은 부른 쪽이 한다.

    ``order`` 는 잠근 주문, ``s_data`` 는 그 문서의 사본이다. 거둬들인 파일이 없어도 판 번호를 올린다.
    그래야 취소하기 전에 열어 둔 화면이 옛 도면으로 덮어쓰지 못한다.
    """
    _restore_drawing(s_data, plan)
    sync_steps_in_drawing_write(db, order, s_data, actor_user_id=user.id, trigger=TRIGGER_TRANSFER_CANCEL)
    deletable = _drop_attachments(db, order_id, s_data, plan.new_keys)
    deleted = len(deletable & plan.new_keys)
    order.structured_data = s_data
    flag_modified(order, 'structured_data')
    order.mutation_version = (order.mutation_version or 0) + 1
    add_cancel_log(
        order, order_id, actor_id, status=plan.status, deleted=deleted, restored=len(plan.files), cleaned=plan.removed)
    reserve_file_removal(db, order_id, actor_id, plan.status, deletable)
    # 최종 도면을 올릴 때는 영업에 알리지 않았으니 취소도 알리지 않는다.
    notice = None if plan.final else _add_notice(db, order_id, s_data, user, actor_id)
    return SavedCancel(deleted, notice)


def _send_notice(db: Session, order_id: int, notice: CancelNotice) -> None:
    """폰 알림 · 배지 · 실시간 알림을 보낸다. 넘어져도 저장한 취소는 그대로다."""
    try:
        row = notice.row
        enqueue_push_for_notification(row.id, db=db)
        people = resolve_notification_recipient_user_ids(
            db, target_team=notice.team, target_manager_name=notice.manager_name, include_admin=True, order_id=order_id)
        invalidate_badge_cache_for_user_ids(people)
        emit_erp_notification_to_users(people, {
            'notification_id': row.id, 'order_id': order_id,
            'notification_type': 'DRAWING_TRANSFER_CANCELLED',
            'title': row.title, 'message': row.message,
        })
    except Exception as e:  # noqa: BLE001 — 알림이 막혀도 취소는 이미 저장됐다
        logger.warning("cancel-transfer notification finalize failed: %s", e, exc_info=True)


def tell_cancel(db: Session, order: Order, order_id: int, saved: SavedCancel) -> None:
    """저장한 뒤에 부른다. 열려 있는 생산 화면의 도면을 바꾸고, 목록을 새로 읽게 하고, 영업에 알린다."""
    if is_drawing_hotfix_stage(order):
        emit_production_drawing_changed(order_id)
    invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
    invalidate_after_drawing_transfer()
    if saved.notice is not None:
        _send_notice(db, order_id, saved.notice)
