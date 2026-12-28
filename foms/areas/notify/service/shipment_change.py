"""출고가 바뀌면 알린다."""

from __future__ import annotations

import datetime as _dt
import logging
from dataclasses import dataclass, replace
from typing import Any, Optional

from sqlalchemy import event
from sqlalchemy.orm import Session

from foms.areas.notify.service.badge import invalidate_badge_cache_for_user_ids
from foms.services.notifications.drawing_date_change import (
    apply_date_change,
    forget_date_changes,
    send_date_changes,
)
from foms.areas.notify.service.push_queue import enqueue_push_for_notification
from foms.areas.notify.service.realtime import emit_erp_notification_to_users
from foms.areas.notify.service.recipients import fan_out_new_notification
from foms.areas.notify.service.shipment_change_items import (
    forget_item_dates,
    moved_item_days,
    remember_item_dates,
)
from foms.areas.notify.service.shipment_change_text import (
    _customer_name,
    _format_message,
    _original_from,
    _shipment_facts,
    shipment_change_deep_link,
)
from foms.core.auth import signed_in_value
from foms.core.notify_people import resolve_notification_recipient_user_ids
from foms.core.realtime import has_app_context
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_date_sync import pending_construction_date_changes
from foms.services.partners.schedule_request import wish_kept_after_finish
from foms.services.shipment_change_alerts import (
    _dates_to_md,
    _is_initial_date_assignment,
)
from models import Notification, Order, User

logger = logging.getLogger("foms.services.notifications.shipment_change")

__all__ = [
    "DEBOUNCE_SECONDS",
    "NOTIFICATION_TYPE",
    "TARGET_TEAM",
    "ShipmentAlertDispatch",
    "apply_shipment_change_alert",
    "finalize_shipment_change_alert",
    "register_shipment_change_alert_listener",
    "shipment_change_deep_link",
]

#: 벨/푸시 알림 유형(``push_sender._DEFAULT_P1_TYPES`` 에 반드시 함께 등록돼 있어야 한다).
NOTIFICATION_TYPE = "SHIPMENT_ORDER_CHANGED"

#: 수신 팀 코드. ``foms/web/auth/routes.py`` ``TEAMS`` canonical enum 값이며
#: ``recipients.resolve_recipients_for_notification`` 이 ``upper(User.team)`` 로 매칭한다.
#: '출고팀'(SHIPMENT)은 enum 에만 있고 실제 사용자가 없어, 그쪽으로 보내면 아무도 받지 못한다.
TARGET_TEAM = "CONSTRUCTION"

#: 같은 주문의 연속 변경을 한 줄로 합치는 창(초).
DEBOUNCE_SECONDS = 60

#: 커밋 전 만들어 둔 finalize 입력(주문별). ``Session.info`` 키.
_PENDING_DISPATCH = "foms_shipment_change_alert_dispatch"

#: 전역 ``Session`` 리스너 중복 등록 방지(두 번 등록되면 알림도 2배로 난다).
_LISTENERS_REGISTERED = False


@dataclass(frozen=True)
class ShipmentAlertDispatch:
    """커밋 이후 finalize 가 쓰는 값 묶음(ORM 객체를 담지 않는다).

    세션은 ``expire_on_commit=True`` 라 커밋 뒤 ORM 속성을 읽으면 refresh SELECT 가 나가
    ``after_commit`` 안에서 새 트랜잭션이 열린다. 그래서 필요한 값만 커밋 전에 굳혀 옮긴다.
    """

    notification_id: int
    order_id: int
    title: str
    message: str
    recipient_user_ids: tuple[int, ...]
    created_new: bool


# --------------------------------------------------------------------------- #
# apply / finalize
# --------------------------------------------------------------------------- #
def _find_recent_notification(
    db: Session, order_id: int, *, now: _dt.datetime
) -> Optional[Notification]:
    """동일 order+type 의 60초 내 최근 알림(actor 무관). 없으면 ``None``.

    Args:
        db: 활성 세션.
        order_id: 대상 주문 id.
        now: 비교 기준 시각(UTC naive).

    Returns:
        merge 대상 :class:`~models.Notification` 또는 ``None``.
    """
    prev = (
        db.query(Notification)
        .filter(
            Notification.order_id == order_id,
            Notification.notification_type == NOTIFICATION_TYPE,
        )
        .order_by(Notification.id.desc())
        .first()
    )
    if prev is None or prev.created_at is None:
        return None
    if (now - prev.created_at).total_seconds() > DEBOUNCE_SECONDS:
        return None
    return prev


