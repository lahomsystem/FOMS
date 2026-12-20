"""도면팀 받은 요청 서랍(설계서 2026-12-20-drawing-request-drawer §3 · §5) — 스위치 · 누가 보나 · 읽기(쿼리 2개).

* 스위치 ``FOMS_DRAWING_REQUEST_DRAWER``(기본 꺼짐) — 꺼지면 받아 오는 길이 404, 템플릿 값도 거짓.
* 보는 사람 = 도면팀 · 관리자(협력사 계정 · 쉬는 계정은 아님) — :mod:`~foms.services.drawing.tablet_pc_same` 과 같은 꼴.
* 읽기 = (1) 내 상태 줄 + 알림(종류 목록 · 최근 45일 · 새것부터 200건) (2) 그 주문들의 칸 몇 개와 JSONB 조각만.
  줄 만들기는 :mod:`~foms.services.drawing.request_drawer_rows`(조회 없음).
"""

from __future__ import annotations

import datetime
from typing import Any

from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.drawing import request_drawer_rows as rows
from foms.services.feature_flags import env_bool
from foms.services.notifications.link_target import open_target
from foms.services.notifications.open_path import mark_alert_entry
from foms.services.orders.erp_policy_permissions import is_drawing_team_member
from models import Notification, NotificationUserState, Order

SWITCH_ENV = "FOMS_DRAWING_REQUEST_DRAWER"
LOOKBACK_DAYS = 45
MAX_NOTES = 200


def enabled() -> bool:
    """서랍 스위치(기본 꺼짐)."""
    return env_bool(SWITCH_ENV, False)


def applies(user: Any) -> bool:
    """이 사람에게 서랍을 보이나 — 스위치 켜짐 + (관리자 또는 도면팀). 협력사 · 쉬는 계정은 아님. 조회 없음."""
    if not enabled() or not user:
        return False
    if getattr(user, "is_active", None) is False or getattr(user, "partner_org_id", None) is not None:
        return False
    if str(getattr(user, "role", None) or "").strip().upper() == "ADMIN":
        return True
    return is_drawing_team_member(user)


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
        oid, due, stage, customer, partner_org_id, status, deleted_at, history, fix, assignments, assignees, as_block = row
        if deleted_at is not None or status == "DELETED":
            continue
        out[int(oid)] = {"customer": customer, "due": due, "stage": stage, "partner_org_id": partner_org_id,
                         "history": history if isinstance(history, list) else [],
                         "fix": fix if isinstance(fix, dict) else {},
                         "assignments": assignments if isinstance(assignments, dict) else {},
                         "drawing_assignees": assignees if isinstance(assignees, list) else [],
                         "as_drawing": as_block if isinstance(as_block, dict) else {}}
    return out


def drawer_data(db: Any, user: Any) -> dict[str, Any]:
    """``{today, items}`` — 응답 ``data`` 그대로. 쿼리 2개."""
    notes = _notes(db, int(user.id))
    orders = _orders(db, {int(n["order_id"]) for n in notes if n["order_id"] is not None})

    def _open_url(note: dict[str, Any]) -> str:
        return mark_alert_entry(open_target(note["_note"], {}, user, phone=False).url)  # 바깥 주소는 같은 사이트 주소로 바꾼다

    today = get_today_kst()
    return {"today": today.isoformat(),
            "items": rows.build_items(notes, orders, me_id=user.id, today=today, open_url_of=_open_url)}
