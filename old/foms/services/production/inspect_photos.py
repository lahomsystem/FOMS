"""최종 검수 사진 읽기 · 권한 판정(설계서 2026-12-23 최종 검수 사진).

화면 넷(태블릿 카드 · 출고 폰 · 시공 폰 · API)이 여기 한 곳에서 사진을 찾고 권한을 묻는다. 쓰기는
:mod:`foms.services.production.inspect_photo_write`.

사진은 **올릴 때의 도면 신원**(``fix_ident``)으로 묶인다. 도면이 새것으로 바뀌어도 옛 사진을 감추지 않는다 — 바뀐 도면이라도
제품은 다시 만들지 않을 수 있어서다(사장님 2026-12-23). 읽을 때 이어받은 도면(``successor_idents``)까지 따라가 지금 확정 도면에
붙인다. 도면 없이 만든 주문(주문 카드)의 사진은 나중에 도면이 올라오면 첫 도면에 붙는다. 지금 도면 어디에도 안 이어지는
사진(취소된 품목)은 화면에 나오지 않고 줄만 남는다.
"""

from __future__ import annotations

from typing import Any, Iterable, Optional

from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.files.list_thumb import list_thumb_source_key, list_thumb_url, mid_thumb_url
from foms.services.orders.drawing_factory import factory_made, hand_checked_parts, sheet_factory
from foms.services.orders.drawing_fix import fix_ident
from foms.services.production.change_tag import follow_idents, successor_idents
from foms.services.production.date_groups import date_done_map
from foms.services.production.drawing_notes_read import note_at, note_view_url
from foms.services.production.order_card import is_order_entry, order_entry
from foms.services.production.part_access import can_write_sheet, is_part_admin, writable_parts
from foms.services.production.part_constants import MARK_STATE_NONE, PART_INSPECT
from models import ProductionInspectPhoto

_ORDER_IDENT = fix_ident(order_entry())


def rows_by_order(db: Any, order_ids: Iterable[int]) -> dict[int, list[ProductionInspectPhoto]]:
    """주문들의 살아 있는 사진(올린 차례) — 쿼리 한 번. 사진이 없는 주문은 칸이 없다."""
    ids = sorted({int(i) for i in order_ids})
    out: dict[int, list[ProductionInspectPhoto]] = {}
    if not ids:
        return out
    query = (db.query(ProductionInspectPhoto)
             .filter(ProductionInspectPhoto.order_id.in_(ids), ProductionInspectPhoto.deleted_at.is_(None))
             .order_by(ProductionInspectPhoto.id))
    for row in query:
        out.setdefault(int(row.order_id), []).append(row)
    return out


def current_entries(sd: Any) -> list[dict[str, Any]]:
    """지금 확정 도면들 — 한 장도 없으면 주문 카드 한 장."""
    return resolve_final_drawing_files(sd or {}) or [order_entry()]


def rows_by_key(sd: Any, rows: Iterable[ProductionInspectPhoto]) -> dict[str, list[ProductionInspectPhoto]]:
    """사진들을 지금 확정 도면 key 별로 나눈다(이어받은 도면까지 따라감). 쿼리 0."""
    rows = list(rows)
    if not rows:
        return {}
    entries = current_entries(sd)
    keys = {fix_ident(entry): entry["key"] for entry in entries}
    keys.setdefault(_ORDER_IDENT, entries[0]["key"])
    moved = successor_idents(sd)
    out: dict[str, list[ProductionInspectPhoto]] = {}
    for row in rows:
        chain = follow_idents([row.drawing_ident], moved)  # 그 도면이 아직 있으면 그대로, 없으면 이어받은 도면
        key = next((keys[ident] for ident in chain if ident in keys), None)
        if key is not None:
            out.setdefault(key, []).append(row)
    return out


def photo_view(row: ProductionInspectPhoto) -> dict[str, Any]:
    """화면에 넘길 사진 한 장 — 원본 · 작은 그림 주소와 올린 사람 · 때."""
    full = note_view_url(row.storage_key)
    return {"id": int(row.id), "url": full, "thumb": list_thumb_url(row.storage_key) or full,
            "mid": mid_thumb_url(row.storage_key) or full, "by": row.created_by_name or "", "at": note_at(row.created_at)}


def views_by_key(sd: Any, rows: Iterable[ProductionInspectPhoto]) -> dict[str, list[dict[str, Any]]]:
    """지금 확정 도면 key → 사진 목록(:func:`photo_view`)."""
    return {key: [photo_view(row) for row in found] for key, found in rows_by_key(sd, rows).items()}


