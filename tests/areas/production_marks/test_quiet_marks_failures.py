"""부품 표시 · 펜 기록 · 검수 사진 주소에서 DB 가 실패할 때의 답을 새 코드와 옛 코드에 같이 넣어 견준다."""
from __future__ import annotations

from typing import Any, Callable

import pytest
from flask import g
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from db import db_session
from foms.api.production import drawing_notes as old_notes
from foms.api.production import inspect_photos as old_photos
from foms.api.production import part_marks as old_marks
from foms.api.production import part_marks_read as old_since
from foms.areas.production_marks.routes import drawing_notes as new_notes
from foms.areas.production_marks.routes import inspect_photos as new_photos
from foms.areas.production_marks.routes import part_mark_answers as new_answers
from foms.areas.production_marks.routes import part_marks as new_marks
from foms.areas.production_marks.routes import part_marks_read as new_since
from foms.services.orders.revision import RevisionConflictError, RevisionError
from models import User
from tests.support.production_part_claim_seed import make_user


def _reply(app, call: Callable[[], Any], url: str, user_id: int | None = None, **request: Any) -> tuple[int, Any]:
    with app.test_request_context(url, **request):
        g.current_user = db_session.get(User, user_id) if user_id else None
        response, status = call()
        return status, response.get_json()


def _lead() -> int:
    return make_user("김철수", lead=True).id


def _broken(error: Exception) -> Callable[..., Any]:
    def work(*args: Any, **kwargs: Any) -> Any:
        raise error

    return work


def _nameless() -> RevisionError:
    """까닭 번호가 없는 저장 거절."""
    error = RevisionConflictError({1: 2})
    error.error_code = ""
    return error


@pytest.mark.parametrize("error", [
    RevisionConflictError({1: 2}), _nameless(), IntegrityError("x", None, Exception()), SQLAlchemyError("x"),
])
def test_failed_mark_write_answers_like_old_code(error: Exception, app) -> None:
    handler = _broken(error)
    old = _reply(app, lambda: old_marks._run(handler), "/")
    new = _reply(app, lambda: new_answers.run_write(handler), "/")
    assert new == old
    assert old[1]["success"] is False


def test_failed_receiver_list_answers_like_old_code(app, monkeypatch) -> None:
    user, url = _lead(), "/?order_id=1&drawing_key=a&part=cut"
    replies = []
    for module, view in ((old_marks, old_marks.api_part_mark_receivers), (new_marks, new_marks.api_part_mark_receivers)):
        monkeypatch.setattr(module, "order_and_mark", _broken(SQLAlchemyError("x")))
        replies.append(_reply(app, view, url, user))
    assert replies[1] == replies[0]
    assert replies[0][0] == 500


def test_failed_mark_refresh_answers_like_old_code(app, monkeypatch) -> None:
    user, url = _lead(), "/?order_ids=1&since=2027-01-01T00:00:00"
    replies = []
    for module in (old_since, new_since):
        monkeypatch.setattr(module, "fetch_sync", _broken(SQLAlchemyError("x")))
        replies.append(_reply(app, module.api_part_marks_since, url, user))
    assert replies[1] == replies[0]
    assert replies[0][0] == 500


def test_failed_pen_note_read_answers_like_old_code(app, monkeypatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_PEN_RECORD", "1")
    user, url = _lead(), "/?order_id=1&drawing_key=a"
    replies = []
    for module in (old_notes, new_notes):
        monkeypatch.setattr(module, "read_note", _broken(SQLAlchemyError("x")))
        replies.append(_reply(app, module.api_drawing_note_get, url, user))
    assert replies[1] == replies[0]
    assert replies[0][0] == 500


@pytest.mark.parametrize("write", [True, False])
def test_failed_photo_work_answers_like_old_code(write: bool, app) -> None:
    user, cleaned, replies = _lead(), [], []
    for module in (old_photos, new_photos):
        replies.append(_reply(app, lambda m=module: m._run(_broken(SQLAlchemyError("x")), write=write,
                                                           on_fail=lambda: cleaned.append(1)), "/", user))
    assert replies[1] == replies[0]
    assert cleaned == [1, 1]


def test_oversized_pen_payload_is_refused_like_old_code(app, monkeypatch) -> None:
    answers = []
    for module in (old_notes, new_notes):
        monkeypatch.setattr(module, "MAX_PAYLOAD_CHARS", 10)
        with app.test_request_context("/", method="PUT", data={"payload": '{"order_id": 1, "x": 1}'}):
            with pytest.raises(Exception) as refused:
                module._put_job()
        answers.append((refused.value.status, refused.value.code, refused.value.message))
    assert answers[1] == answers[0]
    assert answers[0][1] == "NOTE_TOO_LARGE"
