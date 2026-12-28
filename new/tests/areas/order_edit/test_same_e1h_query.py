"""주소에 목록 조건(``page`` · ``search`` 따위)이 붙은 채 주문서를 열 때 숨은 칸과 주소가 옛것과 같은지 본다."""

from __future__ import annotations

from typing import Any

import pytest
from flask import render_template, request, session

from db import db_session
from foms.areas.order_edit.service.view_context import build_order_edit_get_context
from foms.services.request_utils import get_preserved_filter_args
from models import Order, User
from tests.areas.order_edit.test_same_e1h import BODY, _as_old, _read, _without_handlers, boss, order  # noqa: F401

QUERY = {"page": "3", "search": "홍길동 & \"따옴표\"", "status": "", "sort_by": "id", "sort_order": "desc",
         "filter_manager_name": "김철수", "return_to": "erp_dashboard", "etc": "버릴 값"}


@pytest.mark.parametrize("order", [False], indirect=True, ids=["일반 지방 주문"])
@pytest.mark.parametrize("missing", [None, "/regional?tab=missing"], ids=["보통", "지방 누락 목록에서"])
def test_query_values_become_the_same_hidden_boxes(app: Any, order: int, boss: int, missing: str | None) -> None:
    pages = []
    for name in BODY:
        with app.test_request_context(f"/edit/{order}", query_string=QUERY):
            session["user_id"] = boss
            user = db_session.get(User, boss)
            context = build_order_edit_get_context(db_session.get(Order, order), user=user)
            context.update(preserved_args=get_preserved_filter_args(request.args), current_user=user,
                           regional_missing_return=missing)
            pages.append(_read(render_template(name, **context)))
    old, new = pages
    before = [_without_handlers(event) for event in old.events]
    assert [_as_old(event) for event in new.events] == before

    boxes = {event[2]["name"]: event[2]["value"] for event in new.events
             if event[0] == "열기" and event[1] == "input" and event[2].get("type") == "hidden"
             and event[2].get("name") in QUERY}
    assert boxes == {key: value for key, value in QUERY.items() if key not in ("return_to", "etc")}
    action = next(event[2]["action"] for event in new.events
                  if event[0] == "열기" and event[1] == "form" and "/edit/" in event[2].get("action", ""))
    assert "page=3" in action and ("return_to=erp_dashboard" in action) == bool(missing)
