"""뒤에서 도는 일이 꺼낸 휴대폰 알림 한 건을 보낸다."""

from __future__ import annotations

import datetime as _dt
import logging
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.core.settings import env_text
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications import push_sender
from models import DomainSideEffectOutbox, Notification

_LOGGER = logging.getLogger("sidefx_notification_push")

__all__ = [
    "NOTIFICATION_EFFECT_TYPE",
    "REQUIRED_ENV",
    "STALE_AFTER",
    "NotificationPushDeliveryError",
    "handle_notification_push",
]
NOTIFICATION_EFFECT_TYPE = "NOTIFICATION"

#: 이보다 오래된 알림은 OS 푸시를 보내지 않는다.
STALE_AFTER = _dt.timedelta(minutes=30)
_PERMANENT_REASONS = frozenset({"flag_off", "pywebpush_unavailable"})

#: SIDEFX 에서 웹 푸시를 보내려면 있어야 하는 환경변수.
REQUIRED_ENV = ("FOMS_WEB_PUSH_ENABLED", "VAPID_PRIVATE_KEY", "VAPID_CLAIMS_SUB")
_ENV_WARNED = False


def _warn_missing_env_once() -> None:
    global _ENV_WARNED  # noqa: PLW0603 — 이 프로세스에서 한 번만 알리면 되고, 시험이 이 이름을 되돌려 놓는다
    if _ENV_WARNED:
        return
    missing = [name for name in REQUIRED_ENV if not env_text(name)]
    if not missing:
        return
    _ENV_WARNED = True
    _LOGGER.warning(
        "[notif-push] SIDEFX 환경변수 없음: %s — 긴급 멘션·당일 실측 OS 푸시가 나가지 않을 수 있습니다",
        ", ".join(missing),
    )


class NotificationPushDeliveryError(RuntimeError):
    """행을 처리할 세션이 없다(worker 가 재시도/DEAD 처리)."""


def _notification_id(row: DomainSideEffectOutbox) -> Optional[int]:
    payload: Any = row.payload if isinstance(row.payload, dict) else {}
    raw = payload.get("notification_id")
    if raw is None or isinstance(raw, bool):
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def handle_notification_push(row: DomainSideEffectOutbox) -> None:
    """``NOTIFICATION`` 행 1개를 처리한다(commit 은 worker 소유).

    Args:
        row: PROCESSING 으로 claim 된 outbox 행(worker 세션 attach).

    Raises:
        NotificationPushDeliveryError: 세션 미attach.
    """
    _warn_missing_env_once()
    session = Session.object_session(row)
    if session is None:
        raise NotificationPushDeliveryError(f"outbox row {row.id} is not attached to a session")

    nid = _notification_id(row)
    if nid is None:
        _LOGGER.info("[notif-push] notification_id 없음(id=%s) — skip", row.id)
        return
    notif = session.get(Notification, nid)
    if notif is None:
        _LOGGER.info("[notif-push] 알림 %s 없음(id=%s) — skip", nid, row.id)
        return
    created_at = getattr(notif, "created_at", None)
    if created_at is None or created_at < now_utc_naive() - STALE_AFTER:
        _LOGGER.info("[notif-push] 알림 %s 이 30분 넘게 지남(created_at=%s) — skip", nid, created_at)
        return

    summary = push_sender.send_push_for_notification(nid, db=session, skip_attempted=True)
    reason = (summary or {}).get("reason")
    if reason in _PERMANENT_REASONS:
        _LOGGER.error("[notif-push] 웹 푸시 발송 불가(reason=%s, notification=%s)", reason, nid)
        return
    _LOGGER.info("[notif-push] notification=%s summary=%s", nid, summary)
