"""도면팀 펜 최종 저장 API(설계서 2026-12-19 태블릿 펜 §5 · §9 5단계).

* ``GET /api/orders/<id>/final-pen`` — 펜 화면을 처음 열 때 한 번. ``data.sheets`` = ``[{n, key, url, is_image, saved, pen[, base_url]}]``.
* ``GET /api/orders/<id>/final-pen?key=<장 key>`` — 펜으로 저장한 장(``pen``)을 열 때 그 장 하나. ``data.note`` = 전에 쓴 기록
  ``{objects, base_w, base_h}``(표시 없는 장이면 null). 화면은 ``base_url``(처음 원본) 위에 이 기록을 다시 얹는다(사장님 12-21).
* 생산 · 시공 단계(2026-12-28)에도 같은 두 길로 최종 도면을 이어서 고친다 — ``payload`` 에 ``note``(공장에 남길 메모, 꼭) ·
  ``ack_worked`` · ``ack_order_made`` 를 더 싣고, 되물을 것이 있으면 409 ``data.warnings`` 로 답한다. 규칙은 바로 반영 전달 그대로다.
* ``PUT /api/orders/<id>/final-pen`` — 저장. ``multipart/form-data``: ``payload``(JSON 글 ``{key, seen_key, objects, base_w, base_h}``
  — 폼 칸 또는 파일 칸) + ``ink``(펜 기록만 그린 투명 PNG). 바탕(펜 표시가 있는 장은 처음 원본, 없으면 그 장) + 펜 기록을 합친 그림을
  그 장 자리에 최종 도면으로 바꿔 끼우고(전달 길 ``perform_drawing_transfer`` · ``replace_of`` — 이력 ``final_upload`` ·
  ``previous_current_files`` 에 원본), 기록 원본은 옆 JSON 으로 올려 새 줄에 표시(``pen_base_key`` · ``pen_note_key``)를 단다.
  ``objects`` 가 없는 몸(옛 화면)은 지금처럼 합친 그림만 — 표시 없음. ``data`` = ``{handover: {total, uploaded, missing, ready}, current_key}``.

문 = 로그인 → 주문(없으면 404) → :func:`~foms.services.orders.drawing_fix_transfer.can_send_drawing`(관리자 · 지정 도면 담당 · 최종 도면 단계면 도면팀 누구나, 아니면 403)
→ 단계(409) → 지금 도면(409) → 그림(400). 스위치(``final_pen_save.enabled``)가 꺼져 있으면 둘 다 없는 길과 같은 404 다.
GET 은 행을 잠그지 않는다. PUT 은 원본 읽기 · 합치기 · 올리기를 잠그기 **전에** 하고, 잠근 뒤 주문 버전(``mutation_version``)이
그새 바뀌었으면 409 ``NOTE_CHANGED`` · 그 장이 지금 도면이 아니면 409 ``DRAWING_NOT_CURRENT`` 로 거절하고 올린 그림을 지운다.
전달이 커밋된 뒤 뒷일에서 예외가 나면 그림을 지우지 않는다(이미 최종 도면이다 — 저장은 된 것으로 답한다).
거절 꼴 ``{"success": false, "data": {"code": "<코드>"}, "error": "<글>"}``(코드 · 글은 :mod:`~foms.services.orders.final_pen_save`).
"""

from __future__ import annotations

import json
from typing import Any, Optional

from flask import Blueprint, abort, g, jsonify, request

from db import get_db
from foms.api.drawing.erp_orders_drawing import perform_drawing_transfer
from foms.services.orders.drawing_fix_transfer import can_send_drawing
from foms.services.error_logging import log_handled_exception
from foms.services.orders import final_pen_save as pen
from foms.services.orders.final_drawing_gate import final_drawing_progress
from foms.services.orders.revision import lock_order_row
from foms.services.production.drawing_note_write import MAX_INK_BYTES
from models import Order

erp_orders_final_pen_bp = Blueprint("erp_orders_final_pen", __name__, url_prefix="/api/orders")
#: 템플릿이 스위치를 읽는 이름 — 기다림 칸의 펜 단추 · 안내 글 · 펜 화면 조각이 이 값을 본다.
erp_orders_final_pen_bp.add_app_template_global(pen.enabled, "drawing_final_pen_on")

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
        raise _Unauthorized()
    order = lock_order_row(db, order_id) if lock else db.get(Order, order_id, populate_existing=True)
    if order is None:
        raise pen.FinalPenRefusal("NOT_FOUND")
    if not can_send_drawing(user, order):  # 최종 도면 단계는 도면팀 누구나 · 관리자(사장님 12-20)
        raise pen.FinalPenRefusal("PEN_FORBIDDEN")
    return user, order


class _Unauthorized(Exception):
    pass


