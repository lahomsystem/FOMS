"""재시공 알림을 보낸다.

- 접수: 채널톡 도면방 · 주문 담당 개인방, 출고팀 · 관리자 · 도면팀 ERP 알림.
- 공장으로 넘어감: 생산 반장 ERP 알림.
- 제작 완료: 출고팀 · 관리자 ERP 알림.
- 잘못 접수해 취소: 접수 글을 받은 도면방과 담당 개인방.
- 시공팀에게는 보내지 않는다. 팀이 시공팀인 관리자도 받지 않는다.

모두 재시공을 저장(커밋)한 뒤에 부른다. 알림이 실패해도 저장한 것은 그대로 둔다.
"""

from __future__ import annotations

import logging
from typing import Any, Iterable

from foms.areas.remake.queries.remake_notice import lead_ids
from foms.areas.remake.schemas.remake_notice import (
    ADMIN_ROLE,
    DRAWING_TEAM,
    EXCLUDED_TEAM,
    SHIPMENT_TEAM,
    TYPE_MADE,
    TYPE_REGISTERED,
    TYPE_TO_FACTORY,
)
from foms.core.notify import (
    emit_erp_notification_to_users,
    enqueue_push_for_notification,
    fan_out_new_notification,
)
from foms.services.notifications.drawing_file_removed import send_drawing_room_message
from foms.services.notifications.muted_teams import muted_user_ids
from foms.services.notifications.recipients import resolve_recipients_for_notification
from models import Notification

logger = logging.getLogger(__name__)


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


def _rows(db: Any, order: Any, kind: str, text: str, actor_user_id: Any) -> list[Notification]:
    customer = _customer(order)
    title = f"재시공 — {customer}" if customer else "재시공"
    common = dict(order_id=order.id, notification_type=kind, title=title, message=text,
                  created_by_user_id=actor_user_id, is_read=False)
    if kind == TYPE_TO_FACTORY:
        return [Notification(target_type="USER", target_user_id=uid, **common) for uid in lead_ids(db)]
    # 한 줄에 팀 · 역할을 함께 실어 출고팀이면서 관리자인 사람도 한 번만 받는다.
    rows = [Notification(target_type="ORDER", target_team=SHIPMENT_TEAM, target_role=ADMIN_ROLE, **common)]
    if kind == TYPE_REGISTERED:  # 도면팀은 요청 서랍의 '재시공' 칩으로 받는다.
        rows.append(Notification(target_type="ORDER", target_team=DRAWING_TEAM, **common))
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
    except Exception:  # noqa: BLE001 — 알림이 실패해도 이미 저장한 재시공은 그대로 둔다.
        logger.warning("[REMAKE_NOTICE] %s order %s failed", kind, getattr(order, "id", None), exc_info=True)
        try:
            db.rollback()
        except Exception:  # noqa: BLE001 — 되돌리지 못해도 기록만 남기고 업무는 잇는다.
            logger.warning("[REMAKE_NOTICE] rollback failed order %s", getattr(order, "id", None), exc_info=True)
    if kind == TYPE_REGISTERED:
        _room(db, order, text)
    return made


def _push(db: Any, rows: list[Notification]) -> None:
    for row in rows:
        try:
            enqueue_push_for_notification(row.id, db=db)
            user_ids = {uid for uid, _src in resolve_recipients_for_notification(db, row)}
            user_ids -= muted_user_ids(db, user_ids)
            emit_erp_notification_to_users(user_ids, {"notification_id": row.id, "order_id": row.order_id,
                                                      "notification_type": row.notification_type,
                                                      "title": row.title, "message": row.message})
        except Exception:  # noqa: BLE001 — 한 사람의 푸시가 실패해도 나머지는 보낸다.
            logger.warning("[REMAKE_NOTICE] push failed (notification %s)", getattr(row, "id", None), exc_info=True)


def _room(db: Any, order: Any, text: str) -> None:
    """도면방 + 주문 담당 개인방에 보낸다. 스테이징도 진짜 직원 방을 가리키므로 운영에서만 보낸다."""
    try:
        send_drawing_room_message(db, order, text)
    except Exception:  # noqa: BLE001 — 채널톡이 막혀도 재시공은 이미 저장했다.
        logger.warning("[REMAKE_NOTICE] room send failed", exc_info=True)


def notify_cancelled(db: Any, order: Any, *, no: int, items: Iterable[str]) -> None:
    """잘못 접수한 재시공을 취소했다고 알린다. 접수 글을 받은 채널톡 방에만 보내고 ERP 알림은 없다."""
    _room(db, order, message_text(order, no=no, items=list(items or ()), what="잘못 접수해 취소했습니다"))
