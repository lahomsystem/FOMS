"""휴대폰 홈의 한 달 달력을 만든다."""

from __future__ import annotations

import datetime
from collections.abc import Collection, Mapping
from typing import Any, NamedTuple

from foms.areas.board.queries.tower import _tower_base_query
from foms.areas.board.schemas.calendar_colors import DEFAULT_COLORS
from foms.areas.board.schemas.months import (
    _CAL_MONTH_SPAN,
    _month_first,
    _month_gap,
    _shift_month,
)
from foms.areas.board.service.calendar_colors import load_colors, tone_for
from foms.areas.board.service.company_load import company_load
from foms.areas.board.service.tower_amounts import _construction_amount_parts
from foms.areas.board.service.tower_rules import (
    _apply_mine_only,
    _day_counts,
    _pill_label,
    _unshipped_construction_by,
)
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.common.business_calendar import get_holidays_kr
from foms.services.erp_display import get_today_kst
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.integrations.kma.seoul_daily_weather import (
    load_days as load_weather_days,
)
from foms.services.orders.calendar_month_photos import month_photo
from foms.services.orders.glance_rules import man_label
from foms.services.shipment.separate_day_counts import construction_counts_ours
from foms.services.shipment.separate_install import separate_map
from models import Order

_CAL_DOW = ["일", "월", "화", "수", "목", "금", "토"]


#: 남은 자수가 이만큼보다 적으면 '거의 참', 이만큼까지면 '얼마 안 남음'. 출고 화면과 협력사 희망일 판의 기준과 같다.
_UNITS_TIGHT_BELOW, _UNITS_LOW_UP_TO = 15, 40
#: 남은 시공자가 이만큼까지면 빨강, 이만큼까지면 노랑.
_WORKERS_OUT_UP_TO, _WORKERS_FEW_UP_TO = 2, 6


class _MonthFacts(NamedTuple):
    """한 달 치 숫자. 모두 날짜로 찾는다."""

    measure: Mapping[str, Any]
    construction: Mapping[str, Any]
    as_count: Mapping[str, Any]
    unshipped: Mapping[str, Any]
    amount: Mapping[str, Any]
    company: Mapping[str, dict[str, Any]]
    weather: Mapping[str, Any]
    holidays: Collection[str]


def _at(numbers: Mapping[str, Any], iso: str) -> int:
    """그날의 수. 없으면 0."""
    return int(numbers.get(iso, 0) or 0)


def _load_fields(load: dict[str, Any] | None) -> dict[str, Any]:
    """회사 전체 시공 건수와 남은 자수 · 시공자, 그 숫자의 색."""
    units_left = load["left"] if load else None
    workers_left = load["workers"] if load else None
    load_tone = worker_tone = ""
    if units_left is not None:
        load_tone = "tight" if units_left < _UNITS_TIGHT_BELOW else "low" if units_left <= _UNITS_LOW_UP_TO else "ok"
    if workers_left is not None:
        worker_tone = ("out" if workers_left <= _WORKERS_OUT_UP_TO
                       else "few" if workers_left <= _WORKERS_FEW_UP_TO else "ok")
    return {
        "all_construction": int(load["count"]) if load else 0,
        "units_left": units_left,
        "load_tone": load_tone,
        "workers_left": workers_left,
        "worker_tone": worker_tone,
    }


def _six_hour_slots(found: Any) -> list[Any] | None:
    """여섯 시간씩 나눈 칸 넷. 넷이 다 있지 않으면 None 이고, 화면은 그날 날씨로 채운다."""
    return list(found) if isinstance(found, list) and len(found) == 4 else None


def _weather_fields(day: dict[str, Any]) -> dict[str, Any]:
    """그날 날씨 종류와 기온, 시간 띠에 쓸 자료."""
    wx = str(day.get("kind") or "")
    t_max, t_min = day.get("t_max"), day.get("t_min")
    return {
        "wx": wx,
        "t_max_label": f"{t_max}°" if wx and t_max is not None else "",
        "t_min_label": f"{t_min}°" if wx and t_min is not None else "",
        "wx_slots": _six_hour_slots(day.get("slots")) if wx else None,
        "wx_detail": _six_hour_slots(day.get("slot_detail")) if wx else None,
    }


def _weather_words(day: dict[str, Any]) -> str:
    """화면 읽는 프로그램이 읽을 날씨 글."""
    wx = str(day.get("kind") or "")
    if not wx:
        return ""
    t_max, t_min = day.get("t_max"), day.get("t_min")
    words = f", 날씨 {WEATHER_LABELS.get(wx, '')}"
    if t_max is None:
        return words
    return words + (f" 최고 {t_max}도" if t_min is None else f" {t_min}~{t_max}도")


