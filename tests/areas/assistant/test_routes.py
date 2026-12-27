"""상담 AI 주소마다 옛 코드와 새 코드에 같은 요청을 보내 상태 · 머리말 · 본문이 같은지 본다.

손님 글은 모두 꾸민 것이고, 채널톡으로 나가는 자리는 가짜다.
"""

from __future__ import annotations

import dataclasses
import importlib
import inspect
import io
import logging
import re
from datetime import datetime
from types import SimpleNamespace

import pytest
import requests
from flask import g
from sqlalchemy.exc import OperationalError

from db import db_session
from models import User
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_send import fresh, posted, ready, token, user  # noqa: F401 — ready 는 fixture
from tests.support.cs_agent_fakes import keys  # noqa: F401 — fixture

AREA_ENV = "FOMS_NEW_AREAS"
TURN = "/api/cs-agent/turns/{turn}"
ADMIN = "/api/admin/cs-agent"
WAM = "/channel/wam/cs-draft"
PC = "/api/cs-agent/pc-switch"
PANEL_OLD = "foms.api.admin.cs_agent"
PC_TOKEN = "synthetic-pc-switch-token-abcdefghij"

#: (메서드, 주소, 요청 재료). 저장까지 가지 않는 요청이라 두 쪽에 차례로 보내도 서로 물들지 않는다.
REQUESTS = [
    ("POST", f"{TURN}/send", {"json": {}}),
    ("POST", f"{TURN}/send", {"json": ["객체가 아님"]}),
    ("POST", f"{TURN}/send", {"json": {"token": "틀림", "mode": "edited", "text": "합성 글"}}),
    ("POST", f"{TURN}/discard", {"json": {"token": "틀림"}}),
    ("POST", f"{TURN}/discard", {"data": "json 아님", "content_type": "application/json"}),
    ("POST", f"{TURN}/rewrite", {"json": {"token": "틀림", "note": "짧게"}}),
    ("POST", f"{TURN}/reconcile", {"json": {"token": "틀림"}}),
    ("GET", f"{TURN}/status", {}),
    ("POST", f"{TURN}/edit-detail", {"json": {"detail": "합성 까닭"}}),
    ("POST", f"{TURN}/edit-detail", {"json": []}),
    ("POST", f"{TURN}/edit-photos", {"data": {}}),
    ("POST", f"{TURN}/edit-photos", {"photo": b"not-a-picture"}),
    ("DELETE", f"{TURN}/edit-photos/1", {}),
    ("GET", "/cs-agent/turns/{turn}/send?c=uc-1", {}),
    ("GET", "/cs-agent/turns/{turn}/edit?c=uc-1", {}),
    ("GET", "/cs-agent/turns/{turn}/edit?c=other", {}),
    ("GET", "/cs-agent/turns/{turn}/photos/1", {}),
    ("GET", f"{ADMIN}/state", {}),
    ("POST", f"{ADMIN}/switch/loop", {"json": {"on": "yes"}}),
    ("POST", f"{ADMIN}/switch/draft", {"json": {"mode": "없는 값"}}),
    ("POST", f"{ADMIN}/settings", {"json": {}}),
    ("POST", f"{ADMIN}/calculator-check", {"json": {}}),
    ("GET", f"{ADMIN}/missing-products", {}),
    ("GET", f"{ADMIN}/fix-proposals", {}),
    ("POST", f"{ADMIN}/fix-proposals/none/decide", {"json": {"decision": "approve"}}),
    ("GET", "/admin/cs-agent", {}),
    ("GET", WAM, {}),
    ("GET", f"{WAM}/", {}),
    ("GET", f"{WAM}/app.js", {}),
    ("GET", f"{WAM}/app-handoff.js", {}),
    ("GET", f"{WAM}/app-graft.js", {}),
    ("GET", f"{WAM}/app.css", {}),
    ("GET", PC, {}),
]
PEOPLE = {"로그인 안 함": None, "상담 직원": ("STAFF", "CS"), "다른 팀": ("MANAGER", "DRAWING"), "관리자": ("ADMIN", None)}


