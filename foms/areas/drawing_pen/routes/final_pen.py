"""확정 도면 펜의 주소."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, NamedTuple, Optional

from flask import abort, g, jsonify, request

from foms.areas.drawing_base.service.final_drawing_gate import final_drawing_progress
from foms.areas.drawing_fix.service.transfer import can_send_drawing
from foms.areas.drawing_handoff.service.transfer import perform_drawing_transfer
from foms.areas.drawing_pen.service import final_pen_save as pen
from foms.areas.drawing_pen.service.final_pen import Unauthorized, saved_state
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from foms.services.orders.revision import lock_order_row
from foms.services.production.drawing_note_write import MAX_INK_BYTES
from models import Order

logger = logging.getLogger(__name__)

#: ``payload`` 글 상한(검사 전 — 기록 원본 8MB 는 검사가 따로 잰다, 생산 펜과 같은 값). 넘으면 413.
MAX_PAYLOAD_CHARS = 12_000_000


def _ok(data: dict[str, Any]):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def _fail(status: int, code: str, message: str, warnings: Any = None):
    data = {"code": code, **({"warnings": warnings} if warnings else {})}
    return jsonify({"success": False, "data": data, "error": message}), status


def _refused(refusal: pen.FinalPenRefusal):
    return _fail(refusal.status, refusal.code, refusal.message)


def _gate(db: Any, order_id: int, *, lock: bool) -> tuple[Any, Any]:
    """스위치(꺼짐 404) → 로그인 → 주문(``lock`` 이면 행 잠금, 아니면 최신 값 읽기만) → 전달 권한. ``(사용자, 주문)``."""
    if not pen.enabled():
        abort(404)
    user = getattr(g, "current_user", None)
    if user is None:
        raise Unauthorized()
    order = lock_order_row(db, order_id) if lock else db.get(Order, order_id, populate_existing=True)
    if order is None:
        raise pen.FinalPenRefusal("NOT_FOUND")
    if not can_send_drawing(user, order):  # 최종 도면 단계는 도면팀 누구나 · 관리자
        raise pen.FinalPenRefusal("PEN_FORBIDDEN")
    return user, order


def _payload() -> dict[str, Any]:
    raw = request.form.get("payload")
    payload_file = request.files.get("payload")
    if raw is None and payload_file is not None:
        try:
            raw = payload_file.read(MAX_PAYLOAD_CHARS * 4 + 1).decode("utf-8")
        except UnicodeDecodeError:
            raise pen.FinalPenRefusal("BAD_REQUEST") from None
    if not isinstance(raw, str) or not raw:
        raise pen.FinalPenRefusal("BAD_REQUEST")
    if len(raw) > MAX_PAYLOAD_CHARS:
        raise pen.FinalPenRefusal("NOTE_TOO_LARGE")
    try:
        body = json.loads(raw)
    except ValueError:
        raise pen.FinalPenRefusal("BAD_REQUEST") from None
    if not isinstance(body, dict):
        raise pen.FinalPenRefusal("BAD_REQUEST")
    return body


def api_order_final_pen_get(order_id: int):
    """펜 화면 장 목록 · ``?key=`` 면 그 장의 전에 쓴 기록(읽기만)."""
    db = get_db()
    try:
        _user, order = _gate(db, order_id, lock=False)  # 읽기만 — 행 잠금을 쥐지 않는다
        if not pen.can_open(order):
            raise pen.FinalPenRefusal("NOT_FINAL_STEP")
        sheet_key = request.args.get("key")
        if sheet_key is not None:
            data = {"note": pen.read_note(order, pen.clean_key(sheet_key))}
        else:
            data = {"sheets": pen.sheets(order), "blocked": pen.blocked_text(order)}
    except Unauthorized:
        db.rollback()
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    except pen.FinalPenRefusal as refusal:
        db.rollback()
        return _refused(refusal)
    db.rollback()  # 읽기만 했다
    return _ok(data)


@dataclass
class _Made:
    """이 요청이 올린 것 — 거절되거나 실패하면 함께 지운다."""

    new_key: str = ""
    uploaded: list[str] = field(default_factory=list)


class _Prepared(NamedTuple):
    """행 잠금 밖에서 미리 해 둔 것 — 바꿀 장 · 그 번호 · 읽을 때의 주문 버전 · 펜 표시."""

    key: str
    number: int
    version: Any
    mark: Optional[Callable[[dict[str, Any]], None]]
    #: 전달 메모와, 직원이 알고도 보내겠다고 한 것.
    sending: dict[str, Any]


def _prepare_pictures(db: Any, order_id: int, made: _Made) -> _Prepared:
    """검사하고 합친 그림과 기록을 올린다. 올린 것은 하나씩 ``made`` 에 바로 적어 중간에 멈춰도 지울 수 있다."""
    _user, order = _gate(db, order_id, lock=False)
    body = _payload()
    key = pen.clean_key(body.get("key"))
    seen = body.get("seen_key")
    number = pen.check_sheet(order, key, seen.strip() if isinstance(seen, str) else "")
    memo = pen.fix_note(order, body)
    note = pen.clean_note(body)
    base = pen.base_of(order, key) if note is not None else key  # 다시 고친 장은 처음 원본 위에 다시 합친다
    ink_file = request.files.get("ink")
    ink = pen.read_ink(ink_file.read(MAX_INK_BYTES + 1) if ink_file is not None else b"")
    version = order.mutation_version
    db.rollback()  # 읽기 끝 — 원본 읽기 · 합치기 · 올리기(수백 ms ~ 수 초)는 행 잠금 밖에서 한다
    made.new_key = pen.store_final_picture(order_id, base, number, ink)
    made.uploaded.append(made.new_key)
    mark = None
    if note is not None:
        note_key = pen.store_note(order_id, number, made.new_key, base, note)
        made.uploaded.append(note_key)
        mark = pen.mark_pen(made.new_key, base, note_key)
    sending = {"note": memo, "ack_worked": body.get("ack_worked"), "ack_order_made": body.get("ack_order_made") is True}
    return _Prepared(key, number, version, mark, sending)


def _swap_in(db: Any, order_id: int, ready: _Prepared, new_key: str) -> tuple[Any, dict[str, Any], int]:
    """행을 잠그고 그 장 자리에 최종 도면으로 바꿔 끼운다. ``(주문, 전달 답, 상태)``."""
    user, order = _gate(db, order_id, lock=True)
    if order.mutation_version != ready.version:  # 올리는 사이 누가 이 주문을 고쳤다 — 그 위에 덮지 않는다
        raise pen.FinalPenRefusal("NOTE_CHANGED")
    if pen.check_sheet(order, ready.key, "") != ready.number:
        raise pen.FinalPenRefusal("DRAWING_NOT_CURRENT")
    payload, status = perform_drawing_transfer(
        db, order, order_id, user, user.id, **ready.sending, mode="",
        files=pen.transfer_files(new_key, ready.number, ready.key),  # 신원 · 공장 잇기는 전달 길이 한 곳에서 한다
        prepare_structured=pen.fix_prepare(order, ready.key, new_key, ready.mark))  # 펜 표시는 같은 쓰기에 싣는다
    return order, payload, status


def _after_crash(db: Any, order_id: int, made: _Made):
    """예기치 못한 실패 뒤 — 이미 저장됐으면 성공으로 답하고, 저장되지 않았으면 올린 것을 지운다."""
    db.rollback()
    log_handled_exception(f"final pen save order={order_id}")
    state, handover = saved_state(db, order_id, made.new_key)
    if state == "saved":  # 커밋은 끝났고 뒷일(알림 · 캐시)만 실패 — 최종 도면이 된 파일을 지우면 안 된다
        return _ok({"handover": handover, "current_key": made.new_key})
    if state == "not_saved":
        pen.discard_picture(*made.uploaded)
    return _refused(pen.FinalPenRefusal("SAVE_FAILED"))


def api_order_final_pen_put(order_id: int):
    """저장 — 합친 그림을 올리고 그 장 자리에 최종 도면으로 바꿔 끼운다(전달 길이 커밋한다)."""
    if not pen.enabled():  # 아래 넓은 except 가 404 를 500 으로 바꾸지 않게 try 밖에서
        abort(404)
    db = get_db()
    made = _Made()
    try:
        ready = _prepare_pictures(db, order_id, made)
        order, payload, status = _swap_in(db, order_id, ready, made.new_key)
    except Unauthorized:
        db.rollback()
        pen.discard_picture(*made.uploaded)
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    except pen.FinalPenRefusal as refusal:
        db.rollback()
        pen.discard_picture(*made.uploaded)
        return _refused(refusal)
    except Exception:  # noqa: BLE001 — 전달 길의 예기치 못한 실패는 저장됐는지 다시 보고 답한다
        logger.warning('최종 펜 전달이 도중에 멈춤', exc_info=True)
        return _after_crash(db, order_id, made)
    if not payload.get("success"):
        db.rollback()
        pen.discard_picture(*made.uploaded)
        why = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        return _fail(status, str(why.get("code") or payload.get("error") or payload.get("code") or "TRANSFER_REFUSED"),
                     str(payload.get("message") or pen.MESSAGES["SAVE_FAILED"]), why.get("warnings"))
    return _ok({"handover": final_drawing_progress(order.structured_data), "current_key": made.new_key})
