"""자재 주소와 화면의 거절 갈래 · 저장 실패 갈래를 새 코드와 옛 코드에 같이 넣어 견준다."""
from __future__ import annotations

from typing import Any, Callable

import pytest
from flask import g
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

from db import db_session
from foms.api.production import materials as old_api
from foms.areas.production_base.service.materials import MaterialRefusal as NewRefusal
from foms.areas.production_materials.routes import material_answers as new_answers
from foms.areas.production_materials.routes import materials as new_api
from foms.areas.production_materials.routes import materials_page as new_page
from foms.services.production.materials import MaterialRefusal
from foms.web.production import materials_page as old_page
from models import User
from tests.support.production_part_claim_seed import make_user


def _user_id(kind: str) -> int | None:
    if kind == "none":
        return None
    if kind == "outsider":
        return make_user("홍길동", team=None, role="PARTNER", partner_org_id=7).id
    return make_user("김철수", lead=True).id


def _raising(error: Exception) -> Callable[..., Any]:
    def work(*args: Any, **kwargs: Any) -> Any:
        raise error

    return work


def _reply(app, call: Callable[[], Any], user_id: int | None) -> tuple[Any, ...]:
    with app.test_request_context("/"):
        g.current_user = db_session.get(User, user_id) if user_id else None
        try:
            response, status = call()
        except HTTPException as stopped:
            return ("abort", stopped.code)
        return status, response.get_json()


def _error(kind: str, refusal: type[Exception]) -> Exception:
    """옛 코드와 새 코드는 거절 예외 종류가 따로라서 각자 제 것을 던진다."""
    return {"refusal": lambda: refusal("BAD_REQUEST"), "clash": lambda: IntegrityError("x", None, Exception()),
            "database": lambda: SQLAlchemyError("x")}[kind]()


def _handlers(kind: str) -> tuple[Callable[..., Any], Callable[..., Any]]:
    return _raising(_error(kind, MaterialRefusal)), _raising(_error(kind, NewRefusal))


@pytest.mark.parametrize("kind, error, status", [
    ("none", "refusal", 401), ("outsider", "refusal", 403), ("lead", "refusal", 400),
    ("lead", "clash", 409), ("lead", "database", 500),
])
def test_material_save_answers_like_old_code(kind: str, error: str, status: int, app, monkeypatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_MATERIALS", "1")
    user_id, (old_handler, new_handler) = _user_id(kind), _handlers(error)
    old = _reply(app, lambda: old_api._write(old_handler), user_id)
    new = _reply(app, lambda: new_answers.write_answer(new_handler), user_id)
    assert new == old
    assert old[0] == status


@pytest.mark.parametrize("kind, error, status", [
    ("none", "refusal", 401), ("outsider", "refusal", 403), ("lead", "refusal", 400), ("lead", "database", 500),
])
def test_material_read_answers_like_old_code(kind: str, error: str, status: int, app, monkeypatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_MATERIALS", "1")
    user_id, (old_handler, new_handler) = _user_id(kind), _handlers(error)
    old = _reply(app, lambda: old_api._read(old_handler), user_id)
    new = _reply(app, lambda: new_api._read(new_handler), user_id)
    assert new == old
    assert old[0] == status


@pytest.mark.parametrize("switch", ["1", "0"])
@pytest.mark.parametrize("name", ["erp_production_materials", "erp_production_materials_stats"])
def test_material_pages_refuse_outsiders_like_old_code(name: str, switch: str, app, monkeypatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_MATERIALS", switch)
    user_id = _user_id("outsider")
    answers = []
    for module in (old_page, new_page):
        view = getattr(module, name).__wrapped__
        answers.append(_reply(app, view, user_id))
    assert answers[1] == answers[0]
    assert answers[0] == ("abort", 403 if switch == "1" else 404)