@pytest.fixture
def ask(client, monkeypatch, ready):
    """스위치를 옛 쪽 · 새 쪽으로 두고 요청 하나를 보낸다. 상담 읽기는 가짜 채널톡으로 간다."""
    monkeypatch.setattr(requests, "get", ready)
    monkeypatch.setattr(requests.Session, "request", lambda *_a, **_k: pytest.fail("바깥으로 요청을 보내려 했다"))

    def send(side, method, path, **kwargs):
        monkeypatch.setenv(AREA_ENV, "assistant" if side == "new" else "")
        if "photo" in kwargs:
            kwargs["data"] = {"photo": (io.BytesIO(kwargs.pop("photo")), "a.png"), "no_personal": "ON "}
        db_session.expire_all()
        return client.open(path, method=method, **kwargs)

    return send


@pytest.fixture
def sign_in(client):
    """그 역할의 사람으로 로그인한다. 사람은 한 번만 만든다."""

    def enter(who):
        if who is None:
            return None
        row = user(role=who[0], team=who[1], name="route")
        with client.session_transaction() as session:
            session["user_id"] = row.id
        return row.id

    return enter


def answer(response):
    """견줄 것만 뽑는다. 요청마다 달라지는 머리말(만든 때 · 걸린 시간 · 요청 번호)은 뺀다."""
    kept = ("Content-Type", "Cache-Control", "Referrer-Policy", "X-Robots-Tag", "X-Content-Type-Options",
            "Content-Disposition", "Location", "ETag", "Last-Modified", "Content-Security-Policy", "X-Frame-Options")
    body = re.sub(rb'"request_id": *"[^"]*"', b'"request_id": ""', response.get_data())  # 5xx 답에 붙는 요청 번호
    return response.status_code, {name: response.headers.get(name) for name in kept}, body


def both_in_one_minute(ask, method, path, extra):
    """화면에 '지금 시:분'이 적히므로 옛 쪽과 새 쪽을 같은 분 안에 묻는다. 그사이 분이 바뀌면 다시 묻는다."""
    while True:
        minute = datetime.now().minute
        old, new = (answer(ask(side, method, path, **extra)) for side in ("old", "new"))
        if datetime.now().minute == minute:
            return old, new


@pytest.mark.parametrize("who", PEOPLE.values(), ids=PEOPLE)
def test_every_address_answers_the_same(ask, sign_in, ready, monkeypatch, who):
    """주소 스물일곱 개 × 네 사람. 권한에서 막히는 것과 서비스까지 가는 것을 모두 지난다."""
    monkeypatch.setenv("CS_WAM_APP_ID", "  synthetic-app  ")
    turn = posted(ready)
    sign_in(who)
    for number in (turn, 999_999):
        for method, path, extra in REQUESTS:
            old, new = both_in_one_minute(ask, method, path.format(turn=number), extra)
            assert _without_tokens(old) == _without_tokens(new), (method, path, number)
    if who in (PEOPLE["상담 직원"], PEOPLE["관리자"]):
        assert ready.calls, "보내기 화면이 상담 글을 읽지 않았다"


def _without_tokens(one):
    """화면에 든 일회용 열쇠는 만든 초가 들어 있어 둘이 다를 수 있다. 그 값만 같은 글로 바꾼다."""
    status, headers, body = one
    if "text/html" not in (headers["Content-Type"] or ""):
        return one
    body = re.sub(rb'(data-[\w-]*token="|name="csrf-token" content="|nonce=")[^"]*"', rb'\1"', body)
    # 새 화면은 묶은 스크립트를 싣는다. 스크립트가 같은 일을 하는지는 tests/frontend/assistant 가 견준다.
    body = re.sub(rb'/static/(js/admin/cs-agent-panel|dist/assistant-panel)\.js(\?v=\w+)?', b'SCRIPT', body)
    body = re.sub(rb'<script src="/static/js/cs-agent/send-screen\.js(\?v=\w+)?" defer></script>\s*'
                  rb'<script src="/static/js/cs-agent/edit-detail\.js(\?v=\w+)?" defer></script>', b'SCRIPT', body)
    body = re.sub(rb'<script src="/static/dist/assistant-send\.js(\?v=\w+)?" defer></script>', b'SCRIPT', body)
    return status, {**headers, "Content-Security-Policy": None}, body


