"""생산 자재 통계(``/erp/production/materials/stats``) 집계 — 설계서 ``docs/specs/2026-12-17-production-materials_SPEC.md`` §7.

한 번 부를 때 쿼리는 넷 안쪽(§7-7): 자재 목록 + 앞 기간 합계 1, 기간 기록 1, 대상 주문 ``structured_data`` 1, 입력률 1.
주문마다 쿼리하지 않는다. 시험 주문(고객 이름 ``CLAUDE-TEST-``)과 휴지통 주문은 모든 숫자에서 뺀다(§7-2).

"기간 안에 생산이 끝난 주문"(§7-2 입력률 대상)은 ``order_events`` 의 ``PRODUCTION_COMPLETED`` 가 기간 안에 있는 주문이다 —
제작 완료 단추 · 밤 자동 넘김 · 날짜 탭 마지막 완료가 모두 이 이벤트를 남긴다(``complete_order`` · ``auto_advance``).
"""

from __future__ import annotations

import datetime
import re
from collections import defaultdict
from typing import Any, Mapping, Optional

from sqlalchemy import func, or_, select, union
from sqlalchemy.orm import Session

from foms.services.datetime_kst import get_today_kst
from foms.services.drawing_wizard_part_memory import TEST_ORDER_PREFIX
from foms.services.orders.drawing_factory import current_factories
from foms.services.orders.drawing_fix import fix_ident
from foms.services.orders.item_no_drawing import drop_no_drawing
from foms.services.production.materials import MaterialRefusal
from foms.services.production.part_color import linked_items
from foms.services.production.product_family import FAMILY_NAMES, FAMILY_UNKNOWN, family_of
from models import Order, OrderEvent, ProductionMaterial, ProductionMaterialNone, ProductionMaterialUse

#: 생산이 끝났다고 보는 이벤트(§7-2).
DONE_EVENT = "PRODUCTION_COMPLETED"
#: 평소보다 많이 쓴 주문 — 같은 갈래 평균의 몇 배를 넘으면(§7-5).
OVER_RATIO = 1.3
#: 갈래의 장이 이만큼 있어야 많이 쓴 주문을 센다(§7-5, 사장님 12-19 답 "5장 이상부터").
OVER_MIN_SHEETS = 5
#: 많이 쓴 주문 표 · 모델 번호 표 줄 수 상한.
OVER_ROWS_MAX = 50
MODEL_ROWS_MAX = 100
#: 고를 수 있는 가장 긴 기간(날).
MAX_DAYS = 366
#: 판재 단위 — 1개당 · 1m 당 · 많이 쓴 주문은 이 단위 기록만 더한다.
SHEET_UNIT = "장"
#: "늘 보이기" 자재 알약 색(시안 ③ :333-337 차례) — 다섯째부터는 처음 색으로 돌아간다.
PINNED_PILLS = ("k-mdf18", "k-pb15", "k-pb18", "k-mdf27")
#: 목록 자재 종류 색(자재 목록 화면 ``CATEGORY_COLOR`` 와 같다).
CATEGORY_PILLS = {"BOARD": "k-mdf18", "EDGE": "k-add", "GLASS": "k-pb15", "HARDWARE": "k-mdf27", "ETC": "k-etc"}
FACTORY_CHOICES = (0, 1, 2)

_KST_OFFSET = datetime.timedelta(hours=9)
_NUM_RE = re.compile(r"\d+(?:\.\d+)?")

U = ProductionMaterialUse


# --------------------------------------------------------------------------- 기간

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
    """비교할 바로 앞 기간 — 한 달이면 앞 달 통째, 그 밖은 같은 날 수만큼 바로 앞(§7-3)."""
    if period_kind(start, end) == "month":
        last = start - datetime.timedelta(days=1)
        return last.replace(day=1), last
    days = (end - start).days + 1
    return start - datetime.timedelta(days=days), start - datetime.timedelta(days=1)


def presets(today: Optional[datetime.date] = None) -> dict[str, Any]:
    """기간 단추 셋(이번 주 · 이번 달 · 지난달)의 날짜 — 화면이 처음 그릴 때 쓴다(§7-2)."""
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


# --------------------------------------------------------------------------- 쿼리

