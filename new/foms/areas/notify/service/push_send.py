"""휴대폰 알림을 줄 세우고 기기마다 보낸다."""

from __future__ import annotations

import datetime as _dt
import json
import logging
from typing import Any, Dict, List, Optional, Set, Tuple

from foms.areas.notify.queries.choices import users_who_turned_off
from foms.areas.notify.queries.muted import muted_user_ids, push_exempt
from foms.areas.notify.queries.push import (
    _active_subscriptions,
    _installer_day,
    _notice_recipient_is_partner,
    _order_customer_name,
    _pending_states,
    _unread_counts,
)
from foms.areas.notify.schemas.facts import read_facts
from foms.areas.notify.schemas.push_rules import (
    _TERMINAL_STATUSES,
    PUSH_HTTP_TIMEOUT_SECONDS,
    PUSH_TTL_SECONDS,
    _endpoint_hash,
    _now,
    _should_push,
    _should_push_type,
    _urgency,
)
from foms.areas.notify.schemas.types import is_list_only
from foms.areas.notify.service.push_overlap import (
    PUSH_OVERLAP_SKIPPED,
    earlier_production_phrases,
    overlapped_users,
)
from foms.areas.notify.service.push_payload import (
    _build_payload,
    _payload_for_recipient,
    _test_payload,
)
from foms.areas.notify.service.push_queue import _web_push_enabled
from foms.core.db import db_session, get_db
from foms.core.settings import env_text
from models import (
    Notification,
    NotificationDeliveryStatus,
    NotificationEvent,
    NotificationEventType,
    NotificationPushSubscription,
    NotificationUserState,
)

logger = logging.getLogger("foms.services.notifications.push_sender")


def _vapid_private_key() -> str:
    """VAPID 개인키 문자열(미설정 시 빈 문자열)."""
    return env_text("VAPID_PRIVATE_KEY")


def _vapid_claims_sub() -> str:
    """VAPID ``sub`` 클레임(mailto). 미설정 시 운영 기본 주소."""
    default = "mailto:lahomsystem@gmail.com"  # noqa: FOMS1 — 회사 정보에 푸시 연락처 칸이 없어 옛 기본 주소를 그대로 쓴다
    return env_text("VAPID_CLAIMS_SUB", default)


def _import_pywebpush() -> Tuple[Any, Any]:
    """``(webpush, WebPushException)`` 반환. 미설치면 ImportError 를 그대로 전파."""
    from pywebpush import WebPushException, webpush  # noqa: PLC0415 — 이 꾸러미가 없어도 서버는 떠야 한다

    return webpush, WebPushException


def _record_event(
    db: Any,
    notif: Notification,
    state: NotificationUserState,
    event_type: str,
    endpoint_hash: Optional[str] = None,
    metadata: Optional[dict] = None,
) -> None:
    """append-only push 이벤트 1건 기록(endpoint 원문 금지, hash 만)."""
    db.add(
        NotificationEvent(
            notification_id=notif.id,
            user_state_id=state.id,
            recipient_user_id=state.user_id,
            event_type=event_type,
            channel="webpush",
            endpoint_hash=endpoint_hash,
            metadata_json=metadata,
        )
    )


def _update_state_status(state: NotificationUserState, any_success: bool) -> None:
    """구독 발송 결과를 state 에 반영(더 진행된 상태는 덮어쓰지 않음)."""
    if state.last_delivery_status in _TERMINAL_STATUSES:
        return
    state.last_delivery_status = (
        NotificationDeliveryStatus.PUSH_ATTEMPTED
        if any_success
        else NotificationDeliveryStatus.PUSH_FAILED
    )