def test_both_sides_really_ran(ask, sign_in, ready, monkeypatch):
    """스위치가 정말 다른 코드를 골랐는지 본다. 안 그러면 위 시험은 옛것끼리 견준 것이다."""
    sign_in(("ADMIN", None))
    ran = []
    for side, place in (("old", "foms.services.cs_agent.send_flow"), ("new", "foms.areas.assistant.service.send.flow")):
        route = "foms.api.cs_agent_send" if side == "old" else "foms.areas.assistant.routes.send_api"
        result = importlib.import_module(place).FlowResult
        monkeypatch.setattr(importlib.import_module(route), "discard_turn",
                            lambda *_a, _side=side, _result=result, **_k: ran.append(_side) or _result("discarded", 200))
        ask(side, "POST", TURN.format(turn=1) + "/discard", json={})
    assert ran == ["old", "new"]


def test_a_discard_that_succeeds_leaves_the_same_row(app, ask, sign_in, ready):
    """성공하는 버리기는 줄을 바꾸므로 똑같이 만든 두 차례에 하나씩 보낸다."""
    turns = {"old": posted(ready, "uc-1"), "new": posted(ready, "uc-2")}
    who = sign_in(("STAFF", "CS"))
    seen = {}
    for side, turn in turns.items():
        response = ask(side, "POST", TURN.format(turn=turn) + "/discard", json={"token": token(app, turn, who)})
        row = fresh(turn)
        seen[side] = (answer(response), row.state, row.outcome, row.send_state)
    assert seen["old"] == seen["new"] and seen["new"][0][0] == 200 and seen["new"][2] == "discarded"


@pytest.mark.parametrize("path,name,old_module,new_module", [
    (f"{TURN}/send", "send_turn", "foms.api.cs_agent_send", "send_api"),
    (f"{TURN}/rewrite", "request_rewrite", "foms.api.cs_agent_send", "send_api"),
    (f"{TURN}/edit-detail", "save_detail", "foms.api.cs_agent_edit_detail", "edit_api"),
])
def test_a_db_error_gives_the_same_words_and_log(ask, sign_in, ready, monkeypatch, caplog, path, name, old_module, new_module):
    """DB 오류면 정한 글만 나가고, 로그에도 같은 글이 남는다."""
    sign_in(("STAFF", "CS"))
    caplog.set_level(logging.WARNING)

    def broken(*_args, **_kwargs):
        raise OperationalError("select 1", {}, Exception("synthetic"))

    seen = {}
    for side, module in (("old", old_module), ("new", f"foms.areas.assistant.routes.{new_module}")):
        monkeypatch.setattr(importlib.import_module(module), name, broken)
        caplog.clear()
        response = ask(side, "POST", path.format(turn=1), json={"token": "x"})
        lines = [record.getMessage() for record in caplog.records if record.name == old_module]
        seen[side] = (answer(response), lines)
    assert seen["old"] == seen["new"] and seen["new"][0][0] == 500 and len(seen["new"][1]) == 1


