"""주문 목록 화면을 나눈 새 코드가 옛 코드와 같은 화면 · 같은 SQL · 같은 기록을 내는지 나란히 열어 본다."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from flask import Flask, render_template, request, template_rendered
from sqlalchemy import event

from db import db_session, engine
from foms.areas.order_list.routes import page as new
from foms.areas.order_list.service import listing as new_listing
from foms.web.orders import listing as old
from models import Order, PartnerOrg, User

FIRST_ORDER, FIRST_USER = 1_200_001, 1_100_001
GIVEN = ("orders", "status_list", "STATUS", "current_status", "search_query", "sort_column", "sort_direction", "page",
         "per_page", "total_orders", "active_column_filters", "user", "current_region", "parent_template")

#: 열 때마다 달라지는 마지막 접속 시각.
_NOW = re.compile(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+|datetime\.datetime\([^)]*\)")
Open = Callable[..., dict[str, Any]]


def full_document(**changed: Any) -> dict[str, Any]:
    """모든 칸이 찬 주문서."""
    return {"parties": {"customer": {"name": "홍길동", "phone": "010-0000-1111"}, "manager": {"name": "김철수"},
                        "orderer": {"name": " 가나 가구 "}},
            "site": {"address_full": "부산 바다로 1", "address_main": "부산"},
            "items": [{"product_name": "붙박이장"}, {"name": "신발장"}, {}],
            "schedule": {"measurement": {"date": "2026-02-01", "time": "10:30"}, "construction": {"date": "2026-03-01"}},
            "workflow": {"stage": "RECEIVED"}, "flags": {"happy_call": "ABSENT"}, **changed}


@pytest.fixture
def add(app: Flask) -> Callable[..., int]:
    """주문을 하나 심는다. 번호는 차례대로 붙는다."""
    numbers = iter(range(FIRST_ORDER, FIRST_ORDER + 1000))

    def seed(document: Any = None, **columns: Any) -> int:
        number = next(numbers)
        values = {"received_date": "2026-01-01", "customer_name": "이영희", "phone": "010-0000-0000", "address": "서울",
                  "product": "장", "status": "RECEIVED", "is_erp_order": document is not None,
                  "structured_data": document, "payment_amount": 1000, **columns}
        db_session.add(Order(id=number, **values))
        db_session.commit()
        return number

    return seed


def columns_of(value: Any) -> Any:
    """화면에 넘긴 주문이나 직원을 칸과 값으로 편다."""
    if isinstance(value, list):
        return [columns_of(one) for one in value]
    if isinstance(value, (Order, User)):
        return {key: _NOW.sub("<때>", repr(one)) for key, one in sorted(vars(value).items()) if key != "_sa_instance_state"}
    return repr(value)


@contextmanager
def watching(app: Flask) -> Iterator[dict[str, list[Any]]]:
    """그 사이에 나간 SQL 과 그린 화면을 적는다."""
    seen: dict[str, list[Any]] = {"sql": [], "drawn": []}

    def on_sql(_conn: Any, _cursor: Any, statement: str, values: Any, *_rest: Any) -> None:
        if "area_switches" in repr(values):  # 몇 초마다 다시 읽는 구역 스위치라 화면과 상관없이 끼어든다
            return
        seen["sql"].append((statement, _NOW.sub("<때>", repr(values))))

    def on_draw(_app: Flask, template: Any, context: dict[str, Any], **_extra: Any) -> None:
        if template.name == "orders/index.html":
            seen["drawn"].append({name: columns_of(context[name]) for name in GIVEN})

    event.listen(engine, "after_cursor_execute", on_sql)
    try:
        with template_rendered.connected_to(on_draw, app):
            yield seen
    finally:
        event.remove(engine, "after_cursor_execute", on_sql)


@pytest.fixture
def open_both(app: Flask, capsys: pytest.CaptureFixture[str], caplog: pytest.LogCaptureFixture) -> Open:
    """같은 주소를 옛 코드와 새 코드로 열어 모두 같은지 보고, 새 코드가 낸 것을 돌려준다."""
    for number, name, team, role in ((FIRST_USER, "l1a", "CS", "ADMIN"), (FIRST_USER + 1, "l1a-maker", "PRODUCTION", "STAFF")):
        db_session.add(User(id=number, username=name, password="x", role=role, team=team, name="김철수", is_active=True))
    db_session.commit()

    def look(module: Any, address: str, user_id: int, headers: dict[str, str], cookie: str) -> dict[str, Any]:
        db_session.remove()
        client = app.test_client()
        with client.session_transaction() as kept:
            kept["user_id"] = user_id
        if cookie:
            client.set_cookie("foms_partner_org", cookie)
        capsys.readouterr()
        caplog.clear()
        with pytest.MonkeyPatch.context() as patch, caplog.at_level(logging.ERROR), watching(app) as seen:
            # 새 템플릿이 옛것과 같은지는 test_same_l1h_a.py 와 test_same_l1h_b.py 가 본다. 여기서는 옛 템플릿에 그려 건넨 값을 견준다.
            patch.setattr(module, "render_template", lambda _name, **given: render_template("orders/index.html", **given))
            patch.setitem(app.view_functions, "order_pages.index", module.index)
            patch.setitem(app.view_functions, "order_pages.orders_index_alias", module.orders_index_alias)
            answer = client.get(address, headers=headers)
        with client.session_transaction() as kept:
            left = {name: value for name, value in kept.items() if name in ("user_id", "_flashes")}
        return {"status": answer.status_code, "html": answer.get_data(as_text=True), "session": left,
                "place": answer.headers.get("Location"), "part": answer.headers.get("X-FOMS-GNAV-FRAGMENT"),
                "printed": capsys.readouterr().out,
                "logged": [(one.name, one.getMessage()) for one in caplog.records], **seen}

    def both(address: str, user_id: int = FIRST_USER, headers: dict[str, str] | None = None, cookie: str = "") -> dict[str, Any]:
        given = (address, user_id, headers or {}, cookie)
        look(old, *given)  # 처음에만 읽고 기억해 두는 것을 미리 읽힌다
        was, now = look(old, *given), look(new, *given)
        for name in was:
            assert now[name] == was[name], name
        return now

    return both


def shown(answer: dict[str, Any]) -> list[int]:
    """화면에 나온 주문 번호에서 첫 번호를 뺀 것."""
    return [int(row["id"]) - FIRST_ORDER for row in answer["drawn"][0]["orders"]]


@pytest.fixture
def mixed(add: Callable[..., int]) -> None:
    """거르는 값마다 걸리는 주문과 안 걸리는 주문."""
    db_session.add(PartnerOrg(id=1_100_501, name="가나 가구"))
    db_session.commit()
    add(status="RECEIVED", is_regional=False, notes="문 앞", received_time="09:10", completion_date="2026-05-05")
    add(status="MEASURE", is_regional=True, options="옵션 하나", measurement_date="2026-02-02", measurement_time="11:20")
    add(full_document(), status="MEASURE", is_regional=False, payment_amount=777, manager_name="김철수")
    add(status="DRAWING", is_regional=True, partner_org_id=1_100_501, scheduled_date="2026-04-04")
    add(status="DELETED")


@pytest.mark.parametrize("query, expected", [
    ("", [3, 2, 1, 0]), ("?status=ALL", [3, 2, 1, 0]), ("?status=MEASURE", [2, 1]), ("?status=MEASURED", [2, 1]),
    ("?status=", [3, 2, 1, 0]), ("?status=없는단계", []), ("?region=metro", [2, 0]), ("?region=regional", [3, 1]),
    ("?region=other", [3, 2, 1, 0]), ("?status=MEASURE&region=regional", [1]),
    ("?search=홍길동&status=DRAWING&region=regional", [2]), ("?q=옵션", [1]), ("?search=%20&q=09:10", [0]),
    ("?search=2026-04-04", [3]), ("?search=2026-05-05", [0]), ("?search=문 앞", [0]), ("?search=11:20", [1]),
    ("?partner_org=all", [3]), ("?partner_org=1100501", [3]), ("?partner_org=이상한값", []),
    ("?page=2", []), ("?page=글자", [3, 2, 1, 0]),
    (f"?filter_id={FIRST_ORDER}", [0]), ("?filter_payment_amount=777", [2]), ("?filter_status=MEAS", [2, 1]),
    ("?filter_notes=문&filter_options=", [0]), ("?filter_notes=문&filter_options=하나", []), ("?filter_없는칸=1", [3, 2, 1, 0]),
])
def test_each_filter(open_both: Open, mixed: None, query: str, expected: list[int]) -> None:
    answer = open_both("/" + query)
    assert answer["status"] == 200 and shown(answer) == expected
    assert answer["part"] is None and answer["drawn"][0]["parent_template"] == "'orders/layout.html'"


@pytest.mark.parametrize("column", new_listing.FILTERABLE_COLUMNS)
def test_each_column_filter(open_both: Open, mixed: None, column: str) -> None:
    answer = open_both(f"/?filter_{column}=2&status=MEASURE&region=metro")
    assert answer["drawn"][0]["active_column_filters"] == repr({column: "2"})


def test_partner_kept_in_cookie(open_both: Open, mixed: None) -> None:
    assert shown(open_both("/", cookie="all")) == [3]
    assert shown(open_both("/?partner_org=", cookie="all")) == [3, 2, 1, 0]


def test_hundred_orders_a_page(open_both: Open, add: Callable[..., int]) -> None:
    for _ in range(103):
        add()
    first, second = open_both("/"), open_both("/?page=2")
    assert len(shown(first)) == 100 and shown(second) == [2, 1, 0] and first["drawn"][0]["total_orders"] == "103"


def test_values_of_a_row(open_both: Open, add: Callable[..., int]) -> None:
    empty = {"customer": {}, "orderer": {"name": "  "}}
    documents = [
        full_document(source=new_listing.SOURCE_MARKER),
        full_document(items=[{"name": "신발장"}], site={"address_main": "부산"}, source="OTHER"),
        full_document(items=[{}, {"name": "둘째"}], parties=empty, site={}, schedule={}),
        full_document(items=[], parties=None, site=None, schedule=None, flags="이상한 값", workflow="이상한 값"),
        full_document(schedule={"measurement": None, "construction": None}, flags={"happy_call": None}, workflow={"stage": "happycall"}),
        full_document(workflow={"stage": "MEASURE"}), json.dumps(full_document()), "읽지 못하는 글", {},
    ]
    for document in documents:
        add(document, measurement_date="2025-01-01")
    add(full_document(), is_erp_order=False, options=json.dumps({"online_options_summary": "색 : 흰색\n발주사 : 다라 가구\n끝"}))
    for options in ('{"online_options_summary": ""}', "[1]", "{틀린 글", '{"online_options_summary": "없음"}'):
        add(options=options, status="HAPPYCALL")

    rows = {int(row["id"]) - FIRST_ORDER: row for row in open_both("/")["drawn"][0]["orders"]}
    assert rows[0]["product"] == "'붙박이장 외 2개'" and rows[0]["orderer_name"] == "'가나 가구'"
    assert rows[0]["scheduled_date"] == "'2026-03-01'" and rows[0]["happy_call"] == "'ABSENT'" and rows[0]["channel_source"] == "'NAVER'"
    assert rows[1]["product"] == "'신발장'" and rows[1]["address"] == "'부산'" and rows[1]["channel_source"] == "None"
    assert rows[2]["product"] == "'장'" and rows[2]["orderer_name"] == "''" and rows[2]["measurement_date"] == "'2025-01-01'"
    assert rows[5]["happy_call"] == "''" and rows[9]["orderer_name"] == "'다라 가구'" and rows[9]["customer_name"] == "'이영희'"
    assert "orderer_name" not in rows[10]


def test_happy_call_stages(open_both: Open, add: Callable[..., int]) -> None:
    """해피콜 표시는 접수와 해피콜 단계에서만 보인다. 주문서에 단계가 없으면 주문의 상태로 본다."""
    for stage, status in (("RECEIVED", "MEASURE"), ("happycall", "MEASURE"), ("MEASURE", "RECEIVED"),
                          (None, "RECEIVED"), (None, "HAPPYCALL"), (None, "MEASURE")):
        add(full_document(workflow={"stage": stage}), status=status)
    rows = {int(row["id"]) - FIRST_ORDER: row["happy_call"] for row in open_both("/")["drawn"][0]["orders"]}
    assert [rows[number] for number in range(6)] == ["'ABSENT'", "'ABSENT'", "''", "'ABSENT'", "'ABSENT'", "''"]


def test_name_picked_first(open_both: Open, add: Callable[..., int]) -> None:
    """제품 이름 칸이 둘 다 차 있을 때와, 옵션의 발주사가 빈칸이나 다음 줄에 있을 때."""
    add(full_document(items=[{"product_name": "붙박이장", "name": "신발장"}]))
    for summary in ("발주사 :   다라 가구  \n끝", "발주사 : \n마바 가구\n끝"):
        add(options=json.dumps({"online_options_summary": summary}))
    last, middle, first = open_both("/")["drawn"][0]["orders"]
    assert first["product"] == "'붙박이장'"
    assert (middle["orderer_name"], last["orderer_name"]) == ("'다라 가구'", "'마바 가구'")


def test_listing_leaves_the_order_alone(app: Flask, add: Callable[..., int]) -> None:
    """목록에 보일 값은 베낀 것에만 적는다. 원래 주문에 적으면 다음 저장 때 함께 저장된다."""
    add(full_document())
    with app.test_request_context("/"):
        db = db_session()
        [row] = new_listing.list_values(db, new_listing.read_filter(request.args, "", ""))["orders"]
        assert row.customer_name == "홍길동" and not db.dirty
        assert db.get(Order, FIRST_ORDER).customer_name == "이영희"


def test_zero_deposit_is_shown(open_both: Open, add: Callable[..., int], monkeypatch: pytest.MonkeyPatch) -> None:
    add(full_document())
    for module in (old, new_listing):
        monkeypatch.setattr(module, "erp_deposit_amount_from_structured", lambda _document: 0)
    assert open_both("/")["drawn"][0]["orders"][0]["payment_amount"] == "0"


def test_only_the_middle_part(open_both: Open, mixed: None) -> None:
    for answer in (open_both("/", headers={"X-FOMS-GNAV": "1"}), open_both("/?view=nav-fragment")):
        assert answer["part"] == "1" and answer["drawn"][0]["parent_template"] == "'orders/gnav_swap_shell.html'"


def test_sent_to_own_first_screen(open_both: Open, monkeypatch: pytest.MonkeyPatch) -> None:
    maker = open_both("/?status=MEASURE", user_id=FIRST_USER + 1)
    assert maker["status"] == 302 and maker["place"] == "/erp/production/home?status=MEASURE"
    for module in (old, new):
        monkeypatch.setattr(module, "should_use_erp_mobile_home", lambda _user_id, _request: True)
    phone = open_both("/?status=MEASURE")
    assert phone["status"] == 302 and phone["place"].startswith("/erp/dashboard")


def test_old_address(open_both: Open) -> None:
    answer = open_both("/orders/?status=MEASURE")
    assert answer["status"] == 302 and answer["place"].endswith("/?status=MEASURE")


@pytest.mark.parametrize("log_fails", [False, True])
def test_broken_order_sends_back_to_login(open_both: Open, app: Flask, add: Callable[..., int],
                                          monkeypatch: pytest.MonkeyPatch, log_fails: bool) -> None:
    add(full_document(parties={"customer": "글"}))
    if log_fails:
        monkeypatch.setattr(app.logger, "exception", lambda *_args: 1 / 0)
    answer = open_both("/")
    assert answer["status"] == 302 and answer["place"].startswith("/login") and "user_id" not in answer["session"]
    assert "다시 로그인해주세요" in str(answer["session"]) and "'str' object has no attribute 'get'" in answer["printed"]
    assert len(answer["logged"]) == (0 if log_fails else 1)


def test_unreadable_letters_show_an_empty_list(open_both: Open, mixed: None, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail() -> None:
        raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "틀린 글자")

    for module in (old, new):
        monkeypatch.setattr(module, "get_db", fail)
    whole, part = open_both("/?status=MEASURE&page=3"), open_both("/", headers={"X-FOMS-GNAV": "1"})
    assert whole["status"] == 200 and shown(whole) == [] and whole["drawn"][0]["page"] == "1" and part["part"] == "1"
    assert whole["drawn"][0]["user"] == "None" and "인코딩 오류" in whole["printed"]
