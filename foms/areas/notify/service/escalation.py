"""급한 알림을 오래 확인하지 않으면 윗사람에게 다시 알린다."""

from __future__ import annotations

import datetime as _dt
import logging
import re
from typing import Any, Dict, Iterable, List, Optional, Set

from foms.api.notifications import invalidate_badge_cache_for_user_ids
from foms.areas.notify.queries.escalation import (
    _already_notified_user_ids,
    _has_event,
    _role_user_ids,
    _urgent_pending_query,
)
from foms.areas.notify.schemas.escalation_rules import _TARGETS_META_KEY, _stage_minutes
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.facts import safe_facts
from foms.services.notifications.push_sender import enqueue_push_for_notification
from foms.services.notifications.realtime_notifications import emit_erp_notification_to_users
from foms.services.notifications.recipients import fan_out_new_notification
from models import Notification, NotificationEvent, NotificationEventType, User

logger = logging.getLogger("foms.services.notifications.escalation")
_ESCALATION_SHORT = "긴급 미확인"

# 담당자 이름을 모를 때만 쓰는 종 목록 제목(옛 꼴). 보통은 ``긴급 미확인 — 홍길동 · 15분``.
_ESCALATION_TITLE = _ESCALATION_SHORT
_SOURCE_MESSAGE_LIMIT = 160


def _record_event(
    db: Any,
    notification_id: int,
    user_state_id: int,
    recipient_user_id: int,
    event_type: str,
    target_user_ids: Optional[Iterable[int]] = None,
) -> None:
    """append-only 에스컬레이션 이벤트 1건 기록.

    :param target_user_ids: 이번에 에스컬레이션 알림을 보낸 상급자 id 목록. 다음 스윕이
        같은 원본으로 같은 사람에게 또 보내지 않도록 metadata 에 남긴다.
    """
    metadata = None
    if target_user_ids is not None:
        metadata = {_TARGETS_META_KEY: [int(x) for x in target_user_ids]}
    db.add(
        NotificationEvent(
            notification_id=notification_id,
            user_state_id=user_state_id,
            recipient_user_id=recipient_user_id,
            event_type=event_type,
            metadata_json=metadata,
        )
    )


def _shorten(text: Optional[str], limit: int = _SOURCE_MESSAGE_LIMIT) -> str:
    """원본 본문을 한 줄 요약으로 자른다(줄바꿈 제거, 초과분은 말줄임)."""
    raw = " ".join(str(text or "").split())
    if not raw:
        return ""
    return raw if len(raw) <= limit else raw[: limit - 1].rstrip() + "…"


def _owner_label(db: Any, user_id: Optional[int]) -> str:
    """미확인 담당자 표기(이름 + 팀). 조회 실패 시 '담당자 미상'."""
    user = db.get(User, int(user_id)) if user_id is not None else None
    if user is None:
        return "담당자 미상"
    name = (getattr(user, "name", None) or getattr(user, "username", None) or "").strip()
    team = (getattr(user, "team", None) or "").strip()
    if not name:
        return "담당자 미상"
    return f"{name}({team})" if team else name


def _build_escalation_message(
    db: Any, source: Notification, overdue_user_id: Optional[int], minutes: int, stage: int
) -> str:
    """에스컬레이션 알림 본문(원본 제목·담당자·경과·원본 요약).

    :param stage: 1=담당자 미확인, 2=매니저까지 미확인(운영 에스컬레이션)
    :return: in-app 알림 목록에 그대로 표시되는 한 줄 본문
    """
    owner = _owner_label(db, overdue_user_id)
    if stage >= 2:
        head = f"{owner} 미확인 · 매니저 단계에서도 {minutes}분 더 지났습니다."
    else:
        head = f"{owner}가 {minutes}분 동안 확인하지 않았습니다."
    parts = [head, f"원본: {source.title}"]
    body = _shorten(getattr(source, "message", None))
    if body:
        parts.append(body)
    if source.order_id:
        parts.append(f"주문 #{int(source.order_id)}")
    return " · ".join(parts)


def _owner_name(db: Any, user_id: Optional[int]) -> str:
    """사실 칸에 적을 확인 안 한 사람 이름(팀 없이 이름만). 모르면 빈 글."""
    user = db.get(User, int(user_id)) if user_id is not None else None
    if user is None:
        return ""
    return (getattr(user, "name", None) or getattr(user, "username", None) or "").strip()


