"""휴대폰 알림을 보낼 때 읽는 주문 · 받는 기기 · 안 읽은 수."""

from __future__ import annotations

import logging
from typing import Any, Dict, Iterable, List

from sqlalchemy import func

from foms.areas.notify.schemas.installer_text import TYPE_ASSIGNED as INSTALLER_ASSIGNED
from foms.areas.notify.schemas.installer_text import assigned_day
from foms.areas.notify.schemas.notice_push import is_notice_notification_type
from foms.areas.notify.schemas.proposal_push import is_erp_action_notification_type
from foms.areas.notify.schemas.push_rules import (
    _TERMINAL_STATUSES,
    _WORKER_HEALTH_TYPES,
    _clean_customer_name,
)
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.order_mutation_policy import normalize_team
from models import (
    NotificationEvent,
    NotificationEventType,
    NotificationPushSubscription,
    NotificationUserState,
    Order,
    User,
)

logger = logging.getLogger("foms.services.notifications.push_sender")


def _order_customer_name(db: Any, notif: Any) -> str:
    """알림이 걸린 주문의 고객 이름(없으면 빈 문자열).

    알림 1건당 한 번만 부른다(구독·수신자 루프 밖). structured_data 의
    ``parties.customer.name`` 이 정본이고, 비어 있으면 ``Order.customer_name`` 칸을 쓴다.
    조회가 실패해도 발송은 일반 문구로 계속한다.
    """
    oid = getattr(notif, "order_id", None)
    ntype = (getattr(notif, "notification_type", "") or "").strip().upper()
    # AI 할 일 제안 잠금화면에는 손님 이름을 싣지 않는다(접목판 3.14) — 이름을 읽지도 않는다.
    if not oid or ntype in _WORKER_HEALTH_TYPES or is_erp_action_notification_type(ntype):
        return ""
    try:
        row = (
            db.query(Order.structured_data, Order.customer_name)
            .filter(Order.id == int(oid))
            .first()
        )
    except Exception as exc:  # noqa: BLE001 — 이름이 없어도 배너는 나가야 한다
        logger.warning("[push] customer name lookup failed order=%s: %s", oid, exc)
        return ""
    if row is None:
        return ""
    sd, column_name = row
    sd = sd if isinstance(sd, dict) else {}
    name = ((sd.get("parties") or {}).get("customer") or {}).get("name")
    return _clean_customer_name(name) or _clean_customer_name(column_name)


def _installer_day(db: Any, notif: Any) -> str:
    """시공 배정 알림이면 그 주문의 시공일(오늘 이후 가장 이른 날) — 다른 알림은 조회 없이 빈 글."""
    oid = getattr(notif, "order_id", None)
    if (getattr(notif, "notification_type", "") or "").strip().upper() != INSTALLER_ASSIGNED or not oid:
        return ""
    try:
        sd = db.query(Order.structured_data).filter(Order.id == int(oid)).scalar()
    except Exception as exc:  # noqa: BLE001 — 날짜를 몰라도 배너는 나간다(시공 첫 화면 오늘로 연다)
        logger.warning("[push] installer day lookup failed order=%s: %s", oid, exc)
        return ""
    return assigned_day(sd, get_today_kst())


def _notice_recipient_is_partner(db: Any, notif: Any) -> bool:
    """공지 알림을 받는 사람이 협력사 직원인가(알림 1건당 한 번 — 공지 알림은 받는 사람이 한 명이다)."""
    if not is_notice_notification_type(getattr(notif, "notification_type", "")):
        return False
    uid = getattr(notif, "target_user_id", None)
    if not uid:
        return False
    try:
        org_id = db.query(User.partner_org_id).filter(User.id == int(uid)).scalar()
    except Exception as exc:  # noqa: BLE001 — 주소를 몰라도 배너는 나가야 한다(본사 목록으로 연다)
        logger.warning("[push] notice recipient lookup failed user=%s: %s", uid, exc)
        return False
    return org_id is not None


