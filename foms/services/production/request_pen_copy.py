"""공장 [도면 수정 요청] 에 내 펜 기록 붙이기 — 검사와 그림 복사(설계서 2026-12-19 태블릿 펜 최종 도면 · 사람별 생산 기록 §5-3 · §9 4단계).

몸 ``pen_note: {note_id}`` 가 오면 :func:`check_pen_note` 가 그 기록 줄이 (1) 내 것인지(403 ``PEN_FORBIDDEN``) (2) 요청에 고른 도면 장의
것인지(400 ``BAD_REQUEST``) (3) 합친 그림이 살아 있는지(409 ``NOTE_CHANGED``) 를 이 차례로 본다. 통과하면 :func:`copy_note_picture` 가
그 순간의 합친 그림을 ``orders/<id>/drawing_gateway/revisions`` 로 **복사**한다 — 생산이 기록을 다시 저장하면 앞 그림은 지운 표시가
되기 때문에, 요청에는 보낸 그 순간의 그림이 얼어 있어야 한다. 복사한 그림은 요청 줄에 사진(3장 한도)과 따로 ``pen`` 칸으로 싣는다
(:func:`pen_row`)::

    pen: {key, filename, by, at, drawing_no}

글은 생산 쪽 펜 기록 저장이 이미 쓰는 글(``drawing_note_write.MESSAGES``)을 그대로 쓴다(설계서 §6-5 "지금 생산 쪽 글이 있으면 그 글").
저장소는 인자로 받는다(부르는 쪽이 ``get_storage()`` 를 넘긴다). 한 요청이 올린 복사본은 요청이 되감기면 :func:`discard_copy` 로 지운다.
"""

from __future__ import annotations

import io
from typing import Any, Optional

from foms.services.orders.drawing_fix_requests import RequestRefusal
from foms.services.orders.drawing_revision_files import normalize_revision_files
from foms.services.error_logging import log_handled_exception
from foms.services.production import pen_record
from foms.services.production.drawing_note_write import MESSAGES
from models import OrderAttachment, ProductionDrawingNote

BAD_REQUEST = "BAD_REQUEST"
PEN_FORBIDDEN = "PEN_FORBIDDEN"
NOTE_CHANGED = "NOTE_CHANGED"
SAVE_FAILED = "SAVE_FAILED"
_SAVE_FAILED_TEXT = "저장하지 못했어요. 잠시 뒤 다시 해 주세요."
_NAME_DROP = '/\\:*?"<>|'


def _refuse(status: int, code: str) -> RequestRefusal:
    return RequestRefusal(status, code, MESSAGES.get(code) or _SAVE_FAILED_TEXT)


def parse_note_id(body: Any) -> Optional[int]:
    """몸의 ``pen_note`` → 기록 줄 번호. 칸이 없거나 ``null`` 이면 None(펜 없는 요청 — 지금과 같다), 모양이 틀리면 400 ``BAD_REQUEST``."""
    raw = body.get("pen_note") if isinstance(body, dict) else None
    if raw is None:
        return None
    note_id = raw.get("note_id") if isinstance(raw, dict) else None
    if not isinstance(note_id, int) or isinstance(note_id, bool) or note_id <= 0:
        raise _refuse(400, BAD_REQUEST)
    return note_id