def _saved_state(db: Any, order_id: int, new_key: str) -> tuple[str, Optional[dict[str, Any]]]:
    """예외 뒤 — 전달이 이미 커밋됐는지 DB 로 확인한다(새 key 가 지금 도면에 있으면 커밋된 것).

    Returns:
        ``("saved", 넘기기 진행)`` · ``("not_saved", None)`` · ``("unknown", None)``(확인도 실패 — 파일은 지우지 않고 남긴다).
    """
    if not new_key:
        return "not_saved", None
    try:
        order = db.get(Order, order_id, populate_existing=True)
        sd = order.structured_data if order is not None and isinstance(order.structured_data, dict) else {}
        rows = sd.get("drawing_current_files")
        found = any(isinstance(row, dict) and row.get("key") == new_key for row in (rows if isinstance(rows, list) else []))
        handover = final_drawing_progress(sd) if found else None
        db.rollback()
    except Exception:  # noqa: BLE001 - 확인도 못 하면 최종 도면일지 모르는 파일을 지우지 않는다
        db.rollback()
        log_handled_exception(f"final pen save order={order_id}: commit check failed")
        return "unknown", None
    return ("saved", handover) if found else ("not_saved", None)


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


@erp_orders_final_pen_bp.route("/<int:order_id>/final-pen", methods=["GET"])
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
    except _Unauthorized:
        db.rollback()
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    except pen.FinalPenRefusal as refusal:
        db.rollback()
        return _refused(refusal)
    db.rollback()  # 읽기만 했다
    return _ok(data)


@erp_orders_final_pen_bp.route("/<int:order_id>/final-pen", methods=["PUT"])
def api_order_final_pen_put(order_id: int):
    """저장 — 합친 그림을 올리고 그 장 자리에 최종 도면으로 바꿔 끼운다(전달 길이 커밋한다)."""
    if not pen.enabled():  # 아래 넓은 except 가 404 를 500 으로 바꾸지 않게 try 밖에서
        abort(404)
    db = get_db()
    new_key = ""
    uploaded: list[str] = []  # 이 요청이 올린 합친 그림 · 기록 JSON — 거절 · 실패면 같이 지운다
    try:
        user, order = _gate(db, order_id, lock=False)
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
        new_key = pen.store_final_picture(order_id, base, number, ink)
        uploaded.append(new_key)
        mark = None
        if note is not None:
            note_key = pen.store_note(order_id, number, new_key, base, note)
            uploaded.append(note_key)
            mark = pen.mark_pen(new_key, base, note_key)
        user, order = _gate(db, order_id, lock=True)
        if order.mutation_version != version:  # 올리는 사이 누가 이 주문을 고쳤다 — 그 위에 덮지 않는다
            raise pen.FinalPenRefusal("NOTE_CHANGED")
        if pen.check_sheet(order, key, "") != number:
            raise pen.FinalPenRefusal("DRAWING_NOT_CURRENT")
        payload, status = perform_drawing_transfer(
            db, order, order_id, user, user.id, note=memo, mode="",
            files=pen.transfer_files(new_key, number, key),   # 신원 · 공장 잇기는 전달 길(최종 도면 올림)이 한 곳에서 한다
            prepare_structured=pen.fix_prepare(order, key, new_key, mark),  # 펜 표시는 같은 쓰기에 싣는다
            ack_worked=body.get("ack_worked"), ack_order_made=body.get("ack_order_made") is True)
    except _Unauthorized:
        db.rollback()
        pen.discard_picture(*uploaded)
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    except pen.FinalPenRefusal as refusal:
        db.rollback()
        pen.discard_picture(*uploaded)
        return _refused(refusal)
    except Exception:  # noqa: BLE001 - 전달 길의 예기치 못한 실패 — 커밋 전이면 되감고 올린 그림을 지운다
        db.rollback()
        log_handled_exception(f"final pen save order={order_id}")
        state, handover = _saved_state(db, order_id, new_key)
        if state == "saved":  # 커밋은 끝났고 뒷일(알림 · 캐시)만 실패 — 최종 도면이 된 파일을 지우면 안 된다
            return _ok({"handover": handover, "current_key": new_key})
        if state == "not_saved":
            pen.discard_picture(*uploaded)
        return _refused(pen.FinalPenRefusal("SAVE_FAILED"))
    if not payload.get("success"):
        db.rollback()
        pen.discard_picture(*uploaded)
        why = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        return _fail(status, str(why.get("code") or payload.get("error") or payload.get("code") or "TRANSFER_REFUSED"),
                     str(payload.get("message") or pen.MESSAGES["SAVE_FAILED"]), why.get("warnings"))
    return _ok({"handover": final_drawing_progress(order.structured_data), "current_key": new_key})


__all__ = ["api_order_final_pen_get", "api_order_final_pen_put", "erp_orders_final_pen_bp"]
