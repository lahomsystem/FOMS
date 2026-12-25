"""공장마다 나눈 패킹의 줄과 숫자를 읽는다. 쿼리는 하지 않는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.packing.queries.packing_load import (
    group_made,
    moved_loads,
    second_load_chosen,
    sheet_load_factory,
)
from foms.areas.packing.schemas.packing_factory import (
    _CUSTOM,
    _HW,
    _LEGACY_KEY,
    _STATE_KEYS,
    HARDWARE_LABEL,
    LAYOUT_FACTORY,
    LAYOUT_KEY,
    LOADED_KEY,
)
from foms.areas.production_base.service.factory_constants import (
    DEFAULT_FACTORY,
    FACTORIES,
    FACTORY_2,
    factory_label,
)
from foms.services.datetime_kst import parse_iso_as_utc
from foms.services.orders.drawing_confirm_partial import file_item_uids, item_ref
from foms.services.orders.drawing_factory import current_factories, has_second_factory
from foms.services.orders.drawing_transfer import clean_sheet_id
from foms.services.shipment.item_load import item_load_map


def stored_packing(sd: Any) -> Optional[dict[str, Any]]:
    """저장된 패킹. 없거나 줄 목록이 깨졌으면 None."""
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    packing = shipment.get("packing") if isinstance(shipment, dict) else None
    if isinstance(packing, dict) and isinstance(packing.get("items"), list):
        return packing
    return None


def is_factory_layout(sd: Any) -> bool:
    """패킹을 공장마다 나눠 보일 주문인지.

    2공장에서 만드는 도면이 있거나, 2공장에서 싣기로 한 도면이 있거나, 이미 공장마다 나눠 저장했으면 True 다.
    싣는 곳만 2공장이고 확정 도면이 없으면 False 다. 나누면 제품 줄이 사라지고 철물 한 줄만 남기 때문이다.
    """
    if not isinstance(sd, dict):
        return False
    if has_second_factory(sd):
        return True
    if second_load_chosen(sd) and any(f == FACTORY_2 for _k, _e, f, _m in _doc_rows(sd)):
        return True
    packing = stored_packing(sd)
    return bool(packing and packing.get(LAYOUT_KEY) == LAYOUT_FACTORY)


def _factory_of(raw: Any) -> int:
    return raw if raw in FACTORIES and not isinstance(raw, bool) else DEFAULT_FACTORY


def _line(key: str, label: str, factory: int, kind: str, row: Any, qty: Any = 1) -> dict[str, Any]:
    line = {"key": key, "label": label, "qty": qty, "checked": False, "at": None, "by_name": None, "issue": None,
            "factory": factory, "kind": kind}
    if isinstance(row, dict):
        for name in _STATE_KEYS:
            if name in row:
                line[name] = row[name]
        line["checked"] = bool(line["checked"])
    return line


def _doc_label(sd: dict[str, Any], entry: dict[str, Any], index: int, refs: dict[str, dict[str, Any]]) -> str:
    names = [str((refs.get(uid) or {}).get("product_name") or (refs.get(uid) or {}).get("name") or "").strip()
             for uid in file_item_uids(sd, entry)]
    names = [n for n in names if n]
    tail = ", ".join(names) if names else str(entry.get("filename") or "").strip()
    return f"도면 {index} {tail}".strip()


def _doc_rows(sd: Any) -> list[tuple[str, dict[str, Any], int, int]]:
    """도면 장마다 `(줄 열쇠, 도면, 싣는 공장, 만든 공장)`. 싣는 공장은 고른 상차지를 따른다."""
    sd = sd if isinstance(sd, dict) else {}
    loads, out = item_load_map(sd), []
    moved = moved_loads(sd)
    seen: dict[str, int] = {}
    for entry, made in current_factories(sd):
        factory = sheet_load_factory(sd, entry, made, loads, moved)
        sid = clean_sheet_id(entry.get("sheet_id"))
        if sid:
            seen[sid] = seen.get(sid, 0) + 1
            key = f"sheet:{sid}" if seen[sid] == 1 else f"sheet:{sid}:{seen[sid]}"
        else:
            key = f"file:{entry['key']}"
        out.append((key, entry, factory, made))
    return out


def doc_line_keys(sd: Any) -> list[tuple[str, dict[str, Any], int]]:
    """도면 장마다 `(줄 열쇠, 도면, 싣는 공장)`. 같은 시트가 두 번 오면 뒤에 `:2` 를 붙인다."""
    return [(key, entry, factory) for key, entry, factory, _made in _doc_rows(sd)]


def factory_lines(sd: Any) -> list[dict[str, Any]]:
    """공장마다 도면 · 철물 · 더한 줄 차례로 늘어놓고, 저장된 체크와 누락 신고를 얹는다."""
    sd = sd if isinstance(sd, dict) else {}
    packing = stored_packing(sd) or {}
    stored = [r for r in packing.get("items") or [] if isinstance(r, dict) and r.get("key")]
    rows = {str(r["key"]): r for r in stored}
    items = sd.get("items") if isinstance(sd.get("items"), list) else []
    refs = {item_ref(items, i): it for i, it in enumerate(items) if isinstance(it, dict)}
    docs: list[dict[str, Any]] = []
    for index, (key, entry, factory) in enumerate(doc_line_keys(sd), 1):
        docs.append(_line(key, _doc_label(sd, entry, index, refs), factory, "sheet", rows.get(key)))
    customs = [_line(str(r["key"]), str(r.get("label") or ""), _factory_of(r.get("factory")), "custom", r, r.get("qty") or 1)
               for r in stored if str(r["key"]).startswith(_CUSTOM)]
    present = [f for f in FACTORIES if any(l["factory"] == f for l in docs + customs)] or [DEFAULT_FACTORY]
    out: list[dict[str, Any]] = []
    for f in present:
        out += [l for l in docs if l["factory"] == f]
        out.append(_line(f"{_HW}{f}", HARDWARE_LABEL, f, "hardware", rows.get(f"{_HW}{f}")))
        out += [l for l in customs if l["factory"] == f]
    return out


def _loaded_alive(packing: dict[str, Any], factory: int, lines: list[dict[str, Any]], made: bool = True,
                  made_at: Any = None) -> Optional[dict[str, Any]]:
    """아직 유효한 상차 완료 기록. 없으면 None. 저장값은 고치지 않는다.

    출발 보고를 했으면 기록이 있기만 하면 된다. 그 전에는 제작이 끝나 있고, 줄이 늘지 않았고, 모든 줄이 체크돼
    있어야 한다. 기록보다 늦게 체크한 줄이 있거나 제작 완료를 다시 했으면 상차 완료도 다시 눌러야 한다.
    """
    record = (packing.get(LOADED_KEY) or {}).get(str(factory)) if isinstance(packing.get(LOADED_KEY), dict) else None
    if not isinstance(record, dict):
        return None
    if packing.get("departed_at"):
        return record
    current = {l["key"] for l in lines}
    saved = {str(k) for k in record.get("keys") or [] if isinstance(k, str)}
    if not made or not current or not current <= saved or not all(l["checked"] for l in lines):
        return None
    loaded_at = parse_iso_as_utc(record.get("at"))
    if loaded_at is not None and (parse_iso_as_utc(made_at) or loaded_at) > loaded_at:
        return None
    if loaded_at is not None and any((parse_iso_as_utc(l.get("at")) or loaded_at) > loaded_at for l in lines):
        return None
    return record


def factory_groups(sd: Any, lines: Optional[list[dict[str, Any]]] = None) -> list[dict[str, Any]]:
    """공장마다 묶은 `{factory, label, lines, checked, total, loaded, made}`.

    `loaded` 는 유효한 상차 완료 기록(없으면 None), `made` 는 그 묶음의 제작이 끝났는지다.
    """
    lines = factory_lines(sd) if lines is None else lines
    packing = stored_packing(sd) or {}
    made_by = {key: made for key, _e, _f, made in _doc_rows(sd)}  # 제작이 끝났는지는 싣는 곳이 아니라 만든 공장으로 본다
    groups = []
    for f in FACTORIES:
        own = [l for l in lines if l["factory"] == f]
        if not own:
            continue
        made, made_at = group_made(sd, f, [made_by[l["key"]] for l in own if l["key"] in made_by])
        record = _loaded_alive(packing, f, own, made, made_at)
        groups.append({"factory": f, "label": factory_label(f), "lines": own,
                       "checked": sum(1 for l in own if l["checked"]), "total": len(own),
                       "loaded": {"at": record.get("at"), "by_name": record.get("by_name")} if record else None,
                       "made": made})
    return groups


def legacy_count(sd: Any) -> int:
    """제품마다 나눠 체크하던 때의 줄 가운데 공장 꼴 목록에 없는 것의 수. 출발 보고 전에만 화면이 알려 준다."""
    packing = stored_packing(sd) or {}
    if packing.get("departed_at"):
        return 0
    return sum(1 for r in packing.get("items") or []
               if isinstance(r, dict) and _LEGACY_KEY.match(str(r.get("key") or "")) and (r.get("checked") or r.get("issue")))


def factory_payload(sd: Any, user_factories: tuple[int, ...]) -> dict[str, Any]:
    """화면에 보낼 자료. 1공장뿐인 주문의 칸에 공장 묶음 칸을 더한 것이다."""
    lines = factory_lines(sd)
    groups = factory_groups(sd, lines)
    packing = stored_packing(sd)
    can = [g["factory"] for g in groups if g["factory"] in user_factories]
    return {
        "items": lines,
        "checked_count": sum(1 for l in lines if l["checked"]),
        "issues_count": sum(1 for l in lines if l.get("issue")),
        "total": len(lines),
        "persisted": packing is not None,
        "departed_at": (packing or {}).get("departed_at"),
        "departed_by_name": (packing or {}).get("departed_by_name"),
        "layout": LAYOUT_FACTORY,
        "groups": [{k: g[k] for k in ("factory", "label", "checked", "total", "loaded", "made")} | {"can_check": g["factory"] in can}
                   for g in groups],
        "can_check": can,
        "legacy_count": legacy_count(sd),
    }
