"""휴대폰 홈의 한 달 달력을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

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


def _month_calendar(
    base: Any, today: datetime.date, first: datetime.date, colors: dict[str, Any] | None = None,
    weather: dict[str, Any] | None = None, company: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """월간 현장 달력: 일요일 시작 주 격자 + 날짜별 실측/시공/AS 수·시공 출고가 합.

    company: 켜진 프리랜서에게만 싣는 회사 전체 숫자(:func:`_company_load` — 그날 전체 시공 건수 · 남은 자수).

    빨간 점(출고 전 시공)은 오늘·내일 칸에만 — 먼 날짜의 출고 전은 정상 상태다.
    colors: 시공 금액별 기준(`calendar_amount_colors`) — 출고가 알약 색. None 이면 기본값.
    weather: `seoul_daily_weather.load_days` 결과. 칸마다 하루 날씨 종류(wx)·최고/최저 기온과
      6시간 칸 자료(wx_slots 종류 · wx_detail 종류·강도·강수확률·풍속). 자료 없는 날은 wx="" (띠는 회백색).
      그림(시간 줄)은 calendar_weather_timeline 이 화면 그릴 때 만든다 — 이 페이로드는 JSON 캐시라 자료만 싣는다.
    """
    wx_days = (weather or {}).get("days") or {}
    colors = colors if colors is not None else dict(DEFAULT_COLORS)
    next_first = _shift_month(first, 1)
    last = next_first - datetime.timedelta(days=1)
    grid_start = first - datetime.timedelta(days=(first.weekday() + 1) % 7)
    grid_end = last + datetime.timedelta(days=(5 - last.weekday()) % 7)
    month_dates = [(first + datetime.timedelta(days=i)).isoformat() for i in range(last.day)]
    soon_dates = [
        d.isoformat() for d in (today, today + datetime.timedelta(days=1)) if first <= d <= last
    ]

    meas_by, cons_by, as_by = _day_counts(base, month_dates)
    unshipped_by = _unshipped_construction_by(base, soon_dates)
    all_by, _month_all, amount_by, month_amount = _construction_amount_parts(base, month_dates)
    holidays = get_holidays_kr(first.year)

    weeks: list[list[dict[str, Any]]] = []
    day = grid_start
    while day <= grid_end:
        week: list[dict[str, Any]] = []
        for col in range(7):
            iso = day.isoformat()
            in_month = first <= day <= last
            measure = int(meas_by.get(iso, 0) or 0) if in_month else 0
            construction = int(cons_by.get(iso, 0) or 0) if in_month else 0
            as_count = int(as_by.get(iso, 0) or 0) if in_month else 0
            unshipped = int(unshipped_by.get(iso, 0) or 0) if in_month else 0
            amount_won = int(amount_by.get(iso, 0) or 0) if in_month else 0
            amount_label = man_label(amount_won)
            aria = f"{day.month}월 {day.day}일 {_CAL_DOW[col]}요일, 실측 {measure}건, 시공 {construction}건, AS {as_count}건"
            if amount_label:
                aria += f", 출고가 {amount_label}원"
            if unshipped:
                aria += f", 출고 전 시공 {unshipped}건"
            load = (company or {}).get(iso) if in_month else None
            all_construction = int(load["count"]) if load else 0
            units_left = load["left"] if load else None
            # 남은 자수 색: 출고 화면 띠의 경고(40 이하)와 협력사 희망일 판의 "거의 찼어요"(15 미만)를 그대로 쓴다.
            load_tone = "" if units_left is None else "tight" if units_left < 15 else "low" if units_left <= 40 else "ok"
            workers_left = load["workers"] if load else None
            # 남은 시공자 색(사장님 2026-12-02): 6명 이하 노랑 · 2명 이하 빨강.
            worker_tone = "" if workers_left is None else "out" if workers_left <= 2 else "few" if workers_left <= 6 else "ok"
            if load:
                aria += f", 전체 시공 {all_construction}건"
                if units_left is not None:
                    aria += f", 남은 시공자 {workers_left}명, 남은 자수 {units_left}"
            wx_day = wx_days.get(iso) if in_month else None
            wx = str(wx_day.get("kind") or "") if isinstance(wx_day, dict) else ""
            t_max = wx_day.get("t_max") if isinstance(wx_day, dict) else None
            t_min = wx_day.get("t_min") if isinstance(wx_day, dict) else None
            slots = wx_day.get("slots") if isinstance(wx_day, dict) else None
            detail = wx_day.get("slot_detail") if isinstance(wx_day, dict) else None
            if wx:
                aria += f", 날씨 {WEATHER_LABELS.get(wx, '')}"
                if t_min is not None and t_max is not None:
                    aria += f" {t_min}~{t_max}도"
                elif t_max is not None:
                    aria += f" 최고 {t_max}도"
            week.append({
                "iso": iso,
                "day": day.day,
                "dow": col,
                "in_month": in_month,
                "is_today": day == today,
                "is_past": day < today,
                "is_holiday": iso in holidays,
                "measure": measure,
                "construction": construction,
                "as_count": as_count,
                "all_construction": all_construction,
                "units_left": units_left,
                "load_tone": load_tone,
                "workers_left": workers_left,
                "worker_tone": worker_tone,
                "amount_label": amount_label,
                "amount_pill": _pill_label(amount_won),
                "tone": tone_for(amount_won, colors),
                "wx": wx,
                "t_max_label": f"{t_max}°" if wx and t_max is not None else "",
                "t_min_label": f"{t_min}°" if wx and t_min is not None else "",
                # 시간 줄 보기(사람마다 고름)의 6시간 칸 4개 — 없으면 None(그날 날씨로 채운다)
                "wx_slots": list(slots) if wx and isinstance(slots, list) and len(slots) == 4 else None,
                # 시간 줄 v2: 6시간 칸마다 종류·강도·강수확률·풍속(없으면 None — 그날 날씨로 채운다)
                "wx_detail": list(detail) if wx and isinstance(detail, list) and len(detail) == 4 else None,
                "unshipped": unshipped,
                "aria": aria,
            })
            day += datetime.timedelta(days=1)
        weeks.append(week)

    month_cells = [c for week in weeks for c in week if c["in_month"] and c["wx"]]
    this_month = today.replace(day=1)
    prev_first = _shift_month(first, -1)
    return {
        "month": first.strftime("%Y-%m"),
        "label": f"{first.year}년 {first.month}월",
        "is_this_month": first == this_month,
        "prev": prev_first.strftime("%Y-%m") if abs(_month_gap(prev_first, this_month)) <= _CAL_MONTH_SPAN else None,
        "next": next_first.strftime("%Y-%m") if abs(_month_gap(next_first, this_month)) <= _CAL_MONTH_SPAN else None,
        "weeks": weeks,
        "measure_total": sum(int(v or 0) for v in meas_by.values()),
        "construction_total": sum(int(v or 0) for v in cons_by.values()),
        "as_total": sum(int(v or 0) for v in as_by.values()),
        "amount_label": man_label(month_amount) or "0원",
        # 오늘 시트 '출고가 합계' 는 그날 목록(전체 시공). 위 합계는 발주 PUSH 주문 출고가. 칸은 영발·발주 몫.
        "today_all_amount_label": man_label(int(all_by.get(today.isoformat(), 0) or 0)),
        "colors": colors,
        "company": company is not None,
        "photo": month_photo(first.month),
        # 날씨가 하나라도 있는 달만 그림 정의(defs)를 싣는다(대시보드 전송 바이트 예산, perf-gate)
        "wx_used": sorted({c["wx"] for c in month_cells}),
        # 범례: 이 달 띠에 실제로 그려지는 날씨만(6시간 칸 종류 포함), 순서는 맑음 → 함박눈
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
    숫자만 싣는다(사장님 2026-12-02). 건수 모집단은 협력사 달력과 같다(사람 거르기 없는 타워 base).
    건수 · 남은 자수 · 시공자에서 별도 시공을 뺀다(사장님 2026-12-03 답 "달력 둘만 빼기" — 출고 화면과 같은 판정).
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
