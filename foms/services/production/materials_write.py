"""생산 도면별 자재 입력 — 한 주문의 도면 장 목록 읽기 · 한 장 통째 저장(설계서 2026-12-17 §3-2 · §4 · §9).

저장 한 tx: 쓰기 문(:func:`~foms.services.production.write_access.can_write_production`, 403) → 주문 줄 잠금(``FOR UPDATE`` — 같은 주문의
저장을 줄 세운다) → 살아 있는 ERP 주문 · 읽기 범위(아니면 404) → ident 가 지금 확정 도면에 있는 장(아니면 409 ``DRAWING_NOT_CURRENT``) →
줄 검사 · 같은 자재 + 같은 모델 번호 합치기 → 그 장의 옛 줄 · 표지를 지우고 새 줄(또는 "자재 없음" 표지)을 넣기 → 바뀐 것이 있으면
주문 이벤트 ``PRODUCTION_MATERIAL_SAVED`` + 감사 한 줄. 커밋은 API 가 한다. 주문 ``structured_data`` 는 건드리지 않는다.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Optional

from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_factory import current_factories
from foms.services.orders.drawing_fix import fix_ident
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.orders.revision import lock_order_row
from foms.services.production.home_access import can_view_production_home
from foms.services.production.materials import (
    MaterialRefusal,
    clean_model_no,
    clean_name,
    clean_qty,
    clean_unit,
    fmt_qty,
)
from foms.services.production.part_mark_notes import actor_name
from foms.services.production.write_access import can_write_production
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


def order_sheets(db: Any, user: Any, order_id: int) -> dict[str, Any]:
    """이 주문의 도면 장 목록 + 장마다 기록 · 없음 표지 · 바뀜 여부(쿼리 3 — 주문 · 기록 · 표지).

    장마다 ``state`` = ``EMPTY``(아직 안 넣음) · ``FILLED``(넣음) · ``NONE``(자재 없음). ``changed`` = 넣은 뒤 그 장의 도면 key 가 바뀜.

    Returns:
        ``{"order_id", "total", "done", "sheets": [{ident, no, key, filename, view_url, factory, state, changed, lines, none}]}``.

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
    for number, (entry, factory) in enumerate(current_factories(order.structured_data), 1):
        ident = fix_ident(entry)
        if not ident:
            continue
        rows, mark = uses.get(ident, []), nones.get(ident)
        state = "FILLED" if rows else ("NONE" if mark is not None else "EMPTY")
        keys = {r.drawing_key for r in rows} | ({mark.drawing_key} if mark is not None else set())
        done += 1 if state != "EMPTY" else 0
        sheets.append({
            "ident": ident, "no": number, "key": entry["key"], "filename": entry.get("filename"), "view_url": entry.get("view_url"),
            "factory": int(factory), "state": state, "changed": bool(keys) and keys != {entry["key"]},
            "lines": [_use_view(r) for r in rows],
            "none": ({"by_name": mark.by_name, "at": mark.at.isoformat() if mark.at else None} if mark is not None else None),
        })
    return {"order_id": int(order_id), "total": len(sheets), "done": done, "sheets": sheets}


# --------------------------------------------------------------------------- #
# 저장
# --------------------------------------------------------------------------- #
def _resolve_line(db: Any, raw: Any, old: dict[int, ProductionMaterialUse]) -> dict[str, Any]:
    """줄 하나 → ``{material_id, name, category, unit, model_no, qty}``.

    ``material_id`` 가 있으면 목록의 자재를 따른다. 이 장에 이미 같은 자재가 있으면 그 줄의 이름 · 종류 · 단위 스냅샷을 그대로 쓴다
    (목록을 고쳐도 옛 기록은 그대로 — 설계서 §1 스냅샷 원칙). 꺼 둔 자재를 새로 넣는 것은 거절. ``material_id`` 가 없으면 이름 · 단위를 직접 받는다.
    """
    if not isinstance(raw, dict):
        raise MaterialRefusal("BAD_REQUEST")
    material_id = raw.get("material_id")
    if material_id is None or material_id == "":
        name, category, unit, mid = clean_name(raw.get("name")), "ETC", clean_unit(raw.get("unit")), None
    else:
        if isinstance(material_id, bool) or not isinstance(material_id, int):
            raise MaterialRefusal("BAD_REQUEST")
        mid = int(material_id)
        if mid in old:
            kept = old[mid]
            name, category, unit = kept.material_name, kept.category, kept.unit
        else:
            material = db.get(ProductionMaterial, mid)
            if material is None:
                raise MaterialRefusal("NOT_FOUND", "자재를 찾을 수 없어요. 새로 불러올게요.")
            if not material.active:
                raise MaterialRefusal("MATERIAL_OFF")
            name, category, unit = material.name, material.category, material.unit
    return {"material_id": mid, "name": name, "category": category, "unit": unit,
            "model_no": clean_model_no(raw.get("model_no")), "qty": clean_qty(raw.get("qty"), unit)}


