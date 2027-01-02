"""AI 직원 화면의 거절 답이 옛 길과 새 길에서 같은지 본다."""

from __future__ import annotations

from types import ModuleType, SimpleNamespace
from typing import Any, Callable

import pytest

from foms.api import ai_staff as old_api
from foms.areas.ai_staff.routes import api as new_api

USER = SimpleNamespace(id=1, name="홍길동", role="ADMIN")


def boom(error: Exception) -> Callable[..., Any]:
    """부르면 ``error`` 를 던지는 함수."""
    def raise_it(*_args: Any, **_kwargs: Any) -> Any:
        raise error
    return raise_it


def call(app: Any, monkeypatch: pytest.MonkeyPatch, module: ModuleType, route: str, service: str,
         refusal: str, code: str) -> tuple[int, Any, str, list[str]]:
    """한쪽 길에서 서비스가 거절할 때의 답 상태 · 본문 · 캐시 머리글 · DB 에 한 일."""
    done: list[str] = []
    db = SimpleNamespace(commit=lambda: done.append("커밋"), rollback=lambda: done.append("되돌림"))
    error = getattr(module, refusal)(code, ("past_size",))
    monkeypatch.setattr(module, "_viewer", lambda: (USER, SimpleNamespace(is_admin=True), None))
    monkeypatch.setattr(module, "_admin_only", lambda: (USER, None))
    monkeypatch.setattr(module, "get_db", lambda: db)
    monkeypatch.setattr(module, service, boom(error))
    with app.test_request_context("/", method="POST", json={"levels": {}}):
        response, status = getattr(module, route)()
    return status, response.get_json(), response.headers["Cache-Control"], done


@pytest.mark.parametrize(("route", "service", "refusal", "code", "status"), [
    ("ai_staff_levels", "save_levels", "LevelError", "LEVEL_FORBIDDEN", 404),
    ("ai_staff_levels", "save_levels", "LevelError", "LEVEL_SHAPE", 400),
    ("ai_staff_evals_marks", "queue_view", "EvalError", "EVAL_BUSY", 409),
    ("ai_staff_evals_marks", "queue_view", "EvalError", "EVAL_FORBIDDEN", 404),
    ("ai_staff_evals_grow", "grow_view", "EvalError", "EVAL_SHAPE", 400),
    ("ai_staff_evals_grow", "grow_view", "EvalError", "EVAL_FORBIDDEN", 404),
])
def test_a_refusal_is_answered_the_same(app: Any, monkeypatch: pytest.MonkeyPatch, route: str, service: str,
                                        refusal: str, code: str, status: int) -> None:
    old = call(app, monkeypatch, old_api, route, service, refusal, code)
    new = call(app, monkeypatch, new_api, route, service, refusal, code)
    assert new == old
    assert new[0] == status
