"""도면 위에 펜으로 쓴 기록을 읽어 카드 · 작업 시트 · 주문 첨부 목록에 싣는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from foms.areas.production_base.service import pen_record
from foms.core.clock import md_hm
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files, superseded_drawing_keys
from models import OrderAttachment, ProductionDrawingNote

#: 도면이 바뀌기 전에 쓴 기록 그림에 주문 첨부 목록이 붙이는 글.
OLD_LABEL = "생산 · 바뀌기 전"
PRODUCTION_CATEGORY = "production"
NoteIndex = dict[int, list[Any]]


def note_view_url(storage_key: Optional[str]) -> str:
    """도면과 기록을 합친 그림의 주소. key 가 없으면 빈 글."""
    key = str(storage_key or "").strip()
    return f"/api/files/view/{key}" if key else ""


def note_at(value: Any) -> str:
    """저장 시각(UTC naive)을 한국 시각 'M/D HH:MM' 으로. 없으면 빈 글."""
    if not isinstance(value, datetime.datetime):
        return ""
    return md_hm(value)


def note_view(head: Any) -> dict[str, Any]:
    """기록 하나를 ``{id, owner_id, version, by, at, view_url}`` 로. ``by`` 는 기록 주인, ``id`` 는 수정 요청이 가리키는 번호다."""
    owner = getattr(head, "owner_user_id", None)
    return {"id": int(head.id), "owner_id": int(owner) if owner is not None else None, "version": int(head.version),
            "by": getattr(head, "owner_name", None) or head.updated_by_name or "", "at": note_at(head.updated_at),
            "view_url": note_view_url(getattr(head, "storage_key", None))}


def _latest_first(head: Any) -> tuple[datetime.datetime, int]:
    return head.updated_at or datetime.datetime.min, int(head.id)


def fetch_note_heads(db: Any, order_ids: Iterable[int]) -> list[Any]:
    """그 주문들의 기록 머리와 합친 그림 key 를 쿼리 한 번으로 읽는다. 무거운 ``objects`` 는 읽지 않는다.

    첨부는 바깥 잇기라 그림이 지워져도 기록 줄은 남는다(``storage_key`` 가 None).
    """
    ids = sorted({int(i) for i in order_ids})
    if not ids:
        return []
    note = ProductionDrawingNote
    return (
        db.query(note.id, note.order_id, note.drawing_key, note.sheet_id, note.drawing_no, note.version,
                 note.attachment_id, note.updated_by_name, note.updated_at, note.owner_user_id, note.owner_name,
                 OrderAttachment.storage_key)
        .outerjoin(OrderAttachment, OrderAttachment.id == note.attachment_id)
        .filter(note.order_id.in_(ids))
        .all()
    )


def index_notes(heads: Iterable[Any]) -> NoteIndex:
    """기록 머리를 ``{주문 id: [머리…]}`` 로 묶는다."""
    out: NoteIndex = {}
    for head in heads:
        out.setdefault(int(head.order_id), []).append(head)
    return out


def board_notes(db: Any, files: dict[int, list[dict[str, Any]]]) -> Optional[NoteIndex]:
    """작업판에 실을 기록 사전. 기능이 꺼졌으면 None, 켜졌으면 확정 도면이 있는 주문만 한 번에 읽는다."""
    if not pen_record.enabled():
        return None
    return index_notes(fetch_note_heads(db, (oid for oid, entries in files.items() if entries)))


def _earlier_keys(key: str, successors: dict[str, str]) -> set[str]:
    """이 도면이 이어받은 앞 도면들의 key. 여러 번 바뀌었으면 끝까지 거슬러 올라간다."""
    found: set[str] = set()
    while (key := successors.get(key, "")) and key not in found:
        found.add(key)
    return found


def replaced_drawing(structured_data: Any, key: str) -> Optional[tuple[int, dict[str, str]]]:
    """이 주문의 확정 도면이었다가 바뀐 도면이면 ``(그때 도면 번호, 그때 도면)``. 아니면 None.

    번호는 바뀌기 바로 전 목록에서 세고, 그 목록이 없으면 그 도면을 넘긴 목록에서 센다.
    """
    if key not in superseded_drawing_keys(structured_data):
        return None
    history = [row for row in structured_data.get("drawing_transfer_history") or [] if isinstance(row, dict)]
    lists = [row.get(field) for field in ("previous_current_files", "files") for row in reversed(history)]
    return next(((number, entry) for files in lists
                 for number, entry in enumerate(resolve_final_drawing_files({"drawing_current_files": files}), 1)
                 if entry["key"] == key), None)


def _is_old_twin(head: Any, entry: dict[str, Any], number: int, current_keys: set[str], successors: dict[str, str]) -> bool:
    """바뀌기 전 도면의 기록인지. 지금 확정 도면에 없는 key 가운데, 이어받은 파일이거나 같은 시트의 것이다.

    둘 다 적혀 있지 않은 도면만 도면 번호로 짝을 찾는다. 이어받은 표가 있으면 번호가 바뀌어도 그 표를 믿는다.
    """
    if str(head.drawing_key) in current_keys:
        return False
    before = _earlier_keys(str(entry.get("key") or ""), successors)
    if str(head.drawing_key) in before:
        return True
    sheet = str(entry.get("sheet_id") or "")
    if sheet:
        return str(head.sheet_id or "") == sheet
    if before or str(head.drawing_key) in successors.values():
        return False
    return head.drawing_no is not None and int(head.drawing_no) == number


def note_fields(index: Optional[NoteIndex], order_id: int, entry: dict[str, Any], number: int,
                current_keys: set[str], viewer_id: Optional[int] = None,
                successors: Optional[dict[str, str]] = None) -> dict[str, Any]:
    """도면 한 장의 ``{note, notes, note_old, old_notes}`` 를 읽어 둔 사전에서 뽑는다.

    ``note`` 는 처음 보일 기록으로, 보는 사람(``viewer_id``)의 기록이 있으면 그것이고 없으면 가장 최근 것이다.
    ``notes`` 는 늦게 저장한 순이다. ``old_notes`` 는 도면이 바뀌기 전에 쓴 기록이고 지금 기록이 있어도 싣는다. 기능이 꺼졌으면(``index`` 가 None) ``notes`` 를 싣지 않는다.
    """
    if index is None:
        return {"note": None, "note_old": False}
    heads = index.get(int(order_id), [])
    key = str(entry.get("key") or "")
    mine = sorted((h for h in heads if str(h.drawing_key) == key), key=_latest_first, reverse=True)
    old = sorted((h for h in heads if _is_old_twin(h, entry, number, current_keys, successors or {})), key=_latest_first, reverse=True)
    old_notes = [note_view(h) for h in old]
    if mine:
        notes = [note_view(h) for h in mine]
        own = next((n for n in notes if viewer_id is not None and n["owner_id"] == int(viewer_id)), None)
        return {"note": own or notes[0], "notes": notes, "note_old": False, "old_notes": old_notes}
    return {"note": None, "notes": [], "note_old": bool(old), "old_notes": old_notes}


def card_note(ctx: dict[str, Any], order_id: int, entry: dict[str, Any], number: int,
              successors: Optional[dict[str, str]] = None) -> dict[str, Any]:
    """작업판 카드 한 장의 ``note`` · ``notes`` · ``note_old``."""
    return note_fields(ctx.get("notes"), order_id, entry, number, ctx["current_keys"].get(int(order_id), set()),
                       ctx.get("user_id"), successors)


def pen_config(user: Any) -> dict[str, Any]:
    """작업판 설정에 펼칠 펜 칸 ``{"pen": {on, can_write, first}}``. 기능이 꺼졌으면 빈 dict."""
    if not pen_record.enabled():
        return {}
    return {"pen": {"on": True, "can_write": pen_record.can_write(user), "first": pen_record.sees_note_first(user)}}


def attach_sheet_notes(db: Any, order: Any, user: Any, items: list[dict[str, Any]]) -> None:
    """작업 시트의 도면마다 ``note`` · ``notes`` 를 제자리에서 단다. 먼저 보기를 켠 사람은 큰 그림도 기록이 합쳐진 것으로 바꾼다.

    기능이 꺼졌으면 ``note`` 를 None 으로만 싣고 쿼리하지 않는다.
    """
    for item in items:
        item["note"] = None
    if not pen_record.enabled() or not items:
        return
    files = resolve_final_drawing_files(order.structured_data or {})
    numbers = {entry["key"]: (n, entry) for n, entry in enumerate(files, 1)}
    index = index_notes(fetch_note_heads(db, [order.id]))
    current = set(numbers)
    first = pen_record.sees_note_first(user)
    viewer = getattr(user, "id", None)
    for item in items:
        number, entry = numbers.get(str(item.get("key") or ""), (0, {"key": item.get("key")}))
        fields = note_fields(index, int(order.id), entry, number, current, viewer)
        item["note"], item["notes"] = fields["note"], fields["notes"]
        if first and fields["note"] and fields["note"]["view_url"]:
            item["view"] = fields["note"]["view_url"]


def annotate_production_old(db: Any, order: Any, attachments: list[Any], items: list[dict[str, Any]]) -> None:
    """주문 첨부 목록에서, 지금 확정 도면에 없는 도면의 기록 그림에 '생산 · 바뀌기 전'을 붙인다.

    기능이 켜졌고 '생산' 분류 그림이 있을 때만 기록을 한 번 읽는다.
    """
    if not pen_record.enabled():
        return
    if not any(str(getattr(a, "category", "") or "").strip().lower() == PRODUCTION_CATEGORY for a in attachments):
        return
    current = {entry["key"] for entry in resolve_final_drawing_files(getattr(order, "structured_data", None) or {})}
    old_ids = {int(h.attachment_id) for h in fetch_note_heads(db, [order.id])
               if h.attachment_id is not None and str(h.drawing_key) not in current}
    for attachment, item in zip(attachments, items):
        if getattr(attachment, "id", None) in old_ids:
            item["production_old"] = True
            item["production_label"] = OLD_LABEL


__all__ = [
    "OLD_LABEL",
    "annotate_production_old",
    "attach_sheet_notes",
    "board_notes",
    "card_note",
    "fetch_note_heads",
    "index_notes",
    "note_at",
    "note_fields",
    "note_view",
    "note_view_url",
    "pen_config",
    "replaced_drawing",
]
