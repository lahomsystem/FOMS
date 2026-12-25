"""급한 알림을 오래 확인하지 않으면 윗사람에게 다시 알린다."""

from __future__ import annotations

import datetime as _dt
import logging
import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set

from foms.areas.notify.queries.escalation import (
    _already_notified_user_ids,
    _has_event,
    _role_user_ids,
    _urgent_pending_query,
)
from foms.areas.notify.schemas.escalation_rules import _TARGETS_META_KEY, _stage_minutes
from foms.areas.notify.service.badge import invalidate_badge_cache_for_user_ids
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


@dataclass
class _Sweep:
    """한 바퀴 돌며 재촉한 것을 모은다."""

    db: Any
    now: _dt.datetime
    minutes: int
    created: List[int] = field(default_factory=list)
    recipients: List[int] = field(default_factory=list)
    #: 원본 알림 번호 → 이미 재촉받은 윗사람. 지난 바퀴와 이번 바퀴를 함께 센다.
    notified_by_source: Dict[int, Set[int]] = field(default_factory=dict)

    @property
    def cutoff(self) -> _dt.datetime:
        """이보다 먼저 시작한 단계는 기다릴 만큼 기다렸다."""
        return self.now - _dt.timedelta(minutes=self.minutes)

    def raise_to(self, state: Any, source: Notification, candidates: List[int], stage: int) -> None:
        """아직 재촉받지 않은 윗사람에게 한 줄씩 알리고, 이 단계를 마쳤다고 남긴다. 알릴 사람이 없어도 남긴다."""
        targets = _fresh_targets(self.db, self.notified_by_source, source.id, candidates)
        if targets:
            self._notify(state, source, targets, stage)
        _record_event(
            self.db,
            source.id,
            state.id,
            state.user_id,
            NotificationEventType.ESCALATED if stage == 1 else NotificationEventType.OPERATOR_ESCALATED,
            target_user_ids=targets,
        )

    def _notify(self, state: Any, source: Notification, uids: List[int], stage: int) -> None:
        message = _build_escalation_message(self.db, source, state.user_id, self.minutes, stage)
        owner = _owner_name(self.db, state.user_id)
        waited = _elapsed_minutes(state.created_at, self.now, self.minutes)
        facts = _escalation_facts(owner, waited, source)
        title = _escalation_title(owner, waited)
        for uid in uids:
            created = _create_escalation_notification(
                self.db, uid, source, self.now, message, title=title, facts=facts,
            )
            self.created.append(int(created.id))
            self.recipients.append(int(uid))


def _escalate_one(sweep: _Sweep, state: Any, source: Notification) -> int:
    """확인하지 않은 알림 하나를 때가 됐으면 다음 단계로 올린다.

    Returns:
        이번에 올린 단계(1 = 팀 매니저, 2 = 관리자). 올리지 않았으면 0.
    """
    db = sweep.db
    if state.escalated_at is None:
        if state.created_at is None or state.created_at >= sweep.cutoff:
            return 0
        state.escalated_at = sweep.now
        sweep.raise_to(state, source, _escalation_targets(db, state.user_id, "MANAGER"), 1)
        return 1
    if state.escalated_at >= sweep.cutoff or _has_event(db, state.id, NotificationEventType.OPERATOR_ESCALATED):
        return 0
    sweep.raise_to(state, source, _role_user_ids(db, "ADMIN", None), 2)
    return 2


def escalate_overdue_urgent(
    db: Any, now: Optional[_dt.datetime] = None
) -> Dict[str, Any]:
    """미확인 긴급 알림을 단계적으로 에스컬레이션한다. 단계마다 한 번만 알린다.

    호출자 트랜잭션에 참여하며 별도 commit 하지 않는다(flush 만). CLI/worker 래퍼가
    commit 한 뒤 ``finalize_escalation_delivery`` 로 배달한다.

    :param db: SQLAlchemy 세션
    :param now: 기준 시각(테스트 주입용, 기본 현재 시각)
    :return: {escalated, operator_escalated, checked, created_notification_ids,
              recipient_user_ids}
    """
    sweep = _Sweep(db, now or now_utc_naive(), _stage_minutes())
    stages = [_escalate_one(sweep, state, notif) for state, notif in _urgent_pending_query(db).all()]
    db.flush()
    return {
        "escalated": stages.count(1),
        "operator_escalated": stages.count(2),
        "checked": len(stages),
        "created_notification_ids": sweep.created,
        # 배지는 사람마다 한 번만 비우면 된다. 푸시는 알림 번호마다 따로 나간다.
        "recipient_user_ids": sorted(set(sweep.recipients)),
    }


def _tell_open_screens(recipients: List[int]) -> int:
    """받는 사람의 배지를 비우고 열려 있는 화면에 알린다. 알린 수를 준다."""
    if not recipients:
        return 0
    invalidate_badge_cache_for_user_ids(recipients)
    # DB 에는 급하지 않은 알림으로 둔다. 급하다고 적으면 이 알림을 또 재촉한다. 화면에서만 눈에 띄게 한다.
    return emit_erp_notification_to_users(
        recipients,
        {
            "title": _ESCALATION_TITLE,
            "message": "",
            "urgent": True,
            "notification_type": "URGENT_ESCALATION",
            "kind": "erp_notification",
        },
    )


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

    realtime_sent = _tell_open_screens(recipients)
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
