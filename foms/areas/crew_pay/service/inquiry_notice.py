"""문의가 오거나 답이 달리면 알림을 보낸다."""

from __future__ import annotations

import logging
from typing import Any

from foms.areas.crew_pay.queries.users import desk_user_ids
from foms.areas.crew_pay.service.inquiries import REASONS
from foms.areas.crew_pay.service.phone_view import settings_value
from foms.areas.crew_pay.service.settings_phone import phone_is_hidden
from foms.services.notifications.facts import safe_facts
from foms.services.notifications.installer_notice_text import (
    TITLE_PAY_ANSWERED,
    TYPE_PAY_ANSWERED,
    TYPE_PAY_INQUIRY,
    pay_answer_message,
    pay_inquiry_message,
    pay_inquiry_title,
)
from foms.services.notifications.installer_notices import _rollback, _save_and_push
from models import Notification, User

logger = logging.getLogger(__name__)
_FACT_KIND = "installer_pay_inquiry"


def _facts(inquiry: Any) -> dict | None:
    """누를 곳을 짚는 사실 칸 — 달 · 기사님 열쇠 · 문의 번호만(금액 · 글은 싣지 않는다)."""
    return safe_facts(_FACT_KIND, link_id=int(inquiry.id), month=inquiry.month,
                      worker_key=str(inquiry.worker_key or "").strip() or None)


def _reason_label(reason: Any) -> str:
    return REASONS.get(reason, "")


def notify_inquiry_created(db: Any, inquiry: Any, actor_user_id: Any = None) -> int:
    """문의가 들어왔음을 회계팀 · 관리자 화면 알림으로(푸시 없음). 커밋 뒤에 부른다.

    Args:
        db: 커밋을 마친 세션.
        inquiry: 방금 만든 ``InstallerPayInquiry``(``id · month · worker_key · user_id · line_ref · reason · message``).
        actor_user_id: 문의를 보낸 기사님 계정(비우면 ``inquiry.user_id``).

    Returns:
        만든 알림 수(받을 사람이 없거나 실패면 0).
    """
    try:
        user_ids = desk_user_ids(db)
        if not user_ids:
            return 0
        actor = actor_user_id if actor_user_id is not None else getattr(inquiry, "user_id", None)
        sender = db.get(User, int(inquiry.user_id)) if getattr(inquiry, "user_id", None) else None
        name = (getattr(sender, "name", "") or "").strip() or str(inquiry.worker_key or "")
        title = pay_inquiry_title(name)
        text = pay_inquiry_message(inquiry.line_ref, _reason_label(inquiry.reason), inquiry.message)
        facts = _facts(inquiry)
        rows = [Notification(notification_type=TYPE_PAY_INQUIRY, target_type="USER", target_user_id=uid,
                             title=title, message=text, facts=facts, created_by_user_id=actor, is_read=False)
                for uid in user_ids]
        return _save_and_push(db, rows, actor, realtime=True)
    except Exception:  # noqa: BLE001 - 알림 실패는 문의 저장과 무관
        logger.warning("[INSTALLER_NOTICE] %s failed (%s)", "pay_inquiry", getattr(inquiry, "id", None), exc_info=True)
        _rollback(db, "pay_inquiry", getattr(inquiry, "id", None))
        return 0


def notify_inquiry_answered(db: Any, inquiry: Any, actor_user_id: Any = None) -> int:
    """회계 담당이 답했음을 그 기사님 계정에 화면 알림 + 휴대폰 푸시로. 커밋 뒤에 부른다.

    Args:
        db: 커밋을 마친 세션.
        inquiry: 답을 단 ``InstallerPayInquiry``(``user_id`` 가 받는 기사님 계정).
        actor_user_id: 답한 회계 담당 계정(비우면 ``inquiry.answered_by``).

    Returns:
        만든 알림 수(받을 계정이 없거나 실패면 0).
    """
    try:
        uid = getattr(inquiry, "user_id", None)
        if not uid or phone_is_hidden(settings_value(db)):   # 폰을 막아 두었으면 눌러도 볼 것이 없다
            return 0
        actor = actor_user_id if actor_user_id is not None else getattr(inquiry, "answered_by", None)
        row = Notification(notification_type=TYPE_PAY_ANSWERED, target_type="USER", target_user_id=int(uid),
                           title=TITLE_PAY_ANSWERED, message=pay_answer_message(inquiry.line_ref),
                           facts=_facts(inquiry), created_by_user_id=actor, is_read=False)
        return _save_and_push(db, [row], actor)
    except Exception:  # noqa: BLE001 - 알림 실패는 답 저장과 무관
        logger.warning("[INSTALLER_NOTICE] %s failed (%s)", "pay_answer", getattr(inquiry, "id", None), exc_info=True)
        _rollback(db, "pay_answer", getattr(inquiry, "id", None))
        return 0
