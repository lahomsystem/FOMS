"""도면 한 장에 쓴 자재를 저장한다. 고친 줄만 바꾸지 않고 그 장의 기록을 통째로 새로 쓴다."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_base.service.materials import (
    MaterialRefusal,
    clean_model_no,
    clean_name,
    clean_qty,
    clean_unit,
    fmt_qty,
)
from foms.areas.production_base.service.part_mark_notes import actor_name
from foms.areas.production_base.service.write_access import can_write_production
from foms.areas.production_materials.queries.materials_write import (
    _catalog,
    _name_key,
    _readable_order,
    order_sheets,
)
from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_factory import current_factories
from foms.services.orders.drawing_fix import fix_ident
from models import (
    Order,
    OrderEvent,
    ProductionMaterial,
    ProductionMaterialNone,
    ProductionMaterialUse,
    SecurityLog,
)

SAVED_EVENT = "PRODUCTION_MATERIAL_SAVED"
MAX_LINES = 60


def _resolve_line(raw: Any, old: dict[int, ProductionMaterialUse],
                  by_id: dict[int, ProductionMaterial], by_name: dict[str, ProductionMaterial]) -> dict[str, Any]:
    """줄 하나 → ``{material_id, name, category, unit, model_no, qty}``.

    ``material_id`` 가 있으면 목록의 자재를 따른다. 이 장에 이미 같은 자재가 있으면 그 줄의 이름 · 종류 · 단위 스냅샷을 그대로 쓴다
    (목록을 고쳐도 옛 기록은 그대로다). 꺼 둔 자재를 새로 넣는 것은 거절. ``material_id`` 가 없으면 이름 · 단위를 직접 받되,
    이름이 켜 둔 목록 자재와 같으면(공백 · 대소문자 무시) 그 목록 자재로 넣는다.
    """
    if not isinstance(raw, dict):
        raise MaterialRefusal("BAD_REQUEST")
    material_id = raw.get("material_id")
    mid, listed = None, None
    if material_id is None or material_id == "":
        name = clean_name(raw.get("name"))
        listed = by_name.get(_name_key(name))
        if listed is None:
            category, unit = "ETC", clean_unit(raw.get("unit"))
        else:
            mid = int(listed.id)
    else:
        if isinstance(material_id, bool) or not isinstance(material_id, int):
            raise MaterialRefusal("BAD_REQUEST")
        mid = int(material_id)
    if mid is not None:
        if mid in old:
            kept = old[mid]
            name, category, unit = kept.material_name, kept.category, kept.unit
        else:
            material = listed or by_id.get(mid)
            if material is None:
                raise MaterialRefusal("NOT_FOUND", "자재를 찾을 수 없어요. 새로 불러올게요.")
            if not material.active:
                raise MaterialRefusal("MATERIAL_OFF")
            name, category, unit = material.name, material.category, material.unit
    return {"material_id": mid, "name": name, "category": category, "unit": unit,
            "model_no": clean_model_no(raw.get("model_no")), "qty": clean_qty(raw.get("qty"), unit)}


def merge_lines(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """같은 자재(목록 id, 없으면 이름 · 단위) + 같은 모델 번호(대소문자 무시) 줄은 수량을 더해 하나로 — 처음 나온 차례를 지킨다."""
    merged: dict[tuple, dict[str, Any]] = {}
    for line in lines:
        who = ("id", line["material_id"]) if line["material_id"] is not None else ("name", line["name"].lower(), line["unit"])
        slot = (who, (line["model_no"] or "").lower())
        if slot in merged:
            merged[slot]["qty"] = clean_qty(merged[slot]["qty"] + line["qty"], line["unit"])
        else:
            merged[slot] = dict(line)
    return list(merged.values())


def _summary(number: int, lines: list[dict[str, Any]], none: bool) -> str:
    """이벤트 한 줄의 글 — ``도면 2 · 18T MDF 5장 외 2`` · ``도면 2 · 자재 없음`` · ``도면 2 · 비움``."""
    if none:
        return f"도면 {number} · 자재 없음"
    if not lines:
        return f"도면 {number} · 비움"
    first = lines[0]
    text = f"도면 {number} · {first['name']} {fmt_qty(first['qty'])}{first['unit']}"
    return f"{text} 외 {len(lines) - 1}" if len(lines) > 1 else text


def _signature(lines: list[Any], none: bool, keys: Any) -> tuple:
    """저장 전 · 후를 견주는 지문(바뀐 것이 없으면 이벤트도 남기지 않는다). ``keys`` = 기록 · 표지가 가리키는 도면 key 들 —
    도면이 바뀐 뒤 같은 수량으로 다시 저장하면 이 값이 달라서 새로 쓴다('도면 바뀜' 배지가 풀린다)."""
    rows = sorted((l["material_id"] or 0, l["name"], l["unit"], l["model_no"] or "", str(Decimal(str(l["qty"])).quantize(Decimal("0.1"))))
                  for l in lines)
    return (bool(none), tuple(rows), frozenset(keys))


@dataclass(frozen=True)
class _Sheet:
    """기록을 붙일 도면 한 장."""

    order_id: int
    ident: str
    key: str
    factory: int


def _replace_sheet(db: Any, user: Any, sheet: _Sheet, old_rows: list[ProductionMaterialUse], old_mark: Any,
                   new_lines: list[dict[str, Any]], none: bool, now: Any) -> None:
    """그 장의 옛 기록과 '자재 없음' 표지를 지우고 새로 넣는다. 같은 자재 줄은 처음 넣은 사람과 때를 이어받는다."""
    by_id, by_name = getattr(user, "id", None), actor_name(user)
    carried = {(r.material_id, r.material_name, r.unit, r.model_no or ""): r for r in old_rows}
    for row in old_rows:
        db.delete(row)
    if old_mark is not None:
        db.delete(old_mark)
    db.flush()
    where = {"order_id": sheet.order_id, "drawing_ident": sheet.ident, "drawing_key": sheet.key, "factory": sheet.factory}
    for line in new_lines:
        was = carried.get((line["material_id"], line["name"], line["unit"], line["model_no"] or ""))
        db.add(ProductionMaterialUse(
            **where, material_id=line["material_id"], material_name=line["name"], category=line["category"],
            unit=line["unit"], model_no=line["model_no"], qty=line["qty"],
            created_by_user_id=was.created_by_user_id if was else by_id, created_by_name=was.created_by_name if was else by_name,
            created_at=was.created_at if was else now, updated_by_user_id=by_id, updated_by_name=by_name, updated_at=now))
    if none:
        db.add(ProductionMaterialNone(**where, by_user_id=by_id, by_name=by_name, at=now))
    db.flush()


def _find_drawing(order: Order, ident: str) -> tuple[int, dict[str, Any], Any]:
    """지금 확정 도면에서 그 장을 찾아 ``(도면 번호, 도면, 공장)`` 을 준다. 도면이 바뀌어 없어졌으면 거절한다."""
    for number, (entry, factory) in enumerate(current_factories(order.structured_data), 1):
        if fix_ident(entry) == ident:
            return number, entry, factory
    raise MaterialRefusal("DRAWING_NOT_CURRENT")


def save_sheet(db: Any, user: Any, order_id: int, ident: str, lines: Any, none: Any) -> dict[str, Any]:
    """한 장 통째 저장 — 옛 줄 · 표지를 지우고 새 줄(또는 표지)을 넣는다. 한 tx(커밋은 API).

    Args:
        db: 세션.
        user: 로그인한 사람(쓰기 문 :func:`can_write_production`).
        order_id: 주문 id.
        ident: 도면 장 열쇠(``sheet:<id>`` · ``file:<key>``).
        lines: ``[{material_id?, name?, unit?, model_no?, qty}]``.
        none: True 면 "이 도면은 자재 없음" — 줄을 모두 비우고 표지만 남긴다(보낸 줄은 무시). 줄을 넣어 저장하면 표지는 지운다.

    Returns:
        :func:`order_sheets` 와 같은 꼴 + ``changed``(바뀐 것이 있었는지).

    Raises:
        MaterialRefusal: ``FORBIDDEN`` · ``NOT_FOUND`` · ``DRAWING_NOT_CURRENT`` · 값 검사 거절들.
    """
    if not can_write_production(user):
        raise MaterialRefusal("FORBIDDEN")
    ident = ident.strip() if isinstance(ident, str) else ""
    if not ident or len(ident) > 520 or not isinstance(none, (bool, type(None))) or not isinstance(lines, (list, type(None))):
        raise MaterialRefusal("BAD_REQUEST")
    none, lines = bool(none), lines or []
    if len(lines) > MAX_LINES:
        raise MaterialRefusal("TOO_MANY_LINES")
    order = _readable_order(db, user, order_id, lock=True)
    number, entry, factory = _find_drawing(order, ident)

    old_rows = (db.query(ProductionMaterialUse)
                .filter(ProductionMaterialUse.order_id == int(order_id), ProductionMaterialUse.drawing_ident == ident)
                .order_by(ProductionMaterialUse.id).all())
    old_by_material = {int(r.material_id): r for r in old_rows if r.material_id is not None}
    by_id, by_name = ({}, {}) if none else _catalog(db, lines, old_by_material)
    new_lines = [] if none else merge_lines([_resolve_line(raw, old_by_material, by_id, by_name) for raw in lines])
    old_mark = db.get(ProductionMaterialNone, (int(order_id), ident))

    before = _signature([{"material_id": r.material_id, "name": r.material_name, "unit": r.unit, "model_no": r.model_no, "qty": r.qty}
                         for r in old_rows], old_mark is not None,
                        {r.drawing_key for r in old_rows} | ({old_mark.drawing_key} if old_mark is not None else set()))
    after = _signature(new_lines, none, {entry["key"]} if (new_lines or none) else ())
    if before != after:
        now = now_utc_naive()
        _replace_sheet(db, user, _Sheet(int(order_id), ident, entry["key"], int(factory)), old_rows, old_mark, new_lines, none, now)
        _event_and_audit(db, user, order, number, ident, new_lines, none, now)
    result = order_sheets(db, user, order_id) if can_view_production_home(user) else {}
    result["changed"] = before != after
    return result


def _event_and_audit(db: Any, user: Any, order: Order, number: int, ident: str, lines: list[dict[str, Any]], none: bool,
                     now: Any) -> None:
    """이벤트 한 줄 + 감사 한 줄 — 같은 tx. payload 에는 글 · 줄 수 · 장 열쇠만 싣는다(수량 표는 기록 표에 있다)."""
    text = _summary(number, lines, none)
    payload = {"drawing_ident": ident, "drawing_no": number, "count": len(lines), "none": none, "text": text}
    db.add(OrderEvent(order_id=order.id, event_type=SAVED_EVENT, payload=payload, created_by_user_id=user.id, created_at=now))
    context = order_audit_context(order)
    db.add(SecurityLog(user_id=user.id, action=SAVED_EVENT, target_type="order", target_id=int(order.id),
                       message=describe_order_action(order_id=order.id, action=SAVED_EVENT, note=text, **context),
                       detail={**payload, **context}))
