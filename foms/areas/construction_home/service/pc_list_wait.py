"""PC 목록에 아직 시공 단계가 아닌 집의 바라는 날을 붙인다."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from foms.services.partners.schedule_request import clean_date, wish_day_request


def wish_dates_for(orders: Iterable[Any]) -> dict[int, str]:
    """목록 줄 가운데 협력사 희망일로만 날이 있는 집(우리 시공일 없음) → 희망일 — 이미 읽은 주문에서 꺼낸다(쿼리 없음).

    판정은 출고 화면 · 달력과 같은 :func:`wish_day_request`(우리 시공일이 잡히면 시공일이 이긴다).
    """
    out: dict[int, str] = {}
    for order in orders:
        if getattr(order, "partner_org_id", None) is None:
            continue
        req = wish_day_request(order.structured_data, str(order.erp_stage_code or ""))
        day = clean_date((req or {}).get("date"))
        if day:
            out[int(order.id)] = day
    return out


def mark_wish_dates(rows: list[dict], wish: dict[int, str]) -> None:
    """줄 DTO 에 ``wish_date`` 를 단다 — 우리 시공일이 없는 줄만(시공일이 생기면 시공일이 이긴다)."""
    for row in rows:
        if not row.get("construction_date") and row["id"] in wish:
            row["wish_date"] = wish[row["id"]]