def _recipient_user_ids(db: Session) -> tuple[int, ...]:
    """배지 무효화·realtime 대상(팀원 + ADMIN)을 커밋 전에 굳힌다.

    ``after_commit`` 에서 조회하면 새 트랜잭션이 열리므로 여기서 미리 확정한다.

    Args:
        db: 활성 세션.

    Returns:
        오름차순 user id 튜플.
    """
    ids = resolve_notification_recipient_user_ids(
        db,
        target_type="TEAM",
        target_team=TARGET_TEAM,
        target_manager_name=None,
        include_admin=True,
    )
    return tuple(sorted(int(uid) for uid in ids))


def _create_notification(
    db: Session,
    order: Order,
    *,
    title: str,
    message: str,
    actor_user_id: Optional[int],
    actor_name: str,
    now: _dt.datetime,
    facts: Optional[dict] = None,
) -> Notification:
    """신규 알림 row 를 만들고 **같은 트랜잭션에서** 팀 팬아웃한다.

    공유 ``notification_user_states`` row 를 직접 만들지 않고 반드시
    ``fan_out_new_notification`` 훅을 경유한다(알림 SSOT 규약).

    Args:
        db: 활성 세션.
        order: 대상 주문.
        title: 알림 제목.
        message: 알림 본문.
        actor_user_id: 변경자 id(요청 밖이면 ``None``).
        actor_name: 변경자 표시명.
        now: 생성 시각(UTC naive).

    Returns:
        flush 되어 id 가 채워진 :class:`~models.Notification`.
    """

    notif = Notification(
        order_id=int(order.id),
        notification_type=NOTIFICATION_TYPE,
        target_type="TEAM",
        target_team=TARGET_TEAM,
        title=title,
        message=message,
        facts=facts,
        created_by_user_id=actor_user_id,
        created_by_name=actor_name or None,
        created_at=now,
    )
    db.add(notif)
    db.flush()
    fan_out_new_notification(db, notif, actor_user_id=actor_user_id)
    return notif


def _upsert_alert_notification(
    db: Session,
    order: Order,
    *,
    from_md: str,
    to_md: str,
    title: str,
    actor_user_id: Optional[int],
    actor_name: str,
    from_dates: Any = None,
    to_dates: Any = None,
    item_move: Optional[tuple[Optional[str], Optional[str]]] = None,
) -> tuple[Notification, bool]:
    """60초 debounce — merge 대상이 있으면 갱신하고, 없으면 새로 만든다.

    merge 는 최초 ``from`` 을 보존하고 ``to`` 만 최신으로 올린다.

    Args:
        db: 활성 세션.
        order: 대상 주문.
        from_md: 이번 변경의 이전 시공일 표기.
        to_md: 이번 변경의 이후 시공일 표기.
        title: 알림 제목.
        actor_user_id: 변경자 id.
        actor_name: 변경자 표시명.

    Returns:
        ``(notification, created_new)``.
    """
    order_id = int(order.id)
    now = now_utc_naive()
    prev = _find_recent_notification(db, order_id, now=now)
    if prev is not None:
        prev.title = title
        prev.message = _format_message(order_id, _original_from(prev.message, from_md), to_md)
        merged = _shipment_facts(from_dates, to_dates, prev.facts, item_move)
        if merged is not None:
            prev.facts = merged
        return prev, False
    notif = _create_notification(
        db,
        order,
        title=title,
        message=_format_message(order_id, from_md, to_md),
        actor_user_id=actor_user_id,
        actor_name=actor_name,
        now=now,
        facts=_shipment_facts(from_dates, to_dates, item_move=item_move),
    )
    return notif, True


