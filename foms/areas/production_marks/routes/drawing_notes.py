"""도면 위에 쓴 글과 그림을 읽고 적는 주소."""

from __future__ import annotations

import json
from typing import Any, Callable

from flask import abort, g, request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from foms.areas.production_base.service import pen_record
from foms.areas.production_marks.routes.answers import (
    fail,
    login_needed,
    ok,
    refuse_reader,
)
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
from foms.core.cache import ATTACHMENT_DASHBOARD_FAMILIES, invalidate_dashboard_families
from foms.services.error_logging import log_handled_exception

#: ``payload`` 글자 수의 상한. 넘으면 413 으로 거절한다. 기록 원본의 크기(8MB)는 저장할 때 따로 잰다.
#: 폼 칸으로 보낸 글이 1 MiB 를 넘으면 여기 오기 전에 ``foms/platform/request_limits.py`` 가 먼저 막는다.
MAX_PAYLOAD_CHARS = 12_000_000
_READ_FAILED = "기록을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요."


def _refused(refusal: NoteRefusal):
    return fail(refusal.status, refusal.code, refusal.message)


def _user() -> Any:
    """로그인한 사람(없으면 None). 펜 기록 기능이 꺼져 있으면 없는 주소처럼 404 를 낸다."""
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
    """누구의 기록인지(보내지 않으면 None, 곧 나). 값이 있으면 주문 번호처럼 검사한다."""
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
    """``multipart/form-data`` 로 온 저장 요청을 읽는다. 기록 원본과 좌표 기준은 저장하는 쪽이 검사한다."""
    raw = request.form.get("payload")
    payload_file = request.files.get("payload")  # 폼 칸에는 1 MiB 한도가 있어 화면은 파일 칸으로 보낸다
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
    """쓰기 한 번. 로그인과 권한을 먼저 보고 나서 보낸 값을 읽는다. 저장하지 못하면 되돌리고 올린 그림도 지운다."""
    user = _user()
    if user is None:
        return login_needed()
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
    except IntegrityError:  # 같은 사람이 같은 도면을 동시에 두 번 처음 저장했다. 나중 것은 낡은 화면이다
        db.rollback()
        discard_uploads(job)
        return _refused(NoteRefusal("NOTE_CHANGED"))
    except SQLAlchemyError:
        db.rollback()
        discard_uploads(job)
        log_handled_exception("도면 펜 기록 저장")
        return _refused(NoteRefusal("SAVE_FAILED"))
    except Exception:  # 뜻밖의 오류여도 올린 그림은 지우고 오류는 그대로 올린다
        db.rollback()
        discard_uploads(job)
        raise
    invalidate_dashboard_families(*ATTACHMENT_DASHBOARD_FAMILIES)  # 생산 첨부가 바뀌었으니 첨부를 올리거나 지울 때와 같은 캐시를 비운다
    return ok(data)


def api_drawing_note_get():
    """그 도면에 내가 쓴 기록(``owner`` 를 보내면 그 사람 기록)의 원본. 없으면 null. 쓰기 화면을 열 때 부른다."""
    user = _user()
    refused = refuse_reader(user, "생산 화면을 볼 수 있는 직원만 볼 수 있어요.")
    if refused is not None:
        return refused
    db = get_db()
    try:
        order_id, key = _order_id(request.args.get("order_id")), _drawing_key(request.args.get("drawing_key"))
        data = read_note(db, user, order_id, key, _owner(request.args.get("owner")))
    except NoteRefusal as refusal:
        db.rollback()
        return _refused(refusal)
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("도면 펜 기록 읽기")
        return fail(500, "READ_FAILED", _READ_FAILED)
    db.rollback()  # 읽기만 했다
    return ok(data)


def api_drawing_note_put():
    """기록을 저장한다. 원본은 기록 표에, 도면과 합친 그림은 주문의 생산 첨부에 넣고 앞 그림은 지운 것으로 표시한다."""
    return _write(_put_job, lambda db, user, job: save_note(db, user, job))  # 감사 기록은 save_note 가 남긴다


def _delete_job() -> NoteJob:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise NoteRefusal("BAD_REQUEST")
    return NoteJob(order_id=_order_id(body.get("order_id")), key=_drawing_key(body.get("drawing_key")),
                   seen_version=_seen_version(body.get("seen_version")), owner=_owner(body.get("owner")))


def api_drawing_note_delete():
    """내 기록을 지운다. 합친 그림도 지운 것으로 표시한다."""
    return _write(_delete_job, lambda db, user, job: delete_note(db, user, job))


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "production_drawing_notes.api_drawing_note_get": api_drawing_note_get,
    "production_drawing_notes.api_drawing_note_put": api_drawing_note_put,
    "production_drawing_notes.api_drawing_note_delete": api_drawing_note_delete,
}
