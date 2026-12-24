"""폰 알림 겹침 거르기 · 생산 변경 이어 붙이기 — 설계서 2026-12-17-notification-text-and-link §5.

도면 전달 + 생산 변경(도면)처럼 한 일이 알림 둘로 갈라지는 경우, 같은 사람 폰에는 한 번만 울린다.
기준: 같은 주문 · 같은 사람 · 앞뒤 2분 안 · 같은 묶음(``type_catalog.overlap_slot``)에서 순서가 앞선 알림이 이미 있으면
뒤선 알림은 그 사람에게 보내지 않는다(종 목록에는 그대로 남는다). 긴급은 늘 보낸다.
긴급을 받은 사람에게는 같은 묶음의 긴급 아닌 알림을 보내지 않는다.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Callable, Dict, Iterable, List, Optional

from models import Notification, NotificationDeliveryStatus, NotificationUserState

from foms.services.notifications.facts import read_facts
from foms.services.notifications.push_text import production_short
from foms.services.notifications.type_catalog import is_list_only, normalize_type, overlap_slot

#: 겹쳐서 안 보낸 사람마다 ``notification_events`` 에 남기는 이벤트 이름(``event_type`` 은 제약 없는 글 칸이다).
PUSH_OVERLAP_SKIPPED = "push_overlap_skipped"

#: 앞뒤로 이 안에 만든 알림만 겹침으로 본다.
OVERLAP_WINDOW = _dt.timedelta(minutes=2)

#: 앞선 알림이 이 사람 폰에 못 나간 상태 — 이러면 앞선 알림으로 치지 않는다(뒤 알림까지 버리면 폰이 한 번도 안 울린다).
_NOT_DELIVERED = frozenset({NotificationDeliveryStatus.PUSH_FAILED, NotificationDeliveryStatus.QUEUE_UNAVAILABLE})


def overlapped_users(
    db: Any, notif: Notification, user_ids: Iterable[int],
    is_push: Optional[Callable[[Any, bool], bool]] = None,
) -> Dict[int, int]:
    """``{사람 id: 겹친 알림 id}`` — 이 알림을 폰으로 보내지 않을 사람과 까닭이 된 알림.

    ``is_push(종류, 긴급)`` 를 주면 폰 알림 대상이 아닌 앞선 알림(환경변수로 빠진 종류 등)은 치지 않는다.
    앞선 알림이 이 사람에게 보내기 실패 · 큐 장애로 끝났어도 치지 않는다.

    조회는 한 번(같은 주문의 앞뒤 2분 알림 × 받는 사람). 주문이 없거나 묶음이 없는 알림은 조회하지 않는다.
    """
    ids = sorted({int(u) for u in user_ids if u is not None})
    if not ids or not notif.order_id or bool(notif.is_urgent) or notif.created_at is None:
        return {}
    mine_facts = read_facts(notif)
    mine = overlap_slot(notif.notification_type, notif.title, mine_facts)
    if mine is None:
        return {}
    rows = (
        db.query(
            Notification.id,
            Notification.notification_type,
            Notification.title,
            Notification.facts,
            Notification.is_urgent,
            NotificationUserState.user_id,
            NotificationUserState.last_delivery_status,
        )
        .join(NotificationUserState, NotificationUserState.notification_id == Notification.id)
        .filter(
            Notification.order_id == int(notif.order_id),
            Notification.id != int(notif.id),
            Notification.created_at >= notif.created_at - OVERLAP_WINDOW,
            Notification.created_at <= notif.created_at + OVERLAP_WINDOW,
            NotificationUserState.user_id.in_(ids),
        )
        .order_by(Notification.id)
        .all()
    )
    skipped: Dict[int, int] = {}
    for other_id, other_type, other_title, other_facts, other_urgent, user_id, delivery in rows:
        if delivery in _NOT_DELIVERED:
            continue
        if is_push is not None and not is_push(other_type, bool(other_urgent)):
            continue
        facts = other_facts if isinstance(other_facts, dict) else {}
        slot = overlap_slot(other_type, other_title, facts)
        if slot is None or slot[0] != mine[0]:
            continue
        # 폰을 안 울리는 알림(도면 바로 반영 도면 전달)은 사람 폰에 닿지 않았으니 앞선 알림으로 치지 않는다.
        if is_list_only(other_type, other_title, facts):
            continue
        if bool(other_urgent) or slot[1] < mine[1]:
            skipped.setdefault(int(user_id), int(other_id))
    return skipped


def earlier_production_phrases(db: Any, notif: Notification) -> List[str]:
    """같은 주문 · 같은 팀에서 앞뒤 2분 안에 먼저 만든 생산 변경의 짧은 말(오래된 것부터). 이 알림 것은 맨 끝에 붙는다."""
    own = production_short(notif.title or "", read_facts(notif))
    if normalize_type(notif.notification_type) != "PRODUCTION_ORDER_CHANGED" or not notif.order_id or notif.created_at is None:
        return [own]
    rows = (
        db.query(Notification.title, Notification.facts)
        .filter(
            Notification.notification_type == "PRODUCTION_ORDER_CHANGED",
            Notification.order_id == int(notif.order_id),
            Notification.target_team == notif.target_team,
            Notification.id < int(notif.id),
            Notification.created_at >= notif.created_at - OVERLAP_WINDOW,
            # 같은 팀이어도 담당 영업이 다르면 남의 몫이다 — 이 알림 받는 사람이 함께 받은 알림만 잇는다.
            Notification.id.in_(
                db.query(NotificationUserState.notification_id).filter(
                    NotificationUserState.user_id.in_(
                        db.query(NotificationUserState.user_id).filter(
                            NotificationUserState.notification_id == int(notif.id)
                        )
                    )
                )
            ),
        )
        .order_by(Notification.id)
        .all()
    )
    phrases = [production_short(t or "", f if isinstance(f, dict) else {}) for t, f in rows]
    return phrases + [own]
