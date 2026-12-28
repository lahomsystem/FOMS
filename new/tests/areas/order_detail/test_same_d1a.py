"""통화 기록 · QR 그림 · 라벨을 나눈 새 코드가 옛 코드와 같은 답 · 같은 줄 · 같은 SQL 차례를 내는지 견준다."""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from typing import Any

import pytest
from flask import Flask, make_response, session
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.exceptions import HTTPException

from db import db_session, engine
from foms.api import orders as old_api
from foms.areas.order_detail.routes import api as new_api
from foms.areas.order_detail.routes import page as new_page
from foms.areas.order_detail.service import call_log as new_log
from foms.core.area import one_job
from foms.services.common import dashboard_cache
from foms.web.orders import dashboard as old_page
from models import Base, Order, User
from tests.areas.order_quest.conftest import _empty_tables, _Watch, plain
from tests.support.confirm_seed import seed_user

FIRST_ORDER = 1_090_001
USERS = {"cs": 990_001, "viewer": 990_002, "noname": 990_003}
LOGGER = "foms.api.orders.call_log"


class Desk:
    """빈 DB 에 자료를 심고 주소를 부르는 자리. 옛 코드와 새 코드가 같은 번호를 쓴다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch) -> None:
        self.app, self.is_new, self.next_order = app, is_new, FIRST_ORDER
        self.log: list[str] = []
        self.emptied: list[Any] = []
        patch.setattr(dashboard_cache, "invalidate_dashboard_families", lambda *a, **k: self.emptied.append((a, k)))
        for who, team, role in (("cs", "CS", "STAFF"), ("viewer", "CS", "VIEWER"), ("noname", "CS", "STAFF")):
            actor = seed_user(f"d1a_{who}", team=team, role=role)
            user = db_session.get(User, actor.id)
            user.id = USERS[who]
            user.name = "" if who == "noname" else "홍길동"
            db_session.commit()

    def order(self, doc: Any = None, **columns: Any) -> int:
        number, self.next_order = self.next_order, self.next_order + 1
        values = {"received_date": "2026-01-01", "customer_name": "손님", "phone": "010-0000-0000", "address": "서울",
                  "product": "장", "status": "RECEIVED", "is_erp_order": True, "erp_stage_code": "RECEIVED",
                  "structured_data": {} if doc is None else doc, **columns}
        db_session.add(Order(id=number, **values))
        db_session.commit()
        return number

    def ask(self, view: Callable[..., Any], order_id: int, who: str | None = "cs", username: str | None = "로그인",
            **request: Any) -> Any:
        """주소 함수를 한 번 부르고 답(또는 오류)을 견줄 수 있는 모양으로 돌려준다."""
        db_session.remove()
        with self.app.test_request_context(f"/x/{order_id}", method="POST", **request), one_job(), _Watch(self.log):
            if who:
                session["user_id"] = USERS[who]
            if username:
                session["username"] = username
            try:
                response = make_response(view.__wrapped__(order_id))
                answer = (response.status_code, sorted((k, v) for k, v in response.headers.items() if k != "Date"), response.get_data())
            except HTTPException as error:
                answer = ("중단", error.code)
            except Exception as error:  # noqa: BLE001 — 옛것이 터지면 새것도 같이 터지는지 본다
                answer = ("오류", type(error).__name__, str(error))
        db_session.rollback()
        return plain(answer) if isinstance(answer[-1], str) else _readable(answer)

    def call(self, order_id: int, body: Any = None, **more: Any) -> Any:
        view = new_api.api_order_call_log if self.is_new else old_api.api_order_call_log
        if body is not None:
            more["json"] = body
        return self.ask(view, order_id, **more)

    def rows(self) -> dict[str, list[str]]:
        db_session.remove()
        with engine.connect() as conn:
            found = {t.name: [plain(dict(row._mapping)) for row in conn.execute(t.select())]
                     for t in Base.metadata.sorted_tables if t is not User.__table__}
        return {name: rows for name, rows in found.items() if rows}


def _readable(answer: tuple) -> Any:
    """답 본문의 때 · 임의 번호만 지운다. QR 그림은 바이트 그대로 둔다."""
    if len(answer) != 3:
        return answer
    status, headers, body = answer
    if dict(headers).get("Content-Type", "").startswith("image/"):
        return status, headers, body
    # 싣는 스타일 · 스크립트 파일은 새 묶음으로 바뀌었다. 무엇을 싣는지는 test_same_d1h.py 가 본다.
    text = re.sub(r"\s*(<link\b[^>]*>|<script\b.*?</script>)", "", body.decode(), flags=re.S)
    return status, plain([h for h in headers if h[0] != "Content-Length"]), plain(text)


@pytest.fixture
def both(app: Flask) -> Callable[[Callable[[Desk], Any]], Any]:
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> Any:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch)
                answers = story(desk)
            seen.append((answers, desk.rows(), desk.emptied, desk.log))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert now == was
        return seen[1]

    return run


def test_denied_and_bad_request(both: Any) -> None:
    def story(desk: Desk) -> Any:
        number = desk.order()
        ok = {"result": "connected"}
        return [
            desk.call(number, ok, who="viewer"),
            desk.call(number, ok, who=None),
            desk.call(number),
            desk.call(number, {"result": "nope"}),
            desk.call(number, {**ok, "memo": 3}),
            desk.call(number, {**ok, "measurement_date": "내일"}),
            desk.call(number, ["목록"]),
            desk.call(1_099_999, ok),
            desk.call(1_099_999, ok, headers={"If-Match": "x"}),
            desk.call(number, ok, headers={"If-Match": "x"}),
            desk.call(number, ok, headers={"If-Match": '"999"'}),
        ]

    answers, rows, emptied, _log = both(story)
    assert [a[0] for a in answers[:6]] == [403, 401, 400, 400, 400, 400]
    assert [a[0] for a in answers[7:10]] == [404, 404, 400] and answers[10][0] in (409, 412)
    assert not emptied and "order_events" not in rows


def test_saved_calls(both: Any) -> None:
    def story(desk: Desk) -> Any:
        old_calls = [{"memo": str(i)} for i in range(50)]
        full = desk.order({"calls": old_calls, "schedule": {"measurement": {"date": "2026-02-01", "time": "9"}}})
        odd = desk.order({"calls": "이상", "schedule": {"measurement": None}})
        empty = desk.order()
        return [
            desk.call(full, {"result": "no_answer", "memo": " 메모 " + "가" * 1200}, headers={"If-Match": ' "1" '}),
            desk.call(full, {"result": "connected", "measurement_date": "2026-02-01"}, who="noname"),
            desk.call(full, {"result": "callback", "measurement_date": " 2026-03-04 "}, who="noname", username=None),
            desk.call(odd, {"result": "schedule_confirmed", "measurement_date": "2026-03-05"}),
            desk.call(empty, {"result": "connected", "memo": None}),
        ]

    answers, rows, emptied, _log = both(story)
    assert [a[0] for a in answers] == [200] * 5
    assert (("orders", "measurement"), {}) in emptied
    assert "SYSTEM" in str(rows["orders"]) and "로그인" in str(rows["orders"])
    assert any("MEASUREMENT_DATE_CHANGED" in row for row in rows["order_events"])


def test_same_key_again(both: Any) -> None:
    def story(desk: Desk) -> Any:
        number = desk.order()
        key = {"Idempotency-Key": " 열쇠-d1a "}
        first = desk.call(number, {"result": "connected"}, headers=key)
        again = desk.call(number, {"result": "connected"}, headers=key)
        other = desk.call(number, {"result": "no_answer"}, headers=key)
        order = db_session.get(Order, number)
        order.structured_data = {}
        flag_modified(order, "structured_data")
        db_session.commit()
        emptied_calls = desk.call(number, {"result": "connected"}, headers=key)
        return [first, again, other, emptied_calls]

    answers = both(story)[0]
    assert [a[0] for a in answers] == [200, 200, 409, 200]
    assert '"calls_count":0' in answers[3][2].replace(" ", "").replace("\\n", "")


def test_save_breaks_and_log_names(both: Any, caplog: pytest.LogCaptureFixture) -> None:
    def story(desk: Desk) -> Any:
        broken = desk.order()
        with engine.begin() as conn:  # 저장 리스너를 거치지 않고 모양이 깨진 문서를 심는다
            conn.execute(Order.__table__.update().where(Order.id == broken).values(structured_data={"schedule": "글"}))
        fine = desk.order()
        caplog.clear()
        first = desk.call(broken, {"result": "connected", "measurement_date": "2026-03-05"})

        def fail(*_a: Any, **_k: Any) -> None:
            raise RuntimeError("비우기 실패")

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(dashboard_cache, "invalidate_dashboard_families", fail)
            second = desk.call(fine, {"result": "connected", "measurement_date": "2026-03-05"})
        said = [(r.name, r.levelname, r.getMessage()) for r in caplog.records if "call-log" in r.getMessage()]
        return [first, second, said]

    with caplog.at_level(logging.WARNING):
        first, second, said = both(story)[0]
    assert first[0] == 500 and second[0] == 200
    assert [(name, level) for name, level, _ in said] == [(LOGGER, "ERROR"), (LOGGER, "WARNING")]


def test_body_and_headers_read_late(app: Flask) -> None:
    def never(*_a: Any) -> Any:
        raise AssertionError("아직 읽을 때가 아니다")

    with app.test_request_context("/x"):
        assert new_log.log_call_response(1, None, None, never, never)[1] == 401
        actor = seed_user("d1a_late", team="CS")
        assert new_log.log_call_response(1_099_999, actor.id, None, lambda: {"result": "connected"}, never)[1] == 404


def test_qr(both: Any) -> None:
    def story(desk: Desk) -> Any:
        number = desk.order()
        view = new_api.api_order_qr_svg if desk.is_new else old_api.api_order_qr_svg
        return [desk.ask(view, number), desk.ask(view, 1_099_999)]

    found, missing = both(story)[0]
    assert found[0] == 200 and found[2].startswith(b"<?xml") and missing[0] == 404


def test_label(both: Any) -> None:
    def story(desk: Desk) -> Any:
        numbers = [
            desk.order({"parties": {"customer": {"name": "김철수"}}, "items": [{"product_name": "붙박이장"}, {"name": "신발장"}]}),
            desk.order({"items": [{"name": "신발장"}]}),
            desk.order('{"parties": {"customer": {"name": "이영희"}}}'),
            desk.order("깨진 글"),
            desk.order("[]"),
            desk.order({"items": "x"}, product=""),
        ]
        view = new_page.erp_order_label if desk.is_new else old_page.erp_order_label
        return [desk.ask(view, number) for number in [*numbers, 1_099_999]]

    answers = both(story)[0]
    assert "김철수" in answers[0][2] and "외 1개" in answers[0][2] and "이영희" in answers[2][2]
    assert answers[-1] == plain(("중단", 404)) or answers[-1] == ("중단", 404)
