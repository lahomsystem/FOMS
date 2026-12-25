"""휴대폰 홈 한 벌(오늘 할 일 · 챙길 일 · 달력)을 모은다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.board.queries.tower import _tower_base_query
from foms.areas.board.service.calendar_colors import load_colors
from foms.areas.board.service.field_ops import _day_label, _type_counts_for_date
from foms.areas.board.service.risk import _risk_radar
from foms.areas.board.service.tower_calendar import (
    _company_load,
    _month_calendar,
    _weather_window,
)
from foms.areas.board.service.tower_rules import (
    _apply_mine_only,
    _inbound_count,
    _mine_open_count,
    _today_total,
)
from foms.services.erp_display import get_today_kst


def build_mobile_control_tower(
    db: Any, current_user: Any, *, today: datetime.date | None = None, mine_only: bool = False
) -> dict[str, Any]:
    """모바일 홈 컨트롤 타워 전체 페이로드 (JSON 직렬화 가능).

    mine_only=True면 '내작업' 토글 — 타워 전체를 현재 사용자 담당분으로 필터.
    """
    today = today or get_today_kst()
    today_iso = today.isoformat()
    base = _tower_base_query(db, current_user)
    if mine_only:
        base = _apply_mine_only(base, current_user)
    risk = _risk_radar(base, today)
    measure_count, construction_count, as_count = _type_counts_for_date(base, today_iso)
    first = today.replace(day=1)
    calendar = _month_calendar(base, today, first, load_colors(db), _weather_window(db, first),
                               _company_load(db, current_user, today, first))
    today_cell = next(
        (cell for week in calendar["weeks"] for cell in week if cell["iso"] == today_iso), {}
    )
    return {
        "calendar": calendar,
        "today_iso": today_iso,
        "today_label": _day_label(today_iso, today),
        "today_amount_label": calendar.get("today_all_amount_label") or "0원",
        "today_unshipped": int(today_cell.get("unshipped") or 0),
        "today_count": _today_total(base, today_iso),
        "today_measure_count": measure_count,
        "today_construction_count": construction_count,
        "today_as_count": as_count,
        "risk_groups": risk,
        "risk_total": sum(g["count"] for g in risk),
        "inbound_count": _inbound_count(base),
        "mine_open_count": _mine_open_count(base, current_user, base_is_mine=mine_only),
    }
