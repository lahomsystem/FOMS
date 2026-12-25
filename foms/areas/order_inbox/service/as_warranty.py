"""보증 기간 표시."""

from __future__ import annotations

import datetime
import re
from typing import Any, Optional

from foms.services.erp_actions.as_warranty import IN, OVER, UNKNOWN

#: 회사 무상 AS 기간(D224 — 시공일로부터 1년).
FREE_AS_YEARS = 1
_SPLIT = re.compile(r"[,|]")


def construction_day(order: Any) -> Optional[datetime.date]:
    """시공일(``structured_data.schedule.construction.date`` — 없으면 납작 칸)의 마지막 날, 못 읽으면 ``None``."""
    data = getattr(order, "structured_data", None)
    node = data.get("schedule") if isinstance(data, dict) else None
    node = node.get("construction") if isinstance(node, dict) else None
    raw = (node.get("date") if isinstance(node, dict) else None) or getattr(order, "erp_construction_date", None) or ""
    days = []
    for part in _SPLIT.split(str(raw)):
        try:
            days.append(datetime.date.fromisoformat(part.strip()[:10]))
        except ValueError:
            continue
    return max(days) if days else None


def _last_free_day(day: datetime.date) -> datetime.date:
    """무상 기간 마지막 날 — 시공일 :data:`FREE_AS_YEARS` 해 뒤 같은 달 · 날(없는 날이면 그 달 28일)."""
    try:
        return day.replace(year=day.year + FREE_AS_YEARS)
    except ValueError:
        return day.replace(year=day.year + FREE_AS_YEARS, day=28)


def state(order: Any, today: datetime.date) -> tuple[str, Optional[datetime.date]]:
    """(무상 기간 판정 :data:`IN` · :data:`OVER` · :data:`UNKNOWN`, 시공일) — 시공일이 없으면 모름."""
    day = construction_day(order)
    if day is None:
        return UNKNOWN, None
    return (IN if today <= _last_free_day(day) else OVER), day


def label(order: Any, today: datetime.date) -> str:
    """화면 말 — '무상 기간 안(시공일 …)' · '무상 기간 지남(시공일 …)' · '시공일이 없어 무상 기간을 몰라요'."""
    verdict, day = state(order, today)
    if day is None:
        return "시공일이 없어 무상 기간을 몰라요"
    return f"무상 기간 {'안' if verdict == IN else '지남'}(시공일 {day.isoformat()})"


def billing_for_register(order: Any, today: datetime.date) -> str:
    """AS 접수 무상 · 유상 칸 값 — 무상 기간 안이면 ``free``, 지남 · 모름이면 ``undecided``(사람이 정한다)."""
    return "free" if state(order, today)[0] == IN else "undecided"
