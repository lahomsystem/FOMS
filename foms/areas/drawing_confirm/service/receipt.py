"""고객컨펌 완료를 받아 확정하고 도면팀 · 협력사에 알린다."""

from __future__ import annotations

import logging
from typing import Any, NamedTuple

from sqlalchemy.orm import Session

from foms.areas.drawing_base.service.confirm_partial import (
    PartialConfirmError,
    PartialConfirmPlan,
    plan_partial_confirm,
)
from foms.areas.drawing_base.service.receipt_authz import can_confirm_drawing_receipt
from foms.areas.drawing_confirm.service.customer_confirmed import (
    apply_drawing_customer_confirmed_alert,
    finalize_drawing_customer_confirmed_alert,
)
from foms.areas.drawing_confirm.service.receipt_command import record_drawing_receipt
from foms.areas.drawing_confirm.service.revision import Refusal
from foms.core.notify import invalidate_badge_cache_for_user_ids
from foms.core.order_doc import read_doc
from foms.services.auth.partner_scope import awaiting_partner_approval
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from foms.services.orders.admin_override import AdminOverride, record_admin_override_event, resolve_admin_override
from foms.services.orders.state_axes import read_main_stage
from foms.services.partners.notify import notify_partner_drawing_ready
from models import Notification, Order, User

logger = logging.getLogger(__name__)

#: 관리자가 검사를 건너뛴 기록에 남는 주소 이름. 옛 기록과 이어지도록 옛 이름을 그대로 쓴다.
RECEIPT_ROUTE = 'erp_orders_draftsman.api_order_confirm_drawing_receipt'


class ReceiptRequest(NamedTuple):
    """화면이 보낸 고객컨펌 완료. ``sent`` 는 받은 본문 그대로고 ``path`` 는 오류 기록에 적는 주소다."""

    sent: dict[str, Any]
    path: str
    emergency_override: Any
    override_reason: str


class ReadyReceipt(NamedTuple):
    """확정해도 되는 주문의 지금 모습. ``skipped_by`` 는 도면 상태 검사를 건너뛴 관리자다."""

    old_drawing_status: Any
    old_stage: Any
    partial_plan: PartialConfirmPlan | None
    skipped_by: AdminOverride | None


class SavedReceipt(NamedTuple):
    """저장한 확정에서 답과 알림에 쓰는 것."""

    next_stage: str
    notices: list[Notification]


def read_receipt_request(data: dict[str, Any], path: str) -> ReceiptRequest:
    """본문을 읽는다."""
    reason = str(data.get('override_reason', '') or '').strip()
    return ReceiptRequest(data, path, data.get('emergency_override', False), reason)


def check_receipt(db: Session, order: Order, asked: ReceiptRequest, user: User) -> ReadyReceipt | Refusal:
    """확정해도 되는지 본다. 도면 상태 · 권한 · 고른 도면과 취소할 제품 차례로 보고, 아무것도 바꾸지 않는다."""
    s_data = read_doc(order.structured_data)
    skipped_by = None
    if s_data.get('drawing_status') != 'TRANSFERRED':
        skipped_by = resolve_admin_override(user, asked.sent)
        if skipped_by is None:
            return Refusal('전달된 도면(확정 대기 상태)에서만 고객컨펌 완료를 기록할 수 있습니다.', 400)

    if not can_confirm_drawing_receipt(
        db, order, user, s_data,
        emergency_override=asked.emergency_override, override_reason=asked.override_reason,
    ):
        message = '고객컨펌 완료는 지정된 영업 담당자나 도면팀만 할 수 있습니다.'
        if user.role == 'MANAGER':
            message += ' (긴급 오버라이드가 필요합니다.)'
        return Refusal(message, 403)

    try:
        plan = plan_partial_confirm(s_data, asked.sent.get('final_drawing_keys'), asked.sent.get('cancel_items'))
    except PartialConfirmError as exc:
        return Refusal(str(exc), 400, exc.code)
    return ReadyReceipt(s_data.get('drawing_status', 'UNKNOWN'), read_main_stage(order), plan, skipped_by)


def save_receipt(
    db: Session, order: Order, asked: ReceiptRequest, ready: ReadyReceipt, user: User, *, stage_moved: bool,
) -> SavedReceipt:
    """확정을 주문에 적고 기록과 알림 줄을 만든다. 저장(commit)은 부른 쪽이 한다."""
    next_stage = record_drawing_receipt(
        db, order, actor_user_id=user.id, actor_name=user.name, old_drawing_status=ready.old_drawing_status,
        old_stage=ready.old_stage, stage_moved=stage_moved, body=asked.sent, partial_plan=ready.partial_plan,
        emergency_override=asked.emergency_override, override_reason=asked.override_reason)
    if ready.skipped_by is not None:
        record_admin_override_event(
            db, order, override=ready.skipped_by, gates=['DRAWING_STATUS'], route=RECEIPT_ROUTE, axis='DRAWING',
            from_value=str(ready.old_drawing_status or ''), to_value='CONFIRMED')
    return SavedReceipt(next_stage, _customer_confirmed_alert_rows(db, order, next_stage, user, asked.path))


def tell_receipt(db: Session, order: Order, saved: SavedReceipt, path: str) -> None:
    """저장(commit)한 뒤 도면팀과 협력사에 알리고 목록 화면이 새로 읽게 한다.

    생산 · 시공 목록도 지금 도면으로 첨부 수를 세므로 함께 비운다. 단계가 바뀐 목록은 단계를 옮길 때 이미 비웠다.
    """
    _finalize_customer_confirmed_alert(db, saved.notices, path)
    notify_partner_drawing_ready(db, order)
    invalidate_order_dashboard_families(
        order, extra=(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION, DASHBOARD_FAMILY_CONSTRUCTION))


def _customer_confirmed_alert_rows(
    db: Session, order: Order, next_stage: str, actor: User, path: str,
) -> list[Notification]:
    """확정한 뒤 고객컨펌 단계일 때만 도면팀 알림 줄을 만든다. 만들다 실패하면 빈 목록이고 확정은 그대로다.

    생산으로 넘어간 뒤의 확정이면 도면팀이 할 일이 없어 보내지 않는다. 협력사 주문은 협력사가 제작을 요청할 때 보낸다.
    """
    if str(next_stage or '').strip().upper() != 'CONFIRM' or awaiting_partner_approval(order, order.structured_data):
        return []
    try:
        with db.begin_nested():  # 알림 줄을 넣다 DB 오류가 나도 확정한 내용은 남는다
            return apply_drawing_customer_confirmed_alert(
                db, order, actor_user_id=actor.id, actor_name=actor.name or '')
    except Exception:
        logger.exception("handled exception endpoint=%s %s", path,
                         "confirm-drawing-receipt customer-confirmed alert rows")
        return []


def _finalize_customer_confirmed_alert(db: Session, notifications: list[Notification], path: str) -> None:
    """만든 알림을 푸시 · 배지 · 실시간으로 내보낸다. 실패해도 확정은 그대로다."""
    if not notifications:
        return
    try:
        finalize_drawing_customer_confirmed_alert(
            db, notifications, invalidate_badges=invalidate_badge_cache_for_user_ids)
    except Exception:
        logger.exception("handled exception endpoint=%s %s", path,
                         "confirm-drawing-receipt customer-confirmed alert finalize")
