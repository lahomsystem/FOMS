"""업무 규칙의 거절을 받는 자리에 컴퓨터가 낸 오류가 섞여 들어와도, 그 글은 화면으로 나가지 않는다.

주소마다 SQL 을 하나씩 차례로 실패시킨다. 던지는 것은 글을 숫자로 바꾸다 나는 것과 같은 ``ValueError`` 라서, 주소는 이것을
업무 규칙의 거절로 안다.
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import event
from sqlalchemy.engine import Engine

from tests.domains.test_as_close_no_visit import _login, _order

RAW = "invalid literal for int() with base 10: '가'"
DRAFT = {"draft_key": "new.send", "step": 2, "payload": {"schema_version": 1, "step": 2, "data": {"customer_name": "홍길동"}}}
FORCE = {"confirm": True, "to_stage": "MEASURE", "reason": "단계를 잘못 눌렀어요"}

#: endpoint 이름, 메서드, 주소, 본문, 화면에 나갈 글.
ADDRESSES = [
    ("erp_order_draft.api_put_order_draft", "PUT", "/api/erp/order-draft", DRAFT,
     "임시 저장을 하지 못했습니다. 잠시 뒤 다시 해 주세요."),
    ("orders.api_order_stage_override", "POST", "/api/orders/{order}/workflow/stage-override", FORCE,
     "단계를 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요."),
    ("orders.api_bulk_stage_override", "POST", "/api/orders/workflow/stage-override/bulk", {**FORCE, "order_ids": ["{order}"]},
     "단계를 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요."),
    ("erp_orders_structured.api_patch_order_structured_fields", "PATCH", "/api/orders/{order}/structured/fields",
     {"field": "notes", "value": "새 메모"}, "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."),
    ("events.api_set_order_change_reason", "POST", "/api/orders/{order}/change-reason",
     {"change_set": "00000000-0000-4000-9000-000000000001", "code": "customer_request"},
     "사유를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요."),
    *((name, "GET", path, {}, "정산 자료를 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.") for name, path in (
        ("settlement_api.api_settlement_aggregates", "/api/settlement/aggregates"),
        ("settlement_api.api_settlement_rows", "/api/settlement/rows"),
        ("settlement_api.api_settlement_products", "/api/settlement/products"),
        ("settlement_channel_api.api_settlement_channel", "/api/settlement/channel"),
    )),
]


@pytest.fixture(autouse=True)
def code(monkeypatch) -> None:
    """옛 코드로 본다. 새 코드의 시험은 이 준비만 바꿔서 같은 시험을 돌린다."""
    monkeypatch.setenv("FOMS_NEW_AREAS", "")


@pytest.fixture(autouse=True)
def _switches(monkeypatch) -> None:
    for name in ("FOMS_WIZARD_NEW_ORDER_ENABLED", "FOMS_INLINE_EDIT_ENABLED"):
        monkeypatch.setenv(name, "true")


class Fuse:
    """주소 안에서 나가는 SQL 을 세다가 정한 차례에 오류를 던진다."""

    def __init__(self) -> None:
        self.left = 0
        self.blown = False

    def count(self, *_statement: Any) -> None:
        if self.left:
            self.left -= 1
            if not self.left:
                self.blown = True
                raise ValueError(RAW)

    def guard(self, view: Any, nth: int) -> Any:
        """``view`` 안에서 나가는 ``nth`` 번째 SQL 이 실패하게 감싼다."""
        def armed(*args: Any, **more: Any) -> Any:
            self.left, self.blown = nth, False
            try:
                return view(*args, **more)
            finally:
                self.left = 0
        return armed


@pytest.fixture
def fuse():
    fuse = Fuse()
    event.listen(Engine, "before_cursor_execute", fuse.count)
    yield fuse
    event.remove(Engine, "before_cursor_execute", fuse.count)


@pytest.mark.parametrize("name, method, path, body, words", ADDRESSES, ids=[row[0].split(".")[1] for row in ADDRESSES])
def test_whichever_step_fails_the_screen_gets_our_words(client, monkeypatch, fuse, name, method, path, body, words) -> None:
    _login(client)
    views = client.application.view_functions
    view = views[name]
    said = set()
    for nth in range(1, 60):
        order_id = _order()
        sent = {key: [order_id] if value == ["{order}"] else value for key, value in body.items()}
        monkeypatch.setitem(views, name, fuse.guard(view, nth))
        answer = client.open(path.format(order=order_id), method=method, json=sent)
        text = answer.get_data(as_text=True)
        assert "invalid literal" not in text, f"{nth}번째 SQL 이 실패했을 때 컴퓨터 글이 나갔다: {text}"
        if not fuse.blown:
            break
        said.add((answer.status_code, answer.get_json().get("error")))
    assert (400, words) in said, (nth, answer.status_code, text)


def test_a_step_that_is_not_a_number(client) -> None:
    _login(client)
    answer = client.put("/api/erp/order-draft", json={**DRAFT, "step": "둘"})
    assert (answer.status_code, answer.get_json()["error"]) == (400, ADDRESSES[0][4])
