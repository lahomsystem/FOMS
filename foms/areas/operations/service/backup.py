"""마지막 백업 기록을 읽어 상황판에 띄울 판정을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy.orm import Session, scoped_session

from foms.core.clock import now_utc_naive
from foms.core.settings import saved_setting
from foms.services.backup_status import HEARTBEAT_SETTING_KEY

#: 백업은 하루에 한 번 돈다. 조금 늦을 수 있으니 24시간에 여섯 시간을 더한다.
STALE_AFTER_HOURS = 30


def load_heartbeat(session: Session | scoped_session) -> dict[str, Any] | None:
    """마지막으로 성공한 백업의 기록. 한 번도 없었으면 None."""
    heartbeat = saved_setting(session, HEARTBEAT_SETTING_KEY).value
    return heartbeat if isinstance(heartbeat, dict) else None


def evaluate_backup_status(
    heartbeat: dict[str, Any] | None,
    *,
    now: datetime.datetime | None = None,
) -> dict[str, Any]:
    """백업이 제때 되고 있는지 판정한다. 기록이 아예 없는 것도 정상으로 보지 않는다.

    Args:
        heartbeat: ``load_heartbeat`` 가 준 기록.
        now: 판정할 때의 시각(UTC). 비우면 지금이다.

    Returns:
        ``state``(``ok`` · ``stale`` · ``missing``) · ``headline`` · ``age_hours`` · ``heartbeat``.
    """
    now = now or now_utc_naive()
    if not heartbeat:
        return _verdict("missing", "성공 기록이 없습니다 — 백업이 한 번도 성공하지 않았거나 심박이 오지 않습니다.")

    # 보낸 쪽 시계는 틀릴 수 있어 우리가 받은 시각을 먼저 본다.
    stamp = _parse(heartbeat.get("received_at")) or _parse(heartbeat.get("finished_at"))
    if stamp is None:
        return _verdict("missing", "심박에 시각이 없습니다 — 기록이 손상됐습니다.", heartbeat=heartbeat)

    age_hours = (now - stamp).total_seconds() / 3600.0
    if age_hours > STALE_AFTER_HOURS:
        headline = f"마지막 성공이 {age_hours:.1f}시간 전입니다 (기준 {STALE_AFTER_HOURS}시간)."
        return _verdict("stale", headline, age_hours, heartbeat)
    return _verdict("ok", f"마지막 성공 {age_hours:.1f}시간 전.", age_hours, heartbeat)


def _verdict(
    state: str, headline: str, age_hours: float | None = None, heartbeat: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {"state": state, "headline": headline, "age_hours": age_hours, "heartbeat": heartbeat}


def _parse(stamp: Any) -> datetime.datetime | None:
    """시각 글자를 시간대 없는 시각으로 읽는다. 읽지 못하면 None."""
    if not isinstance(stamp, str) or not stamp:
        return None
    try:
        parsed = datetime.datetime.fromisoformat(stamp.replace("Z", ""))
    except ValueError:
        return None
    return parsed.replace(tzinfo=None)
