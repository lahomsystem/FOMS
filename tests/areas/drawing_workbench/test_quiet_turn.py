"""작업판 줄의 차례 · 주 단추 값과 AS 찾기가 실패할 때의 답이 옛 코드와 같은지 본다."""

from __future__ import annotations

import inspect
import itertools
import logging
from typing import Any

import pytest

import app as _app  # noqa: F401  (순환 import 를 앱이 먼저 푼다)
from flask import g
from foms.api.drawing import as_search as old_routes
from foms.areas.drawing_workbench.routes import as_search as new_routes
from foms.areas.drawing_workbench.service import list_rows as new_rows
from foms.web.drawing import workbench as old_rows
from models import User

STATUSES = ["", "PENDING", "IN_PROGRESS", "TRANSFERRED", "RETURNED", "CONFIRMED", "없는 값"]


@pytest.mark.parametrize("status", STATUSES)
def test_turn_fields_for_every_choice(app: Any, status: str) -> None:
    labels = set()
    for flags in itertools.product((False, True), repeat=5):
        has_assignee, can_transfer, can_confirm, can_sales, gated = flags
        for count, handover in ((0, ""), (2, "KITCHEN")):
            args = (status, has_assignee, can_transfer, can_confirm, can_sales, count, 2, gated, handover)
            got = new_rows._row_turn_fields(*args)
            assert got == old_rows._row_turn_fields(*args)
            labels.add(got["primary_action_label"])
    assert ("수정 요청" in labels) == (status == "TRANSFERRED")


def test_as_search_failure_answers_the_same(app: Any, monkeypatch: pytest.MonkeyPatch,
                                            caplog: pytest.LogCaptureFixture) -> None:
    def _boom(*_a: Any, **_k: Any) -> Any:
        raise RuntimeError("찾다가 실패")

    seen = []
    for routes in (old_routes, new_routes):
        monkeypatch.setattr(routes.as_search, "search_ended_orders", _boom)
        caplog.clear()
        with app.test_request_context("/erp/api/drawing-workbench/as-search?q=홍길동"):
            g.current_user = User(username="u", password="x", name="김철수", role="STAFF", is_active=True)
            response, status = inspect.unwrap(routes.api_as_search)()
        logs = [(r.levelno, r.getMessage()) for r in caplog.records if r.levelno >= logging.WARNING]
        seen.append((status, response.get_json(), logs))
    assert seen[0] == seen[1]
    assert seen[0][0] == 500 and seen[0][2]
