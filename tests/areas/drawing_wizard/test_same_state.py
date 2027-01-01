"""마법사 도면을 읽고 저장하는 새 주소가 옛 주소와 같은 답을 주고 같은 것을 남기는지 견준다.

같은 주소를 옛 함수와 새 함수로 한 번씩 부른다. 부르기 전의 DB 를 떠 두었다가 되돌리므로 두 쪽이 똑같은
자료에서 시작하고, 번호까지 같아야 한다. SQL 도 횟수뿐 아니라 차례와 글자까지 견준다.
"""

from __future__ import annotations

import copy
import itertools
import json
import logging
import re
import uuid
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

import pytest
from flask import make_response
from sqlalchemy import event, text
from sqlalchemy.orm import Session

from db import db_session
from foms.api.drawing import wizard as old
from models import Order, OrderAttachment
from tests.areas.drawing_wizard import world
from tests.support.session_login import login_user

from foms.areas.drawing_wizard.routes import state as new  # isort: skip
from foms.areas.drawing_wizard.service import common as new_common  # isort: skip
from tests.support.drawing_new_names import in_code, name_in

from foms.areas.drawing_wizard.service import state as new_state  # isort: skip
from tests.support.short_ids import short

# 물을 때마다 달라지는 헤더. 걸린 시간을 적는 것은 컴퓨터가 바쁘면 옛것끼리도 다르다.
CHANGING_HEADERS = ("Set-Cookie", "Date", "X-Request-ID", "Server-Timing", "X-FOMS-REQ-DIAG")
OLD_ENDPOINT = old.erp_orders_drawing_wizard_bp.name
DRAFTER, ADMIN = ("STAFF", "DRAWING"), ("ADMIN", None)
STAMP = "2026-03-09 00:00:00"
CLOCK = datetime(2026, 3, 10, 1, 0, 0)
LOGGERS = {"foms.api.drawing.wizard", "foms.areas.drawing_wizard.routes.state",
           "foms.areas.drawing_wizard.service.common", "foms.areas.drawing_wizard.service.validate"}


def _sheet(name: str, objects: int = 0, **more: Any) -> dict[str, Any]:
    thing = {"type": "rect", "x": 1, "y": 1, "w": 5, "h": 5, "stroke": "#112233", "strokeWidth": 1}
    return {"id": name, "name": f"도면 {name}", "form": {"memo": "메모"}, "objects": [
        {"id": f"{name}-{i}", **thing} for i in range(objects)], **more}


SENT = {"v": 1, "sheets": [_sheet("s-1", 2), _sheet("s-2", 1)]}
STORED = {"updated_by": 5, "v": 1, "updated_at": STAMP, "updated_by_name": "김철수", "sheets": [_sheet("s-1", 1), "엉뚱한 값"],
          "pending": {"s-1": {"key": "orders/1/drawing_wizard/a.png", "sig": "x"}}, "versions": {"s-1": [{"n": 1}]}}
WHOLE = {"parties": {"customer": {"name": "홍길동"}, "manager": {"name": "이영희"}}, "items": [
    {"product_name": " 붙박이장 ", "width": 100, "depth": 60, "height": 200, "price": "1,200,000"},
    {"product_name": None, "spec": " 규격 ", "price": ""}, {"product_name": "거울", "width": 5, "price": 0, "no_drawing": True},
    {"product_name": "선반", "price": False}], "drawing_status": "PENDING", "workflow": {"stage": "DRAWING"}}
ROUND = {"round_id": "r-1", "no": 1, "status": "WAITING", "history": []}
AS_ORDER = {"status": "COMPLETED", "erp_stage_code": "COMPLETED"}


def _with(wizard: Any, **more: Any) -> dict[str, Any]:
    return {**copy.deepcopy(WHOLE), "drawing_wizard": copy.deepcopy(wizard), **more}