def _elapsed_minutes(state_created_at: Optional[_dt.datetime], now: _dt.datetime, floor: int) -> int:
    """원본 알림이 만들어진 뒤 흐른 분. 못 재면 단계 기준 분(``floor``)."""
    if state_created_at is None:
        return floor
    return max(int((now - state_created_at).total_seconds() // 60), floor)


def _escalation_facts(owner_name: str, minutes: int, source: Notification) -> Optional[Dict[str, Any]]:
    """종 목록 · 폰 글이 읽는 사실 칸. 적지 못해도 알림은 만들어진다(None)."""
    source_type = str(getattr(source, "notification_type", "") or "")
    if not re.match(r"^[A-Z_]+$", source_type) or len(source_type) > 40:
        source_type = None  # 사실 칸 규칙에 안 맞는 종류 이름은 뺀다
    return safe_facts(
        "escalated", owner_name=owner_name or None, minutes=minutes, source_type=source_type,
    )


def _escalation_title(owner_name: str, minutes: int) -> str:
    """종 목록 제목 ``긴급 미확인 — 홍길동 · 15분``."""
    return f"{_ESCALATION_SHORT} — {owner_name} · {minutes}분" if owner_name else _ESCALATION_SHORT


def _create_escalation_notification(
    db: Any,
    recipient_user_id: int,
    source: Notification,
    now: _dt.datetime,
    message: Optional[str] = None,
    title: Optional[str] = None,
    facts: Optional[Dict[str, Any]] = None,
) -> Notification:
    """상급자 1인에게 에스컬레이션 알림 생성(비긴급 — 재-escalation 방지).

    본문에는 무슨 알림이 방치됐는지 담는다. push/realtime 은 generic payload 유지라
    잠금화면에는 노출되지 않는다.

    :return: flush 된 Notification (id 확보). 배달은 호출부 commit 후 finalize.
    """
    notif = Notification(
        order_id=source.order_id,
        notification_type="URGENT_ESCALATION",
        target_type="USER",
        target_user_id=int(recipient_user_id),
        is_urgent=False,
        title=title or _ESCALATION_TITLE,
        message=message,
        facts=facts,
        is_read=False,
        created_at=now,
    )
    db.add(notif)
    db.flush()
    fan_out_new_notification(db, notif, actor_user_id=None)
    return notif


def _escalation_targets(
    db: Any, overdue_user_id: int, primary_role: str
) -> List[int]:
    """에스컬레이션 대상 id. primary_role(팀 매니저) 우선, 없으면 ADMIN 폴백."""
    user = db.get(User, int(overdue_user_id))
    team = getattr(user, "team", None) if user else None
    targets = _role_user_ids(db, primary_role, team)
    if not targets and primary_role != "ADMIN":
        targets = _role_user_ids(db, "ADMIN", None)
    return targets


def _fresh_targets(db: Any, notified_by_source: Dict[int, Set[int]], source_id: int, candidates: Iterable[int]) -> List[int]:
    """이 원본으로 아직 통보받지 않은 대상만 남기고, 통보 예정으로 표시한다."""
    seen = notified_by_source.get(int(source_id))
    if seen is None:
        seen = _already_notified_user_ids(db, source_id)
        notified_by_source[int(source_id)] = seen
    fresh: List[int] = []
    for uid in candidates:
        uid = int(uid)
        if uid in seen:
            continue
        seen.add(uid)
        fresh.append(uid)
    return fresh


def escalate_overdue_urgent(
    db: Any, now: Optional[_dt.datetime] = None
) -> Dict[str, Any]:
    """미확인 긴급 알림을 단계적으로 에스컬레이션(idempotent).

    호출자 트랜잭션에 참여하며 별도 commit 하지 않는다(flush 만). CLI/worker 래퍼가
    commit 한 뒤 ``finalize_escalation_delivery`` 로 배달한다.

    :param db: SQLAlchemy 세션
    :param now: 기준 시각(테스트 주입용, 기본 현재 시각)
    :return: {escalated, operator_escalated, checked, created_notification_ids,
              recipient_user_ids}
    """
    now = now or now_utc_naive()
    minutes = _stage_minutes()
    stage1_cutoff = now - _dt.timedelta(minutes=minutes)
    stage2_cutoff = now - _dt.timedelta(minutes=minutes)

    escalated = 0
    operator = 0
    checked = 0
    created_notification_ids: List[int] = []
    recipient_user_ids: List[int] = []
    # 원본 알림 id -> 이미 통보한 상급자 id (과거 스윕 + 이번 스윕 누적).
    notified_by_source: Dict[int, Set[int]] = {}

    def _notify(
        source: Notification, uids: List[int], stage: int, overdue_user_id: int,
        state_created_at: Optional[_dt.datetime] = None,
    ) -> None:
        """대상 목록에 에스컬레이션 알림을 1인 1건씩 생성한다."""
        if not uids:
            return
        message = _build_escalation_message(db, source, overdue_user_id, minutes, stage)
        owner = _owner_name(db, overdue_user_id)
        waited = _elapsed_minutes(state_created_at, now, minutes)
        facts = _escalation_facts(owner, waited, source)
        title = _escalation_title(owner, waited)
        for uid in uids:
            created = _create_escalation_notification(
                db, uid, source, now, message, title=title, facts=facts,
            )
            created_notification_ids.append(int(created.id))
            recipient_user_ids.append(int(uid))

    for state, notif in _urgent_pending_query(db).all():
        checked += 1
        # Stage 1: 아직 escalate 안 됐고 생성 후 5분 경과 -> 팀 매니저 에스컬레이션.
        if state.escalated_at is None:
            if state.created_at is not None and state.created_at < stage1_cutoff:
                state.escalated_at = now
                targets = _fresh_targets(
                    db, notified_by_source, notif.id, _escalation_targets(db, state.user_id, "MANAGER")
                )
                _notify(notif, targets, 1, state.user_id, state.created_at)
                _record_event(
                    db,
                    notif.id,
                    state.id,
                    state.user_id,
                    NotificationEventType.ESCALATED,
                    target_user_ids=targets,
                )
                escalated += 1
            continue
        # Stage 2: escalate 후 다시 5분 경과, 여전히 미ack -> ADMIN 운영 에스컬레이션.
        if state.escalated_at < stage2_cutoff and not _has_event(
            db, state.id, NotificationEventType.OPERATOR_ESCALATED
        ):
            targets = _fresh_targets(db, notified_by_source, notif.id, _role_user_ids(db, "ADMIN", None))
            _notify(notif, targets, 2, state.user_id, state.created_at)
            _record_event(
                db,
                notif.id,
                state.id,
                state.user_id,
                NotificationEventType.OPERATOR_ESCALATED,
                target_user_ids=targets,
            )
            operator += 1

    db.flush()
    # recipient 중복 제거(동일 매니저가 여러 원본에서  Escalation 받을 수는 있음 —
    # badge invalidate 용 set 만 정리; push 는 notif id 별로 유지).
    unique_recipients = sorted(set(recipient_user_ids))
    return {
        "escalated": escalated,
        "operator_escalated": operator,
        "checked": checked,
        "created_notification_ids": created_notification_ids,
        "recipient_user_ids": unique_recipients,
    }


def finalize_escalation_delivery(
    db: Any,
    created_notification_ids: Optional[List[int]] = None,
    recipient_user_ids: Optional[List[int]] = None,
) -> Dict[str, Any]:
    """에스컬레이션 알림 commit 이후 badge + realtime + push 배달.

    ``escalate_overdue_urgent`` 가 만든 id 목록을 받아 멘션/도면 finalize 와 동일 계약을
    적용한다. 이 함수는 commit 하지 않는다(enqueue 는 이미 커밋된 row 를 worker 가 재조회).

    :param db: SQLAlchemy 세션(badge/enqueue 헬퍼용)
    :param created_notification_ids: 이번 스윕에서 생성한 escalation 알림 id
    :param recipient_user_ids: 배지 invalidate + socket emit 대상
    :return: {pushed, realtime_sent, recipients}
    """
    ids = [int(x) for x in (created_notification_ids or []) if x is not None]
    recipients = [int(x) for x in (recipient_user_ids or []) if x is not None]
    if not ids and not recipients:
        return {"pushed": 0, "realtime_sent": 0, "recipients": 0}

    if recipients:
        invalidate_badge_cache_for_user_ids(recipients)

    realtime_sent = 0
    if recipients:
        # DB is_urgent=False 유지(루프 방지). 클라 강조용으로 payload urgent=true (Spec D2).
        realtime_sent = emit_erp_notification_to_users(
            recipients,
            {
                "title": _ESCALATION_TITLE,
                "message": "",
                "urgent": True,
                "notification_type": "URGENT_ESCALATION",
                "kind": "erp_notification",
            },
        )

    pushed = 0
    for nid in ids:
        try:
            result = enqueue_push_for_notification(nid, db=db)
            if result.get("enqueued"):
                pushed += 1
        except Exception:
            logger.exception(
                "[escalation] push enqueue failed notification_id=%s", nid
            )

    return {
        "pushed": pushed,
        "realtime_sent": int(realtime_sent),
        "recipients": len(recipients),
    }