def _load_words(load: dict[str, Any]) -> str:
    """화면 읽는 프로그램이 읽을 회사 전체 숫자."""
    words = f", 전체 시공 {load['all_construction']}건"
    if load["units_left"] is not None:
        words += f", 남은 시공자 {load['workers_left']}명, 남은 자수 {load['units_left']}"
    return words


def _calendar_cell(
    day: datetime.date, first: datetime.date, today: datetime.date, facts: _MonthFacts, colors: dict[str, Any],
) -> dict[str, Any]:
    """달력의 하루 칸. 앞뒤 달의 날은 숫자를 비운다."""
    iso, dow = day.isoformat(), (day.weekday() + 1) % 7
    in_month = (day.year, day.month) == (first.year, first.month)
    measure, construction, as_count, unshipped, amount_won = (
        _at(numbers, iso) if in_month else 0 for numbers in facts[:5])
    company_day = facts.company.get(iso) if in_month else None
    load = _load_fields(company_day)
    found = facts.weather.get(iso) if in_month else None
    weather = found if isinstance(found, dict) else {}
    amount_label = man_label(amount_won)
    aria = f"{day.month}월 {day.day}일 {_CAL_DOW[dow]}요일, 실측 {measure}건, 시공 {construction}건, AS {as_count}건"
    if amount_label:
        aria += f", 출고가 {amount_label}원"
    if unshipped:
        aria += f", 출고 전 시공 {unshipped}건"
    if company_day:
        aria += _load_words(load)
    return {
        "iso": iso,
        "day": day.day,
        "dow": dow,
        "in_month": in_month,
        "is_today": day == today,
        "is_past": day < today,
        "is_holiday": iso in facts.holidays,
        "measure": measure,
        "construction": construction,
        "as_count": as_count,
        **load,
        "amount_label": amount_label,
        "amount_pill": _pill_label(amount_won),
        "tone": tone_for(amount_won, colors),
        **_weather_fields(weather),
        "unshipped": unshipped,
        "aria": aria + _weather_words(weather),
    }


def _weeks_of(first: datetime.date, last: datetime.date) -> list[list[datetime.date]]:
    """그 달을 덮는 주들. 일요일에 시작해 토요일에 끝난다."""
    start = first - datetime.timedelta(days=(first.weekday() + 1) % 7)
    end = last + datetime.timedelta(days=(5 - last.weekday()) % 7)
    days = [start + datetime.timedelta(days=n) for n in range((end - start).days + 1)]
    return [days[n:n + 7] for n in range(0, len(days), 7)]


def _month_moves(first: datetime.date, today: datetime.date) -> dict[str, Any]:
    """앞뒤 달로 가는 단추에 쓸 달. 너무 먼 달이면 None 이라 단추가 꺼진다."""
    this_month = today.replace(day=1)

    def near(month: datetime.date) -> str | None:
        return month.strftime("%Y-%m") if abs(_month_gap(month, this_month)) <= _CAL_MONTH_SPAN else None

    return {"is_this_month": first == this_month, "prev": near(_shift_month(first, -1)), "next": near(_shift_month(first, 1))}


