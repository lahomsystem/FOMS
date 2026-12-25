"""아침 칩 '어제부터 내 담당 몇 장'을 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service.date_panes import key_slot
from foms.areas.production_base.service.order_card import row_keys
from foms.areas.production_base.service.part_constants import (
    PRODUCTION_PART_KEYS,
    PRODUCTION_PART_LABELS,
)
from foms.areas.production_base.service.part_marks_query import my_old_claims
from foms.core.clock import to_utc_naive

_WEEKDAY_KO = "월화수목금토일"

#: 칩의 한 자리 — (출고일 글, 날짜 장 key, 파트). 출고일이 없으면 빈 글.
Slot = tuple[str, str, str]


def _day_label(day: Optional[datetime.date]) -> str:
    """아침 칩 줄 이름 — 그 주문이 선 장의 출고일."""
    if day is None:
        return "출고일 없음"
    return f"출고 {day.month}/{day.day} ({_WEEKDAY_KO[day.weekday()]})"


def _count_claims(claims: Iterable[Any], rows: list[dict[str, Any]], split: bool,
                  today: datetime.date) -> tuple[dict[Slot, int], dict[str, Optional[datetime.date]]]:
    """지금 확정 도면의 표시만 자리마다 센다 — (자리별 장수, 출고일 글 → 날짜)."""
    by_id = {int(r["id"]): r for r in rows}
    counts: dict[Slot, int] = {}
    days_of: dict[str, Optional[datetime.date]] = {}
    for mark in claims:
        row = by_id.get(int(mark.order_id))
        if row is None or mark.drawing_key not in row_keys(row):  # 지금 장만(도면 0장 생산 줄은 주문 카드 @order)
            continue
        pane, day = key_slot(row, mark.drawing_key, today)  # 날짜 나눔 주문은 그 도면이 보이는 가장 이른 묶음 날
        day_iso = day.isoformat() if day else ""
        days_of[day_iso] = day
        slot = (day_iso, pane, str(mark.part) if split else "")
        counts[slot] = counts.get(slot, 0) + 1
    return counts, days_of


def _chip_days(counts: dict[Slot, int], days_of: dict[str, Optional[datetime.date]]) -> list[dict[str, Any]]:
    """센 것을 출고일 · 파트 차례의 줄로 만든다. 출고일이 없는 줄은 맨 뒤."""
    order = {key: i for i, key in enumerate(PRODUCTION_PART_KEYS)}
    ranked = sorted(counts.items(), key=lambda kv: (not kv[0][0], kv[0][0], order.get(kv[0][2], -1)))
    return [{"key": pane, "label": _day_label(days_of[day_iso]), "count": n, "part": part or None,
             "part_label": PRODUCTION_PART_LABELS.get(part) if part else None}
            for (day_iso, pane, part), n in ranked]


def morning_chip(db: Any, user: Any, parts: Any, rows: list[dict[str, Any]],
                 today: datetime.date) -> Optional[dict[str, Any]]:
    """아침 칩 "어제부터 내 담당 2장" — 출고일마다 몇 장인지(작은 창의 [보기] 링크에 쓴다).

    출고일은 그 주문이 선 첫 날짜 장이고, 날짜 띠와 같은 ``ship_dates.pane_slots`` 로 정한다. 오늘 나가는 주문은 '지난 7일' 장으로 간다.
    생산 줄의 지금 확정 도면만 센다(옛 판은 뺀다). 하나도 없으면 None 이고 칩을 그리지 않는다. 칩 숫자는 내 파트 전부의 합이다.
    파트가 여럿이면 줄을 출고일 · 파트마다 나누고 파트 이름(``part_label``)과 파트(``part``)를 싣는다. 파트가 하나면 둘 다 None 이다.

    Args:
        db: 세션.
        user: 보는 사람(파트 계정).
        parts: 내 파트들(정의 순서) — 파트 key 글 하나도 받는다.
        rows: 첫 화면 행 전부.
        today: KST 오늘.

    Returns:
        ``{count, days: [{key, label, count, part, part_label}]}`` 또는 None.
    """
    parts = (parts,) if isinstance(parts, str) else tuple(parts)
    prod = [r for r in rows if r.get("home_view") == "prod"]
    midnight = to_utc_naive(datetime.datetime.combine(today, datetime.time(0, 0)), assume_utc_if_naive=False)
    claims = my_old_claims(db, getattr(user, "id", 0), parts, (r["id"] for r in prod), midnight)
    if not claims:
        return None
    counts, days_of = _count_claims(claims, prod, len(parts) > 1, today)
    if not counts:
        return None
    return {"count": sum(counts.values()), "days": _chip_days(counts, days_of)}
