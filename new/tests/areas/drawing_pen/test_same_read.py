"""펜 화면 읽기와, 저장하다 넘어진 뒤 다시 확인하는 규칙을 옛것과 새것에 똑같이 시켜 견준다."""

from __future__ import annotations

import copy
import io
import json
from types import SimpleNamespace
from typing import Any

import pytest
from flask import g
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.datastructures import MultiDict
from werkzeug.exceptions import HTTPException

import foms.api.drawing.final_pen as old_routes
import foms.areas.drawing_pen.routes.final_pen as new_routes
import foms.areas.drawing_pen.service.final_pen as new_rules
from db import db_session
from foms.areas.drawing_pen.service import final_pen_save as new_save
from foms.services.orders import final_pen_save as old_save
from models import Order
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401 — quiet · team 은 준비물
    CapturingStorage,
    key,
    make_order,
    quiet,
    sd_of,
    team,
)
from tests.support.drawing_new_names import in_code

SIDES = [(old_routes, old_save), (new_routes, new_save)]
RULES = [old_routes, new_rules]
NOTE = {"objects": [{"type": "pen", "points": [10, 10, 200, 10], "stroke": "#e11d1d", "strokeWidth": 3}],
        "base_w": 1478, "base_h": 1035}


@pytest.fixture(autouse=True)
def _far_order_numbers(app: Any) -> None:
    """주문 번호를 멀리 띄운다. 1 · 2 번이면 다른 숫자와 섞여 자리 글로 바꿀 수 없다."""
    db_session.add(Order(id=900_000, customer_name="자리", phone="", address="",
                         product="", received_date="2026-01-01"))
    db_session.commit()


class _Session:
    """주문 하나만 돌려주고 되돌린 횟수를 세는 가짜 DB."""

    def __init__(self, order: Any) -> None:
        self.order, self.asked, self.rolled = order, [], 0

    def get(self, model: Any, order_id: int, **how: Any) -> Any:
        """물은 것을 적고 주문을 준다. 주문 자리에 예외를 넣어 두었으면 넘어진다."""
        self.asked.append((model.__name__, order_id, how))
        if isinstance(self.order, Exception):
            raise self.order
        return self.order

    def rollback(self) -> None:
        """되돌린 횟수를 센다."""
        self.rolled += 1


def _order(**doc: Any) -> SimpleNamespace:
    return SimpleNamespace(structured_data=doc)


STATES: dict[str, tuple[Any, str, str, int]] = {
    "올린 그림이 없음": (_order(drawing_current_files=[{"key": ""}]), "", "not_saved", 0),
    "주문이 없음": (None, "new", "not_saved", 1),
    "문서가 비었음": (SimpleNamespace(structured_data=None), "new", "not_saved", 1),
    "문서가 목록임": (SimpleNamespace(structured_data=["new"]), "new", "not_saved", 1),
    "도면 칸이 없음": (_order(), "new", "not_saved", 1),
    "도면 칸이 글자임": (_order(drawing_current_files="new"), "new", "not_saved", 1),
    "다른 도면뿐": (_order(drawing_current_files=[{"key": "old"}, "new"]), "new", "not_saved", 1),
    "새 도면이 있음": (_order(drawing_current_files=["글", {"key": "old"}, {"key": "new"}]), "new", "saved", 1),
    "읽다가 넘어짐": (RuntimeError("끊김"), "new", "unknown", 1),
}


@pytest.mark.parametrize(("order", "new_key", "state", "rolled"), STATES.values(), ids=STATES)
def test_saved_or_not_is_the_same(app, monkeypatch, order, new_key, state, rolled):
    """넘어진 뒤 저장됐는지 보는 답 · DB 에 물은 것 · 되돌린 횟수 · 남긴 기록이 같다."""
    seen = []
    with app.app_context():
        for rules in RULES:
            logs: list[str] = []
            monkeypatch.setattr(rules, "log_handled_exception", logs.append)
            db = _Session(order)
            seen.append([in_code(rules, "_saved_state")(db, 7, new_key), db.asked, db.rolled, logs])
    assert seen[1] == seen[0]
    assert seen[1][0][0] == state and seen[1][2] == rolled
    assert bool(seen[1][3]) == (state == "unknown")


def test_words_are_the_same():
    """안내 글과 상태 번호, 켬 · 끔 값 읽기가 옛것과 같다."""
    assert new_save.MESSAGES == old_save.MESSAGES
    for code in old_save.MESSAGES:
        old, new = (save.FinalPenRefusal(code) for save in (old_save, new_save))
        assert (new.status, new.code, new.message) == (old.status, old.code, old.message)
    assert new_save.TRANSFER_NOTE == old_save.TRANSFER_NOTE
    assert new_routes.MAX_PAYLOAD_CHARS == old_routes.MAX_PAYLOAD_CHARS


def _add_pen(oid: int, storage: CapturingStorage, how: str) -> None:
    """첫 장에 펜 표시를 달고, 정한 대로 기록 파일을 놓는다."""
    order = db_session.get(Order, oid)
    doc = copy.deepcopy(order.structured_data)
    note = {**NOTE, "key": doc["drawing_current_files"][0]["key"],
            "base_key": key(oid, "other" if how == "wrong" else "base")}
    old_save.mark_pen(note["key"], key(oid, "base"), key(oid, "note"))(doc)
    order.structured_data = doc
    flag_modified(order, "structured_data")
    db_session.commit()
    if how != "missing":
        storage.store[key(oid, "note")] = b"{" if how == "broken" else json.dumps(note).encode("utf-8")