@pytest.mark.parametrize("expected", [None, "", "   ", "k" * 31, f"  {'k' * 32}  ", PC_TOKEN])
@pytest.mark.parametrize("given", [None, "", "wrong", "k" * 32, f" {PC_TOKEN} ", "töken-é"])
def test_the_pc_switch_reads_the_key_the_same_way(app, ask, monkeypatch, expected, given):
    """열쇠가 없음 · 짧음 · 틀림 · 맞음에서 두 쪽이 같은 답을 준다."""
    for limiter in app.extensions.get("limiter", set()):
        limiter.reset()
    if expected is None:
        monkeypatch.delenv("FOMS_CS_PC_SWITCH_TOKEN", raising=False)
    else:
        monkeypatch.setenv("FOMS_CS_PC_SWITCH_TOKEN", expected)
    headers = {} if given is None else {"X-FOMS-CS-PC-TOKEN": given}
    old, new = (answer(ask(side, "GET", PC, headers=headers)) for side in ("old", "new"))
    assert old == new


#: (주소, 서비스 함수, 옛 주소 모듈, 새 주소 모듈, 요청 재료). 본문의 칸마다 다른 값을 넣어, 하나라도 다른 칸을 읽으면 드러난다.
HANDED = [
    ("POST", f"{TURN}/send", "send_turn", "foms.api.cs_agent_send", "send_api",
     {"json": {"token": "t", "mode": "edited", "text": "글", "edit_reason": "말투", "confirm": True, "shown_ms": 7}}),
    ("POST", f"{TURN}/send", "send_turn", "foms.api.cs_agent_send", "send_api", {"json": {"mode": ""}}),
    ("POST", f"{TURN}/discard", "discard_turn", "foms.api.cs_agent_send", "send_api", {"json": {"token": "t"}}),
    ("POST", f"{TURN}/rewrite", "request_rewrite", "foms.api.cs_agent_send", "send_api",
     {"json": {"token": "t", "note": "짧게"}}),
    ("POST", f"{TURN}/reconcile", "reconcile_one", "foms.api.cs_agent_send", "send_api", {"json": {"token": "t"}}),
    ("POST", f"{TURN}/edit-detail", "save_detail", "foms.api.cs_agent_edit_detail", "edit_api", {"json": {"detail": "까닭"}}),
    ("POST", f"{TURN}/edit-photos", "add_photo", "foms.api.cs_agent_edit_detail", "edit_api", {"photo": b"synthetic"}),
    ("DELETE", f"{TURN}/edit-photos/3", "delete_photo", "foms.api.cs_agent_edit_detail", "edit_api", {}),
    ("POST", f"{ADMIN}/fix-proposals/p-1/decide", "decide", "foms.api.cs_agent_fix_proposals", "fix_api",
     {"json": {"decision": "reject", "note": "메모"}}),
]


def _plain(value):
    """넘긴 값에서 견줄 것만. 때마다 새로 만드는 DB 세션과 지금 시각은 종류만, 사람은 번호만 본다."""
    if dataclasses.is_dataclass(value):
        return dataclasses.asdict(value)
    if isinstance(value, User):
        return value.id
    return value if isinstance(value, (str, int, bytes, bool, type(None))) else type(value).__name__


@pytest.mark.parametrize("status", [200, 409])
@pytest.mark.parametrize("method,path,name,old_module,new_module,extra", HANDED, ids=lambda v: v if isinstance(v, str) else "")
def test_services_get_the_same_values(ask, sign_in, monkeypatch, method, path, name, old_module, new_module, extra, status):
    """주소가 서비스에 같은 값을 넘기고, 서비스가 준 결과를 같은 꼴로 돌려준다."""
    sign_in(("ADMIN", None))
    seen = {}
    for side, module in (("old", old_module), ("new", f"foms.areas.assistant.routes.{new_module}")):
        given = []

        def service(*args, _given=given, **kwargs):
            _given.append(([_plain(one) for one in args], {key: _plain(one) for key, one in kwargs.items()}))
            return SimpleNamespace(ok=status < 300, code="approved", message="합성 글", data={"n": 1}, status=status, version=4)

        monkeypatch.setattr(importlib.import_module(module), name, service)
        seen[side] = (given, answer(ask(side, method, path.format(turn=11), **extra)))
    assert seen["old"] == seen["new"]
    assert len(seen["new"][0]) == 1 and seen["new"][1][0] == status