def _month_calendar(
    base: Any, today: datetime.date, first: datetime.date, colors: dict[str, Any] | None = None,
    weather: dict[str, Any] | None = None, company: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """한 달 달력. 날마다 실측 · 시공 · AS 건수와 시공 출고가를 싣는다.

    출고 전 시공을 알리는 빨간 점은 오늘과 내일 칸에만 붙는다. 먼 날짜는 아직 출고 전인 것이 당연하다.
    `colors` 는 출고가 알약의 색 기준, `weather` 는 날마다의 날씨, `company` 는 프리랜서에게만 싣는 회사 전체 숫자다.
    이 값은 JSON 으로 담아 두므로 그림은 싣지 않고 자료만 싣는다.
    """
    colors = colors if colors is not None else dict(DEFAULT_COLORS)
    last = _shift_month(first, 1) - datetime.timedelta(days=1)
    month_dates = [(first + datetime.timedelta(days=i)).isoformat() for i in range(last.day)]
    soon_dates = [d.isoformat() for d in (today, today + datetime.timedelta(days=1)) if first <= d <= last]
    meas_by, cons_by, as_by = _day_counts(base, month_dates)
    unshipped_by = _unshipped_construction_by(base, soon_dates)
    all_by, _month_all, amount_by, month_amount = _construction_amount_parts(base, month_dates)
    facts = _MonthFacts(meas_by, cons_by, as_by, unshipped_by, amount_by, company or {},
                        (weather or {}).get("days") or {}, get_holidays_kr(first.year))
    weeks = [[_calendar_cell(day, first, today, facts, colors) for day in week] for week in _weeks_of(first, last)]
    month_cells = [c for week in weeks for c in week if c["in_month"] and c["wx"]]
    return {
        "month": first.strftime("%Y-%m"),
        "label": f"{first.year}년 {first.month}월",
        **_month_moves(first, today),
        "weeks": weeks,
        "measure_total": sum(int(v or 0) for v in meas_by.values()),
        "construction_total": sum(int(v or 0) for v in cons_by.values()),
        "as_total": sum(int(v or 0) for v in as_by.values()),
        "amount_label": man_label(month_amount) or "0원",
        # 달력 칸과 이 달 합계는 우리가 발주한 몫이고, 오늘 목록의 합계는 그날 시공 전부다.
        "today_all_amount_label": man_label(_at(all_by, today.isoformat())),
        "colors": colors,
        "company": company is not None,
        "photo": month_photo(first.month),
        # 날씨가 하나도 없는 달에는 그림 정의를 보내지 않아 화면이 가벼워진다.
        "wx_used": sorted({c["wx"] for c in month_cells}),
        "wx_legend": _weather_legend(month_cells),
        "yellow_label": man_label((colors.get("yellow_from") or 0) * 10000),
        "pink_label": man_label((colors.get("pink_from") or 0) * 10000),
    }


WEATHER_LABELS = {"sun": "맑음", "partly": "구름조금", "cloud": "흐림", "drizzle": "부슬비", "rain": "비",
                  "heavy": "장대비", "flurry": "부슬눈", "snow": "함박눈"}


def _weather_legend(cells: list[dict[str, Any]]) -> list[list[str]]:
    used: set[str] = set()
    for c in cells:
        used.add(c["wx"])
        for s in (c.get("wx_detail") or []):
            if isinstance(s, dict) and s.get("k"):
                used.add(s["k"])
        used.update(k for k in (c.get("wx_slots") or []) if k)
    return [[k, label] for k, label in WEATHER_LABELS.items() if k in used]


def _company_load(db: Any, current_user: Any, today: datetime.date, first: datetime.date) -> dict[str, dict[str, Any]] | None:
    """켜진 프리랜서 달력에 싣는 회사 전체 숫자(그날 전체 시공 건수 · 남은 자수). 그 밖의 사람은 None.

    프리랜서 달력은 내 주문만 세서 그날 회사가 얼마나 찼는지 모른다 — 시공일 잡을 때 참고하게 협력사 달력처럼
    숫자만 싣는다. 건수 모집단은 협력사 달력과 같다(사람 거르기 없는 타워 base).
    건수 · 남은 자수 · 시공자에서 별도 시공을 뺀다(출고 화면과 같은 판정).
    칸의 '내 것' 숫자(실측 · 시공)는 모바일 홈 달력 셈 그대로다.
    """
    if not is_list_freelancer(current_user):
        return None
    last = _shift_month(first, 1) - datetime.timedelta(days=1)
    dates = [(first + datetime.timedelta(days=i)).isoformat() for i in range(last.day)]
    everyone = db.query(Order).filter(Order.dashboard_active_filter(days=60), Order.is_erp_order.is_(True))
    settings = load_erp_shipment_settings()
    counts = construction_counts_ours(everyone, dates, separate_map(settings))
    return company_load(db, counts, first, last, today, settings)


def _weather_window(db: Any, first: datetime.date) -> dict[str, Any]:
    """달력 격자(앞뒤 한 주 여유)에 해당하는 날씨를 읽는다."""
    return load_weather_days(db, first - datetime.timedelta(days=7), _shift_month(first, 1) + datetime.timedelta(days=7))


def build_month_calendar(
    db: Any,
    current_user: Any,
    month: str | None,
    *,
    mine_only: bool = False,
    today: datetime.date | None = None,
) -> dict[str, Any]:
    """월간 현장 달력 페이로드(달 이동 ajax용). month='YYYY-MM', 범위 밖·오류면 이번 달."""
    today = today or get_today_kst()
    base = _tower_base_query(db, current_user)
    if mine_only:
        base = _apply_mine_only(base, current_user)
    first = _month_first(month, today)
    return _month_calendar(base, today, first, load_colors(db), _weather_window(db, first),
                           _company_load(db, current_user, today, first))


def construction_day_counts(db: Any, current_user: Any, month: str | None,
                            today: datetime.date | None = None) -> dict[str, Any]:
    """시공일 · 실측일 고르기 달력(flatpickr) 칸 숫자 — 그 달 날짜별 시공 · 실측 건수(모바일 홈 달력과 같은 셈)."""
    today = today or get_today_kst()
    first = _month_first(month, today)
    last = _shift_month(first, 1) - datetime.timedelta(days=1)
    dates = [(first + datetime.timedelta(days=i)).isoformat() for i in range(last.day)]
    meas_by, cons_by, _as = _day_counts(_tower_base_query(db, current_user), dates)
    return {"month": first.strftime("%Y-%m"),
            "days": {d: int(cons_by.get(d, 0) or 0) for d in dates if cons_by.get(d)},
            "measure_days": {d: int(meas_by.get(d, 0) or 0) for d in dates if meas_by.get(d)}}
