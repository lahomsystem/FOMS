"""기사님 휴대폰과 도면팀 화면에 보일 체크리스트를 만든다. 이미 읽은 주문 문서만 쓰고 조회하지 않는다."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Any, Optional

from foms.services.install_checklist.schemas import check_key
from foms.services.install_checklist.access import enabled
from foms.services.install_checklist.publish import read_list
from foms.core.order_doc import read_doc
from foms.services.construction.my_drawings import other_people_drawing_views
from foms.services.construction_dashboard_display import _is_drawing_file_entry, _preview_item_from_file_entry
from foms.services.erp_permissions import can_act_construction


def is_same_picture(entry: dict[str, Any], sheet: dict[str, Any]) -> bool:
    """전달한 도면이 체크리스트를 올릴 때의 그림과 같은지. 다르면 번호의 자리가 어긋날 수 있다."""
    return bool(sheet.get("sig")) and entry.get("sig") == sheet["sig"]


def _shown_drawings(sd: dict[str, Any], hidden: set[str]) -> Iterator[tuple[dict[str, Any], str]]:
    """현장 상세의 도면 탭과 같은 차례로 (도면, 크게 보는 주소)를 낸다."""
    seen = set(hidden)
    for entry in sd.get("drawing_current_files") or []:
        item = _preview_item_from_file_entry(entry) if _is_drawing_file_entry(entry) else None
        if item and item["view"] not in seen:
            seen.add(item["view"])
            yield entry, item["view"]


def _rows(sheet_id: str, sheet: dict[str, Any], checks: dict[str, Any], with_place: bool) -> list[dict[str, Any]]:
    out = []
    for number, row in enumerate(sheet["items"], 1):
        shown = {"id": row["id"], "no": number, "text": row["text"], "changed": bool(row.get("changed")),
                 "done": check_key(sheet_id, row["id"]) in checks}
        if with_place and "x" in row:
            shown.update(x=row["x"], y=row["y"])
        out.append(shown)
    return out


def phone_list(order: Any, user: Any, day: str) -> Optional[dict[str, Any]]:
    """기사님 휴대폰에 보일 한 집의 체크리스트. 전달한 도면이 있는 시트만 담고, 없으면 None 이다.

    시공팀 기사님에게는 그날 맡은 품목의 도면에 적힌 것만 보인다.
    """
    sd = read_doc(order.structured_data)
    saved = read_list(sd)
    if not saved["sheets"]:
        return None
    is_crew = getattr(user, "team", None) == "CONSTRUCTION"
    hidden = other_people_drawing_views(order, user, day) if is_crew else set()
    sheets, seen = [], set()
    for number, (entry, view) in enumerate(_shown_drawings(sd, hidden), 1):
        sheet_id = entry.get("sheet_id")
        sheet = saved["sheets"].get(sheet_id)
        if sheet and sheet_id not in seen:
            seen.add(sheet_id)
            rows = _rows(sheet_id, sheet, saved["checks"], is_same_picture(entry, sheet))
            sheets.append({"id": sheet_id, "no": number, "view": view, "rows": rows})
    rows = [row for sheet in sheets for row in sheet["rows"]]
    if not rows:
        return None
    return {"order_id": order.id, "sheets": sheets, "total": len(rows), "done": sum(row["done"] for row in rows)}


def attach_lists(cards: Sequence[dict[str, Any]], orders: Sequence[Any], user: Any, day: str) -> None:
    """시공 카드마다 체크리스트를 ``checklist`` 로 붙인다. AS 로 가는 날과 재시공으로 다시 가는 날에는 붙이지 않는다."""
    if not enabled():
        return
    by_id = {order.id: order for order in orders}
    for card in cards:
        revisit = str((card.get("remake") or {}).get("visit_date") or "")[:10]
        if card.get("as_visit") or (revisit and revisit == day):
            continue
        shown = phone_list(by_id[card["id"]], user, day)
        if shown:
            card["checklist"] = {**shown, "can": can_act_construction(user) and card.get("phase") != "done"}


def desk_list(sd: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """도면팀 화면에 보일, 시트마다 기사님이 확인한 줄과 위치가 보이는지."""
    saved = read_list(sd)
    sent = {entry.get("sheet_id"): entry for entry in sd.get("drawing_current_files") or [] if isinstance(entry, dict)}
    out = {}
    for sheet_id, sheet in saved["sheets"].items():
        checks = {row["id"]: saved["checks"].get(check_key(sheet_id, row["id"])) for row in sheet["items"]}
        out[sheet_id] = {
            "done": {row["id"]: {"text": row["text"], "by": check.get("by_name") or "", "at": check.get("at") or ""}
                     for row in sheet["items"] if (check := checks[row["id"]])},
            "place_hidden": sheet_id in sent and not is_same_picture(sent[sheet_id], sheet)
            and any("x" in row for row in sheet["items"]),
        }
    return out