def apply_shipment_change_alert(
    db: Session,
    order: Order,
    *,
    from_dates: Any,
    to_dates: Any,
    actor_user_id: Optional[int] = None,
    actor_name: str = "",
    item_move: Optional[tuple[Optional[str], Optional[str]]] = None,
) -> Optional[ShipmentAlertDispatch]:
    """커밋 **전** 호출: 알림을 생성하거나 60초 debounce merge 한다.

    연속 이동(``8/5 → 8/12`` 뒤 ``8/12 → 8/20``)은 ``8/5 → 8/20`` 한 줄로 남는다.
    **최초 지정**(``미정 → 날짜``)은 변경이 아니라서 ``None`` 을 돌려 알림을 만들지 않는다.

    Args:
        db: 활성 세션(호출자 트랜잭션, 커밋하지 않는다).
        order: 대상 주문(영속 상태, ``id`` 필요).
        from_dates, to_dates: 바뀌기 전과 바뀐 뒤 시공일(정규화·콤마 연결 문자열).
        actor_user_id: 변경자 id(요청 밖이면 ``None``).
        actor_name: 변경자 표시명.

    Returns:
        커밋 후 :func:`finalize_shipment_change_alert` 에 넘길 값. 최초 지정이면 ``None``.
    """
    if _is_initial_date_assignment(from_dates):
        logger.debug("[SHIPMENT_BELL] 최초 시공일 지정은 알림 제외: order=%s from=%r to=%r",
                     getattr(order, "id", None), from_dates, to_dates)
        return None
    order_id = int(order.id)
    notif, created_new = _upsert_alert_notification(
        db,
        order,
        from_md=_dates_to_md(from_dates),
        to_md=_dates_to_md(to_dates),
        title=f"시공일 변경 — {_customer_name(order)}",
        actor_user_id=actor_user_id,
        actor_name=actor_name,
        from_dates=from_dates,
        to_dates=to_dates,
        item_move=item_move,
    )
    return ShipmentAlertDispatch(
        notification_id=int(notif.id),
        order_id=order_id,
        title=notif.title,
        message=notif.message,
        recipient_user_ids=_recipient_user_ids(db),
        created_new=created_new,
    )


def finalize_shipment_change_alert(db: Session, dispatch: ShipmentAlertDispatch) -> None:
    """커밋 **후** 호출: push enqueue(신규만) + 배지 무효화 + realtime emit.

    debounce merge(``created_new=False``)는 OS push 만 생략한다 — 60초 안에 두 번 울리지
    않게 하되 배지/실시간 갱신은 유지한다.

    Args:
        db: push enqueue 가 큐 미가용 표기에 쓸 세션.
        dispatch: :func:`apply_shipment_change_alert` 가 돌려준 값 묶음.

    Returns:
        None.
    """
    # 배지 캐시는 in-process dict 라 앱 컨텍스트가 없어도 안전하다.
    invalidate_badge_cache_for_user_ids(dispatch.recipient_user_ids)
    if not has_app_context():
        logger.debug(
            "[SHIPMENT_BELL] 앱 컨텍스트 밖 — push/realtime 생략(id=%s)",
            dispatch.notification_id,
        )
        return

    if dispatch.created_new:
        enqueue_push_for_notification(dispatch.notification_id, db=db)

    emit_erp_notification_to_users(
        dispatch.recipient_user_ids,
        {
            "notification_id": dispatch.notification_id,
            "order_id": dispatch.order_id,
            "notification_type": NOTIFICATION_TYPE,
            "title": dispatch.title,
            "message": dispatch.message,
        },
    )


# --------------------------------------------------------------------------- #
# 세션 이벤트 배선
# --------------------------------------------------------------------------- #
def _resolve_actor(db: Session) -> tuple[Optional[int], str]:
    """변경자(id·표시명). 요청 컨텍스트가 없으면 ``(None, "")``.

    Args:
        db: 활성 세션(사용자 표시명 조회용, 대개 identity map 적중).

    Returns:
        ``(actor_user_id, actor_name)``.
    """
    raw_user_id = signed_in_value()
    if not str(raw_user_id or "").strip().isdigit():
        return None, ""
    actor_id = int(raw_user_id)
    user = db.get(User, actor_id)
    return actor_id, str(getattr(user, "name", "") or "").strip()


