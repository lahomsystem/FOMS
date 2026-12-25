"""협력사 시공 달력 한 달."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Any

from foms.areas.partner_portal.queries.construction_calendar import _base
from foms.areas.partner_portal.service.calendar_day_orders import own_orders_by_day
from foms.services.common.business_calendar import get_holidays_kr
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.orders.calendar_month_photos import month_photo
from foms.services.orders.dashboard_control_tower import (
    _construction_amounts,
    _month_first,
    _month_gap,
    _pill_label,
    _shift_month,
    _weather_legend,
    _weather_window,
)
from foms.services.orders.glance_rules import man_label
from foms.services.shipment.separate_day_counts import construction_counts_ours
from foms.services.shipment.separate_install import separate_map
from models import Order

# 협력사 달력이 넘겨 볼 수 있는 달(이번 달 기준 앞뒤).
MONTH_SPAN = 6


def _weather_cell(wx_day: Any) -> dict[str, Any]:
    """우리 모바일 홈 달력과 같은 날씨 칸(하루 날씨 · 최고/최저 · 6시간 칸 4개). 자료 없는 날은 wx=""."""
    day = wx_day if isinstance(wx_day, dict) else {}
    wx = str(day.get("kind") or "")
    slots, detail = day.get("slots"), day.get("slot_detail")
    t_max, t_min = day.get("t_max"), day.get("t_min")
    return {
        "wx": wx,
        "t_max_label": f"{t_max}°" if wx and t_max is not None else "",
        "t_min_label": f"{t_min}°" if wx and t_min is not None else "",
        "wx_slots": list(slots) if wx and isinstance(slots, list) and len(slots) == 4 else None,
        "wx_detail": list(detail) if wx and isinstance(detail, list) and len(detail) == 4 else None,
    }


@dataclass(frozen=True)
class _MonthFacts:
    """달력 칸을 채울 날짜별 값."""

    count_by: dict[str, Any]
    amount_by: dict[str, Any]
    day_orders: dict[str, Any]
    holidays: Any
    weather: dict[str, Any]


def _day_cell(day: datetime.date, first: datetime.date, today: datetime.date, facts: _MonthFacts) -> dict[str, Any]:
    iso = day.isoformat()
    in_month = (day.year, day.month) == (first.year, first.month)
    count = int(facts.count_by.get(iso, 0) or 0) if in_month else 0
    amount = int(facts.amount_by.get(iso, 0) or 0) if in_month else 0
    cell = {
        "iso": iso, "day": day.day, "dow": (day.weekday() + 1) % 7, "in_month": in_month,
        "is_today": day == today, "is_past": day < today, "is_holiday": iso in facts.holidays,
        "count": count, "own": len(facts.day_orders.get(iso, ())) if in_month else 0,
        "amount_pill": _pill_label(amount), "amount_label": man_label(amount),
    }
    cell.update(_weather_cell(facts.weather.get(iso) if in_month else None))
    return cell


def _month_weeks(first: datetime.date, last: datetime.date, today: datetime.date,
                 facts: _MonthFacts) -> list[list[dict[str, Any]]]:
    """일요일에 시작하는 주 격자."""
    grid_start = first - datetime.timedelta(days=(first.weekday() + 1) % 7)
    grid_end = last + datetime.timedelta(days=(5 - last.weekday()) % 7)
    days = [grid_start + datetime.timedelta(days=i) for i in range((grid_end - grid_start).days + 1)]
    cells = [_day_cell(day, first, today, facts) for day in days]
    return [cells[i:i + 7] for i in range(0, len(cells), 7)]


def _today_line(cells: list[dict[str, Any]], month: int) -> dict[str, Any] | None:
    """홈 대시보드 '오늘' 줄 값. 이 달에 오늘이 없으면 None."""
    for c in cells:
        if c["is_today"]:
            return {"iso": c["iso"], "label": f"{month}/{c['day']} ({'일월화수목금토'[c['dow']]})",
                    "count": c["count"], "own": c["own"], "amount": c["amount_label"]}
    return None


def _month_link(target: datetime.date, this_month: datetime.date) -> str | None:
    """넘겨 볼 수 있는 달이면 그 달, 아니면 None."""
    return target.strftime("%Y-%m") if abs(_month_gap(target, this_month)) <= MONTH_SPAN else None


def partner_construction_calendar(db, org_id: int, month: str | None = None,
                                  today: datetime.date | None = None) -> dict[str, Any]:
    """월 달력(일요일 시작 주 격자). 칸 = 날짜 · 전체 시공 건수 · 그 협력사 출고가."""
    today = today or get_today_kst()
    this_month = today.replace(day=1)
    first = _month_first(month, today)
    if abs(_month_gap(first, this_month)) > MONTH_SPAN:
        first = this_month
    next_first = _shift_month(first, 1)
    last = next_first - datetime.timedelta(days=1)
    dates = [(first + datetime.timedelta(days=i)).isoformat() for i in range(last.day)]
    base = _base(db)
    # 시공 건수만 쓴다(실측 · AS 수는 이 달력에 없다) — 별도 시공은 뺀 수.
    cons_by = construction_counts_ours(base, dates, separate_map(load_erp_shipment_settings()))
    own_base = base.filter(Order.partner_org_id == org_id)
    amount_by, month_amount = _construction_amounts(own_base, dates)
    day_orders = own_orders_by_day(own_base, dates)
    facts = _MonthFacts(count_by=cons_by, amount_by=amount_by, day_orders=day_orders,
                        holidays=get_holidays_kr(first.year),
                        weather=(_weather_window(db, first) or {}).get("days") or {})
    weeks = _month_weeks(first, last, today, facts)
    month_cells = [c for week in weeks for c in week if c["in_month"]]
    return {
        "month": first.strftime("%Y-%m"),
        "label": f"{first.year}년 {first.month}월",
        "is_this_month": first == this_month,
        "photo": month_photo(first.month),  # 우리 달력과 같은 달 사진 머리띠(흰 글씨가 읽히게)
        "prev": _month_link(_shift_month(first, -1), this_month),
        "next": _month_link(next_first, this_month),
        "weeks": weeks,
        "construction_total": sum(int(v or 0) for v in cons_by.values()),
        "wx_legend": _weather_legend([c for c in month_cells if c["wx"]]),
        "own_amount_label": man_label(month_amount) or "0원",
        "own_total": len({row["id"] for rows in day_orders.values() for row in rows}),
        # 홈 대시보드 '오늘' 줄(우리 모바일 홈 오늘 요약 자리) — 이 달에 오늘이 있을 때만.
        "today": _today_line(month_cells, first.month),
        "day_orders": day_orders,
        # 날짜 고르기 달력(flatpickr)이 칸마다 붙일 숫자 — 이 달 칸만.
        "days": {c["iso"]: {"count": c["count"], "amount": c["amount_pill"]} for c in month_cells},
    }
