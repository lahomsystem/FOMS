"""폼을 읽고 바뀐 칸을 모아 글로 쓰는 새 코드가 옛 코드와 같은 답 · 안내 글 · SQL 을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from flask import Flask, g, get_flashed_messages, make_response, session
from sqlalchemy import event

from db import db_session, engine
from foms.areas.order_edit.routes import edit_form as new_form
from foms.areas.order_edit.service.change_words import describe_order_changes
from foms.areas.order_edit.service.edit_document import apply_edit_to_structured_data
from foms.areas.order_edit.service.edit_form import parse_order_options
from foms.services.audit_message_display import FIELD_LABELS
from foms.web.orders import edit as old
from models import Order, User
from tests.support.item_construction_seed import BLOCKED, FLAG, seed_sd
from tests.support.new_names import find

ORDER, PERSON = 1_180_001, 1_080_001
NAMES = ("received_date", "received_time", "customer_name", "phone", "address", "product", "notes", "status",
         "measurement_date", "measurement_time", "completion_date", "manager_name", "scheduled_date",
         "as_received_date", "as_completed_date", "shipping_scheduled_date", "options_data_json_to_save")
DATES = NAMES[8:11] + NAMES[12:16]
DIRECT = ("product_name", "standard", "internal", "color", "option_detail", "handle", "misc", "quote")
_WHEN = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?|datetime\.datetime\([^)]*\)")

Pair = tuple[Callable[..., Any], Callable[..., Any]]
READ: Pair = (find(old, "_read_edit_form_values"), new_form.read_edit_form_values)
COLLECT: Pair = (find(old, "_collect_edit_changes"), new_form.collect_edit_changes)
ANSWER: Pair = (find(old, "_log_and_respond_order_edit"), new_form.log_and_respond_order_edit)
APPLY: Pair = (find(old, "_apply_edit_to_structured_data"), apply_edit_to_structured_data)
PARSE: Pair = (find(old, "_parse_order_options"), parse_order_options)
DESCRIBE: Pair = (find(old, "_describe_order_changes"), describe_order_changes)


@contextmanager
def watched(log: list[str]) -> Iterator[None]:
    """안에서 나간 SQL 과 커밋을 차례대로 적는다. 돌릴 때마다 달라지는 때는 지운다."""
    def ran(_conn: Any, _cursor: Any, statement: str, values: Any, _context: Any, _many: bool) -> None:
        log.append(_WHEN.sub("<때>", f"{statement} {values!r}"))

    def committed(_conn: Any) -> None:
        log.append("커밋")

    event.listen(engine, "after_cursor_execute", ran)
    event.listen(engine, "commit", committed)
    try:
        yield
    finally:
        event.remove(engine, "after_cursor_execute", ran)
        event.remove(engine, "commit", committed)


def answer_of(run: Callable[[], Any]) -> Any:
    """돌려준 값. 예외가 나면 그 이름과 글."""
    try:
        return run()
    except Exception as error:
        return type(error).__name__, str(error)


def same(pair: Pair, *args: Any) -> Any:
    """DB 를 안 쓰는 함수 둘에 같은 값을 넣어 답이 같은지 보고 그 답을 준다."""
    was, now = (answer_of(lambda code=code: code(*copy.deepcopy(args))) for code in pair)
    assert repr(now) == repr(was)
    return now


class Desk:
    """저장된 주문 하나를 옛 코드와 새 코드로 차례로 고쳐 보는 자리."""

    def __init__(self, app: Flask) -> None:
        self.app = app
        db_session.add(User(id=PERSON, username="same_e1a", password="x", name="홍길동", role="ADMIN", team="CS"))
        db_session.commit()

    def order(self, **changed: Any) -> None:
        """시험할 주문을 새로 심는다(앞의 것은 지운다)."""
        db_session.remove()
        db_session.query(Order).filter(Order.id == ORDER).delete()
        columns = {"received_date": "2026-01-01", "customer_name": "김철수", "phone": "010-0000-0000", "address": "서울 1",
                   "product": "장", "status": "RECEIVED", "is_erp_order": False, **changed}
        db_session.add(Order(id=ORDER, **columns))
        db_session.commit()

    def both(self, pair: Pair, form: dict[str, Any], call: Callable[..., Any], *,
             role: str | None = "ADMIN", headers: dict[str, str] | None = None) -> tuple[Any, list[tuple[str, str]]]:
        """같은 폼으로 둘을 돌려 답 · 안내 글 · SQL · 주문에 남은 값이 같은지 보고 (답, 안내 글)을 준다."""
        seen = []
        for code in pair:
            db_session.remove()
            order, log = db_session.get(Order, ORDER), []
            with self.app.test_request_context("/edit/1", method="POST", data=form, headers=headers):
                session["user_id"] = PERSON
                g.current_user = User(role=role, team="SALES") if role else None
                with watched(log):
                    answer = answer_of(lambda code=code, order=order: call(code, order))
                    db_session.flush()
                told = get_flashed_messages(with_categories=True)
            order = db_session.get(Order, ORDER)  # 기록을 남기면 세션이 닫히므로 다시 집는다
            left = {column.name: getattr(order, column.name) for column in Order.__table__.columns}
            seen.append((repr(answer), told, log, _WHEN.sub("<때>", repr(left))))
            db_session.rollback()
        for was, now in zip(*seen, strict=True):
            assert now == was
        return answer, told

    def read(self, form: dict[str, Any]) -> tuple[Any, list[tuple[str, str]]]:
        return self.both(READ, form, lambda code, order: code(order, db_session))

    def collect(self, form: dict[str, Any], role: str | None = "ADMIN", **values: Any) -> tuple[Any, list[tuple[str, str]]]:
        """폼에서 읽은 값 그대로(values 로 준 칸만 바꿔) 바뀐 칸을 모은다."""
        def call(code: Callable[..., Any], order: Order) -> Any:
            read = dict(zip(NAMES, READ[0](order, db_session), strict=True))
            return code(order, **{**read, **values})
        return self.both(COLLECT, form, call, role=role)


@pytest.fixture
def desk(app: Flask) -> Iterator[Desk]:
    yield Desk(app)
    db_session.remove()
    db_session.query(Order).filter(Order.id == ORDER).delete()
    db_session.query(User).filter(User.id == PERSON).delete()
    db_session.commit()


@pytest.mark.parametrize("options", [
    None, "", "그냥 글", " ", "[1]", "3", "null", '"글"', "{}", '{"모름": 1}', "{잘못",
    *(json.dumps(value, ensure_ascii=False) for value in (
        {"option_type": "online", "online_options_summary": "흰색"}, {"option_type": "online"},
        {"option_type": "direct"}, {"option_type": "direct", "online_options_summary": "흰색"},
        {"option_type": "direct", "details": {name: f"값 {name}" for name in DIRECT}},
        {"option_type": "direct", "details": {"color": None, "모름": 1}},
        {"option_type": "direct", "details": 3}, {"option_type": "direct", "details": None},
        {"option_type": "direct", "details": "product_name"}, {"option_type": "direct", "details": ["color"]},
        {"option_type": "online", "details": {"color": "흰색"}}, {"option_type": "다른 것", "online_options_summary": "x"},
        {"option_type": None}, {"option_type": ["x"]}, {"product_name": "장", "제품명": "문"}, {"quote": 0},
        {"제품명": "장", "규격": "1", "내부": "2", "색상": "3", "상세옵션": "4", "손잡이": "5", "기타": "6", "견적내용": "7"},
        {"견적내용": None},
    )),
])
def test_parse_options(options: str | None) -> None:
    same(PARSE, Order(options=options))


def test_parse_options_reads_each_shape() -> None:
    assert same(PARSE, Order(options='{"제품명": "장"}'))[2]["product_name"] == "장"
    assert same(PARSE, Order(options='{"color": "흰색"}'))[0] == "direct"
    assert same(PARSE, Order(options="그냥 글"))[:2] == ("online", "그냥 글")


@pytest.mark.parametrize("name", [*NAMES[:-1], "options_online", *(f"direct_{name}" for name in DIRECT)])
@pytest.mark.parametrize("value", ["", "  ", "숫자 아님", "2026-02-03"])
def test_read_one_field(desk: Desk, name: str, value: str) -> None:
    desk.order(options="옛 옵션", notes="메모", manager_name="이영희", **{day: "2026-01-05" for day in DATES})
    kind = {"option_type": "direct" if name.startswith("direct_") else "online"} if name not in NAMES else {}
    answer, _ = desk.read({name: value, **kind})
    assert value in (answer[-1] if kind else answer)


def test_read_nothing_sent_keeps_the_order(desk: Desk) -> None:
    desk.order(options="옛 옵션")
    answer, told = desk.read({})
    assert answer[:8] == ("2026-01-01", "", "김철수", "010-0000-0000", "서울 1", "장", "", "RECEIVED")
    assert (answer[-1], told) == ("옛 옵션", [])


@pytest.mark.parametrize("customer", [
    {"name": " 이영희 ", "phone": " 010-1111-1111 "}, {"name": "  ", "phone": ""}, {"name": None}, {}, None, "글", {"name": 3},
])
def test_read_customer_from_document(desk: Desk, customer: Any) -> None:
    desk.order(is_erp_order=True, structured_data={"parties": {"customer": customer}})
    desk.read({})
    desk.read({"customer_name": "", "phone": ""})


@pytest.mark.parametrize("target", ["RECEIVED", "CONSTRUCTION", "CS", "COMPLETED", "AS_COMPLETED", "모름", ""])
@pytest.mark.parametrize("status", ["CONSTRUCTION", "AS_RECEIVED"])
@pytest.mark.parametrize("kind", ["partial", "plain"])
def test_read_status_that_may_not_change(desk: Desk, monkeypatch: pytest.MonkeyPatch, target: str, status: str, kind: str) -> None:
    monkeypatch.setenv(FLAG, "1")
    desk.order(is_erp_order=True, erp_stage_code="CONSTRUCTION", status=status, structured_data=seed_sd("CONSTRUCTION", kind))
    answer, told = desk.read({"status": target})
    if (target, status, kind) == ("CS", "CONSTRUCTION", "partial"):
        assert (answer[7], told[0][0]) == ("CONSTRUCTION", "warning")
        assert BLOCKED in told[0][1]
    if (target, status) == ("CS", "AS_RECEIVED"):
        assert (answer[7], [kind for kind, _ in told]) == ("AS_RECEIVED", ["info"])


def test_read_uses_fresh_dates_after_the_lock(desk: Desk, monkeypatch: pytest.MonkeyPatch) -> None:
    """문지기가 주문을 새로 읽은 뒤의 날짜와, 그 앞에 읽은 접수일을 옛 코드와 같은 차례로 쓴다."""
    def gate(_db: Any, order: Order, _target: str) -> bool:
        for name in NAMES[:-1]:
            setattr(order, name, "새로 읽음")
        return True

    desk.order()
    monkeypatch.setattr(old, "items_gate_blocks_locked", gate)
    monkeypatch.setattr("foms.areas.order_edit.service.edit_form.items_gate_blocks_locked", gate)
    answer, _ = desk.read({"status": "CS"})
    assert "새로 읽음" not in answer[:7]
    assert set(answer[7:16]) == {"새로 읽음"}


def test_collect_every_field_in_order(desk: Desk) -> None:
    desk.order(payment_amount=5)
    form = {name: f"새 {name}" for name in NAMES[:-1]} | {
        "option_type": "online", "is_regional": "on", "is_self_measurement": "on", "measurement_completed": "on",
        "construction_type": "하우드", "payment_amount": "1,200"}
    (changes, *rest), told = desk.collect(form)
    assert list(changes) == [*NAMES[:6], "options", *NAMES[6:16], "is_regional", "is_self_measurement",
                             "measurement_completed", "construction_type", "payment_amount"]
    assert (rest, told) == ([True, True, "하우드 시공", 1200], [])


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("value", [None, "", " ", "다른 값"])
def test_collect_one_field(desk: Desk, name: str, value: str | None) -> None:
    desk.order()
    desk.collect({}, **{name: value})


@pytest.mark.parametrize("amount", ["", " ", ",", "0", "1,000", " 7 ", "-3", "1.5", "천원", "１２"])
@pytest.mark.parametrize("had", [None, 0, 1000])
def test_collect_payment(desk: Desk, amount: str, had: int | None) -> None:
    desk.order(payment_amount=had)
    answer, told = desk.collect({"payment_amount": amount})
    desk.collect({})
    if amount == "천원":
        assert answer == ("ValueError", "Invalid payment amount")
        assert told == [("error", "결제금액은 숫자만 입력해주세요.")]


@pytest.mark.parametrize("role", ["ADMIN", "STAFF", "VIEWER", None])
@pytest.mark.parametrize("had", [None, "하우드 시공", "모름", " "])
@pytest.mark.parametrize("regional", [True, False])
def test_collect_regional(desk: Desk, role: str | None, had: str | None, regional: bool) -> None:
    desk.order(is_regional=regional, construction_type=had, is_self_measurement=regional, measurement_completed=regional)
    for kind in (None, "", " ", "협력사", "협력사 시공", "아무거나"):
        form = {} if kind is None else {"construction_type": kind}
        desk.collect(form, role)
        desk.collect({**form, "is_regional": "on", "is_self_measurement": "", "measurement_completed": "on"}, role)


def test_collect_switch_keeps_the_empty_old_value(desk: Desk) -> None:
    empty = dict.fromkeys(("is_regional", "is_self_measurement", "measurement_completed"))
    desk.order()
    db_session.query(Order).filter(Order.id == ORDER).update(empty)
    db_session.commit()
    changes = desk.collect({"is_self_measurement": "on"})[0][0]
    assert changes["is_self_measurement"] == {"old": None, "new": True}
    assert "is_regional" not in changes


def test_collect_regional_answers(desk: Desk) -> None:
    desk.order()
    assert desk.collect({"is_regional": "on"}) == (
        ("ValueError", "Missing construction_type"), [("error", "지방주문 구분(하우드/협력사)을 선택해주세요.")])
    assert desk.collect({"is_regional": "on", "construction_type": "모름"}) == (
        ("ValueError", "Invalid construction_type"), [("error", "시공 구분은 하우드 시공 또는 협력사 시공만 가능합니다.")])
    desk.order(is_regional=True, construction_type="하우드 시공")
    changes, still_regional, *_ = desk.collect({}, "STAFF")[0]
    assert still_regional and "is_regional" not in changes


@pytest.mark.parametrize("erp", [True, False])
@pytest.mark.parametrize("status", ["RECEIVED", "AS_RECEIVED", "AS_COMPLETED"])
@pytest.mark.parametrize("document", [
    None, {}, [], "[1]", '{"schedule": {}}', "글", {"parties": None}, {"parties": "글"}, {"parties": {"customer": None}},
    {"parties": {"customer": {"name": "김철수", "phone": "1", "memo": "둠"}}, "site": {"address": "서울 1"}},
    {"schedule": {"measurement": {"date": "2026-01-01", "memo": "둠"}, "construction": {"date": "2026-01-02"}}},
    {"schedule": None}, {"schedule": {"measurement": 3}},
])
def test_apply_to_document(desk: Desk, document: Any, status: str, erp: bool) -> None:
    desk.order(is_erp_order=erp, status=status, structured_data=document, address=" 부산 2 ")
    for values in (("2026-02-01", "10:00", "2026-02-02", "이영희", "010-2222-2222"), ("", "", "", "", ""), (None,) * 5, (" ",) * 5):
        desk.both(APPLY, {}, lambda code, order, values=values: code(order, *values))


def test_apply_changes_are_named_like_the_order_page(desk: Desk) -> None:
    desk.order(is_erp_order=True, structured_data={}, address="")
    (_, changes), _ = desk.both(APPLY, {}, lambda code, order: code(order, "2026-02-01", "", "2026-02-02", "이영희", ""))
    assert "schedule.measurement.date" in json.dumps(changes, default=str)
    desk.order(is_erp_order=False, structured_data={})
    assert desk.both(APPLY, {}, lambda code, order: code(order, "2026-02-01", "", "", "", ""))[0] == (False, [])


OPTIONS = [None, "", "없음", " 글 ", "글", "null", "{}", "[1]", "3", {"a": 1}, *(json.dumps(value, ensure_ascii=False) for value in (
    {"option_type": "online", "online_options_summary": "흰색"}, {"option_type": "online", "online_options_summary": ""},
    {"option_type": "online", "online_options_summary": "", "details": {"product_name": "문"}}, {"option_type": "online"},
    {"option_type": "direct", "details": {"product_name": "장", "color": "흰색"}, "online_options_summary": "남은 글"},
    {"option_type": "direct", "details": {"product_name": "장흰", "color": "색"}}, {"option_type": "direct", "details": {"color": "검정"}},
    {"option_type": "direct", "details": {}}, {"option_type": "direct"}, {"option_type": "direct", "details": None},
    {"option_type": "다른 것", "online_options_summary": "가"}, {"option_type": "다른 것", "online_options_summary": "나"},
    {"option_type": "다른 것", "details": {"color": "흰색"}}, {"details": {"product_name": "옛 장"}},
))]


@pytest.mark.parametrize("was", OPTIONS)
def test_describe_options(was: Any) -> None:
    for now in OPTIONS:
        same(DESCRIBE, {"options": {"old": was, "new": now}})


@pytest.mark.parametrize("field", [*FIELD_LABELS, "모르는 칸"])
def test_describe_plain_fields(field: str) -> None:
    values = [None, "", " ", "없음", "RECEIVED", " RECEIVED ", "모름", 0, 1200, True, False]
    for was in values:
        same(DESCRIBE, {field: {"old": was}, "notes": {"new": was}})
        for now in values:
            same(DESCRIBE, {field: {"old": was, "new": now}})


def test_describe_writes_the_same_words() -> None:
    online, direct = '{"option_type": "online", "online_options_summary": "흰색"}', '{"option_type": "direct", "details": {"color": "검정"}}'
    changes = {"status": {"old": "RECEIVED", "new": "모름"}, "options": {"old": online, "new": direct}, "notes": {"old": None, "new": " 새 글 "}}
    lines = same(DESCRIBE, changes)
    assert lines[1:] == [f"{FIELD_LABELS['options']}: 흰색 ⇒ 옵션", f"{FIELD_LABELS['notes']}: 없음 ⇒ 새 글"]
    assert lines[0].endswith(" ⇒ 모름") and "RECEIVED" not in lines[0]


@pytest.mark.parametrize("back", [None, "/regional"])
@pytest.mark.parametrize("referrer", [None, "", "http://localhost/x", "https://example.com/x", "/x"])
@pytest.mark.parametrize("headers", [{}, {"X-Requested-With": "XMLHttpRequest"}])
def test_log_and_answer(desk: Desk, back: str | None, referrer: str | None, headers: dict[str, str]) -> None:
    desk.order()

    def call(code: Callable[..., Any], _order: Order) -> Any:
        said = make_response(code(ORDER, "김철수", ["가", "나"] if back else [], "묶음 번호", [{}, {}], back))
        return said.status_code, said.headers.get("Location"), said.get_data(as_text=True)

    (status, where, _), told = desk.both(ANSWER, {} if referrer is None else {"referrer": referrer}, call, headers=headers)
    assert told == [("success", "주문이 성공적으로 수정되었습니다.")]
    assert (status, where) == (200, None) if headers else status == 302
