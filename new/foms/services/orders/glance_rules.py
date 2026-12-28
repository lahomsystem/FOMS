"""한눈에 보는 목록이 함께 쓰는 짧은 글과 기준 — 홈 달력 · 위험 주문, 협력사 달력, 영업 '내 할 일'.

두 화면이 같은 주문을 다르게 적거나 다른 날짜로 세지 않게 한 곳에 둔다. 조회는 없다.
"""
from __future__ import annotations

import datetime

from foms.services.common.business_calendar import business_days_until

__all__ = ["INSTALL_READY_CODES", "business_window_dates", "items_label", "man_label"]

#: 시공 단계 이후(=출고 · 설치 완료로 간주). 여기에 없으면 아직 '출고 전'이다.
INSTALL_READY_CODES = ("CONSTRUCTION", "COMPLETED", "AS", "AS_RECEIVED", "AS_COMPLETED")


def business_window_dates(today: datetime.date, *, max_business_days: int, window_days: int) -> list[str]:
    """오늘부터 window_days 안에서 영업일 기준 D-max 이하인 날짜 iso 목록.

    규칙 출처(SSOT)는 business_days_until(=대시보드 alert 엔진). foms.web.orders.dashboard의
    _business_alert_date_values와 동일 규칙을 의도적으로 따른다(타워/큐 카운트 정합).
    """
    out: list[str] = []
    for offset in range(window_days + 1):
        day = today + datetime.timedelta(days=offset)
        bd = business_days_until(day.isoformat(), today=today)
        if bd is not None and 0 <= bd <= max_business_days:
            out.append(day.isoformat())
    return out


def items_label(sd: dict) -> str:
    """품목 요약: 첫 품목명 + ' 외 N'. 품목명이 없으면 빈 문자열."""
    names = [
        str(item.get("product_name") or "").strip()
        for item in (sd.get("items") or [])
        if isinstance(item, dict)
    ]
    names = [name for name in names if name]
    if not names:
        return ""
    return names[0] if len(names) == 1 else f"{names[0]} 외 {len(names) - 1}"


def man_label(won: int | None) -> str:
    """원 → '3,470만' / '1억 2,300만'(만 원 반올림). 0·None 은 빈 문자열."""
    if not won or won <= 0:
        return ""
    man = int(round(won / 10000))
    if man <= 0:
        return f"{won:,}원"
    eok, rest = divmod(man, 10000)
    if not eok:
        return f"{man:,}만"
    return f"{eok}억 {rest:,}만" if rest else f"{eok}억"
