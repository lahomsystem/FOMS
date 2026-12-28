"""시공일이 바뀌면 도면팀 화면에 파란 전체 화면 알림을 띄운다.

출고 알림(``shipment_change``)이 커밋 앞뒤로 도는 자리에서 함께 불린다. 폰 알림은 보내지 않는다.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from flask import has_app_context

from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_order_flags import is_erp_order_draft
from foms.services.notifications.badge_cache import invalidate_badge_cache_for_user_ids
from foms.services.notifications.realtime_notifications import (
    emit_erp_notification_to_users,
)
from foms.services.notifications.recipients import fan_out_new_notification
from foms.services.notifications.type_catalog import DRAWING_DATE_CHANGED
from foms.services.orders.confirm_drawing_gate import normalize_stage_code
from foms.services.shipment_change_alerts import (
    _dates_to_md,
    _is_initial_date_assignment,
)
from models import Notification, Order

TARGET_TEAM = "DRAWING"
#: 시공이 이미 끝난 주문. 날짜가 바뀌어도 도면팀이 할 일이 없다.
FINISHED_STAGES = frozenset({"CS", "COMPLETED", "AS", "AS_RECEIVED", "AS_COMPLETED"})
CLOSED_STATUSES = frozenset({"DELETED", "CANCELLED", "COMPLETED", "AS_COMPLETED"})
_PENDING = "foms_drawing_date_change_pending"


@dataclass(frozen=True)
class _Sent:
    """커밋 뒤에 화면으로 보낼 값. 커밋하면 ORM 값을 다시 읽어야 하므로 미리 꺼내 둔다."""

    payload: dict[str, Any]
    user_ids: tuple[int, ...]
    first_date: str


def is_before_construction_end(order: Order) -> bool:
    """아직 시공이 끝나지 않은, 살아 있는 주문인가."""
    if order.deleted_at is not None or is_erp_order_draft(order):
        return False
    document = order.structured_data if isinstance(order.structured_data, dict) else {}
    workflow = document.get("workflow") if isinstance(document.get("workflow"), dict) else {}
    stage = normalize_stage_code(workflow.get("stage") or order.erp_stage_code).upper()
    return stage not in FINISHED_STAGES and str(order.status or "").upper() not in CLOSED_STATUSES


def _create(db: Any, order: Order, title: str, message: str, actor: tuple[Optional[int], str]) -> tuple[Notification, tuple[int, ...]]:
    actor_id, actor_name = actor
    note = Notification(
        order_id=int(order.id), notification_type=DRAWING_DATE_CHANGED, target_type="TEAM", target_team=TARGET_TEAM,
        is_urgent=True, title=title, message=message, created_by_user_id=actor_id, created_by_name=actor_name or None,
        created_at=now_utc_naive(),
    )
    db.add(note)
    db.flush()
    states = fan_out_new_notification(db, note, actor_user_id=actor_id, skip_admins=True)
    return note, tuple(sorted(int(state.user_id) for state in states))


def apply_date_change(db: Any, order: Order, change: dict[str, str], actor: tuple[Optional[int], str]) -> None:
    """커밋 전에 알림을 만든다. 시공일을 처음 정한 것과 시공이 끝난 주문은 알리지 않는다.

    한 트랜잭션에서 두 번 불리면 새로 만들지 않고 글만 고친다. 커밋이 다르면 바뀔 때마다 한 건씩 만든다.
    이미 [확인]을 누른 사람도 그 뒤에 바뀐 날짜를 봐야 하기 때문이다.

    Args:
        db: 커밋 직전 세션.
        order: 시공일이 바뀐 주문.
        change: ``{"from": 옛 시공일, "to": 새 시공일}``.
        actor: 바꾼 사람의 (번호, 이름).
    """
    if _is_initial_date_assignment(change["from"]) or not is_before_construction_end(order):
        return
    pending = db.info.setdefault(_PENDING, {})
    before = pending.get(order.id)
    first_date = before.first_date if before is not None else change["from"]
    message = f"주문 #{order.id} — 시공일 {_dates_to_md(first_date)} → {_dates_to_md(change['to'])}"
    if before is not None:
        db.get(Notification, before.payload["notification_id"]).message = message
        before.payload["message"] = message
        return
    title = f"시공일 변경 — {order.customer_name or '-'}"
    note, user_ids = _create(db, order, title, message, actor)
    pending[order.id] = _Sent(user_ids=user_ids, first_date=first_date, payload={
        "urgent": True, "notification_id": int(note.id), "notification_type": DRAWING_DATE_CHANGED,
        "order_id": int(order.id), "title": title, "message": message, "created_by_name": actor[1],
    })


def send_date_changes(db: Any) -> None:
    """커밋한 뒤 열려 있는 화면에 띄우고 종 숫자를 다시 세게 한다.

    저장 안의 작은 저장점(감사 기록 등)이 끝날 때도 불린다. 그때는 바깥 저장이 취소될 수 있어 기다린다.
    """
    if db.in_nested_transaction():
        return
    for sent in (db.info.pop(_PENDING, None) or {}).values():
        invalidate_badge_cache_for_user_ids(sent.user_ids)
        if has_app_context():
            emit_erp_notification_to_users(sent.user_ids, sent.payload)


def forget_date_changes(db: Any) -> None:
    """되돌린 트랜잭션의 알림이 다음 커밋에 섞여 나가지 않게 버린다."""
    db.info.pop(_PENDING, None)