def _call_webpush(webpush: Any, sub: NotificationPushSubscription, payload_json: str, urgency: str) -> None:
    """구독 한 곳에 보낸다.

    ``vapid_claims`` 와 ``headers`` 는 **호출마다 새 dict** 여야 한다. pywebpush 는
    ``vapid_claims`` 에 aud(엔드포인트 출처)·exp 를 직접 써 넣으므로, 한 dict 를 여러
    구독에 돌려 쓰면 두 번째 구독(다른 push 서비스)이 첫 구독의 aud 로 서명돼 거부된다.
    """
    webpush(
        {"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}},
        payload_json,
        vapid_private_key=_vapid_private_key(),
        vapid_claims={"sub": _vapid_claims_sub()},
        ttl=PUSH_TTL_SECONDS,
        headers={"Urgency": urgency},
        timeout=PUSH_HTTP_TIMEOUT_SECONDS,
    )


def _expire_if_gone(sub: NotificationPushSubscription, exc: Any) -> Tuple[Any, bool]:
    """(응답 번호, 구독이 끊겼는가). 끊긴 구독은 만료로 적는다."""
    code = getattr(getattr(exc, "response", None), "status_code", None)
    gone = code in (404, 410)
    if gone and sub.revoked_at is None:
        sub.revoked_at = _now()
    return code, gone


def _deliver_one(
    db: Any,
    notif: Notification,
    state: NotificationUserState,
    sub: NotificationPushSubscription,
    payload_json: str,
    webpush: Any,
    web_push_exc: Any,
    urgency: str,
) -> str:
    """단일 구독 발송. 'sent' / 'revoked' / 'failed' 중 하나를 반환(예외 미전파)."""
    ep_hash = _endpoint_hash(sub.endpoint)
    try:
        _call_webpush(webpush, sub, payload_json, urgency)
    except web_push_exc as exc:  # 구독 만료/유효성 실패
        code, gone = _expire_if_gone(sub, exc)
        if gone:
            _record_event(db, notif, state, NotificationEventType.PUSH_FAILED,
                          ep_hash, {"code": code, "reason": "gone"})
            return "revoked"
        logger.warning("[push] webpush failed hash=%s code=%s", ep_hash, code)
        _record_event(db, notif, state, NotificationEventType.PUSH_FAILED,
                      ep_hash, {"code": code})
        return "failed"
    except Exception as exc:  # noqa: BLE001 — 한 기기가 실패해도 다음 기기로 넘어간다
        logger.error("[push] unexpected send error hash=%s: %s", ep_hash, exc)
        _record_event(db, notif, state, NotificationEventType.PUSH_FAILED,
                      ep_hash, {"error": "send_error"})
        return "failed"
    _record_event(db, notif, state, NotificationEventType.PUSH_ATTEMPTED, ep_hash)
    return "sent"


def _drop_overlapped(db: Any, notif: Notification, states: List[Any]) -> List[Any]:
    """같은 사람 폰에 같은 일이 두 번 울리지 않게 — 앞선 알림이 이미 있으면 이 사람은 건너뛴다(종 목록에는 남는다)."""
    overlapped = overlapped_users(db, notif, (s.user_id for s in states), is_push=_should_push_type)
    if not overlapped:
        return states
    # outbox 재시도로 다시 와도 건너뜀 기록은 사람마다 한 번만 남긴다.
    already = {
        int(uid) for (uid,) in db.query(NotificationEvent.recipient_user_id).filter(
            NotificationEvent.notification_id == notif.id,
            NotificationEvent.event_type == PUSH_OVERLAP_SKIPPED,
        )
        if uid is not None
    }
    kept = []
    for state in states:
        other_id = overlapped.get(int(state.user_id))
        if other_id is None:
            kept.append(state)
            continue
        if int(state.user_id) in already:
            continue
        _record_event(
            db, notif, state, PUSH_OVERLAP_SKIPPED, None,
            {"reason": "overlap", "overlapped_with": other_id},
        )
    db.flush()
    return kept


def _skipped(reason: str) -> Dict[str, Any]:
    """아무에게도 보내지 않았다는 답."""
    return {"sent": 0, "failed": 0, "revoked": 0, "reason": reason}


def _reason_not_to_send(notif: Notification, max_age: Optional[_dt.timedelta]) -> Optional[str]:
    """누가 받든 폰을 울리지 않을 알림이면 그 까닭. 보낼 알림이면 None."""
    if not _should_push(notif):
        return "severity_skipped"
    if max_age is not None and notif.created_at is not None and notif.created_at < _now() - max_age:
        logger.info("[push] 알림 %s 이 %s 넘게 지나 보내지 않음", notif.id, max_age)
        return "stale"
    if is_list_only(notif.notification_type, notif.title, read_facts(notif)):
        # 도면 바로 반영(영업 · CS 가 받는 도면 전달)은 종 목록에만 남기고 폰은 울리지 않는다.
        return "list_only"
    return None


def _states_to_ring(db: Any, notif: Notification, skip_attempted: bool) -> Tuple[List[Any], Set[int]]:
    """폰을 울릴 받는 줄과, 알림을 안 받는 팀이지만 이 종류만 폰으로 받는 사람."""
    states = _pending_states(db, notif.id)
    muted = muted_user_ids(db, (s.user_id for s in states))
    # 배정 · 휴무 결정은 시공팀도 폰으로 받는다(muted_teams 예외) — 대신 앱 숫자는 0으로 둔다(목록 · 배지가 안 보이므로).
    exempt_muted = set(muted) if push_exempt(notif.notification_type) else set()
    muted = muted - exempt_muted
    if muted:  # 시공팀은 알림을 받지 않는다 — 상태를 직접 만드는 길(긴급 호출 등)까지 여기서 막는다
        states = [s for s in states if int(s.user_id) not in muted]
    # 관리자가 이 알림 줄을 꺼 둔 사람은 폰도 울리지 않는다 — 다른 길로 상태가 이미 생겼어도(choice_catalog).
    turned_off = users_who_turned_off(db, (s.user_id for s in states), notif.notification_type) if states else set()
    if turned_off:
        states = [s for s in states if int(s.user_id) not in turned_off]
    if skip_attempted:
        states = [
            s for s in states
            if s.last_delivery_status != NotificationDeliveryStatus.PUSH_ATTEMPTED
        ]
    return states, exempt_muted


def _payload_of(db: Any, notif: Notification) -> Dict[str, Any]:
    """받는 사람 모두에게 같은 알림 내용."""
    return _build_payload(
        notif,
        _order_customer_name(db, notif),
        partner_recipient=_notice_recipient_is_partner(db, notif),
        construction_day=_installer_day(db, notif),
        production_phrases=(
            earlier_production_phrases(db, notif)
            if (notif.notification_type or "").strip().upper() == "PRODUCTION_ORDER_CHANGED"
            else None
        ),
    )


def _ring_devices(
    db: Any, notif: Notification, states: List[Any], exempt_muted: Set[int], webpush: Any, web_push_exc: Any,
) -> Dict[str, Any]:
    """받는 사람의 기기마다 보내고 몇 곳에 갔는지 센다. 끊긴 구독은 실패로도 센다."""
    base_payload = _payload_of(db, notif)
    urgency = _urgency(notif)
    unread_by_user = {uid: n for uid, n in _unread_counts(db, (s.user_id for s in states)).items()
                      if uid not in exempt_muted}
    count = {"sent": 0, "failed": 0, "revoked": 0}
    for state in states:
        subs = _active_subscriptions(db, state.user_id)
        if not subs:
            continue
        payload_json = _payload_for_recipient(
            base_payload, unread_by_user.get(int(state.user_id), 0)
        )
        outcomes = [
            _deliver_one(db, notif, state, sub, payload_json, webpush, web_push_exc, urgency) for sub in subs
        ]
        count["sent"] += outcomes.count("sent")
        count["revoked"] += outcomes.count("revoked")
        count["failed"] += len(outcomes) - outcomes.count("sent")
        _update_state_status(state, "sent" in outcomes)
    return {**count, "reason": None}


def _send_push_impl(
    db: Any,
    notification_id: int,
    *,
    skip_attempted: bool = False,
    max_age: Optional[_dt.timedelta] = None,
) -> Dict[str, Any]:
    """실제 발송 로직(주어진 세션 사용, commit 은 호출자 책임).

    ``skip_attempted`` 가 True 면 이미 ``PUSH_ATTEMPTED`` 인 수신자는 건너뛴다(outbox 재시도가
    같은 사람에게 잠금화면 알림을 두 번 보내지 않게 한다).

    기능 플래그를 **여기서** 본다. enqueue 경로에만 두면 rq 를 거치지 않는 직접 호출자
    (워커 정지 감시자가 정확히 그렇다)가 플래그를 통째로 우회한다 — "웹푸시가 꺼져 있다"
    의 정본은 발송 함수 하나여야 하고, 호출자마다 검사를 복제하면 규칙이 두 벌이 된다.
    """
    if not _web_push_enabled():
        return _skipped("flag_off")

    notif = (
        db.query(Notification).filter(Notification.id == int(notification_id)).first()
    )
    if notif is None:
        return _skipped("notification_not_found")
    reason = _reason_not_to_send(notif, max_age)
    if reason:
        return _skipped(reason)

    states, exempt_muted = _states_to_ring(db, notif, skip_attempted)
    if not states:
        return _skipped("no_pending_states")
    states = _drop_overlapped(db, notif, states)
    if not states:
        return _skipped("overlapped")

    try:
        webpush, web_push_exc = _import_pywebpush()
    except ImportError:
        logger.error("[push] pywebpush 미설치 - 발송 불가")
        return _skipped("pywebpush_unavailable")

    result = _ring_devices(db, notif, states, exempt_muted, webpush, web_push_exc)
    db.flush()
    return result


def send_push_for_notification(
    notification_id: int,
    db: Any = None,
    *,
    skip_attempted: bool = False,
    max_age: Optional[_dt.timedelta] = None,
) -> Dict[str, Any]:
    """알림 1건을 대상 수신자들에게 Web Push 발송(RQ task 진입점).

    job payload 는 ``notification_id`` 만 전달되며, 구독 비밀은 여기서 DB 재조회한다.
    발송 성공/실패는 append-only 이벤트와 user_state 상태로 기록한다. 개별 구독 실패는
    다음 구독으로 계속 진행하고 전체를 raise 하지 않는다(알림 자체는 영향 없음).

    :param notification_id: 발송 대상 알림 id
    :param db: 테스트/재사용용 세션(기본 None → worker db_session 자체 관리)
    :param skip_attempted: True 면 이미 PUSH_ATTEMPTED 인 수신자는 다시 보내지 않는다
    :param max_age: 주면 알림이 이보다 오래됐을 때 보내지 않는다(reason ``stale``)
    :return: {sent, failed, revoked, reason} 요약
    """
    owns_session = db is None
    if owns_session:
        db = db_session()
    try:
        result = _send_push_impl(
            db, int(notification_id), skip_attempted=skip_attempted, max_age=max_age
        )
        if owns_session:
            db.commit()
        return result
    except Exception:
        if owns_session:
            db.rollback()
        raise
    finally:
        if owns_session:
            db_session.remove()


def _send_test_impl(db: Any, subscription_id: int, owns: bool) -> Dict[str, Any]:
    """구독 1건에 generic 테스트 payload 를 즉시 발송."""
    try:
        webpush, web_push_exc = _import_pywebpush()
    except ImportError:
        return {"sent": False, "reason": "pywebpush_unavailable"}
    if not _vapid_private_key():
        return {"sent": False, "reason": "vapid_not_configured"}

    sub = (
        db.query(NotificationPushSubscription)
        .filter(
            NotificationPushSubscription.id == int(subscription_id),
            NotificationPushSubscription.revoked_at.is_(None),
        )
        .first()
    )
    if sub is None:
        return {"sent": False, "reason": "no_active_subscription"}

    ep_hash = _endpoint_hash(sub.endpoint)
    payload = json.dumps(_test_payload(), ensure_ascii=False)
    try:
        _call_webpush(webpush, sub, payload, "normal")
    except web_push_exc as exc:
        code, gone = _expire_if_gone(sub, exc)
        if gone:
            if owns:
                db.commit()
            return {"sent": False, "reason": "subscription_expired", "code": code}
        logger.warning("[push] test webpush failed hash=%s code=%s", ep_hash, code)
        return {"sent": False, "reason": "push_failed", "code": code}
    except Exception as exc:  # noqa: BLE001 — 어떤 까닭으로 실패해도 화면에는 실패했다고 답한다
        logger.error("[push] test send error hash=%s: %s", ep_hash, exc)
        return {"sent": False, "reason": "push_failed"}
    return {"sent": True, "reason": None}


def send_test_push(subscription_id: int, db: Any = None) -> Dict[str, Any]:
    """구독 id 로 즉시 테스트 푸시 발송(알림 row 없이 generic payload).

    :param subscription_id: 대상 활성 구독 id
    :param db: 재사용 세션(기본 None → 요청 컨텍스트 get_db 사용, remove 안 함)
    :return: {sent: bool, reason: Optional[str], code?: int}
    """
    owns = db is None
    if owns:
        db = get_db()
    return _send_test_impl(db, int(subscription_id), owns)