def _read(app: Any, monkeypatch: Any, side: tuple[Any, Any], who: Any, case: dict[str, Any]) -> Any:
    """한쪽 읽기 함수를 부르고 답을 모은다. 주문 번호는 자리 글로 바꾼다."""
    routes, save = side
    oid = make_order(2, stage=case.get("stage", "CONFIRM"), assignees=(who.id,) if case.get("assigned") else ())
    storage = CapturingStorage()
    if case.get("pen"):
        _add_pen(oid, storage, case["pen"])
    before = sd_of(oid)
    rollbacks: list[int] = []
    query = {"key": case["key"](before)} if "key" in case else {}
    with monkeypatch.context() as patch, app.test_request_context(f"/api/orders/{oid}/final-pen", query_string=query):
        patch.setenv("FOMS_DRAWING_FINAL_PEN", case.get("switch", "1"))
        patch.setattr(save, "get_storage", lambda: storage)
        rollback = db_session().rollback
        patch.setattr(db_session(), "rollback", lambda: (rollbacks.append(1), rollback())[1])
        g.current_user = who
        try:
            answer, status = routes.api_order_final_pen_get(case.get("order_id", oid))
            seen = [status, answer.get_json(), answer.headers.get("Cache-Control")]
        except HTTPException as stop:
            seen = [stop.code]
    seen.append(len(rollbacks))
    db_session.rollback()
    assert sd_of(oid) == before
    return json.loads(json.dumps(seen, ensure_ascii=False).replace(str(oid), "<주문>"))


def _first(doc: dict[str, Any]) -> str:
    return doc["drawing_current_files"][0]["key"]


READS: dict[str, tuple[dict[str, Any], int]] = {
    "장 목록": ({}, 200),
    "펜을 쓴 장의 목록": ({"pen": "ok"}, 200),
    "펜을 쓴 장의 기록": ({"pen": "ok", "key": _first}, 200),
    "펜을 안 쓴 장": ({"key": _first}, 200),
    "기록 파일이 없음": ({"pen": "missing", "key": _first}, 500),
    "기록 파일이 깨짐": ({"pen": "broken", "key": _first}, 500),
    "다른 장의 기록": ({"pen": "wrong", "key": _first}, 500),
    "없는 장": ({"key": lambda doc: "orders/1/gone.png"}, 409),
    "빈 장 이름": ({"key": lambda doc: ""}, 400),
    "최종 단계 아님": ({"stage": "DRAWING", "assigned": True}, 409),
    "스위치 꺼짐": ({"switch": "0"}, 404),
    "로그인 안 함": ({"who": None}, 401),
    "권한 없음": ({"who": "sales"}, 403),
    "없는 주문": ({"order_id": 99_999_999}, 404),
}


@pytest.mark.parametrize(("case", "status"), READS.values(), ids=READS)
def test_read_is_the_same(app, monkeypatch, team, case, status):  # noqa: F811 — 불러온 준비물을 받는다
    """장 목록과 전에 쓴 기록을 읽는 답이 옛것과 같고, 주문은 그대로다."""
    name = case.get("who", "drawer")
    who = getattr(team, name) if name else None
    old, new = (_read(app, monkeypatch, side, who, case) for side in SIDES)
    assert new == old
    assert old[0] == status


BODIES: dict[str, dict[str, Any]] = {
    "글로 보냄": {"payload": '{"key": "a"}'},
    "파일로 보냄": {"payload": (io.BytesIO, b'{"key": "a"}')},
    "파일이 한글이 아님": {"payload": (io.BytesIO, b"\xff\xfe")},
    "너무 긴 글": {"payload": '"' + "a" * 30 + '"'},
    "한 글자 넘침": {"payload": '{"a":"' + "a" * 13 + '"}'},
    "꼭 맞음": {"payload": '{"a":"' + "a" * 12 + '"}'},
    "파일이 꼭 맞음": {"payload": (io.BytesIO, b'{"a":"' + b"a" * 12 + b'"}')},
    "파일이 한 글자 넘침": {"payload": (io.BytesIO, b'{"a":"' + b"a" * 13 + b'"}')},
    "파일을 끝까지 읽지 않음": {"payload": (io.BytesIO, b"a" * 81 + b"\xff")},
    "여든한째에서 글자가 잘림": {"payload": (io.BytesIO, b"a" * 80 + "가".encode())},
    "글과 파일을 함께 보냄": {"payload": '{"key": "a"}', "payload_file": (io.BytesIO, b'{"key": "b"}')},
    "빈 글": {"payload": ""},
    "아무것도 안 보냄": {},
}


@pytest.mark.parametrize("sent", BODIES.values(), ids=BODIES)
def test_payload_is_the_same(app, monkeypatch, sent):
    """보낸 글을 읽는 답과 거절이 같다. 길이 한도는 시험에서 스무 글자로 줄인다."""
    seen = []
    for routes, save in SIDES:
        monkeypatch.setattr(routes, "MAX_PAYLOAD_CHARS", 20)
        data = MultiDict((name.removesuffix("_file"), (value[0](value[1]), "payload.json") if isinstance(value, tuple) else value)
                         for name, value in sent.items())
        with app.test_request_context("/", method="PUT", data=data, content_type="multipart/form-data"):
            try:
                seen.append(routes._payload())
            except save.FinalPenRefusal as refusal:
                seen.append(refusal.code)
    assert seen[1] == seen[0]