def _apply_pending_alerts(session: Session) -> None:
    """``before_commit``: 이번 트랜잭션에서 바뀐 시공일마다 알림을 반영한다.

    같은 트랜잭션에서 before_commit 이 두 번 돌아도(savepoint 커밋 등) 주문별 dispatch 를
    덮어쓰며 ``created_new`` 만 OR 로 유지하므로 중복 발송이 나지 않는다.

    Args:
        session: 커밋 직전 세션.

    Returns:
        None.
    """

    # ``before_commit`` 은 커밋이 수행하는 flush 보다 **먼저** 돈다. 시공일 변경은 ``before_flush``
    # 에서 기록되므로, 여기서 한 번 flush 해 주지 않으면 방금 바뀐 시공일을 못 본다.
    # 커밋이 직후에 같은 flush 를 하고 flush() 는 clean 세션에서 즉시 반환하므로 추가 비용은 없다.
    session.flush()
    changes = pending_construction_date_changes(session)
    if not changes:
        return
    actor_user_id, actor_name = _resolve_actor(session)
    pending = session.info.setdefault(_PENDING_DISPATCH, {})
    for order_id, change in changes.items():
        order = session.get(Order, order_id)
        if order is None or order in session.deleted or wish_kept_after_finish(order, change):
            continue
        apply_date_change(session, order, change, (actor_user_id, actor_name))  # 도면팀 파란 전체 화면
        dispatch = apply_shipment_change_alert(
            session,
            order,
            from_dates=change["from"],
            to_dates=change["to"],
            actor_user_id=actor_user_id,
            actor_name=actor_name,
            item_move=moved_item_days(session, order),  # 날짜가 바뀐 제품의 (빠진 날, 생긴 날)
        )
        if dispatch is None:
            continue
        previous = pending.get(order_id)
        if previous is not None and previous.created_new:
            dispatch = replace(dispatch, created_new=True)
        pending[order_id] = dispatch


def _finalize_pending_alerts(session: Session) -> None:
    """``after_commit``: 굳혀 둔 dispatch 를 소비한다.

    push enqueue 는 큐 미가용 시 자체적으로 ``db.commit()`` 을 한 번 더 한다. 그래서 처리
    **전에** ``session.info`` 에서 먼저 꺼내 재진입이 no-op 이 되게 한다.

    Args:
        session: 커밋 직후 세션.

    Returns:
        None.
    """
    pending = session.info.pop(_PENDING_DISPATCH, None)
    if not pending:
        return
    for dispatch in pending.values():
        finalize_shipment_change_alert(session, dispatch)


def register_shipment_change_alert_listener() -> None:
    """전역 ``Session`` 에 출고 벨 알림 리스너를 **1회** 등록한다.

    ``before_flush`` 안에서 알림을 만들지 않는 까닭: ``fan_out_new_notification`` 은 수신자를
    조회한 뒤 ``flush()`` 를 부르고 알림 row 도 새로 add 한다. flush 훅 안에서 그러면 같은
    flush 에 다시 들어가 "저장 한 번에 이벤트 정확히 1건" 이 깨진다. 그래서 두 곳으로 나눈다.

    * ``before_commit`` — 아직 **같은 트랜잭션**이고, SQLAlchemy 가 이 훅 직후 세션에 바뀐 것이
      없을 때까지 flush 를 반복하므로 여기서 add/flush 해도 안전하다. 알림 row 와 주문 변경이
      함께 커밋된다(주문은 그대로인데 알림만 남는 일이 없다).
    * ``after_commit`` — push enqueue·배지 무효화·realtime(커밋 후에만 의미가 있는 것들).

    저장하는 곳마다 따로 부르지 않는다. 그러면 새 저장 경로가 생길 때마다 알림이 빠진다.
    새 주문에는 반응하지 않는다. 새로 만든 주문은 시공일 변경으로 기록되지 않는다.

    Returns:
        None.
    """
    global _LISTENERS_REGISTERED  # noqa: PLW0603 — 두 번 달리면 알림도 두 번 가므로 달았는지 기억해 둔다
    if _LISTENERS_REGISTERED:
        return
    _LISTENERS_REGISTERED = True

    @event.listens_for(Session, "before_flush")
    def _shipment_alert_before_flush(session, flush_context, instances):
        remember_item_dates(session)

    @event.listens_for(Session, "before_commit")
    def _shipment_alert_before_commit(session):
        _apply_pending_alerts(session)

    @event.listens_for(Session, "after_commit")
    def _shipment_alert_after_commit(session):
        forget_item_dates(session)
        _finalize_pending_alerts(session)
        send_date_changes(session)

    @event.listens_for(Session, "after_soft_rollback")
    def _shipment_alert_after_soft_rollback(session, previous_transaction):
        # 롤백된 트랜잭션의 알림 id 는 존재하지 않는다 — 다음 커밋으로 새어가면 안 된다.
        session.info.pop(_PENDING_DISPATCH, None)
        forget_date_changes(session)
        forget_item_dates(session)