def drawing_groups(sd: Any, rows: Iterable[ProductionInspectPhoto], hidden_keys: Iterable[str] = ()) -> list[dict[str, Any]]:
    """시공기사 화면용 — 사진이 있는 도면만 도면 차례로 ``{key, label, photos, by, at}``(이름 · 때는 마지막 사진 것).

    ``hidden_keys`` = 이 사람에게 가리는 도면(남이 맡은 도면) — 그 도면의 사진도 같이 가린다. ``label`` 은
    ``도면 1/2``(번호는 가리기 전 차례 그대로)이고, 도면 없이 만든 주문은 ``도면 없음`` 이다.
    """
    found = views_by_key(sd, rows)
    if not found:
        return []
    entries, hidden = current_entries(sd), set(hidden_keys)
    out = []
    for number, entry in enumerate(entries, 1):
        photos = found.get(entry["key"])
        if photos and entry["key"] not in hidden:
            label = "도면 없음" if is_order_entry(entry) else f"도면 {number}/{len(entries)}"
            out.append({"key": entry["key"], "label": label, "photos": photos, "by": photos[-1]["by"], "at": photos[-1]["at"]})
    return out


def sheet_made(sd: Any, key: str, factory: int) -> bool:
    """그 도면이 제작 완료까지 끝났는지 — 그 공장 완료, 또는 나눠 시공하는 주문에서 그 도면이 든 날짜의 완료."""
    if factory_made(sd, factory):
        return True
    return any(key in (done.get("keys") or ()) for done in date_done_map(sd).values() if done)


def inspect_started(sd: Any, key: str, marks: Iterable[Any]) -> bool:
    """그 도면 검수를 시작했는지(끝낸 것 · 공정 칸을 손으로 체크한 것 포함)."""
    marks = list(marks)
    if any(m.drawing_key == key and m.part == PART_INSPECT and m.state != MARK_STATE_NONE for m in marks):
        return True
    return PART_INSPECT in hand_checked_parts(sd, marks)


def is_inspector(user: Any, factory: int) -> bool:
    """그 공장 도면의 검수 담당 · 반장 · 관리자인지."""
    return PART_INSPECT in writable_parts(user) and can_write_sheet(user, factory)


def can_remove(user: Any, sd: Any, key: str, factory: int, *, in_production: bool) -> bool:
    """사진을 지울 수 있는지 — 제작 완료 전엔 검수 담당 · 반장 · 관리자, 뒤에는 관리자만(사장님 2026-12-23)."""
    if is_part_admin(user):
        return True
    return in_production and not sheet_made(sd, key, factory) and is_inspector(user, factory)


def can_add(user: Any, sd: Any, entry: dict[str, Any], marks: Iterable[Any], *, in_production: bool) -> bool:
    """사진을 올릴 수 있는지 — 검수를 시작한 뒤부터 제작 완료 전까지, 검수 담당 · 반장 · 관리자."""
    factory = sheet_factory(sd, entry)
    return (in_production and not sheet_made(sd, entry["key"], factory) and is_inspector(user, factory)
            and inspect_started(sd, entry["key"], marks))


def find_row(db: Any, photo_id: int) -> Optional[ProductionInspectPhoto]:
    """살아 있는 사진 한 장(지웠거나 없으면 None)."""
    return (db.query(ProductionInspectPhoto)
            .filter(ProductionInspectPhoto.id == photo_id, ProductionInspectPhoto.deleted_at.is_(None))
            .populate_existing().first())


def find_upload(db: Any, order_id: int, user_id: int, token: str) -> Optional[ProductionInspectPhoto]:
    """이 사람이 같은 올리기 번호로 이미 저장한 사진(답만 끊겨 다시 누른 때). 없으면 None."""
    if not token:
        return None
    return (db.query(ProductionInspectPhoto)
            .filter(ProductionInspectPhoto.order_id == order_id, ProductionInspectPhoto.upload_token == token,
                    ProductionInspectPhoto.created_by_user_id == user_id)
            .populate_existing().first())


def is_inspect_photo_key(db: Any, key: str) -> bool:
    """저장 key 가 최종 검수 사진(지운 것 · 작은 그림 포함)의 파일인지."""
    source = list_thumb_source_key(key) or key
    return db.query(ProductionInspectPhoto.id).filter(ProductionInspectPhoto.storage_key == source).first() is not None


__all__ = [
    "can_add",
    "can_remove",
    "current_entries",
    "drawing_groups",
    "find_row",
    "find_upload",
    "inspect_started",
    "is_inspect_photo_key",
    "is_inspector",
    "photo_view",
    "rows_by_key",
    "rows_by_order",
    "sheet_made",
    "views_by_key",
]