def _real_orders() -> tuple[Any, ...]:
    return (Order.not_deleted_filter(), ~Order.customer_name.startswith(TEST_ORDER_PREFIX))


def _uses_in(lo: datetime.datetime, hi: datetime.datetime, factory: int) -> list[Any]:
    where = [U.created_at >= lo, U.created_at < hi, *_real_orders()]
    if factory:
        where.append(U.factory == factory)
    return where


def _materials_with_prev(db: Session, lo: datetime.datetime, hi: datetime.datetime, factory: int) -> list[Any]:
    """쿼리 1 — 자재 목록 + 자재마다 앞 기간 합계."""
    prev = (select(U.material_id.label("mid"), func.sum(U.qty).label("q"))
            .join(Order, Order.id == U.order_id)
            .where(U.material_id.isnot(None), *_uses_in(lo, hi, factory))
            .group_by(U.material_id).subquery())
    M = ProductionMaterial
    return db.execute(
        select(M.id, M.name, M.unit, M.category, M.pinned, M.active, prev.c.q)
        .outerjoin(prev, prev.c.mid == M.id)
        .order_by(M.active.desc(), M.sort_order, M.id)).all()


def _period_rows(db: Session, lo: datetime.datetime, hi: datetime.datetime, factory: int) -> list[Any]:
    """쿼리 2 — 기간 기록 줄."""
    return db.execute(
        select(U.order_id, U.drawing_ident, U.material_id, U.material_name, U.category, U.unit, U.model_no, U.qty,
               U.created_at, U.updated_at, U.created_by_name, U.updated_by_name)
        .join(Order, Order.id == U.order_id)
        .where(*_uses_in(lo, hi, factory))).all()


def _done_ids(lo: datetime.datetime, hi: datetime.datetime) -> Any:
    return (select(OrderEvent.order_id)
            .where(OrderEvent.event_type == DONE_EVENT, OrderEvent.created_at >= lo, OrderEvent.created_at < hi)
            .distinct())


def _orders(db: Session, lo: datetime.datetime, hi: datetime.datetime, factory: int) -> list[Any]:
    """쿼리 3 — 기록이 있거나 기간 안에 생산이 끝난 주문의 ``structured_data``."""
    done = _done_ids(lo, hi)
    rec = select(U.order_id).where(U.created_at >= lo, U.created_at < hi, *([U.factory == factory] if factory else []))
    return db.execute(
        select(Order.id, Order.customer_name, Order.structured_data, Order.id.in_(done).label("done"))
        .where(or_(Order.id.in_(rec), Order.id.in_(done)), *_real_orders())).all()


def _entered(db: Session, order_ids: list[int]) -> set[tuple[int, str]]:
    """쿼리 4 — 대상 주문에서 기록이나 "자재 없음" 표지가 있는 장(언제 넣었든)."""
    if not order_ids:
        return set()
    N = ProductionMaterialNone
    rows = db.execute(union(
        select(U.order_id, U.drawing_ident).where(U.order_id.in_(order_ids)),
        select(N.order_id, N.drawing_ident).where(N.order_id.in_(order_ids)))).all()
    return {(int(r[0]), str(r[1])) for r in rows}


# --------------------------------------------------------------------------- 장 → 제품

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
    """주문 하나의 지금 확정 도면 장 → ``(도면 번호, 공장, 갈래, 이은 품목들)``(§7-4 장의 제품)."""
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


# --------------------------------------------------------------------------- 셈

def _f(value: Any) -> float:
    return float(value or 0)


def _r1(value: float) -> float:
    return round(value, 1)


def _change(total: float, prev: float) -> Optional[int]:
    return round((total - prev) / prev * 100) if prev > 0 else None


