"""도면팀 펜 최종 저장 API(설계서 2026-12-19 태블릿 펜 §5 · §9 5단계).

* ``GET /api/orders/<id>/final-pen`` — 펜 화면을 처음 열 때 한 번. ``data.sheets`` = ``[{n, key, url, is_image, saved}]``.
* ``PUT /api/orders/<id>/final-pen`` — 저장. ``multipart/form-data``: ``payload``(JSON 글 ``{key, seen_key}`` — 폼 칸 또는 파일 칸)
  + ``ink``(펜 기록만 그린 투명 PNG). 원본 + 펜 기록을 합친 그림을 그 장 자리에 최종 도면으로 바꿔 끼운다(전달 길
  ``perform_drawing_transfer`` · ``replace_of`` — 이력 ``final_upload`` · ``previous_current_files`` 에 원본).
  ``data`` = ``{handover: {total, uploaded, missing, ready}, current_key}``.

문 = 로그인 → 주문(잠금, 없으면 404) → :func:`~foms.services.erp_policy.can_transfer_drawing`(관리자 · 지정 도면 담당, 아니면 403)
→ 단계(409) → 지금 도면(409) → 그림(400). 스위치(``final_pen_save.enabled``)가 꺼져 있으면 둘 다 없는 길과 같은 404 다.
거절 꼴 ``{"success": false, "data": {"code": "<코드>"}, "error": "<글>"}``(코드 · 글은 :mod:`~foms.services.orders.final_pen_save`).
"""

from __future__ import annotations

import json
from typing import Any

from flask import Blueprint, abort, g, jsonify, request

from db import get_db
from foms.api.drawing.erp_orders_drawing import perform_drawing_transfer
from foms.services.erp_policy import can_transfer_drawing
from foms.services.orders import final_pen_save as pen
from foms.services.orders.final_drawing_gate import final_drawing_progress
from foms.services.orders.revision import lock_order_row
from foms.services.production.drawing_note_write import MAX_INK_BYTES

erp_orders_final_pen_bp = Blueprint("erp_orders_final_pen", __name__, url_prefix="/api/orders")
#: 템플릿이 스위치를 읽는 이름 — 기다림 칸의 펜 단추 · 안내 글 · 펜 화면 조각이 이 값을 본다.
erp_orders_final_pen_bp.add_app_template_global(pen.enabled, "drawing_final_pen_on")

#: ``payload`` 글 상한(``{key, seen_key}`` 뿐이라 넉넉히 잡아도 작다).
MAX_PAYLOAD_CHARS = 4_000


def _ok(data: dict[str, Any]):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _refused(refusal: pen.FinalPenRefusal):
    return _fail(refusal.status, refusal.code, refusal.message)


def _gate(db: Any, order_id: int) -> tuple[Any, Any]:
    """스위치(꺼짐 404) → 로그인 → 주문 잠금 → 전달 권한. ``(사용자, 주문)``."""
    if not pen.enabled():
        abort(404)
    user = getattr(g, "current_user", None)
    if user is None:
        raise _Unauthorized()
    order = lock_order_row(db, order_id)
    if order is None:
        raise pen.FinalPenRefusal("NOT_FOUND")
    if not can_transfer_drawing(user, order):
        raise pen.FinalPenRefusal("PEN_FORBIDDEN")
    return user, order


class _Unauthorized(Exception):
    pass


def _payload() -> dict[str, Any]:
    raw = request.form.get("payload")
    payload_file = request.files.get("payload")
    if raw is None and payload_file is not None:
        try:
            raw = payload_file.read(MAX_PAYLOAD_CHARS + 1).decode("utf-8")
        except UnicodeDecodeError:
            raise pen.FinalPenRefusal("BAD_REQUEST") from None
    if not isinstance(raw, str) or not raw or len(raw) > MAX_PAYLOAD_CHARS:
        raise pen.FinalPenRefusal("BAD_REQUEST")
    try:
        body = json.loads(raw)
    except ValueError:
        raise pen.FinalPenRefusal("BAD_REQUEST") from None
    if not isinstance(body, dict):
        raise pen.FinalPenRefusal("BAD_REQUEST")
    return body


@erp_orders_final_pen_bp.route("/<int:order_id>/final-pen", methods=["GET"])
def api_order_final_pen_get(order_id: int):
    """펜 화면 장 목록(읽기만)."""
    db = get_db()
    try:
        _user, order = _gate(db, order_id)
        if not pen.is_final_step(order):
            raise pen.FinalPenRefusal("NOT_FINAL_STEP")
        data = {"sheets": pen.sheets(order)}
    except _Unauthorized:
        db.rollback()
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    except pen.FinalPenRefusal as refusal:
        db.rollback()
        return _refused(refusal)
    db.rollback()  # 읽기만 했다(잠금 풀기)
    return _ok(data)


@erp_orders_final_pen_bp.route("/<int:order_id>/final-pen", methods=["PUT"])
def api_order_final_pen_put(order_id: int):
    """저장 — 합친 그림을 올리고 그 장 자리에 최종 도면으로 바꿔 끼운다(전달 길이 커밋한다)."""
    if not pen.enabled():  # 아래 넓은 except 가 404 를 500 으로 바꾸지 않게 try 밖에서
        abort(404)
    db = get_db()
    new_key = ""
    try:
        user, order = _gate(db, order_id)
        body = _payload()
        key = pen.clean_key(body.get("key"))
        seen = body.get("seen_key")
        number = pen.check_sheet(order, key, seen.strip() if isinstance(seen, str) else "")
        ink_file = request.files.get("ink")
        ink = pen.read_ink(ink_file.read(MAX_INK_BYTES + 1) if ink_file is not None else b"")
        new_key = pen.store_final_picture(order_id, key, number, ink)
        payload, status = perform_drawing_transfer(
            db, order, order_id, user, user.id, note=pen.TRANSFER_NOTE, mode="",
            files=pen.transfer_files(new_key, number, key))
    except _Unauthorized:
        db.rollback()
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    except pen.FinalPenRefusal as refusal:
        db.rollback()
        pen.discard_picture(new_key)
        return _refused(refusal)
    except Exception:  # noqa: BLE001 - 전달 길의 예기치 못한 실패 — 되감고 올린 그림을 지운다
        db.rollback()
        pen.discard_picture(new_key)
        return _refused(pen.FinalPenRefusal("SAVE_FAILED"))
    if not payload.get("success"):
        db.rollback()
        pen.discard_picture(new_key)
        return _fail(status, str(payload.get("error") or payload.get("code") or "TRANSFER_REFUSED"),
                     str(payload.get("message") or pen.MESSAGES["SAVE_FAILED"]))
    return _ok({"handover": final_drawing_progress(order.structured_data), "current_key": new_key})


__all__ = ["api_order_final_pen_get", "api_order_final_pen_put", "erp_orders_final_pen_bp"]
