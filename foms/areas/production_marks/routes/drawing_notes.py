"""도면 위에 쓴 글과 그림을 읽고 적는 주소."""

from __future__ import annotations

import json
from typing import Any, Callable

from flask import Blueprint, abort, g, jsonify, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from foms.areas.production_base.service import pen_record
from foms.areas.production_base.service.home_access import can_view_production_home
from foms.areas.production_marks.service.drawing_note_write import (
    MAX_INK_BYTES,
    NoteJob,
    NoteRefusal,
    delete_note,
    discard_uploads,
    read_note,
    save_note,
)
from foms.core.db import get_db
from foms.services.common.dashboard_cache import (
    ATTACHMENT_DASHBOARD_FAMILIES,
    invalidate_dashboard_families,
)
from foms.services.orders.order_mutation_policy import user_can_read_order

production_drawing_notes_bp = Blueprint("production_drawing_notes", __name__, url_prefix="/api/production")

#: ``payload`` 글의 상한(검사 전 — 기록 원본 8MB 는 검사가 따로 잰다). 넘으면 바로 413. 옛 화면처럼 폼 칸으로 보내 1 MiB 를 넘으면 그 앞에서
#: 플랫폼(``foms/platform/request_limits.py``)이 413 ``REQUEST_BODY_TOO_LARGE`` 로 먼저 막는다.
MAX_PAYLOAD_CHARS = 12_000_000
_READ_FAILED = "기록을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요."


def _ok(data: dict[str, Any]):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _refused(refusal: NoteRefusal):
    return _fail(refusal.status, refusal.code, refusal.message)


def _user() -> Any:
    """스위치(꺼짐 = 없는 길과 같은 404) → 로그인(``_set_current_user`` 가 비활성 · 끊긴 세션은 이미 비웠다)."""
    if not pen_record.enabled():
        abort(404)
    return getattr(g, "current_user", None)


def _order_id(value: Any) -> int:
    if isinstance(value, str) and value.strip().isascii() and value.strip().isdigit():
        value = int(value.strip())
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise NoteRefusal("BAD_REQUEST")
    return value


def _owner(value: Any) -> Any:
    """몸 · 물음에 실린 기록 주인(없으면 None = 나). 값이 있으면 주문 번호와 같은 검사."""
    return None if value is None or value == "" else _order_id(value)


def _drawing_key(value: Any) -> str:
    text = value.strip() if isinstance(value, str) else ""
    if not text or len(text) > 500:
        raise NoteRefusal("BAD_REQUEST")
    return text


