"""요청 서랍에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.drawing_workbench.service import request_drawer_rows as rows
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.erp_policy_permissions import is_drawing_team_member
from models import Notification, NotificationUserState, Order, User

LOOKBACK_DAYS = 45
MAX_NOTES = 200


def _notes(db: Any, user_id: int) -> list[dict[str, Any]]:
    """쿼리 1 — 내 상태 줄 + 알림(보관한 줄도 받는다 — 안 끝난 요청은 남겨야 해서 줄 만들 때 거른다)."""
    since = now_utc_naive() - datetime.timedelta(days=LOOKBACK_DAYS)
    q = (db.query(Notification, NotificationUserState)
         .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
         .filter(NotificationUserState.user_id == user_id,
                 Notification.notification_type.in_(rows.TYPES),
                 Notification.created_at >= since)
         .order_by(Notification.created_at.desc(), Notification.id.desc())
         .limit(MAX_NOTES))
    out = []
    for n, state in q.all():
        out.append({"id": n.id, "type": n.notification_type, "title": n.title, "message": n.message,
                    "by": n.created_by_user_id, "by_name": n.created_by_name, "created_at": n.created_at,
                    "order_id": n.order_id, "read_at": state.read_at, "ack_at": state.ack_at,
                    "archived_at": state.archived_at, "_note": n})
    return out


def _drawing_team_ids(db: Any) -> list[int]:
    """관리자 보기용 쿼리 — 지금 도면팀 사람(활성 · 사내 · STAFF/MANAGER · 도면 능력 팀) id."""
    q = db.query(User).filter(User.is_active.is_(True), User.partner_org_id.is_(None),
                              User.role.in_(("STAFF", "MANAGER")))
    return [int(u.id) for u in q.all() if is_drawing_team_member(u)]


def _orders(db: Any, order_ids: set[int]) -> dict[int, dict[str, Any]]:
    """쿼리 2 — 그 주문들의 칸 몇 개와 JSONB 조각만(주문 기록 통째는 읽지 않는다). 지워진 주문은 뺀다."""
    if not order_ids:
        return {}
    pieces = [Order.structured_data[k] for k in rows.SD_PIECES]
    q = (db.query(Order.id, Order.erp_construction_date, Order.erp_stage_code, Order.customer_name,
                  Order.partner_org_id, Order.status, Order.deleted_at, *pieces)
         .filter(Order.id.in_(sorted(order_ids))))
    out: dict[int, dict[str, Any]] = {}
    for row in q.all():
        (oid, due, stage, customer, partner_org_id, status, deleted_at, history, fix, assignments, assignees, as_block, remake,
         as_visit, as_log, as_lifecycle) = row
        if deleted_at is not None or status == "DELETED":
            continue
        out[int(oid)] = {"customer": customer, "due": due, "stage": stage, "partner_org_id": partner_org_id,
                         "history": history if isinstance(history, list) else [],
                         "fix": fix if isinstance(fix, dict) else {},
                         "assignments": assignments if isinstance(assignments, dict) else {},
                         "drawing_assignees": assignees if isinstance(assignees, list) else [],
                         "as_drawing": as_block if isinstance(as_block, dict) else {},
                         "remake": remake if isinstance(remake, dict) else {},
                         "as_visit": as_visit if isinstance(as_visit, dict) else {},
                         "as_log": as_log if isinstance(as_log, list) else [],
                         "as_lifecycle": as_lifecycle if isinstance(as_lifecycle, dict) else {}}
    return out
