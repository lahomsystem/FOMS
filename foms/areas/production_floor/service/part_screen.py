"""part_screen.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.areas.production_base.service.date_panes import key_slot
from foms.areas.production_base.service.order_card import row_keys
from foms.areas.production_base.service.part_constants import (
    PRODUCTION_PART_KEYS,
    PRODUCTION_PART_LABELS,
)
from foms.areas.production_base.service.part_marks_query import my_old_claims
from foms.services.datetime_kst import to_utc_naive

_WEEKDAY_KO = "월화수목금토일"


def _day_label(day: Optional[datetime.date]) -> str:
    """아침 칩 줄 이름 — 그 주문이 선 장의 출고일(사장님 2026-11-25 "모두 '출고'로")."""
    if day is None:
        return "출고일 없음"
    return f"출고 {day.month}/{day.day} ({_WEEKDAY_KO[day.weekday()]})"


def morning_chip(db: Any, user: Any, parts: Any, rows: list[dict[str, Any]],
                 today: datetime.date) -> Optional[dict[str, Any]]:
    """아침 칩 "어제부터 내 담당 2장" — 출고일마다 몇 장인지(작은 창 [보기] 링크용 — 그 주문이 선 첫 날짜 장, 띠와 같은
    ``ship_dates.pane_slots``. 오늘 나가는 주문은 '지난 7일' 장으로 간다, 사장님 2026-11-25 "내일 부터").

    지금 확정 도면 장(옛 판 key 는 뺀다) · 생산 줄만 센다. 하나도 없으면 None(칩을 안 그린다). 칩 숫자 = 내 파트 전부의 합.
    파트가 여럿이면 줄을 시공일 · 파트마다 나누고 줄에 파트 이름(``part_label``)과 그 파트(``part``)를 싣는다 — [보기]가 그 파트
    판으로 간다. 파트 하나인 계정의 줄은 지금 그대로(``part`` · ``part_label`` 없음).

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
    by_id = {int(r["id"]): r for r in prod}
    split = len(parts) > 1
    counts: dict[tuple[str, str, str], int] = {}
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
    if not counts:
        return None
    order = {key: i for i, key in enumerate(PRODUCTION_PART_KEYS)}
    ranked = sorted(counts.items(), key=lambda kv: (not kv[0][0], kv[0][0], order.get(kv[0][2], -1)))  # 날 없음 맨 뒤
    days = [{"key": pane, "label": _day_label(days_of[day_iso]), "count": n, "part": part or None,
             "part_label": PRODUCTION_PART_LABELS.get(part) if part else None}
            for (day_iso, pane, part), n in ranked]
    return {"count": sum(counts.values()), "days": days}