def _as(status: str | None, sheets: list[Any]) -> dict[str, Any]:
    """시공이 끝난 주문. 열린 AS 차수가 있으면 그 상태를 받는다."""
    block = {} if status is None else {"as_drawing": {"current_round_id": "r-1", "rounds": [{**ROUND, "status": status}]}}
    return _with({**STORED, "sheets": sheets}, workflow={"stage": "COMPLETED"}, **block)


def _watch(call: Callable[[], Any], seen: dict[str, Any]) -> Any:
    """부르는 동안의 SQL · 커밋 · 되돌리기를 차례대로 적는다."""
    steps = seen["steps"] = []
    engine, factory = db_session.get_bind(), Session
    listeners = [
        (engine, "before_cursor_execute", lambda _c, _u, sql, values, *_: steps.append((sql, _calm(repr(values))))),
        (factory, "after_commit", lambda _s: steps.append("커밋")),
        (factory, "after_rollback", lambda _s: steps.append("되돌림")),
    ]
    for target, name, listener in listeners:
        event.listen(target, name, listener)
    try:
        return call()
    finally:
        for target, name, listener in listeners:
            event.remove(target, name, listener)


def _calm(text: str) -> str:
    """부를 때마다 달라지는 진짜 시각만 가린다. 시험이 정한 시각은 그대로 둔다."""
    keep = str(CLOCK.date())
    return re.sub(r"(\d{4}-\d\d-\d\d)[T ]\d\d:\d\d:\d\d(\.\d+)?([+-]\d\d:\d\d|Z)?",
                  lambda found: found[0] if found[1] in (keep, STAMP[:10]) else "<때>", text)


