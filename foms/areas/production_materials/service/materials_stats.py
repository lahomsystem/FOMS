"""자재 통계를 셈한다. 기간과 공장을 고르면 자재별 합계, 제품별 1개당 사용량, 많이 쓴 주문, 모델 번호별 사용량을 낸다."""

from __future__ import annotations

import datetime
import re
from collections import defaultdict
from typing import Any, Mapping, Optional

from sqlalchemy.orm import Session

from foms.areas.production_base.service.materials import MaterialRefusal
from foms.areas.production_base.service.part_color import linked_items
from foms.areas.production_materials.queries.materials_stats import (
    entered_pairs,
    materials_with_prev,
    orders_in_period,
    period_rows,
)
from foms.areas.production_materials.service.product_family import (
    FAMILY_NAMES,
    FAMILY_UNKNOWN,
    family_of,
)
from foms.core.clock import get_today_kst
from foms.services.orders.drawing_factory import current_factories
from foms.services.orders.drawing_fix import fix_ident
from foms.services.orders.item_no_drawing import drop_no_drawing

#: 평소보다 많이 쓴 주문 — 같은 갈래 평균의 몇 배를 넘으면.
OVER_RATIO = 1.3

#: 갈래의 장이 이만큼 있어야 많이 쓴 주문을 센다. 장이 적으면 평균이 믿을 만하지 않다.
OVER_MIN_SHEETS = 5

#: 많이 쓴 주문 표 · 모델 번호 표 줄 수 상한.
OVER_ROWS_MAX = 50
MODEL_ROWS_MAX = 100

#: 고를 수 있는 가장 긴 기간(날).
MAX_DAYS = 366

#: 판재 단위 — 1개당 · 1m 당 · 많이 쓴 주문은 이 단위 기록만 더한다.
SHEET_UNIT = "장"

#: "늘 보이기" 자재 알약 색 — 다섯째부터는 처음 색으로 돌아간다.
PINNED_PILLS = ("k-mdf18", "k-pb15", "k-pb18", "k-mdf27")

