"""시공팀 폰 현장 도면 — 그날 내가 하는 품목 도면만(사장님 2026-12-14 "도면이 오늘 강민수가 작업하는것만 보이게").

도면 한 장 → 품목: 전달본의 ``item_uids`` 또는 마법사 시트 ``product_index``(``file_item_uids`` — 부분 확정 · 공장 칩과 같은 길).
품목 → 그날 · 사람: 품목 시공일(``visible_items_for_dates``)과 품목 시공자(``day_item_names`` — 출고 목록과 같은 규칙).

안전한 쪽으로만 뺀다:
- 품목과 이어지지 않은 장(직접 올린 파일 · 품목 번호 없는 시트)은 그대로 보인다.
- 그날 내 품목이 하나도 없으면(이름이 안 맞는 계정 등) 아무것도 빼지 않는다 — 도면 0장이 되지 않게.
쿼리 없음.
"""
from __future__ import annotations

from typing import Any, Iterable

from foms.services.construction_dashboard_display import _preview_item_from_file_entry
from foms.services.erp_shipment_settings import current_separate_map
from foms.services.orders.drawing_confirm_partial import file_item_uids, item_ref
from foms.services.shipment.item_workers import day_item_names, norm_name
from foms.services.shipment_dashboard_helpers import visible_items_for_dates

__all__ = ["my_item_refs", "other_people_drawing_keys", "other_people_drawing_views"]


def _my_names(user: Any) -> set[str]:
    return {norm_name(getattr(user, key, None)) for key in ("name", "username")} - {""}


def my_item_refs(order: Any, user: Any, day: str) -> set[str]:
    """그날 내가 시공자인 품목의 참조(uid 또는 ``idx:N``) — 도면 탭과 완료 준비 "오늘 끝낸 제품"이 함께 쓴다."""
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    all_items = sd.get("items") if isinstance(sd.get("items"), list) else []
    day_items = [it for it in visible_items_for_dates(order, target_date=day) if isinstance(it, dict)]
    me = _my_names(user)
    refs: set[str] = set()
    for it, names in zip(day_items, day_item_names(sd, day_items, current_separate_map())):
        if me & {norm_name(n) for n in names}:
            idx = next((i for i, cand in enumerate(all_items) if cand is it), -1)
            if idx >= 0:
                refs.add(item_ref(all_items, idx))
    return refs


def _others(order: Any, user: Any, day: str, files: Iterable[Any]) -> list[dict[str, Any]]:
    """도면 묶음 가운데 다른 사람 품목이거나 그날이 아닌 품목에만 이어진 장."""
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    mine = my_item_refs(order, user, day)
    if not mine:
        return []
    out = []
    for entry in files:
        refs = file_item_uids(sd, entry) if isinstance(entry, dict) else ()
        if refs and not mine.intersection(refs):
            out.append(entry)
    return out


def other_people_drawing_keys(order: Any, user: Any, day: str, files: Iterable[dict[str, Any]]) -> set[str]:
    """뺄 도면의 key — :func:`other_people_drawing_views` 와 같은 판정(최종 검수 사진도 도면과 같이 가린다)."""
    return {entry["key"] for entry in _others(order, user, day, files) if entry.get("key")}


def other_people_drawing_views(order: Any, user: Any, day: str) -> set[str]:
    """뺄 도면의 크게 보기 주소 — 다른 사람 품목이거나 그날이 아닌 품목에만 이어진 장.

    Args:
        order: 현장 주문(ORM — ``structured_data`` 를 읽기만 한다).
        user: 로그인한 시공팀 사람.
        day: 현장 상세가 보고 있는 날('YYYY-MM-DD').
    """
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    files = sd.get("drawing_current_files")
    if not day or not isinstance(files, list) or not files:
        return set()
    hidden: set[str] = set()
    for entry in _others(order, user, day, files):
        preview = _preview_item_from_file_entry(entry)
        if preview and preview.get("view"):
            hidden.add(preview["view"])
    return hidden
