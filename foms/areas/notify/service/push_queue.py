"""휴대폰 알림 한 건을 보낼 줄에 세운다."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from foms.areas.notify.queries.push import _pending_states
from foms.areas.notify.schemas.push_rules import _PUSH_TASK, _TERMINAL_STATUSES, _TRUTHY
from foms.core.db import get_db
from foms.services.jobs.queue import get_rq_queue, get_rq_runtime_status
from models import Notification, NotificationDeliveryStatus, NotificationEvent, NotificationEventType

logger = logging.getLogger("foms.services.notifications.push_sender")


def _web_push_enabled() -> bool:
    """``FOMS_WEB_PUSH_ENABLED`` env 가 truthy 인지 반환(기본 off)."""
    return (os.environ.get("FOMS_WEB_PUSH_ENABLED", "") or "").strip().lower() in _TRUTHY


def _mark_queue_unavailable(db: Any, notification_id: int) -> None:
    """큐/worker 미가용 시 대상 state 를 queue_unavailable 로 표시 + 이벤트 기록."""
    notif = (
        db.query(Notification).filter(Notification.id == int(notification_id)).first()
    )
    if notif is None:
        return
    for state in _pending_states(db, notif.id):
        if state.last_delivery_status not in _TERMINAL_STATUSES:
            state.last_delivery_status = NotificationDeliveryStatus.QUEUE_UNAVAILABLE
        db.add(
            NotificationEvent(
                notification_id=notif.id,
                user_state_id=state.id,
                recipient_user_id=state.user_id,
                event_type=NotificationEventType.PUSH_QUEUE_UNAVAILABLE,
                channel="webpush",
            )
        )
    db.flush()


def enqueue_push_for_notification(
    notification_id: int, db: Any = None
) -> Dict[str, Any]:
    """알림 생성 커밋 이후 push job 을 enqueue.

    - flag off → 조용히 skip(이벤트 없음).
    - 큐 없음·Redis 닿지 않음 → 대상 state 를 queue_unavailable 로 표시하고 이벤트를
      남긴다(조용히 버리지 않음). 호출측 API 는 이 reason 으로 os_push 미보장을 노출할 수 있다.
    - Redis 는 닿는데 worker 가 0대(확실히 0대든 못 셌든) → **그래도 enqueue 한다**. job 은
      Redis 에 남아 있다가 worker 가 뜨면 나간다. WORKER 재배포 중 약 1분은 worker 가 0대라,
      예전처럼 여기서 막으면 그 사이 알림의 폰 배너가 재시도 없이 버려졌다(2026-09-30 운영
      시험 알림 801). 너무 늦게 꺼낸 job 은 :data:`QUEUED_PUSH_STALE_AFTER` 가 버린다.
      진짜로 큐가 죽었다면 아래 ``q.enqueue`` 가 예외를 내고, 그 예외를 잡는 ``except`` 가
      같은 queue_unavailable 로 처리한다(자기교정).
    - 정상 → RQ 문자열 경로로 enqueue.

    :param notification_id: enqueue 대상 알림 id
    :param db: queue_unavailable 표기에 쓸 세션(기본 None → 요청 컨텍스트 get_db)
    :return: {enqueued: bool, reason: Optional[str]}
    """
    if not _web_push_enabled():
        return {"enqueued": False, "reason": "flag_off"}

    if db is None:
        db = get_db()

    q = get_rq_queue()
    status = get_rq_runtime_status()
    # state 가 없는 status(구 테스트 더블 등)는 닿는 것으로 본다.
    if q is None or status.get("state", "reachable") in ("disabled", "unreachable"):
        _mark_queue_unavailable(db, int(notification_id))
        db.commit()
        return {"enqueued": False, "reason": "queue_unavailable"}
    # "0대"와 "못 셌다"를 가른다 — 못 센 것은 0대로 적지 않는다.
    no_live_worker = bool(status.get("worker_count_known", True)) and (
        int(status.get("worker_count", 0) or 0) == 0
    )

    try:
        q.enqueue(_PUSH_TASK, int(notification_id), job_timeout="2m")
        if no_live_worker:
            logger.info("[push] worker 0대 — Redis 에 대기 enqueue id=%s", notification_id)
        return {"enqueued": True, "reason": "waiting_for_worker" if no_live_worker else None}
    except Exception as exc:  # noqa: BLE001 - enqueue 실패도 미보장으로 표기
        logger.error("[push] enqueue failed id=%s: %s", notification_id, exc, exc_info=True)
        _mark_queue_unavailable(db, int(notification_id))
        db.commit()
        return {"enqueued": False, "reason": "queue_unavailable"}
