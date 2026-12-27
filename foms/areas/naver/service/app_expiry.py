"""네이버 API 앱의 만료일을 챙기고 다가오면 알린다."""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.queries.admins import active_admins
from foms.areas.naver.queries.job_state import saved_state
from foms.core.settings import env_text, write_setting
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.facts import safe_facts
from foms.services.notifications.recipients import fan_out_new_notification
from models import Notification

logger = logging.getLogger("foms.services.integrations.naver_commerce.app_expiry")

SETTING_KEY = "naver_app_expiry"
ENV_KEY = "NAVER_COMMERCE_APP_EXPIRES_ON"
NOTIFICATION_TYPE = "NAVER_APP_EXPIRY"

#: 남은 일수가 이 값 이하가 되는 순간 한 번씩 알린다. 7일 전에 처음 알리고,
#: 한 번 놓쳐도 또 보게 날이 다가올수록 다시 알린다.
THRESHOLDS = (7, 3, 1, 0)


def _notified(state: dict[str, Any]) -> list[int]:
    """이미 알린 기준 일수들. 숫자가 아닌 것은 버린다."""
    return [int(x) for x in (state.get("notified") or []) if str(x).lstrip("-").isdigit()]


def read_expiry_date(session: Session) -> Optional[date]:
    """만료일을 준다. 저장된 설정을 먼저 보고 없으면 환경변수를 읽는다. 형식이 깨졌으면 None.

    None 이면 알림을 보내지 않는다. 만료일을 모르는 것을 곧 만료되는 것으로 보면 수집이 돌 때마다
    알림이 나가, 정작 진짜 경고를 놓치게 된다.
    """
    state = saved_state(session, SETTING_KEY)
    raw = str(state.get("expires_on") or env_text(ENV_KEY)).strip()
    if not raw:
        return None
    try:
        return datetime.strptime(raw[:10], "%Y-%m-%d").date()
    except ValueError:
        logger.warning("[NAVER] 앱 만료일 형식 오류(무시): %r", raw)
        return None


def set_expiry_date(session: Session, expires_on: date) -> None:
    """관리 화면에서 받은 만료일을 저장한다. 날짜가 바뀌면 알린 기록을 지운다."""
    state = saved_state(session, SETTING_KEY)
    new_value = expires_on.strftime("%Y-%m-%d")
    if state.get("expires_on") != new_value:
        # 인증을 갱신했으면 새 만료일에 맞춰 처음부터 다시 알려야 한다.
        state["notified"] = []
    state["expires_on"] = new_value
    write_setting(session, SETTING_KEY, state,
                  description="네이버 커머스API 앱 인증 만료일 (NAVER-INGEST-01)")


def _mark_notified(session: Session, threshold: int) -> None:
    """이 기준 일수는 알렸다고 적어 같은 알림이 두 번 나가지 않게 한다."""
    state = saved_state(session, SETTING_KEY)
    notified = _notified(state)
    if threshold not in notified:
        notified.append(threshold)
    state["notified"] = notified
    write_setting(session, SETTING_KEY, state)


def _due_threshold(days_left: int, notified: list[int]) -> Optional[int]:
    """지금 알려야 할 기준 일수. 아직 알리지 않은 것 가운데 가장 작은 값을 고른다. 없으면 None."""
    for threshold in sorted(THRESHOLDS):
        if days_left <= threshold and threshold not in notified:
            return threshold
    return None


def check_and_notify(
    session: Session, *, today: Optional[date] = None, now: Optional[datetime] = None
) -> Optional[int]:
    """만료가 다가왔으면 관리자 모두에게 한 번 알린다.

    Args:
        session: DB 세션(commit 은 부르는 쪽이 한다).
        today: 기준일(시험에서 넣는다).
        now: 알림을 만든 시각(시험에서 넣는다).

    Returns:
        이번에 알린 기준 일수(예: 7). 보낼 것이 없으면 None.
    """
    expires_on = read_expiry_date(session)
    if expires_on is None:
        return None

    reference = today or now_utc_naive().date()
    days_left = (expires_on - reference).days
    threshold = _due_threshold(days_left, _notified(saved_state(session, SETTING_KEY)))
    if threshold is None:
        return None

    admins = active_admins(session)
    if not admins:
        logger.warning("[NAVER] 앱 만료 D-%d 알림 대상 ADMIN 이 없다", days_left)
        return None

    _notify_admins(session, expires_on, days_left, now or now_utc_naive())
    _mark_notified(session, threshold)
    logger.warning("[NAVER] 앱 인증 만료 D-%d 알림 발송(ADMIN %d명)", days_left, len(admins))
    return threshold


def _notify_admins(session: Session, expires_on: date, days_left: int, created_at: datetime) -> None:
    """관리자 역할 앞으로 알림 한 줄을 넣고 받을 사람을 붙인다. 관리자가 여럿이어도 알림은 한 줄이다."""
    notification = Notification(
        order_id=None,
        notification_type=NOTIFICATION_TYPE,
        target_type="ROLE",
        target_role="ADMIN",
        is_urgent=True,
        title=_title(days_left),
        message=(
            f"커머스API 애플리케이션 인증 만료일이 {expires_on:%Y-%m-%d} 입니다. "
            "만료되면 애플리케이션이 자동 휴면되어 스마트스토어 주문 수집이 **전면 중단**됩니다. "
            "커머스API센터에서 인증을 갱신한 뒤 만료일을 다시 등록하세요."
        ),
        # 폰 알림 글은 여기 적은 남은 일수를 읽는다.
        facts=safe_facts("naver_app_expiry", count=max(days_left, 0)),
        created_at=created_at,
    )
    session.add(notification)
    session.flush()
    fan_out_new_notification(session, notification)


def _title(days_left: int) -> str:
    """알림 목록에 보일 제목."""
    if days_left < 0:
        return "네이버 인증 만료 — 이미 만료됨"
    if days_left == 0:
        return "네이버 인증 만료 — 오늘"
    return f"네이버 인증 만료 — {days_left}일 뒤"