def check_pen_note(db: Any, order_id: int, user: Any, note_id: int,
                   entries: list[dict[str, Any]]) -> tuple[ProductionDrawingNote, OrderAttachment]:
    """붙일 기록 줄과 그 합친 그림 첨부를 검사해 돌려준다(§5-3 차례).

    Args:
        db: 세션. order_id: 요청 주문. user: 누른 사람. note_id: ``pen_note.note_id``. entries: 요청에 고른 확정 도면 항목(``key`` 를 가짐).

    Raises:
        RequestRefusal: 펜 기록 스위치가 꺼졌거나 쓰기 문(:func:`~foms.services.production.pen_record.can_write`)을 못 지나면
            403 ``PEN_FORBIDDEN``(기록 줄은 보지 않는다) · 없는 줄 · 다른 주문 줄 400 ``BAD_REQUEST``(있는지 없는지 알려 주지 않는다) ·
            남의 줄 403 ``PEN_FORBIDDEN`` · 고른 도면 밖 400 ``BAD_REQUEST`` · 그림이 지워졌거나 없음 409 ``NOTE_CHANGED``.
    """
    if not pen_record.can_write(user):  # 스위치 꺼짐 · '펜 기록 쓰기' 칸 꺼짐 — 펜 저장 API 와 같은 문
        raise _refuse(403, PEN_FORBIDDEN)
    row = db.get(ProductionDrawingNote, note_id)
    if row is None or int(row.order_id) != int(order_id):
        raise _refuse(400, BAD_REQUEST)
    if row.owner_user_id is None or int(row.owner_user_id) != int(user.id):
        raise _refuse(403, PEN_FORBIDDEN)
    if row.drawing_key not in {entry.get("key") for entry in entries}:
        raise _refuse(400, BAD_REQUEST)
    picture = db.get(OrderAttachment, row.attachment_id) if row.attachment_id else None
    if picture is None or picture.deleted_at is not None or not picture.storage_key:
        raise _refuse(409, NOTE_CHANGED)
    return row, picture


def copy_name(number: Optional[int], name: Optional[str]) -> str:
    """요청 카드에 보일 복사본 이름 ``도면{n}_펜기록_{이름}.png``(이름이 없으면 이름 칸 없이)."""
    who = "".join(ch for ch in str(name or "").strip() if ch not in _NAME_DROP)[:40]
    head = f"도면{number}_펜기록" if number else "펜기록"
    return f"{head}_{who}.png" if who else f"{head}.png"


def copy_note_picture(storage: Any, order_id: int, row: ProductionDrawingNote, picture: OrderAttachment, *,
                      by_name: str, at: str) -> dict[str, Any]:
    """합친 그림을 요청 그림 자리로 복사하고 요청 줄 ``pen`` 값을 돌려준다.

    Raises:
        RequestRefusal: 원본이 읽히지 않으면 409 ``NOTE_CHANGED``, 올리기 · 경로 검사가 실패하면 500 ``SAVE_FAILED``.
    """
    data = storage.read_file_bytes(picture.storage_key)
    if not data:
        raise _refuse(409, NOTE_CHANGED)
    # 저장 key 에는 한글이 안 들어가게 영문 이름으로 올리고, 카드에 보일 이름은 요청 줄에 따로 적는다.
    saved = storage.upload_file(io.BytesIO(data), f"drawing{row.drawing_no or 0}_pen_request.png",
                                f"orders/{order_id}/drawing_gateway/revisions")
    key = saved.get("key") if isinstance(saved, dict) and saved.get("success") else None
    if not key:
        raise _refuse(500, SAVE_FAILED)
    who = row.owner_name or by_name
    name = copy_name(row.drawing_no, who)
    rows, rejects = normalize_revision_files(order_id, [{"key": key, "filename": name}])
    if rejects:
        storage.delete_file(key)
        raise _refuse(500, SAVE_FAILED)
    return {"key": rows[0]["key"], "filename": rows[0]["filename"], "by": who, "at": at,
            "drawing_no": int(row.drawing_no) if row.drawing_no else None}


def discard_copy(storage: Any, pen: Optional[dict[str, Any]]) -> None:
    """되감긴 요청이 올린 복사본을 바로 지운다(요청 줄이 없으니 고아 — 실패해도 응답에는 영향 없음)."""
    key = pen.get("key") if isinstance(pen, dict) else None
    if key:
        try:
            storage.delete_file(key)
        except Exception:  # noqa: BLE001 — 지우기 실패가 사용자 응답을 바꾸지 않는다(남은 고아 파일은 로그로 찾는다)
            log_handled_exception(f"request_pen_copy.discard_copy key={key}")


__all__ = ["BAD_REQUEST", "NOTE_CHANGED", "PEN_FORBIDDEN", "check_pen_note", "copy_name", "copy_note_picture", "discard_copy",
           "parse_note_id"]
