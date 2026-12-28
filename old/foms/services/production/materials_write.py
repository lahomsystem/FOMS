"""생산 도면별 자재 입력 — 한 주문의 도면 장 목록 읽기 · 한 장 통째 저장(설계서 2026-12-17 §3-2 · §4 · §9).

저장 한 tx: 쓰기 문(:func:`~foms.services.production.write_access.can_write_production`, 403) → 주문 줄 잠금(``FOR UPDATE`` — 같은 주문의
저장을 줄 세운다) → 살아 있는 ERP 주문 · 읽기 범위(아니면 404) → ident 가 지금 확정 도면에 있는 장(아니면 409 ``DRAWING_NOT_CURRENT``) →
줄 검사 · 같은 자재 + 같은 모델 번호 합치기 → 그 장의 옛 줄 · 표지를 지우고 새 줄(또는 "자재 없음" 표지)을 넣기 → 바뀐 것이 있으면
주문 이벤트 ``PRODUCTION_MATERIAL_SAVED`` + 감사 한 줄. 커밋은 API 가 한다. 주문 ``structured_data`` 는 건드리지 않는다.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import or_

from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.drawing_factory import current_factories
from foms.services.orders.drawing_fix import fix_ident
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.orders.revision import lock_order_row
from foms.services.production.date_groups import order_date_groups
from foms.services.production.home_access import can_view_production_home
from foms.services.production.materials_label import sheet_labels
from foms.services.production.materials import (
    MaterialRefusal,
    card_summary,
    day_progress,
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


def _resolve_line(raw: Any, old: dict[int, ProductionMaterialUse],
                  by_id: dict[int, ProductionMaterial], by_name: dict[str, ProductionMaterial]) -> dict[str, Any]:
    """줄 하나 → ``{material_id, name, category, unit, model_no, qty}``.

    ``material_id`` 가 있으면 목록의 자재를 따른다. 이 장에 이미 같은 자재가 있으면 그 줄의 이름 · 종류 · 단위 스냅샷을 그대로 쓴다
    (목록을 고쳐도 옛 기록은 그대로 — 설계서 §1 스냅샷 원칙). 꺼 둔 자재를 새로 넣는 것은 거절. ``material_id`` 가 없으면 이름 · 단위를 직접 받되,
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
    by_id, by_name = ({}, {}) if none else _catalog(db, lines, old_by_material)
    new_lines = [] if none else merge_lines([_resolve_line(raw, old_by_material, by_id, by_name) for raw in lines])
    old_mark = db.get(ProductionMaterialNone, (int(order_id), ident))

    before = _signature([{"material_id": r.material_id, "name": r.material_name, "unit": r.unit, "model_no": r.model_no, "qty": r.qty}
                         for r in old_rows], old_mark is not None,
                        {r.drawing_key for r in old_rows} | ({old_mark.drawing_key} if old_mark is not None else set()))
    after = _signature(new_lines, none, {entry["key"]} if (new_lines or none) else ())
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
