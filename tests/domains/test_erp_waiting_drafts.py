"""새 주문을 쓰다 말고 다른 손님 주문을 쓰기 시작해도, 먼저 쓰던 초안이 덮이지 않고 기다린다.

예전에는 초안을 브라우저(세션)마다 하나만 기억해, '저장하지 않은 작성 내용이 있습니다' 안내에 답하지 않고 새로 쓰면
먼저 쓰던 글이 그 자리에서 덮였다(2026-12-25). 자동 저장 주소의 나머지 약속은 test_erp_add_order_autosave.py 가 본다.
"""

from __future__ import annotations

from tests.contracts.wdcalculator._node_runner import run_wdcalculator_node_check
from tests.domains.test_erp_add_order_autosave import _autosave, _login, _structured


def _offered(client) -> dict | None:
    return client.get("/api/orders/erp/draft").get_json()["draft"]


def _draft_name(app, order_id: int) -> str:
    from db import db_session
    from models import Order

    with app.app_context():
        db_session.expire_all()
        return db_session.get(Order, order_id).structured_data["parties"]["customer"]["name"]


def _saved_name(client, app, name: str, token: str, **extra) -> int:
    order_id = _autosave(client, _structured(name=name, phone="010-0000-0000"), token=token, **extra).get_json()["order_id"]
    assert _draft_name(app, order_id) == name
    return order_id


def test_another_order_does_not_overwrite_the_waiting_draft(client, app) -> None:
    """안내를 둔 채 다른 손님 주문을 써도 먼저 쓰던 초안이 남고, 하나를 버리면 그 앞의 것을 안내한다(2026-12-25)."""
    _login(client, app, "autosave_two_drafts")
    first = _saved_name(client, app, "먼저쓰던손님", "page-1")
    second = _saved_name(client, app, "다른손님", "page-2")
    assert second != first
    assert _draft_name(app, first) == "먼저쓰던손님"
    assert [_offered(client)[key] for key in ("order_id", "draft_token")] == [second, "page-2"]

    client.post("/api/orders/erp/draft/discard", json={"draft_token": "page-3", "order_id": second})
    assert _offered(client)["order_id"] == first
    client.post("/api/orders/erp/draft/discard", json={"draft_token": "page-3", "order_id": first})
    assert _offered(client) is None


def test_discarding_a_gone_draft_keeps_the_one_being_written(client, app) -> None:
    """다른 창에서 이미 버린 초안을 또 버려도, 이 화면이 지금 쓰는 초안은 남는다."""
    _login(client, app, "autosave_discard_twice")
    first = _saved_name(client, app, "먼저쓰던손님", "page-1")
    second = _saved_name(client, app, "다른손님", "page-2")
    for _ in range(2):
        client.post("/api/orders/erp/draft/discard", json={"draft_token": "page-2", "order_id": first})
    assert _offered(client)["order_id"] == second


def test_file_attach_on_a_new_page_does_not_reuse_the_waiting_draft(client, app) -> None:
    """새 화면에서 사진부터 붙이면(초안 만들기) 먼저 쓰던 초안에 붙지 않는다. 내용이 없는 초안은 전처럼 다시 쓴다."""
    _login(client, app, "autosave_attach_first")
    first = _saved_name(client, app, "먼저쓰던손님", "page-1")
    made = client.post("/api/orders/erp/draft", json={"draft_token": "page-2"}).get_json()
    assert (made["reused"], made["order_id"] != first) == (False, True)
    again = client.post("/api/orders/erp/draft", json={"draft_token": "page-3"}).get_json()
    assert (again["reused"], again["order_id"]) == (True, made["order_id"])
    assert _offered(client)["order_id"] == first


def test_resumed_draft_keeps_its_own_row(client, app) -> None:
    """이어쓰면 화면이 초안 번호를 보낸다 — 표식이 달라도 그 초안에 적고, 쓰던 다른 초안은 기다린다."""
    _login(client, app, "autosave_resume_first")
    first = _saved_name(client, app, "먼저쓰던손님", "page-1")
    second = _saved_name(client, app, "다른손님", "page-2")
    assert _saved_name(client, app, "이어쓴손님", "page-3", order_id=first) == first
    assert _draft_name(app, second) == "다른손님"
    assert _offered(client)["order_id"] == first


def test_someone_elses_draft_number_is_ignored(client, app) -> None:
    """남의 초안 번호를 보내도 그 초안에 적거나 버리지 않는다."""
    _login(client, app, "autosave_owner")
    theirs = _saved_name(client, app, "남의손님", "page-1")
    other = app.test_client()
    _login(other, app, "autosave_stranger")
    assert _saved_name(other, app, "내손님", "page-2", order_id=theirs) != theirs
    other.post("/api/orders/erp/draft/discard", json={"draft_token": "page-2", "order_id": theirs})
    assert _draft_name(app, theirs) == "남의손님"
    assert _offered(client)["order_id"] == theirs


def test_only_a_few_waiting_drafts_are_remembered(client, app) -> None:
    """답하지 않은 초안은 새것부터 넷(지금 것 하나와 기다리는 셋)까지 차례로 안내한다."""
    _login(client, app, "autosave_many_drafts")
    made = [_saved_name(client, app, f"손님{i}", f"page-{i}") for i in range(6)]
    offered = []
    while (draft := _offered(client)) is not None:
        offered.append(draft["order_id"])
        client.post("/api/orders/erp/draft/discard", json={"draft_token": "page-x", "order_id": draft["order_id"]})
    assert offered == made[:1:-1]


def test_new_order_screen_keeps_what_was_written_first() -> None:
    """화면 쪽 — 실제 스크립트를 node 로 돌려 본다. 서버가 못 받은 글(브라우저에만 남은 것)도 같다."""
    run_wdcalculator_node_check("tests/support/erp_order_new_draft_node_checks.js")