def _pending_states(db: Any, notification_id: int) -> List[NotificationUserState]:
    """아직 열람/확인/해결되지 않은 수신자 state 목록."""
    return (
        db.query(NotificationUserState)
        .filter(
            NotificationUserState.notification_id == int(notification_id),
            ~NotificationUserState.last_delivery_status.in_(_TERMINAL_STATUSES),
        )
        .all()
    )


def _active_subscriptions(db: Any, user_id: int) -> List[NotificationPushSubscription]:
    """대상 사용자의 활성(미revoke) 구독 전체(다중 디바이스 지원)."""
    return (
        db.query(NotificationPushSubscription)
        .filter(
            NotificationPushSubscription.user_id == int(user_id),
            NotificationPushSubscription.revoked_at.is_(None),
        )
        .all()
    )


def _unread_counts(db: Any, user_ids: Iterable[int]) -> Dict[int, int]:
    """수신자별 미읽음·미보관 알림 수를 GROUP BY 한 번으로 구한다.

    배지 API(``foms/api/notifications/push.py`` ``_unread_count``)와 같은 조건이다 —
    두 곳의 숫자가 다르면 앱 아이콘 숫자와 벨 숫자가 어긋난다. 수신자 루프 안에서
    한 명씩 세면 N+1 이 되므로 여기서 한 번에 센다.

    :param db: 세션
    :param user_ids: 수신자 user id 모음
    :return: {user_id: 미읽음 수} (0 건인 사용자는 키가 없다)
    """
    ids = sorted({int(u) for u in user_ids if u is not None})
    if not ids:
        return {}
    rows = (
        db.query(NotificationUserState.user_id, func.count(NotificationUserState.id))
        .filter(
            NotificationUserState.user_id.in_(ids),
            NotificationUserState.archived_at.is_(None),
            NotificationUserState.read_at.is_(None),
        )
        .group_by(NotificationUserState.user_id)
        .all()
    )
    return {int(uid): int(cnt or 0) for uid, cnt in rows}


def _team_users(db: Any, target: str) -> List[Any]:
    """활성 사용자 중 ``normalize_team(team) == target`` 인 사람(쿼리 1회)."""
    return [
        u for u in (
            db.query(User.id, User.name, User.username, User.team)
            .filter(User.is_active.is_(True), User.team.isnot(None))
            .all()
        )
        if normalize_team(u.team) == target
    ]


def _subscription_aggregates(db: Any, ids: List[int]) -> Dict[int, Dict[str, Any]]:
    """활성 구독의 사용자별 개수·최근 접속·최신 구독 플랫폼/권한(쿼리 1회).

    id 오름차순으로 읽어 마지막 행이 최신 구독이 되게 한다. endpoint·키는 읽지 않는다.
    """
    out: Dict[int, Dict[str, Any]] = {}
    rows = (
        db.query(
            NotificationPushSubscription.user_id,
            NotificationPushSubscription.platform,
            NotificationPushSubscription.permission_state,
            NotificationPushSubscription.last_seen_at,
        )
        .filter(
            NotificationPushSubscription.user_id.in_(ids),
            NotificationPushSubscription.revoked_at.is_(None),
        )
        .order_by(NotificationPushSubscription.id.asc())
        .all()
    )
    for sub in rows:
        agg = out.setdefault(int(sub.user_id), {"count": 0, "last_seen": None})
        agg["count"] += 1
        seen = sub.last_seen_at
        if seen is not None and (agg["last_seen"] is None or seen > agg["last_seen"]):
            agg["last_seen"] = seen
        agg["platform"] = sub.platform
        agg["permission_state"] = sub.permission_state
    return out


def _last_push_times(db: Any, ids: List[int]) -> Dict[int, Any]:
    """수신자별 마지막 push 발송(PUSH_ATTEMPTED) 시각(GROUP BY 쿼리 1회)."""
    rows = (
        db.query(NotificationEvent.recipient_user_id, func.max(NotificationEvent.created_at))
        .filter(
            NotificationEvent.recipient_user_id.in_(ids),
            NotificationEvent.event_type == NotificationEventType.PUSH_ATTEMPTED,
        )
        .group_by(NotificationEvent.recipient_user_id)
        .all()
    )
    return {int(uid): at for uid, at in rows}
