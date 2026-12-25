"""materials_write.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import or_

from foms.areas.production_base.service.date_groups import order_date_groups
from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.materials import (
    MaterialRefusal,
    card_summary,
    day_progress,
)
from foms.areas.production_materials.queries.materials_label import sheet_labels
from foms.services.orders.drawing_factory import current_factories
from foms.services.orders.drawing_fix import fix_ident
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.orders.revision import lock_order_row
from models import (
    Order,
    ProductionMaterial,
    ProductionMaterialNone,
    ProductionMaterialUse,
)


def _readable_order(db: Any, user: Any, order_id: int, *, lock: bool) -> Order:
    """살아 있는 ERP 주문 · 읽기 범위 — 아니면 404 ``NOT_FOUND``(있는지도 안 알려 준다)."""
    if lock:
        order = lock_order_row(db, int(order_id))
    else:
        order = db.query(Order).filter(Order.id == int(order_id)).first()
    if (order is None or order.status == "DELETED" or order.deleted_at is not None or not order.is_erp_order
            or not user_can_read_order(user, order)):
        raise MaterialRefusal("NOT_FOUND")
    return order


def _use_view(row: ProductionMaterialUse) -> dict[str, Any]:
    return {
        "id": int(row.id), "material_id": int(row.material_id) if row.material_id is not None else None,
        "name": row.material_name, "category": row.category, "unit": row.unit, "model_no": row.model_no,
        "qty": float(row.qty), "updated_by_name": row.updated_by_name,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def use_totals(rows: Any) -> dict[tuple[str, str, str], Decimal]:
    """기록 줄들의 자재별 합계(이름 · 갈래 · 단위)."""
    totals: dict[tuple[str, str, str], Decimal] = {}
    for row in rows:
        slot = (row.material_name, row.category, row.unit)
        totals[slot] = totals.get(slot, Decimal(0)) + Decimal(str(row.qty))
    return totals


def order_sheets(db: Any, user: Any, order_id: int) -> dict[str, Any]:
    """이 주문의 도면 장 목록 + 장마다 기록 · 없음 표지 · 바뀜 여부(쿼리 3 — 주문 · 기록 · 표지).

    장마다 ``state`` = ``EMPTY``(아직 안 넣음) · ``FILLED``(넣음) · ``NONE``(자재 없음). ``changed`` = 넣은 뒤 그 장의 도면 key 가 바뀜.

    Returns:
        ``{"order_id", "total", "done", "summary"(카드 칸 글과 같은 값), "sheets": [{ident, no, key, filename, label, view_url, factory, state, changed, lines, none}]}``.

    Raises:
        MaterialRefusal: ``FORBIDDEN``(생산 화면을 볼 수 없음) · ``NOT_FOUND``.
    """
    if not can_view_production_home(user):
        raise MaterialRefusal("FORBIDDEN", "생산 화면을 볼 수 있는 사람만 열 수 있어요.")
    order = _readable_order(db, user, order_id, lock=False)
    uses: dict[str, list[ProductionMaterialUse]] = {}
    for row in (db.query(ProductionMaterialUse).filter(ProductionMaterialUse.order_id == int(order_id))
                .order_by(ProductionMaterialUse.id).all()):
        uses.setdefault(row.drawing_ident, []).append(row)
    nones = {row.drawing_ident: row for row in db.query(ProductionMaterialNone).filter(ProductionMaterialNone.order_id == int(order_id)).all()}
    sheets, done = [], 0
    totals = use_totals(row for rows in uses.values() for row in rows)  # 카드 칸 글과 같은 셈 — 빠진 장에 넣은 기록도 합계에 든다
    pairs = current_factories(order.structured_data)
    labels = sheet_labels(order.structured_data, [entry for entry, _factory in pairs])
    for number, ((entry, factory), label) in enumerate(zip(pairs, labels), 1):
        ident = fix_ident(entry)
        if not ident:
            continue
        rows, mark = uses.get(ident, []), nones.get(ident)
        state = "FILLED" if rows else ("NONE" if mark is not None else "EMPTY")
        keys = {r.drawing_key for r in rows} | ({mark.drawing_key} if mark is not None else set())
        done += 1 if state != "EMPTY" else 0
        sheets.append({
            "ident": ident, "no": number, "key": entry["key"], "filename": entry.get("filename"), "label": label, "view_url": entry.get("view_url"),
            "factory": int(factory), "state": state, "changed": bool(keys) and keys != {entry["key"]},
            "lines": [_use_view(r) for r in rows],
            "none": ({"by_name": mark.by_name, "at": mark.at.isoformat() if mark.at else None} if mark is not None else None),
        })
    view = {"order_id": int(order_id), "total": len(sheets), "done": done, "summary": card_summary(totals), "sheets": sheets}
    groups = order_date_groups(order)
    if groups:  # 날짜 나눔 주문 — 날짜 줄 자재 칸을 그 날 몫으로 다시 칠할 값(2026-12-24)
        by_ident = {ident: use_totals(rows) for ident, rows in uses.items()}
        view["days"] = day_progress([entry for entry, _factory in pairs], {g.day: list(g.keys) for g in groups},
                                    set(uses) | set(nones), by_ident)
    return view


# --------------------------------------------------------------------------- #
# 저장
# --------------------------------------------------------------------------- #
def _name_key(name: Any) -> str:
    """이름 비교 열쇠 — 공백을 모두 없애고 소문자로(목록의 켜 둔 이름 유일 규칙과 같다)."""
    return "".join(str(name or "").split()).lower()


def _catalog(db: Any, lines: list[Any], old: dict[int, ProductionMaterialUse]) -> tuple[dict[int, ProductionMaterial], dict[str, ProductionMaterial]]:
    """이 저장에 필요한 목록 자재를 한 번 읽기로 — ``(id 로 찾기, 켜 둔 이름 열쇠로 찾기)``.

    목록 id 로 넣은 줄(이 장에 이미 있는 자재는 제외)과 직접 적은 줄의 이름을 맞추는 데 쓴다. 필요한 줄이 없으면 읽지 않는다.
    """
    ids, free = set(), False
    for raw in lines:
        if not isinstance(raw, dict):
            continue
        mid = raw.get("material_id")
        if mid is None or mid == "":
            free = True
        elif isinstance(mid, int) and not isinstance(mid, bool) and mid not in old:
            ids.add(mid)
    if not ids and not free:
        return {}, {}
    cond = ProductionMaterial.active.is_(True) if free else ProductionMaterial.id.in_(ids)
    if free and ids:
        cond = or_(cond, ProductionMaterial.id.in_(ids))
    rows = db.query(ProductionMaterial).filter(cond).all()
    return ({int(m.id): m for m in rows},
            {_name_key(m.name): m for m in sorted(rows, key=lambda m: int(m.id)) if m.active})
