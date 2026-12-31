"""도면이 어느 제품 것인지 묻고, 고른 답을 확인해 도면 줄에 적는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service.date_groups import split_day_items
from foms.services.orders.drawing_confirm_partial import file_item_uids
from foms.services.orders.drawing_fix_transfer import refusal
from foms.services.orders.drawing_item_keep import fixed_refs
from foms.services.orders.drawing_transfer_plan import is_manual_file

__all__ = ["check_item_links", "item_link_view", "write_item_links"]
PICK_ITEM = "PICK_ITEM"
PICK_ITEM_MESSAGE = "제품마다 시공일이 다른 주문이에요. 올린 도면마다 어느 제품 도면인지 골라 주세요."
ITEM_CHANGED = "ITEM_CHANGED"
ITEM_CHANGED_MESSAGE = "그사이 주문의 제품이 바뀌었어요. 화면을 새로고침한 뒤 제품을 다시 골라 주세요."
_WEEKDAY_KO = "월화수목금토일"


def _day_text(day: str) -> str:
    """``YYYY-MM-DD`` 를 ``12/28(월)`` 꼴로 바꾼다. 날짜로 못 읽으면 받은 글 그대로."""
    try:
        d = datetime.date.fromisoformat(day)
    except ValueError:
        return day
    return f"{d.month}/{d.day}({_WEEKDAY_KO[d.weekday()]})"


def _key(entry: Any) -> str:
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


def item_link_view(order: Any, sd: Any) -> Optional[dict[str, Any]]:
    """전달 창이 읽는 값 ``{items: [{ref, name, day}], files: {도면 key: [제품 참조]}}``. 물을 것이 없는 주문이면 None."""
    by_day = split_day_items(order, sd)
    if not by_day:
        return None
    lines = sorted(((line, day) for day, day_lines in by_day.items() for line in day_lines), key=lambda x: x[0].index)
    ref_of = {**{line.ref: line.ref for line, _ in lines}, **{line.uid: line.ref for line, _ in lines if line.uid}}
    files = {}
    for entry in sd.get("drawing_current_files") or []:
        if _key(entry):
            files[_key(entry)] = [ref_of[u] for u in file_item_uids(sd, entry) if u in ref_of]
    return {"items": [{"ref": line.ref, "name": line.name, "day": _day_text(day)} for line, day in lines], "files": files}


def check_item_links(order: Any, sd: Any, raw: Any, *, new_files: Iterable[dict[str, Any]],
                     updated_files: Iterable[Any]) -> tuple[Optional[tuple[dict[str, Any], int]], dict[str, list[str]]]:
    """받은 고름을 쓰기 전에 확인하고 ``(거절 또는 None, {도면 key: [제품 참조]})`` 를 준다.

    ``raw`` 가 dict 가 아니면 묻지 않는 길(태블릿 시트 보내기 등)이라 지나간다. 직접 올린 파일은 꼭 골라야 하고,
    ``updated_files`` 에 없는 key 의 고름은 버린다.
    """
    view = item_link_view(order, sd) if isinstance(raw, dict) else None
    if view is None:
        return None, {}
    known = {item["ref"] for item in view["items"]}
    kept = {_key(f) for f in updated_files}
    links: dict[str, list[str]] = {}
    for key, refs in raw.items():
        picked = list(dict.fromkeys(r for r in refs if isinstance(r, str) and r)) if isinstance(refs, list) else []
        if key not in kept or not picked:
            continue
        if not set(picked) <= known:
            return refusal(400, ITEM_CHANGED, ITEM_CHANGED_MESSAGE), {}
        links[key] = picked
    for entry in new_files:
        key = _key(entry)
        if key in kept and key not in view["files"] and is_manual_file(entry) and key not in links:
            return refusal(400, PICK_ITEM, PICK_ITEM_MESSAGE), {}
    return None, links


def write_item_links(sd: dict[str, Any], links: dict[str, list[str]]) -> None:
    """고른 제품을 도면 줄의 ``item_uids`` 에 적는다. 전달 이력의 옛 목록이 같은 dict 를 함께 쓰므로 새 dict 로 바꿔 끼운다."""
    if links:
        links = {key: fixed_refs(sd, refs) for key, refs in links.items()}
        sd["drawing_current_files"] = [
            {**f, "item_uids": links[_key(f)]} if _key(f) in links else f
            for f in sd.get("drawing_current_files") or []
        ]