@pytest.mark.parametrize("path,body,name", [
    ("switch/loop", {"on": False}, "change_loop"), ("switch/draft", {"mode": "memo"}, "change_draft_mode"),
    ("settings", {"values": {"없는 칸": 1}, "expected_version": 0}, None),
    ("settings", {"values": {}, "expected_version": 0}, None),
    ("settings", {"values": {}, "expected_version": 99}, None),
    ("settings", {"values": {}, "expected_version": True}, None),
    ("calculator-check", {}, "read_catalog"), ("missing-products", None, "missing_products"),
])
@pytest.mark.parametrize("break_it", [False, True])
def test_the_panel_answers_and_logs_the_same(ask, sign_in, monkeypatch, caplog, path, body, name, break_it):
    """관리 판의 성공 · 거절 · DB 오류. 저장한 값이 다음 답에 섞이지 않게 저장 함수는 넘긴 값만 적는 가짜로 바꾼다."""
    if break_it and name is None:
        pytest.skip("가짜로 바꿀 함수가 없는 요청")
    sign_in(("ADMIN", None))
    caplog.set_level(logging.WARNING)
    seen = {}
    for side, module in (("old", PANEL_OLD), ("new", "foms.areas.assistant.routes.panel_api")):
        given = []

        def service(*args, _given=given, **kwargs):
            _given.append(([_plain(one) for one in args], {key: _plain(one) for key, one in kwargs.items()}))
            if break_it:
                raise OperationalError("select 1", {}, Exception("synthetic"))
            return SimpleNamespace(products=[]) if name == "read_catalog" else []

        if name and (break_it or name != "read_catalog"):
            monkeypatch.setattr(importlib.import_module(module), name, service)
        caplog.clear()
        method = "GET" if body is None else "POST"
        got = answer(ask(side, method, f"{ADMIN}/{path}", **({} if body is None else {"json": body})))
        seen[side] = (given, got[:2], _without_clock(got[2]), [r.getMessage() for r in caplog.records if r.name == PANEL_OLD])
    assert seen["old"] == seen["new"]
    assert not break_it or (seen["new"][1][0] >= 500 and seen["new"][3])


def _without_clock(body):
    """관리 판 답에 든 '지금' 시각을 지운다."""
    return re.sub(rb"\d{4}-\d\d-\d\d[T ]\d\d:\d\d:\d\d(\.\d+)?", b"", body)


def test_the_role_check_itself_gives_the_same_answer(app):
    """앞의 공통 문을 지나 주소 함수까지 온, 로그인 안 한 사람과 다른 팀 사람에게 주는 답."""
    pairs = [("foms.api.cs_agent_send", "cs_agent_send", "send_api", (1,)),
             ("foms.api.cs_agent_edit_detail", "cs_agent_edit_detail", "edit_api", (1,)),
             ("foms.api.cs_agent_fix_proposals", "cs_agent_fix_decide", "fix_api", ("p",)),
             (PANEL_OLD, "cs_agent_state", "panel_api", ()), (PANEL_OLD, "cs_agent_missing_products", "panel_api", ())]
    for old_module, name, new_module, args in pairs:
        old = inspect.unwrap(getattr(importlib.import_module(old_module), name))
        new = getattr(importlib.import_module(f"foms.areas.assistant.routes.{new_module}"), name)
        for person, status in ((None, 401), (SimpleNamespace(id=1, role="STAFF", team="DRAWING", is_active=True), None)):
            seen = []
            for view in (old, new):
                with app.test_request_context("/", method="POST", json={}):
                    g.current_user = person
                    response, code = view(*args)
                    seen.append((code, response.get_json(), response.headers.get("Cache-Control")))
            assert seen[0] == seen[1] and seen[1][0] == (status or seen[1][0]) and seen[1][0] in (401, 403, 404)