def merge_lines(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """같은 자재(목록 id, 없으면 이름 · 단위) + 같은 모델 번호 줄은 수량을 더해 하나로 — 처음 나온 차례를 지킨다."""
    merged: dict[tuple, dict[str, Any]] = {}
    for line in lines:
        who = ("id", line["material_id"]) if line["material_id"] is not None else ("name", line["name"].lower(), line["unit"])
        slot = (who, line["model_no"] or "")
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


def _signature(lines: list[Any], none: bool) -> tuple:
    """저장 전 · 후를 견주는 지문(바뀐 것이 없으면 이벤트도 남기지 않는다)."""
    rows = sorted((l["material_id"] or 0, l["name"], l["unit"], l["model_no"] or "", str(Decimal(str(l["qty"])).quantize(Decimal("0.1"))))
                  for l in lines)
    return (bool(none), tuple(rows))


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
    found = next(((no, entry, factory) for no, (entry, factory) in enumerate(current_factories(order.structured_data), 1)
                  if fix_ident(entry) == ident), None)
    if found is None:
        raise MaterialRefusal("DRAWING_NOT_CURRENT")
    number, entry, factory = found

    old_rows = (db.query(ProductionMaterialUse)
                .filter(ProductionMaterialUse.order_id == int(order_id), ProductionMaterialUse.drawing_ident == ident)
                .order_by(ProductionMaterialUse.id).all())
    old_by_material = {int(r.material_id): r for r in old_rows if r.material_id is not None}
    new_lines = [] if none else merge_lines([_resolve_line(db, raw, old_by_material) for raw in lines])
    old_mark = db.get(ProductionMaterialNone, (int(order_id), ident))

    before = _signature([{"material_id": r.material_id, "name": r.material_name, "unit": r.unit, "model_no": r.model_no, "qty": r.qty}
                         for r in old_rows], old_mark is not None)
    after = _signature(new_lines, none)
    now, by_id, by_name = now_utc_naive(), getattr(user, "id", None), actor_name(user)

    if before != after:
        carried = {(r.material_id, r.material_name, r.unit, r.model_no or ""): r for r in old_rows}
        for row in old_rows:
            db.delete(row)
        if old_mark is not None:
            db.delete(old_mark)
        db.flush()
        for line in new_lines:
            was = carried.get((line["material_id"], line["name"], line["unit"], line["model_no"] or ""))
            db.add(ProductionMaterialUse(
                order_id=int(order_id), drawing_ident=ident, drawing_key=entry["key"], material_id=line["material_id"],
                material_name=line["name"], category=line["category"], unit=line["unit"], model_no=line["model_no"],
                qty=line["qty"], factory=int(factory),
                created_by_user_id=was.created_by_user_id if was else by_id, created_by_name=was.created_by_name if was else by_name,
                created_at=was.created_at if was else now, updated_by_user_id=by_id, updated_by_name=by_name, updated_at=now))
        if none:
            db.add(ProductionMaterialNone(order_id=int(order_id), drawing_ident=ident, drawing_key=entry["key"], factory=int(factory),
                                          by_user_id=by_id, by_name=by_name, at=now))
        db.flush()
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


__all__ = ["SAVED_EVENT", "MAX_LINES", "merge_lines", "order_sheets", "save_sheet"]
