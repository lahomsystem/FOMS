"""새로 받은 날씨를 저장해 둔 날씨에 합친다.

지난 날은 그날 마지막으로 받은 예보를 그대로 둔다. 새 예보는 오늘과 그 뒤 날짜만 바꾼다.
"""

from __future__ import annotations

import copy
import datetime
from typing import Any, Iterable

from sqlalchemy.orm import Session

from foms.areas.board.queries.weather import locked_weather_row, put_weather
from foms.areas.board.schemas.weather import KINDS, SHORT_MIN_HOURS, day_kind
from foms.core.clock import now_kst

#: 지난 날 보관 일수(달력은 지난달·다음달까지 넘겨 본다).
RETAIN_PAST_DAYS = 62


def merge_days(session: Session, days: dict[str, dict[str, Any]], *, today: datetime.date, keep_short: bool,
               drop_partial: Iterable[str] = ()) -> int:
    """새 날짜 값을 저장된 값에 합쳐 저장하고 커밋한다.

    Args:
        days: 날짜마다 새로 받은 날씨.
        today: 오늘. 이보다 앞선 날은 바꾸지 않고, 보관 일수가 지난 날은 지운다.
        keep_short: 하루치가 다 있는 단기예보를 새 값으로 덮지 않는다. 중기예보를 합칠 때 켠다.
        drop_partial: 새 단기예보에 하루 일부만 온 날짜. 저장된 것도 일부뿐이면 지워서 중기예보가 채우게 한다.

    Returns:
        새로 저장한 날의 수.
    """
    row = locked_weather_row(session)
    current = copy.deepcopy(row.setting_value) if row is not None and isinstance(row.setting_value, dict) else {}
    stored = current.get("days") if isinstance(current.get("days"), dict) else {}
    today_iso = today.isoformat()
    written = 0
    for iso, day in days.items():
        old = stored.get(iso)
        if iso < today_iso or day.get("kind") not in KINDS or (keep_short and _is_short(old) and _has_whole_day(old)):
            continue
        stored[iso] = _keep_earlier_today(old, day) if iso == today_iso and isinstance(old, dict) else day
        written += 1
    for iso in drop_partial:
        if _is_short(stored.get(iso)) and not _has_whole_day(stored[iso]):
            del stored[iso]
    oldest = (today - datetime.timedelta(days=RETAIN_PAST_DAYS)).isoformat()
    kept = {iso: day for iso, day in stored.items() if iso >= oldest}
    put_weather(session, row, {"updated_at": now_kst().replace(microsecond=0).isoformat(), "days": kept})
    session.commit()
    return written


def _is_short(day: Any) -> bool:
    return isinstance(day, dict) and day.get("src") == "short"


def _has_whole_day(day: dict[str, Any]) -> bool:
    """단기예보가 하루를 다 덮는지. 시간 수를 적지 않은 옛 값은 일부만 있는 것으로 본다."""
    return bool(day.get("full")) or int(day.get("hours") or 0) >= SHORT_MIN_HOURS


def _keep_earlier_today(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """오늘 늦게 나온 예보에는 지난 시간이 없으니, 앞서 받아 둔 기온과 칸을 지킨다."""
    day = dict(new)
    # 오후 발표에는 새벽 최저가, 저녁 발표에는 낮 최고가 없어 남은 시간의 기온이 대신 들어온다.
    for name, pick in (("t_min", min), ("t_max", max)):
        if old.get(name) is not None:
            day[name] = old[name] if day.get(name) is None else pick(old[name], day[name])
    if not isinstance(day.get("slots"), list):
        return day
    earlier = _padded(old.get("slots"), len(day["slots"]))
    day["slots"] = [before if now is None else now for now, before in zip(day["slots"], earlier)]
    if isinstance(day.get("slot_detail"), list):
        earlier = _padded(old.get("slot_detail"), len(day["slot_detail"]))
        day["slot_detail"] = [now or before or None for now, before in zip(day["slot_detail"], earlier)]
        # 하루 대표 날씨도 합친 칸으로 다시 정한다. 저녁 몇 시간만 보고 '맑음'이 되지 않게 하려는 것이다.
        day["kind"] = day_kind(day["slot_detail"], day["slots"], day["kind"])
    return day


def _padded(saved: Any, length: int) -> list[Any]:
    """저장된 칸 목록을 `length` 칸이 되게 None 으로 채운다. 목록이 아니면 모두 None 이다."""
    return [*(saved if isinstance(saved, list) else []), *[None] * length]
