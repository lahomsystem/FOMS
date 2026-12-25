"""한 해 시공비를 달마다 모은다."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Callable, Mapping, Optional

from foms.areas.crew_pay.queries.year import _statements_by_month
from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.service.settings import load_settings
from foms.areas.crew_pay.schemas.month_kinds import CLOSED_STATUSES
from foms.areas.crew_pay.service.statements import snapshot_payload
from foms.services import datetime_kst
from foms.areas.crew_pay.service import month_view as mv

#: 달 칸 · 합계 칸에 더하는 돈 칸(받을 돈은 달 화면의 ``pay_after_advance`` — 가불을 뺀 값 — 를 ``net`` 으로 옮긴다).
MONTH_SUM_KEYS = ("construction", "freight", "extras", "adjustment")


def year_months(year: int) -> list[str]:
    return [f"{year:04d}-{m:02d}" for m in range(1, 13)]


def _units(value: Any) -> Decimal:
    return Decimal(str(value)) if value not in (None, "") else Decimal(0)


def _one_decimal(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def _empty_month(month: str, closed: bool = False) -> dict[str, Any]:
    return {"month": month, "closed": closed, "total": 0, "net": 0, **{k: 0 for k in MONTH_SUM_KEYS},
            "units_filled": 0.0}


def _month_row(month: str, view: Mapping[str, Any]) -> dict[str, Any]:
    s = view.get("summary") or {}
    return {"month": month, "closed": bool(view.get("closed")), "total": int(s.get("total") or 0),
            "net": int(s.get("pay_after_advance", s.get("pay")) or 0), **{k: int(s.get(k) or 0) for k in MONTH_SUM_KEYS},
            "units_filled": _one_decimal(_units(s.get("units_filled")))}


def _add_people(acc: dict[str, dict[str, Any]], month: str, people: list[Mapping[str, Any]],
                canon: Callable[[str], str]) -> None:
    """한 달 사람들을 연 합계에 더한다. 이름은 지금 명단 이름으로 모은다(마감 뒤 이름을 바꿔 옛 이름을 별명으로 넣어도
    한 사람). 지급 방식은 늦은 달 값이 이긴다(달을 차례로 넣으므로)."""
    for p in people:
        name = canon(str(p.get("worker") or "")) or str(p.get("worker") or "")
        key = norm_name(name)
        row = acc.setdefault(key, {"name": name, "pay_type": None, "total": 0, "net": 0,
                                   "units_filled": Decimal(0), "months": {}})
        total = int(p.get("total") or 0)
        row["total"] += total
        row["net"] += int(p.get("pay_after_advance", p.get("pay")) or 0)   # 가불을 뺀 실지급액(§3.8)
        row["units_filled"] += _units(p.get("units_filled"))
        row["months"][month] = row["months"].get(month, 0) + total
        if p.get("tax_type"):
            row["pay_type"] = p.get("tax_type")


def year_view(db: Any, year: int, *, today: Optional[date] = None,
              shipment_settings_loader: Optional[Callable[[], Mapping[str, Any]]] = None) -> dict[str, Any]:
    """그해(``year``) 열두 달 사람별 합계. 읽기만 한다(커밋 · 쓰기 없음).

    Args:
        today: 오늘(앞으로 올 달 가르기 · 달 화면에 그대로 넘김). 없으면 한국 시각 오늘.
        shipment_settings_loader: 출고 설정 읽기(없으면 달 화면 기본). 한 번만 읽어 달마다 돌려 쓴다.
    """
    today = today or datetime_kst.get_today_kst()
    this_month = today.strftime("%Y-%m")
    months = year_months(year)
    version, settings = load_settings(db)                                         # 1
    shipment = (shipment_settings_loader or mv._default_shipment_settings)() or {}
    roster = mv.roster_from_settings(shipment, settings)
    by_month = _statements_by_month(db, months)                                   # 2

    month_rows: list[dict[str, Any]] = []
    acc: dict[str, dict[str, Any]] = {}
    for month in months:
        rows = by_month.get(month) or []
        if any(s.status in CLOSED_STATUSES for s in rows):
            view = snapshot_payload(month, rows, version, today=today)
        elif month > this_month or version <= 0:
            month_rows.append(_empty_month(month))
            continue
        else:
            view = mv.month_view(db, month, today=today, shipment_settings_loader=lambda: shipment)
        month_rows.append(_month_row(month, view))
        _add_people(acc, month, view.get("people") or [], roster.canon)

    people = sorted(acc.values(), key=lambda r: r["name"])
    for row in people:
        row["units_filled"] = _one_decimal(row["units_filled"])
    summary = {"total": sum(m["total"] for m in month_rows), "net": sum(m["net"] for m in month_rows),
               **{k: sum(m[k] for m in month_rows) for k in MONTH_SUM_KEYS},
               "units_filled": _one_decimal(sum((_units(m["units_filled"]) for m in month_rows), Decimal(0)))}
    return {"year": year, "months": month_rows, "people": people, "summary": summary}