def _seen_version(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise NoteRefusal("BAD_REQUEST")
    return value


def _put_job() -> NoteJob:
    """``multipart/form-data`` 몸 → :class:`NoteJob`(기록 원본 · 좌표 기준은 버전 견줌 뒤에 서비스가 검사한다)."""
    raw = request.form.get("payload")
    payload_file = request.files.get("payload")  # 12-17 새 화면은 파일 칸으로 보낸다(폼 칸 1 MiB 한도 밖)
    if raw is None and payload_file is not None:
        try:
            raw = payload_file.read(MAX_PAYLOAD_CHARS * 4 + 1).decode("utf-8")
        except UnicodeDecodeError:
            raise NoteRefusal("BAD_REQUEST") from None
    if not isinstance(raw, str) or not raw:
        raise NoteRefusal("BAD_REQUEST")
    if len(raw) > MAX_PAYLOAD_CHARS:
        raise NoteRefusal("NOTE_TOO_LARGE")
    try:
        body = json.loads(raw)
    except ValueError:
        raise NoteRefusal("BAD_REQUEST") from None
    if not isinstance(body, dict):
        raise NoteRefusal("BAD_REQUEST")
    ink_file = request.files.get("ink")
    ink = ink_file.read(MAX_INK_BYTES + 1) if ink_file is not None else b""
    if len(ink) > MAX_INK_BYTES:
        raise NoteRefusal("NOTE_TOO_LARGE")
    return NoteJob(order_id=_order_id(body.get("order_id")), key=_drawing_key(body.get("drawing_key")),
                   seen_version=_seen_version(body.get("seen_version")), objects=body.get("objects"),
                   base_w=body.get("base_w"), base_h=body.get("base_h"), ink=ink, owner=_owner(body.get("owner")))


def _write(make_job: Callable[[], NoteJob], handler: Callable[[Any, Any, NoteJob], dict[str, Any]]):
    """쓰기 한 번 — 스위치 · 로그인 · 쓰기 문(몸 읽기보다 먼저, §8 "문 →") · 몸 → 한 tx. 되감으면 올린 그림을 지운다."""
    user = _user()
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not pen_record.can_write(user):
        return _refused(NoteRefusal("PEN_FORBIDDEN"))
    try:
        job = make_job()
    except NoteRefusal as refusal:
        return _refused(refusal)
    db = get_db()
    try:
        data = handler(db, user, job)
        db.commit()
    except NoteRefusal as refusal:
        db.rollback()
        discard_uploads(job)
        return _refused(refusal)
    except IntegrityError:  # 같은 사람의 같은 장 첫 저장이 동시에 두 번(잠금 없는 레인) — 나중 것은 낡은 화면이다
        db.rollback()
        discard_uploads(job)
        return _refused(NoteRefusal("NOTE_CHANGED"))
    except SQLAlchemyError:
        db.rollback()
        discard_uploads(job)
        return _refused(NoteRefusal("SAVE_FAILED"))
    except Exception:  # 그 밖의 뜻밖의 예외도 올린 그림이 고아로 남지 않게 지우고, 예외는 그대로 올린다
        db.rollback()
        discard_uploads(job)
        raise
    invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)  # 첨부 '생산' 분류가 바뀌었다(업로드 · 삭제와 같은 캐시)
    return _ok(data)


def api_drawing_note_get():
    """쓰기 화면을 열 때 한 번 — 그 장의 내 기록(``owner`` 를 주면 그 사람 기록) 원본(없으면 null). 읽기 전용."""
    user = _user()
    if user is None:
        return _fail(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    # 주문 없이 묻는 읽기 범위 — 우리 직원은 전역, 협력사 · 켜진 프리랜서는 주문마다라 이 길을 받지 않는다(30초 받아 오기와 같은 문)
    if not can_view_production_home(user) or not user_can_read_order(user, None):
        return _fail(403, "FORBIDDEN", "생산 화면을 볼 수 있는 직원만 볼 수 있어요.")
    db = get_db()
    try:
        order_id, key = _order_id(request.args.get("order_id")), _drawing_key(request.args.get("drawing_key"))
        data = read_note(db, user, order_id, key, _owner(request.args.get("owner")))
    except NoteRefusal as refusal:
        db.rollback()
        return _refused(refusal)
    except SQLAlchemyError:
        db.rollback()
        return _fail(500, "READ_FAILED", _READ_FAILED)
    db.rollback()  # 읽기만 했다
    return _ok(data)


def api_drawing_note_put():
    """저장 — 기록 원본은 새 표에, 도면 + 기록을 합친 그림은 주문 첨부 '생산' 분류에(같은 도면 앞 그림은 지운 표시)."""
    return _write(_put_job, lambda db, user, job: save_note(db, user, job))  # 감사 한 줄은 save_note 안(감사 스캔이 호출을 따라간다)


def _delete_job() -> NoteJob:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise NoteRefusal("BAD_REQUEST")
    return NoteJob(order_id=_order_id(body.get("order_id")), key=_drawing_key(body.get("drawing_key")),
                   seen_version=_seen_version(body.get("seen_version")), owner=_owner(body.get("owner")))


def api_drawing_note_delete():
    """내 기록 지우기 — 화면의 "다 지우고 [저장]". 내 줄을 지우고 합친 그림도 지운 표시(15번 답 "그림도 지움")."""
    return _write(_delete_job, lambda db, user, job: delete_note(db, user, job))


__all__ = ["api_drawing_note_delete", "api_drawing_note_get", "api_drawing_note_put", "production_drawing_notes_bp"]