@pytest.fixture
def ask(client: Any, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> Callable[..., Any]:
    """같은 요청을 옛 함수와 새 함수에 보내 견주고, (답, 새 함수가 남긴 것)을 준다."""
    caplog.set_level(logging.INFO)
    views, freed = client.application.view_functions, []
    for module in (old, new_common):
        monkeypatch.setattr(module, "invalidate_dashboard_families", lambda *names: freed.append(names))

    def once(code: Any, name: str, send: Callable[[], Any]) -> dict[str, Any]:
        seen: dict[str, Any] = {}
        ticks, numbers = itertools.count(), itertools.count(1)
        monkeypatch.setattr(uuid, "uuid4", lambda: uuid.UUID(int=next(numbers)))
        for module in (old, new_state):
            monkeypatch.setattr(module, "now_utc_naive", lambda: CLOCK + timedelta(seconds=next(ticks)))

        def view(**kwargs: Any) -> Any:
            # 500 답의 글은 앱이 나가기 직전에 다른 글로 바꾸므로, 함수가 준 답을 여기서 적어 둔다.
            given = make_response(getattr(code, name)(**kwargs))
            seen["given"] = (given.status_code, given.get_data(as_text=True), list(given.headers))
            return given

        monkeypatch.setitem(views, f"{OLD_ENDPOINT}.{name}", view)
        freed.clear()
        caplog.clear()
        db_session.remove()
        answer = _watch(send, seen)
        db_session.remove()
        logs = [(r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records if r.name in LOGGERS]
        return {**seen, "status": answer.status_code, "body": answer.get_data(as_text=True), "headers": [
            pair for pair in answer.headers if pair[0] not in CHANGING_HEADERS],
            "logs": logs, "freed": list(freed), "saved": {name: _calm(rows) for name, rows in world.saved().items()}}

    def run(method: str, oid: int, who: Any = DRAFTER, query: str = "", **kwargs: Any) -> tuple[Any, dict[str, Any]]:
        if who is not None:
            login_user(client, who if hasattr(who, "id") else world.person(role=who[0], team=who[1]))
        db_session.commit()
        raw = db_session.connection().connection.driver_connection
        db_session.commit()
        before = raw.serialize()
        name = "api_get_drawing_wizard" if method == "GET" else "api_put_drawing_wizard"
        found = []
        # 첫 번째는 처음 부를 때만 하는 일(캐시 채우기)을 미리 시켜 두는 것이라 견주지 않는다.
        for code in (old, old, new):
            db_session.remove()
            raw.deserialize(before)
            found.append(once(code, name, lambda: client.open(
                f"/api/orders/{oid}/drawing-wizard{query}", method=method, **kwargs)))
        for key, was in found[1].items():
            assert found[2][key] == was, key
        return found[2]["status"], found[2]

    return run


def _json(seen: dict[str, Any]) -> Any:
    return json.loads(seen["body"])


def _doc(seen: dict[str, Any], oid: int) -> Any:
    """저장된 주문 문서."""
    row, = [r for r in json.loads(seen["saved"]["orders"]) if r["id"] == oid]
    return row["structured_data"]


def _body(state: Any = None, base: Any = None, **more: Any) -> dict[str, Any]:
    return {"state": SENT if state is None else state, "base_updated_at": base, **more}


@pytest.mark.parametrize("who", [DRAFTER, ADMIN, ("MANAGER", "CS"), ("STAFF", "PRODUCTION"), ("VIEWER", "DRAWING"), None])
def test_who(ask: Any, who: Any) -> None:
    """읽기와 저장이 같은 사람에게 열린다."""
    oid = world.order(_with(STORED))
    ask("GET", oid, who)
    status, seen = ask("PUT", oid, who, json=_body(base=STAMP))
    allowed = who in (DRAFTER, ADMIN, ("VIEWER", "DRAWING"))
    assert (status == 200) is allowed
    assert (_doc(seen, oid)["drawing_wizard"]["updated_at"] != STAMP) is allowed


@pytest.mark.parametrize("structured", [WHOLE, _with(STORED), None, {}, [], "글", json.dumps(_with(STORED)), _with([1]), _with({}),
                                        {"parties": None}, {"parties": {"customer": None}}, {"parties": {"customer": {"name": ""}}}], ids=short)
@pytest.mark.parametrize("query", ["", "?item=0", "?item=1", "?item=-1", "?item=글", "?item=99"])
def test_read(ask: Any, structured: Any, query: str) -> None:
    # 주문 문서가 글자로 저장돼 있으면 품목을 읽다가 넘어진다. 옛 주소도 그렇다.
    status, _ = ask("GET", world.order(structured), DRAFTER, query)
    assert status == (500 if isinstance(structured, str) else 200)


def test_read_products_and_photos(ask: Any) -> None:
    oid = world.order(_with(STORED))
    for number, (kind, index, thumb) in enumerate([("measurement", 0, None), ("measure_photo", 9, "t.png"), ("photo", None, None),
                                                    ("photo", -1, "t2.png"), ("photo", 3, "t4.png"), ("drawing", 0, None), ("photo", 4, None)]):
        name = f"사진{number}.{'pdf' if number == 4 else 'png'}"
        db_session.add(OrderAttachment(order_id=oid, filename=name, file_type="image", file_size=1, category=kind, item_index=index,
                                       storage_key=f"orders/{oid}/{number}.{name[-3:]}", thumbnail_key=thumb,
                                       created_at=datetime(2026, 3, 1 + number)))
    db_session.commit()
    _, seen = ask("GET", oid)
    data = _json(seen)["data"]
    assert [photo["item_index"] for photo in data["measure_photos"]] == [None, 3, None, None, None, 0]
    assert data["products"][2]["no_drawing"] is True
    assert (data["pending_count"], data["can_save"], data["customer_name"]) == (1, True, "홍길동")


@pytest.mark.parametrize("structured", [WHOLE, None, {}, "글", json.dumps(WHOLE), _with(None), _with([1]), _with("글"), _with({})],
                         ids=short)
@pytest.mark.parametrize("base", [None, "", STAMP])
def test_first_save(ask: Any, structured: Any, base: Any) -> None:
    """도면이 없던 주문. 화면이 때를 보냈으면 도면이 사라진 것이라 막는다."""
    oid = world.order(structured)
    status, seen = ask("PUT", oid, json=_body(base=base))
    if isinstance(structured, str):
        assert status == 500 and _doc(seen, oid) == structured
        return
    assert status == (409 if base else 200)
    if base:
        same_dict = structured == _with({})
        assert _json(seen)["conflict_reason"] == ("stale" if same_dict else "vanished")
    else:
        assert list(_doc(seen, oid)["drawing_wizard"]) == ["v", "sheets", "updated_at", "updated_by", "updated_by_name"]


def test_same_sheets_again_are_still_written(ask: Any) -> None:
    """저장할 값이 저장돼 있던 값과 똑같아도 주문 문서를 다시 쓴다."""
    person = world.person(role=DRAFTER[0], team=DRAFTER[1])
    oid = world.order(WHOLE)
    _, first = ask("PUT", oid, person, json=_body())
    kept = _doc(first, oid)
    # 시험이 요청 번호를 늘 같은 차례로 주므로, 앞 저장이 남긴 처리 기록과 겹치지 않게 비운다.
    db_session.execute(text("DELETE FROM order_mutation_receipts"))
    again = world.order(kept)
    status, seen = ask("PUT", again, person, json=_body(base=kept["drawing_wizard"]["updated_at"]))
    assert status == 200 and _doc(seen, again) == kept
    assert any(step[0].startswith("UPDATE orders") and "structured_data" in step[0] for step in seen["steps"])


def test_next_save_keeps_what_the_server_owns(ask: Any) -> None:
    """화면이 지어 보낸 칸은 버리고, 저장돼 있던 칸과 그 차례는 그대로 둔다."""
    oid = world.order(_with(STORED))
    lie = {"pending": {}, "versions": {}, "updated_by_name": "이영희", "새 칸": 1, **SENT}
    status, seen = ask("PUT", oid, ADMIN, json=_body(lie, STAMP, auto=True))
    kept = _doc(seen, oid)["drawing_wizard"]
    assert status == 200 and list(kept) == list(STORED)
    assert (kept["pending"], kept["versions"], kept["sheets"]) == (STORED["pending"], STORED["versions"], SENT["sheets"])
    assert kept["updated_by_name"] != "이영희"
    detail = json.loads(seen["saved"]["security_logs"])[-1]["detail"]
    assert [detail[key] for key in ("auto", "sheets_before", "objects_before", "sheets", "objects")] == [True, 2, 1, 2, 3]


@pytest.mark.parametrize("auto", [None, False, 0, 1, "글", []])
def test_auto_mark(ask: Any, auto: Any) -> None:
    ask("PUT", world.order(WHOLE), json=_body(auto=auto))


@pytest.mark.parametrize("base", [None, "", "2026-03-08 00:00:00", 0, 5, ["때"]])
def test_someone_saved_first(ask: Any, base: Any) -> None:
    oid = world.order(_with(STORED))
    status, seen = ask("PUT", oid, json=_body(base=base))
    said = _json(seen)
    assert (status, said["server_updated_at"], said["server_updated_by_name"], said["conflict_reason"]) == (409, STAMP, "김철수", "stale")
    assert _doc(seen, oid) == _with(STORED) and "되돌림" in seen["steps"]


@pytest.mark.parametrize("sheets", [None, [], [None, 3, {"objects": None}, {"objects": [1, 2]}]])
def test_odd_stored_sheets(ask: Any, sheets: Any) -> None:
    status, _ = ask("PUT", world.order(_with({**STORED, "sheets": sheets})), json=_body(base=STAMP))
    assert status == 200


@pytest.mark.parametrize(("mark", "expected"), [('"2"', 409), ("3", 200), ('"3"', 200), (' "3" ', 200), ("2", 409), ("0", 409), ("글".encode().decode("latin-1"), 200),
                                                ("", 200), ("*", 200), ('W/"3"', 200), ("-3", 200)])
def test_order_version(ask: Any, mark: str, expected: int) -> None:
    oid = world.order(WHOLE, mutation_version=3)
    status, seen = ask("PUT", oid, json=_body(), headers={"If-Match": mark})
    assert status == expected
    if status == 200:
        assert _json(seen)["mutation_version"] == 4


@pytest.mark.parametrize("changed", [{"status": "DELETED", "deleted_at": datetime(2026, 3, 1)}, {"is_erp_order": False}, None])
@pytest.mark.parametrize("method", ["GET", "PUT"])
def test_no_order(ask: Any, changed: dict[str, Any] | None, method: str) -> None:
    oid = 987654 if changed is None else world.order(WHOLE, **changed)
    assert ask(method, oid, json=_body({"v": 9}))[0] == 404


@pytest.mark.parametrize("body", [{}, {"state": None}, {"state": {"v": 2, "sheets": []}}, {"state": {"v": 1}},
                                  {"state": {**SENT, "sheets": [_sheet("s-1"), {**_sheet("s-2"), "name": 5}]}}])
def test_wrong_body(ask: Any, body: Any) -> None:
    """틀린 도면은 그사이 남이 저장했는지 보기 전에 막는다."""
    assert ask("PUT", world.order(_with(STORED)), json=body)[0] == 400


@pytest.mark.parametrize(("raw", "expected"), [("", 400), ("{", 400), ("null", 400), ("[]", 400), ("[1]", 500), ('"글"', 500), ("5", 500)])
def test_not_an_object(ask: Any, raw: str, expected: int) -> None:
    status, seen = ask("PUT", world.order(WHOLE), data=raw, content_type="application/json")
    assert status == expected
    assert bool(seen["logs"]) is (expected == 500)


def test_doubled_ids_are_saved_and_logged(ask: Any) -> None:
    status, seen = ask("PUT", world.order(WHOLE), json=_body({"v": 1, "sheets": [SENT["sheets"][0]] * 2}))
    assert status == 200 and "DUP_OBJECT_ID" in seen["logs"][0][1]


@pytest.mark.parametrize("already", [False, True])
@pytest.mark.parametrize("who", [DRAFTER, ADMIN])
def test_drafter_is_assigned(ask: Any, who: Any, already: bool) -> None:
    """담당이 없는 주문을 도면팀이 저장하면 담당이 되고, 목록 캐시도 비운다."""
    person = world.person(role=who[0], team=who[1])
    sd = {**WHOLE, "assignments": {"drawing_assignee_user_ids": [person.id]}} if already else WHOLE
    oid = world.order(sd)
    status, seen = ask("PUT", oid, person, json=_body())
    chosen = who == DRAFTER and not already
    assert status == 200 and bool(_json(seen)["data"]["auto_assigned"]) is chosen and bool(seen["freed"]) is chosen
    assert ("order_events" in seen["saved"]) is chosen
    actions = [row["action"] for row in json.loads(seen["saved"]["security_logs"])]
    assert actions[-2:] == ["DRAWING_WIZARD_SAVED", "DRAFTSMAN_ASSIGNED"] if chosen else actions[-1] == "DRAWING_WIZARD_SAVED"
    receipt = seen["saved"]["order_mutation_receipts"]
    assert ("ORDERS_INDEX" in receipt) is chosen and f"ORDER_DETAIL:{oid}" in receipt


def test_cache_failure_does_not_undo(ask: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_names: Any) -> None:
        raise RuntimeError("캐시가 멎음")

    for module in (old, new_common):
        monkeypatch.setattr(module, "invalidate_dashboard_families", broken)
    status, seen = ask("PUT", world.order(WHOLE), json=_body())
    assert status == 200 and seen["logs"][-1][0] == "WARNING"


@pytest.mark.parametrize("status", [None, "WAITING", "IN_PROGRESS", "CONFIRMED"])
@pytest.mark.parametrize("sent", [[_sheet("s-1", 1)], [_sheet("s-1", 3), _sheet("s-9", 1)], [], [_sheet("s-9")]])
def test_finished_order_keeps_its_sheets(ask: Any, status: str | None, sent: list[Any]) -> None:
    """시공이 끝난 주문의 원래 시트는 저장된 그대로 두고, 새 시트는 열린 차수에만 들어간다."""
    first = _sheet("s-1", 1)
    oid = world.order(_as(status, [first]), **AS_ORDER)
    code, seen = ask("PUT", oid, json=_body({"v": 1, "sheets": sent}, STAMP))
    kept = _doc(seen, oid)["drawing_wizard"]["sheets"]
    lock = _json(seen)["data"]["sheet_lock"]
    assert code == 200 and kept[0] == first
    assert [sheet["id"] for sheet in kept] == (["s-1", "s-9"] if len(sent) and sent[-1]["id"] == "s-9"
                                               and status in ("WAITING", "IN_PROGRESS") else ["s-1"])
    assert (lock is None) is (sent == [first])


def test_round_mark_comes_back_without_report(ask: Any) -> None:
    """시공 전 주문에서도 저장된 시트의 차수 표시는 화면이 빼고 보내도 되살린다."""
    from foms.areas.drawing_as.service.drawing import SHEET_ROUND_KEY

    oid = world.order(_with({**STORED, "sheets": [_sheet("s-1", 1, **{SHEET_ROUND_KEY: "r-1"})]}))
    _, seen = ask("PUT", oid, json=_body(base=STAMP))
    assert _doc(seen, oid)["drawing_wizard"]["sheets"][0][SHEET_ROUND_KEY] == "r-1"
    assert _json(seen)["data"]["sheet_lock"] is None


@pytest.mark.parametrize("rollback_fails", [False, True])
def test_commit_fails(ask: Any, monkeypatch: pytest.MonkeyPatch, rollback_fails: bool) -> None:
    """커밋하다 넘어지면 아무것도 남기지 않고 500 을 준다."""
    oid = world.order(_with(STORED))
    person = world.person(*DRAFTER)
    broken = {"on": False}

    def wrap(name: str, words: str) -> None:
        real = getattr(Session, name)

        def run(self: Any) -> Any:
            if broken["on"]:
                broken["on"] = name == "commit" and rollback_fails
                raise RuntimeError(words)
            return real(self)

        monkeypatch.setattr(Session, name, run)

    wrap("commit", "커밋이 멎음")
    if rollback_fails:
        wrap("rollback", "되돌리기도 멎음")
    for module in (old, new):
        real = in_code(module, "_audit_auto_assign")

        def last(*args: Any, real: Any = real) -> None:
            real(*args)
            broken["on"] = True

        monkeypatch.setattr(module, name_in(module, "_audit_auto_assign"), last)
    status, seen = ask("PUT", oid, person, json=_body(base=STAMP))
    assert (status, json.loads(seen["given"][1])["message"]) == (500, "도면을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.")
    assert _doc(seen, oid) == _with(STORED) and not seen["freed"]
    assert [row[0] for row in seen["logs"]] == ["WARNING", "ERROR"][not rollback_fails:]


def test_reads_the_latest_after_locking(ask: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """잠그기를 기다리는 사이 남이 저장했으면 그것까지 보고 막는다."""
    oid = world.order(_with(STORED))
    person = world.person(*DRAFTER)
    newer = _with({**STORED, "updated_at": "2026-03-09 09:09:09", "updated_by_name": "이영희"})

    for module in (old, new):
        real = module.execute_order_mutation

        def slow(db: Any, *args: Any, real: Any = real, **kwargs: Any) -> Any:
            db.execute(Order.__table__.update().where(Order.__table__.c.id == oid).values(structured_data=newer))
            return real(db, *args, **kwargs)

        monkeypatch.setattr(module, "execute_order_mutation", slow)
    status, seen = ask("PUT", oid, person, json=_body(base=STAMP))
    assert (status, _json(seen)["server_updated_by_name"]) == (409, "이영희")


def test_words_and_names_are_kept() -> None:
    for name in ("_MSG_NOT_FOUND", "_MSG_FORBIDDEN", "_MSG_STATE_VANISHED", "DRAWING_WIZARD_PUT_POLICY_ID"):
        assert in_code(new, name) == getattr(old, name)
    assert new_state._CLIENT_OWNED_STATE_KEYS == old._CLIENT_OWNED_STATE_KEYS
