"""공장 화면 주소(알람 목록 · 화면 언어 · 도면 작은 그림)의 거절 갈래와 실패 갈래를 새 코드와 옛 코드에 같이 넣어 견준다."""
from __future__ import annotations

from typing import Any, Callable

import pytest
from flask import g
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.exceptions import HTTPException

from db import db_session
from foms.api.production import alarms as old_alarms
from foms.api.production import lang as old_lang
from foms.areas.production_floor.routes import alarms as new_alarms
from foms.areas.production_floor.routes import lang as new_lang
from foms.areas.production_floor.routes import part_thumb as new_thumb
from foms.web.production import part_thumb as old_thumb
from models import User
from tests.support.production_part_claim_seed import make_user


def _broken(error: Exception) -> Callable[..., Any]:
    def work(*args: Any, **kwargs: Any) -> Any:
        raise error

    return work


def _user_id(kind: str) -> int | None:
    if kind == "none":
        return None
    if kind == "admin":
        return make_user("이영희", team=None, role="ADMIN").id
    if kind == "outsider":
        return make_user("홍길동", team=None, role="PARTNER", partner_org_id=7).id
    return make_user("김철수", lead=True).id


def _reply(app, call: Callable[[], Any], user_id: int | None, **request: Any) -> tuple[int, Any]:
    with app.test_request_context("/", **request):
        g.current_user = db_session.get(User, user_id) if user_id else None
        answer = call()
        response, status = answer if isinstance(answer, tuple) else (answer, answer.status_code)
        return status, response.get_json()


@pytest.mark.parametrize("switch, kind, broken", [
    ("1", "none", False), ("off", "lead", False), ("1", "outsider", False),
    ("1", "admin", False), ("1", "lead", False), ("1", "lead", True),
])
def test_pending_alarms_answer_like_old_code(switch: str, kind: str, broken: bool, app, monkeypatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_FLOOR_ALARM", switch)
    user_id, replies = _user_id(kind), []
    for module in (old_alarms, new_alarms):
        if broken:
            monkeypatch.setattr(module, "pending_for", _broken(SQLAlchemyError("x")))
        replies.append(_reply(app, module.api_production_alarms_pending, user_id))
    assert replies[1] == replies[0]
    assert replies[0][0] == (500 if broken else 403 if kind == "outsider" else 200)


@pytest.mark.parametrize("kind, body, status", [
    ("none", {"lang": "en"}, 401), ("outsider", {"lang": "en"}, 403),
    ("lead", {"lang": "jp"}, 400), ("lead", {}, 400), ("lead", {"lang": "en"}, 500),
])
def test_refused_language_answers_like_old_code(kind: str, body: dict[str, str], status: int, app,
                                                monkeypatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_LANG", "1")
    user_id, replies = _user_id(kind), []
    for module in (old_lang, new_lang):
        monkeypatch.setattr(module, "_security_row", _broken(SQLAlchemyError("x")))
        replies.append(_reply(app, module.api_production_lang, user_id, method="POST", json=body))
    assert replies[1] == replies[0]
    assert replies[0][0] == status


class _Storage:
    def __init__(self, kind: str, files: dict[str, bytes], url: str | None) -> None:
        self.storage_type, self.files, self.url = kind, files, url
        self.saved: list[str] = []

    def object_exists(self, key: str) -> bool:
        return key in self.files

    def read_file_bytes(self, key: str) -> bytes | None:
        return self.files.get(key)

    def put_private_bytes(self, key: str, data: bytes, content_type: str) -> None:
        self.saved.append(key)

    def get_download_url(self, key: str, expires_in: int = 0) -> str | None:
        return self.url


def _response_shape(call: Callable[[], Any]) -> tuple[Any, ...]:
    try:
        response = call()
    except HTTPException as stopped:
        return ("abort", stopped.code)
    if isinstance(response, bytes) or response is None:
        return ("bytes", response)
    response.direct_passthrough = False
    return (response.status_code, response.headers.get("Location"), response.headers.get("Cache-Control"),
            response.get_data())


def _both_thumbs(app, monkeypatch, storage: Callable[[], _Storage], call: Callable[[Any], Any]) -> list[Any]:
    shapes = []
    for module in (old_thumb, new_thumb):
        made = storage()
        monkeypatch.setattr(module, "get_storage", lambda s=made: s)
        for name in ("schedule_part_thumb", "schedule_part_view"):
            monkeypatch.setattr(module, name, lambda key: None)
        with app.test_request_context("/"):
            shapes.append((_response_shape(lambda m=module: call(m)), made.saved))
    return shapes


@pytest.mark.parametrize("big", [False, True])
@pytest.mark.parametrize("raw", [None, b"", b"not a picture"])
def test_unusable_original_makes_no_thumbnail_like_old_code(big: bool, raw: bytes | None, app, monkeypatch) -> None:
    files = {} if raw is None else {"a/d.png": raw}
    old, new = _both_thumbs(app, monkeypatch, lambda: _Storage("local", files, None),
                            lambda m: m._thumb_bytes("a/d.png", big))
    assert new == old
    assert old[0] == ("bytes", None)


@pytest.mark.parametrize("kind, cached, url", [
    ("local", False, None), ("local", False, "/files/a"), ("r2", True, "/files/a"),
    ("r2", False, None), ("s3", False, "/files/a"),
])
def test_worker_thumbnail_answers_like_old_code(kind: str, cached: bool, url: str | None, app, monkeypatch) -> None:
    key = "a/d.png"
    files = {new_thumb.part_thumb_key(key): b"jpeg"} if cached else {}
    old, new = _both_thumbs(app, monkeypatch, lambda: _Storage(kind, files, url),
                            lambda m: m._worker_thumb_response(key, False))
    assert new == old
