"""home_day.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.production_base.service.lang import KO, t

_WEEKDAY_KO = '월화수목금토일'


def _parse_date(value: Any) -> datetime.date | None:
    if isinstance(value, datetime.date):
        return value
    text = str(value or '').strip()[:10]
    if not text:
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def production_home_day(construction_date: Any, today: datetime.date, lang: str = KO) -> dict[str, Any]:
    """날짜 머리줄 — ``{key, label, sub, is_today}``. 시공일이 없으면 맨 뒤 '시공일 없음'. 숫자는 두 말이 같고 낱말만 ``lang``(답 256)."""
    day = _parse_date(construction_date)
    if day is None:
        return {'key': 'none', 'label': t('시공일 없음', lang), 'sub': '', 'is_today': False}
    md, delta = f"{day.month}/{day.day} ({t(_WEEKDAY_KO[day.weekday()], lang)})", (day - today).days
    if delta in (0, 1):
        return {'key': day.isoformat(), 'label': f"{_day_count(day, today, lang)} {md}", 'sub': '', 'is_today': delta == 0}
    return {'key': day.isoformat(), 'label': md, 'sub': _day_count(day, today, lang), 'is_today': False}


def _day_count(day: datetime.date, today: datetime.date, lang: str = KO) -> str:
    """남은 날 글(달력 날) — '오늘' · '내일' · 'D-n' · 'n일 지남'. 시공일 표(:func:`production_home_day`) · 상차일 표가 같이 쓴다."""
    delta = (day - today).days
    if delta in (0, 1):
        return t('오늘' if delta == 0 else '내일', lang)
    return f"D-{delta}" if delta > 0 else t('{n}일 지남', lang, n=-delta)


def production_home_day_plain(day: Any, today: datetime.date, lang: str = KO) -> str:
    """남은 날(오늘 · 내일)을 뺀 시공일 표 글 '11/30 (월)' — 지방 상차 주문의 시공일 표. 날이 없으면 ''."""
    head = production_home_day(day, today, lang)
    return '' if head['key'] == 'none' else head['label'].removeprefix(t('오늘', lang) + ' ').removeprefix(t('내일', lang) + ' ')