def stats(db: Session, start: datetime.date, end: datetime.date, factory: int = 0) -> dict[str, Any]:
    """자재 통계 한 벌(§7-2 ~ §7-6) — API 가 그대로 돌려준다."""
    lo, hi = _utc_bounds(start, end)
    p_start, p_end = prev_period(start, end)
    materials = _materials_with_prev(db, *_utc_bounds(p_start, p_end), factory)
    rows = _period_rows(db, lo, hi, factory)
    orders = _orders(db, lo, hi, factory)

    # 종류 ETC 는 늘 보이기여도 따로 칸을 두지 않고 "기타" 칸 하나로 모은다(§7-3, 첫 자료의 "기타"가 ETC · 늘 보이기다).
    pinned = [m for m in materials if m.pinned and m.active and m.category != "ETC"]
    pinned_ids = [int(m.id) for m in pinned]
    pinned_pill = {mid: PINNED_PILLS[i % len(PINNED_PILLS)] for i, mid in enumerate(pinned_ids)}
    by_id = {int(m.id): m for m in materials}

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
    entered = _entered(db, done_orders)
    in_count = sum(1 for key in targets if key in entered)

    totals: dict[int, float] = defaultdict(float)
    etc_total, etc_units, etc_names = 0.0, set(), defaultdict(float)
    sheets: dict[tuple[int, str], dict[str, Any]] = {}
    models: dict[tuple[Any, ...], dict[str, Any]] = {}
    for row in rows:
        qty, mid = _f(row.qty), (int(row.material_id) if row.material_id is not None else None)
        if mid is not None:
            totals[mid] += qty
        is_etc = row.category == "ETC"
        if row.category == "ETC":
            etc_total += qty
            etc_units.add(row.unit)
            etc_names[row.material_name] += qty
        key = (int(row.order_id), str(row.drawing_ident))
        sheet = sheets.setdefault(key, {"board": 0.0, "by": defaultdict(float), "etc": 0.0, "last": None, "who": ""})
        if row.unit == SHEET_UNIT:
            sheet["board"] += qty
        if mid in pinned_pill:
            sheet["by"][mid] += qty
        if is_etc:
            sheet["etc"] += qty
        stamp = row.updated_at or row.created_at
        if sheet["last"] is None or (stamp and stamp >= sheet["last"]):
            sheet["last"], sheet["who"] = stamp, row.updated_by_name or row.created_by_name or ""
        _add_model(models, row, mid, qty, by_id, pinned_pill)

    families = _families(sheets, sheet_info, pinned_ids)
    over = _over(sheets, sheet_info, families, customers)
    for fam in families:
        fam["over"] = (sum(1 for o in over if o["family"] == fam["name"]) if fam.pop("_counted") else None)

    kind = period_kind(start, end)
    return {
        "period": {"from": start.isoformat(), "to": end.isoformat(), "kind": kind, "month": start.month,
                   "label": f"{start.month}/{start.day} ~ {end.month}/{end.day}"},
        "prev": {"from": p_start.isoformat(), "to": p_end.isoformat()},
        "factory": factory,
        "coverage": {"done": in_count, "total": len(targets),
                     "pct": round(in_count / len(targets) * 100) if targets else None},
        "pinned": [{"id": int(m.id), "name": m.name, "unit": m.unit} for m in pinned],
        "kpis": [{"id": int(m.id), "name": m.name, "unit": m.unit, "total": _r1(totals.get(int(m.id), 0.0)),
                  "prev": _r1(_f(m.q)), "change_pct": _change(totals.get(int(m.id), 0.0), _f(m.q))} for m in pinned],
        "etc": {"total": _r1(etc_total), "unit": next(iter(etc_units)) if len(etc_units) == 1 else "",
                "names": [n for n, _q in sorted(etc_names.items(), key=lambda kv: -kv[1])[:3]]},
        "over_count": len(over),
        "families": families,
        "over": over[:OVER_ROWS_MAX],
        "models": sorted(models.values(), key=lambda m: -m["qty"])[:MODEL_ROWS_MAX],
    }


def _add_model(models: dict, row: Any, mid: Optional[int], qty: float, by_id: dict, pinned_pill: dict) -> None:
    """§7-6 모델 번호별 묶음 한 줄 더하기."""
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
    """§7-4 제품 갈래 줄 — 만든 개수 많은 순, 제품 모름 맨 아래."""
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
    """§7-5 평소보다 많이 쓴 장 — 차이 큰 순."""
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


__all__ = [
    "DONE_EVENT", "OVER_RATIO", "OVER_MIN_SHEETS", "MAX_DAYS", "parse_query", "period_kind", "prev_period", "presets",
    "stats", "width_mm",
]