#: 목록 자재 종류 색(자재 목록 화면 ``CATEGORY_COLOR`` 와 같다).
CATEGORY_PILLS = {"BOARD": "k-mdf18", "EDGE": "k-add", "GLASS": "k-pb15", "HARDWARE": "k-mdf27", "ETC": "k-etc"}
FACTORY_CHOICES = (0, 1, 2)
_KST_OFFSET = datetime.timedelta(hours=9)
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def _month_end(day: datetime.date) -> datetime.date:
    nxt = (day.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
    return nxt - datetime.timedelta(days=1)


def period_kind(start: datetime.date, end: datetime.date) -> str:
    """기간 모양 — 달력 한 달 통째 ``month`` · 월~일 한 주 ``week`` · 그 밖 ``range``."""
    if start.day == 1 and end == _month_end(start):
        return "month"
    if start.weekday() == 0 and end - start == datetime.timedelta(days=6):
        return "week"
    return "range"


def prev_period(start: datetime.date, end: datetime.date) -> tuple[datetime.date, datetime.date]:
    """비교할 바로 앞 기간 — 한 달이면 앞 달 통째, 그 밖은 같은 날 수만큼 바로 앞."""
    if period_kind(start, end) == "month":
        last = start - datetime.timedelta(days=1)
        return last.replace(day=1), last
    days = (end - start).days + 1
    return start - datetime.timedelta(days=days), start - datetime.timedelta(days=1)


def presets(today: Optional[datetime.date] = None) -> dict[str, Any]:
    """기간 단추 셋(이번 주 · 이번 달 · 지난달)의 날짜 — 화면이 처음 그릴 때 쓴다."""
    today = today or get_today_kst()
    monday = today - datetime.timedelta(days=today.weekday())
    month_start = today.replace(day=1)
    last_start, last_end = prev_period(month_start, _month_end(month_start))
    return {
        "today": today.isoformat(),
        "week": {"from": monday.isoformat(), "to": (monday + datetime.timedelta(days=6)).isoformat()},
        "month": {"from": month_start.isoformat(), "to": _month_end(month_start).isoformat(), "month": today.month},
        "last": {"from": last_start.isoformat(), "to": last_end.isoformat(), "month": last_start.month},
    }


def _day(text: Any) -> datetime.date:
    try:
        return datetime.date.fromisoformat(str(text).strip())
    except ValueError:
        raise MaterialRefusal("BAD_REQUEST") from None


def parse_query(args: Mapping[str, Any], today: Optional[datetime.date] = None) -> tuple[datetime.date, datetime.date, int]:
    """``from`` · ``to``(YYYY-MM-DD, 둘 다 넣음) · ``factory``(0 · 1 · 2) — 없으면 이번 달 · 전체 공장.

    Raises:
        MaterialRefusal: 날짜 꼴이 틀림 · 하나만 옴 · 거꾸로 · 366일 넘음 · 공장 값이 틀림(``BAD_REQUEST``).
    """
    raw_from, raw_to = (args.get("from") or "").strip(), (args.get("to") or "").strip()
    if not raw_from and not raw_to:
        start = (today or get_today_kst()).replace(day=1)
        end = _month_end(start)
    elif raw_from and raw_to:
        start, end = _day(raw_from), _day(raw_to)
    else:
        raise MaterialRefusal("BAD_REQUEST")
    if end < start or (end - start).days + 1 > MAX_DAYS:
        raise MaterialRefusal("BAD_REQUEST")
    raw_factory = (args.get("factory") or "0").strip()
    if raw_factory not in {str(f) for f in FACTORY_CHOICES}:
        raise MaterialRefusal("BAD_REQUEST")
    return start, end, int(raw_factory)


def _utc_bounds(start: datetime.date, end: datetime.date) -> tuple[datetime.datetime, datetime.datetime]:
    """KST 날 [start, end] → DB 의 UTC naive 경계 [시작, 끝)."""
    lo = datetime.datetime.combine(start, datetime.time()) - _KST_OFFSET
    return lo, datetime.datetime.combine(end + datetime.timedelta(days=1), datetime.time()) - _KST_OFFSET


def width_mm(value: Any) -> Optional[float]:
    """품목 가로(mm) — 숫자 또는 글의 첫 숫자(쉼표는 뺀다). 0 이하 · 없음은 None."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        num = float(value)
    else:
        found = _NUM_RE.search(str(value).replace(",", ""))
        if not found:
            return None
        num = float(found.group())
    return num if num > 0 else None


def _sheet_table(sd: Any) -> dict[str, tuple[int, int, str, list[dict[str, Any]]]]:
    """주문 하나의 지금 확정 도면 장 → ``(도면 번호, 공장, 갈래, 이은 품목들)``."""
    if not isinstance(sd, dict):
        return {}
    items = drop_no_drawing(sd.get("items"))
    only = [items[0]] if len(items) == 1 and isinstance(items[0], dict) else []
    out: dict[str, tuple[int, int, str, list[dict[str, Any]]]] = {}
    for no, (entry, factory) in enumerate(current_factories(sd), start=1):
        linked, names = linked_items(sd, entry)
        if names:
            family = family_of(names[0])
        elif only:
            linked = only
            family = family_of(str(only[0].get("product_name") or only[0].get("name") or ""))
        else:
            linked, family = [], FAMILY_UNKNOWN
        out[fix_ident(entry)] = (no, factory, family, linked)
    return out


def _f(value: Any) -> float:
    return float(value or 0)


def _r1(value: float) -> float:
    return round(value, 1)


def _change(total: float, prev: float) -> Optional[int]:
    return round((total - prev) / prev * 100) if prev > 0 else None


def _read_orders(orders: list[Any], factory: int) -> tuple[dict, dict[int, str], list[tuple[int, str]], list[int]]:
    """주문을 훑어 ``(장마다 제품, 주문마다 손님, 자재를 넣어야 할 장, 생산이 끝난 주문)`` 을 모은다."""
    sheet_info: dict[tuple[int, str], tuple[int, int, str, list[dict[str, Any]]]] = {}
    customers: dict[int, str] = {}
    targets: list[tuple[int, str]] = []
    done_orders: list[int] = []
    for order in orders:
        oid = int(order.id)
        customers[oid] = str(order.customer_name or "")
        table = _sheet_table(order.structured_data)
        for ident, info in table.items():
            sheet_info[(oid, ident)] = info
        if order.done:
            done_orders.append(oid)
            targets += [(oid, ident) for ident, info in table.items() if not factory or info[1] == factory]
    return sheet_info, customers, targets, done_orders


def _add_to_sheet(sheets: dict, row: Any, mid: Optional[int], qty: float, pinned_pill: dict) -> None:
    """기록 한 줄을 그 도면 장에 더한다. 넣은 사람은 가장 나중 줄의 사람이다."""
    key = (int(row.order_id), str(row.drawing_ident))
    sheet = sheets.setdefault(key, {"board": 0.0, "by": defaultdict(float), "etc": 0.0, "last": None, "who": ""})
    if row.unit == SHEET_UNIT:
        sheet["board"] += qty
    if mid in pinned_pill:
        sheet["by"][mid] += qty
    if row.category == "ETC":
        sheet["etc"] += qty
    stamp = row.updated_at or row.created_at
    if sheet["last"] is None or (stamp and stamp >= sheet["last"]):
        sheet["last"], sheet["who"] = stamp, row.updated_by_name or row.created_by_name or ""


def _sum_rows(rows: list[Any], by_id: dict, pinned_pill: dict) -> tuple[dict[int, float], dict[str, Any], dict, dict]:
    """기록 줄을 훑어 ``(자재별 합계, 기타 칸, 장별 합계, 모델 번호별 합계)`` 를 낸다."""
    totals: dict[int, float] = defaultdict(float)
    etc_total, etc_units, etc_names = 0.0, set(), defaultdict(float)
    sheets: dict[tuple[int, str], dict[str, Any]] = {}
    models: dict[tuple[Any, ...], dict[str, Any]] = {}
    for row in rows:
        qty, mid = _f(row.qty), (int(row.material_id) if row.material_id is not None else None)
        if mid is not None:
            totals[mid] += qty
        if row.category == "ETC":
            etc_total += qty
            etc_units.add(row.unit)
            etc_names[row.material_name] += qty
        _add_to_sheet(sheets, row, mid, qty, pinned_pill)
        _add_model(models, row, mid, qty, by_id, pinned_pill)
    etc = {"total": _r1(etc_total), "unit": next(iter(etc_units)) if len(etc_units) == 1 else "",
           "names": [n for n, _q in sorted(etc_names.items(), key=lambda kv: -kv[1])[:3]]}
    return totals, etc, sheets, models


def _kpi(material: Any, total: float) -> dict[str, Any]:
    """위쪽 숫자 칸 하나 — 이번 합계와 앞 기간에서 달라진 만큼."""
    return {"id": int(material.id), "name": material.name, "unit": material.unit, "total": _r1(total),
            "prev": _r1(_f(material.q)), "change_pct": _change(total, _f(material.q))}


def _period_view(start: datetime.date, end: datetime.date) -> dict[str, Any]:
    return {"from": start.isoformat(), "to": end.isoformat(), "kind": period_kind(start, end), "month": start.month,
            "label": f"{start.month}/{start.day} ~ {end.month}/{end.day}"}


def stats(db: Session, start: datetime.date, end: datetime.date, factory: int = 0) -> dict[str, Any]:
    """자재 통계 한 벌 — API 가 그대로 돌려준다."""
    lo, hi = _utc_bounds(start, end)
    p_start, p_end = prev_period(start, end)
    materials = materials_with_prev(db, *_utc_bounds(p_start, p_end), factory)
    rows = period_rows(db, lo, hi, factory)
    sheet_info, customers, targets, done_orders = _read_orders(orders_in_period(db, lo, hi, factory), factory)
    entered = entered_pairs(db, done_orders)
    in_count = sum(1 for key in targets if key in entered)

    # 종류가 기타인 자재는 늘 보이기여도 따로 칸을 두지 않고 "기타" 칸 하나로 모은다.
    pinned = [m for m in materials if m.pinned and m.active and m.category != "ETC"]
    pinned_ids = [int(m.id) for m in pinned]
    pinned_pill = {mid: PINNED_PILLS[i % len(PINNED_PILLS)] for i, mid in enumerate(pinned_ids)}
    totals, etc, sheets, models = _sum_rows(rows, {int(m.id): m for m in materials}, pinned_pill)

    families = _families(sheets, sheet_info, pinned_ids)
    over = _over(sheets, sheet_info, families, customers)
    for fam in families:
        fam["over"] = (sum(1 for o in over if o["family"] == fam["name"]) if fam.pop("_counted") else None)

    return {
        "period": _period_view(start, end),
        "prev": {"from": p_start.isoformat(), "to": p_end.isoformat()},
        "factory": factory,
        "coverage": {"done": in_count, "total": len(targets),
                     "pct": round(in_count / len(targets) * 100) if targets else None},
        "pinned": [{"id": int(m.id), "name": m.name, "unit": m.unit} for m in pinned],
        "kpis": [_kpi(m, totals.get(int(m.id), 0.0)) for m in pinned],
        "etc": etc,
        "over_count": len(over),
        "families": families,
        "over": over[:OVER_ROWS_MAX],
        "models": sorted(models.values(), key=lambda m: -m["qty"])[:MODEL_ROWS_MAX],
    }


def _add_model(models: dict, row: Any, mid: Optional[int], qty: float, by_id: dict, pinned_pill: dict) -> None:
    """모델 번호별 묶음에 기록 한 줄을 더한다."""
    model = (row.model_no or "").strip()
    if mid is None:
        key: tuple[Any, ...] = ("free", row.category, row.material_name, model, row.unit)
        view = {"pill_kind": "add", "pill": "", "pill_class": "k-add",
                "model": f"{row.material_name} · {model}" if model else row.material_name, "show_unit": True}
    else:
        key = ("listed", mid, model, row.unit)
        name = by_id[mid].name if mid in by_id else row.material_name
        if mid in pinned_pill:
            view = {"pill_kind": "name", "pill": name, "pill_class": pinned_pill[mid], "model": model or "—"}
        elif row.category == "ETC":
            view = {"pill_kind": "etc", "pill": "", "pill_class": "k-etc",
                    "model": (f"{name} · {model}" if name != "기타" else model) if model else name}
        else:
            view = {"pill_kind": "name", "pill": name, "pill_class": CATEGORY_PILLS.get(row.category, "k-etc"),
                    "model": model or "—"}
        view["show_unit"] = row.unit != SHEET_UNIT
    entry = models.setdefault(key, {**view, "unit": row.unit, "qty": 0.0})
    entry["qty"] = _r1(entry["qty"] + qty)


def _families(sheets: dict, sheet_info: dict, pinned_ids: list[int]) -> list[dict[str, Any]]:
    """제품 갈래 줄 — 만든 개수 많은 순, 제품 모름 맨 아래."""
    acc: dict[str, dict[str, Any]] = {}
    for key, sheet in sheets.items():
        _no, _factory, family, linked = sheet_info.get(key, (0, 0, FAMILY_UNKNOWN, []))
        fam = acc.setdefault(family, {"n": 0, "by": defaultdict(float), "etc": 0.0, "board": 0.0,
                                      "m_board": 0.0, "m_items": {}})
        fam["n"] += 1
        fam["board"] += sheet["board"]
        fam["etc"] += sheet["etc"]
        for mid, qty in sheet["by"].items():
            fam["by"][mid] += qty
        widths = [width_mm(it.get("spec_width")) for it in linked]
        if linked and all(w is not None for w in widths):
            fam["m_board"] += sheet["board"]
            for it, w in zip(linked, widths):
                fam["m_items"][(key[0], id(it))] = w
    out = []
    for family, fam in acc.items():
        n, meters = fam["n"], sum(fam["m_items"].values()) / 1000
        out.append({
            "name": family, "unknown": family == FAMILY_UNKNOWN, "sheets": n,
            "per_sheet": {str(mid): _r1(fam["by"].get(mid, 0.0) / n) for mid in pinned_ids},
            "etc": _r1(fam["etc"] / n), "avg": _r1(fam["board"] / n), "_avg": fam["board"] / n,
            "per_meter": _r1(fam["m_board"] / meters) if meters > 0 else None,
            "_counted": family != FAMILY_UNKNOWN and n >= OVER_MIN_SHEETS and fam["board"] > 0,
        })
    rank = {name: i for i, name in enumerate(FAMILY_NAMES)}
    out.sort(key=lambda f: (f["unknown"], -f["sheets"], rank.get(f["name"], len(rank))))
    return out


def _over(sheets: dict, sheet_info: dict, families: list[dict[str, Any]], customers: dict[int, str]) -> list[dict[str, Any]]:
    """평소보다 많이 쓴 장 — 차이 큰 순."""
    avg = {f["name"]: f.pop("_avg") for f in families}
    counted = {f["name"] for f in families if f["_counted"]}
    out = []
    for (oid, ident), sheet in sheets.items():
        no, _factory, family, _linked = sheet_info.get((oid, ident), (0, 0, FAMILY_UNKNOWN, []))
        mean = avg.get(family, 0.0)
        if family not in counted or sheet["board"] <= mean * OVER_RATIO:
            continue
        out.append({"order_id": oid, "customer": customers.get(oid, ""), "url": f"/erp/orders/{oid}",
                    "family": family, "drawing_no": no or None, "total": _r1(sheet["board"]), "avg": _r1(mean),
                    "diff_pct": round((sheet["board"] / mean - 1) * 100), "by": sheet["who"]})
    out.sort(key=lambda o: (-o["diff_pct"], o["order_id"]))
    return out
