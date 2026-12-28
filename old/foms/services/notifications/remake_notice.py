"""재시공 알림(설계서 2026-12-16 재시공 §4 알림, 사장님 지시 "시공팀은 알람을 안 받게 하자").

- 접수 → 채널톡 도면방 + 주문 담당 개인방(고객 이름 · 장 이름만), 출고팀 + 관리자 · 도면팀 ERP 알림.
- 공장으로 넘어감 → 생산 반장 ERP 알림(관리자가 반장으로 체크한 생산팀 계정).
- 제작 완료 → 출고팀 + 관리자 ERP 알림(사장님 답 "출고팀 + 관리자 둘 다").
- 잘못 접수해 취소 → 접수 글을 받은 도면방 + 주문 담당 개인방(2026-12-21).
- 시공팀에게는 아무것도 보내지 않는다. 관리자라도 팀이 시공팀이면 안 받는다 — 알림 함 · 푸시는 기존 규칙
  (``muted_teams``)이 빼고, 화면에 바로 띄우는 실시간 알림도 여기서 같은 규칙으로 뺀다.

모두 **본 쓰기를 커밋한 뒤** 부른다. 알림이 실패해도 본 쓰기는 그대로 둔다(여기서 예외를 삼킨다).
"""
from __future__ import annotations

import logging
from typing import Any, Iterable, List

from foms.services.notifications.drawing_file_removed import send_drawing_room_message
from foms.services.notifications.muted_teams import muted_user_ids
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import fan_out_new_notification, resolve_recipients_for_notification
from foms.services.production.part_access import is_production_lead
from models import Notification, User

logger = logging.getLogger(__name__)

TYPE_REGISTERED = "REMAKE_REGISTERED"
TYPE_TO_FACTORY = "REMAKE_TO_FACTORY"
TYPE_MADE = "REMAKE_MADE"
#: 시공팀은 어떤 재시공 알림도 받지 않는다(사장님 지시).
EXCLUDED_TEAM = "CONSTRUCTION"
_SHIPMENT_TEAM = "SHIPMENT"
_DRAWING_TEAM = "DRAWING"
_ADMIN_ROLE = "ADMIN"


def _customer(order: Any) -> str:
    name = str(getattr(order, "customer_name", None) or "").strip()
    if name:
        return name
    sd = getattr(order, "structured_data", None)
    customer = ((sd or {}).get("parties") or {}).get("customer") if isinstance(sd, dict) else None
    return str((customer or {}).get("name") or "").strip() if isinstance(customer, dict) else ""


def message_text(order: Any, *, no: int, items: Iterable[str], what: str) -> str:
    """알림 글 — "고객 이름 — 재시공 N회 장 이름: 하는 일". 전화번호 · 주소는 싣지 않는다."""
    names = ", ".join(str(x) for x in items if str(x or "").strip())
    head = f"{_customer(order)} — " if _customer(order) else ""
    return f"{head}재시공 {no}회{(' ' + names) if names else ''}: {what}"


def _lead_ids(db: Any) -> List[int]:
    """생산 반장 계정(관리자가 체크한 생산팀 STAFF · MANAGER)."""
    users = db.query(User).filter(User.production_lead.is_(True)).all()
    return [int(u.id) for u in users if is_production_lead(u)]


def _rows(db: Any, order: Any, kind: str, text: str, actor_user_id: Any) -> List[Notification]:
    customer = _customer(order)
    title = f"재시공 — {customer}" if customer else "재시공"
    common = dict(order_id=order.id, notification_type=kind, title=title, message=text,
                  created_by_user_id=actor_user_id, is_read=False)
    if kind == TYPE_TO_FACTORY:
        return [Notification(target_type="USER", target_user_id=uid, **common) for uid in _lead_ids(db)]
    # 한 줄에 팀 · 역할을 함께 실어 출고팀이면서 관리자인 사람도 한 번만 받는다.
    rows = [Notification(target_type="ORDER", target_team=_SHIPMENT_TEAM, target_role=_ADMIN_ROLE, **common)]
    if kind == TYPE_REGISTERED:  # 도면팀도 ERP 알림으로 받는다 — 요청 서랍 '재시공' 칩(사장님 12-21)
        rows.append(Notification(target_type="ORDER", target_team=_DRAWING_TEAM, **common))
    return rows


def notify(db: Any, order: Any, kind: str, *, no: int, items: Iterable[str], actor_user_id: Any = None) -> int:
    """커밋 뒤 알림 한 번. 만든 ERP 알림 수를 돌려준다(실패하면 0 — 본 쓰기와 무관)."""
    what = {TYPE_REGISTERED: "접수했습니다", TYPE_TO_FACTORY: "공장으로 넘어갔습니다",
            TYPE_MADE: "제작을 마쳤습니다. 재방문 날짜를 잡아 주세요"}.get(kind, "")
    text = message_text(order, no=no, items=list(items or ()), what=what)
    made = 0
    try:
        rows = [r for r in _rows(db, order, kind, text, actor_user_id)
                if getattr(r, "target_team", None) != EXCLUDED_TEAM]
        for row in rows:
            db.add(row)
        db.flush()
        for row in rows:
            fan_out_new_notification(db, row, actor_user_id=actor_user_id)
        db.commit()
        made = len(rows)
        _push(db, rows)
    except Exception:  # noqa: BLE001 - 알림 실패는 재시공 쓰기와 무관
        logger.warning("[REMAKE_NOTICE] %s order %s failed", kind, getattr(order, "id", None), exc_info=True)
        try:
            db.rollback()
        except Exception:  # noqa: BLE001 - 되돌리기 실패도 업무를 막지 않고 남긴다
            logger.warning("[REMAKE_NOTICE] rollback failed order %s", getattr(order, "id", None), exc_info=True)
    if kind == TYPE_REGISTERED:
        _room(db, order, text)
    return made


def _push(db: Any, rows: List[Notification]) -> None:
    for row in rows:
        try:
            enqueue_push_for_notification(row.id, db=db)
            user_ids = {uid for uid, _src in resolve_recipients_for_notification(db, row)}
            user_ids -= muted_user_ids(db, user_ids)
            emit_erp_notification_to_users(user_ids, {"notification_id": row.id, "order_id": row.order_id,
                                                      "notification_type": row.notification_type,
                                                      "title": row.title, "message": row.message})
        except Exception:  # noqa: BLE001
            logger.warning("[REMAKE_NOTICE] push failed (notification %s)", getattr(row, "id", None), exc_info=True)


def notify_cancelled(db: Any, order: Any, *, no: int, items: Iterable[str]) -> None:
    """잘못 접수한 재시공을 취소했다 — 접수 글을 받은 도면방 · 담당 개인방에만 알린다(ERP 알림은 없다)."""
    _room(db, order, message_text(order, no=no, items=list(items or ()), what="잘못 접수해 취소했습니다"))


def _room(db: Any, order: Any, text: str) -> None:
    """도면방 + 주문 담당 개인방(운영에서만 — 스테이징 방은 진짜 직원 방이라 안 보낸다)."""
    try:
        send_drawing_room_message(db, order, text)
    except Exception:  # noqa: BLE001
        logger.warning("[REMAKE_NOTICE] room send failed", exc_info=True)
