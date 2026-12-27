"""채널톡 명령이 옛 코드와 똑같이 답하는지 본다."""

from __future__ import annotations

import base64
import hashlib
import hmac
import importlib
from typing import Any

import pytest

from db import db_session
from foms.services.cs_agent import wam_functions
from models import ChannelManagerLink, Order, User
from tests.areas.channel_inbound.sides import SIDES, ask, body_of, code, outcome, patch_both, said

_KEY = "ab" * 32
_CHANNEL = "made-up-channel"


@pytest.fixture(autouse=True)
def _on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CHANNEL_FUNCTION_ENABLED", "true")
    monkeypatch.setenv("CHANNEL_FUNCTION_SIGNING_KEY", _KEY)
    monkeypatch.setenv("CHANNEL_FUNCTION_CHANNEL_ID", _CHANNEL)


def _sign(body: bytes) -> str:
    return base64.b64encode(hmac.new(bytes.fromhex(_KEY), body, hashlib.sha256).digest()).decode()


def _command(method: Any = "foms", params: Any = None, *, channel: Any = None, caller: Any = None) -> dict[str, Any]:
    return {"method": method, "params": {"text": "주문 1"} if params is None else params,
            "context": {"channel": {"id": _CHANNEL} if channel is None else channel,
                        "caller": {"type": "manager", "id": "mgr-1"} if caller is None else caller}}


def _request(body: bytes, method: str = "PUT", signature: str | None = None) -> dict[str, Any]:
    return {"path": "/api/channel/functions", "method": method, "data": body, "content_type": "application/json",
            "headers": {"x-signature": _sign(body) if signature is None else signature}}


def _both(app: Any, caplog: Any, request: dict[str, Any]) -> list[Any]:
    answers = []
    for side in SIDES:
        caplog.clear()
        answers.append((ask(app, code("handle_function", side), **request), said(caplog)))
    return answers


_CASES: dict[str, dict[str, Any]] = {
    "GET": _request(b"", "GET"),
    "POST": _request(body_of(_command()), "POST"),
    "서명이 없음": _request(body_of(_command()), signature=""),
    "서명이 틀림": _request(body_of(_command()), signature="AAAA"),
    "본문이 깨짐": _request(b"{"),
    "본문이 목록": _request(b"[]"),
    "context 가 없음": _request(b"{}"),
    "다른 채널": _request(body_of(_command(channel={"id": "other"}))),
    "채널이 글자": _request(body_of(_command(channel="x"))),
    "명령 목록": _request(body_of(_command("extension.core.function.getFunctions"))),
    "모르는 명령": _request(body_of(_command("orders.delete"))),
    "명령이 없음": _request(body_of(_command(None))),
    "명령이 목록": _request(body_of(_command(["foms"]))),
    "params 가 글자": _request(body_of(_command(params="주문 1"))),
    "text 가 숫자": _request(body_of(_command(params={"text": 3}))),
    "없는 주문": _request(body_of(_command(params={"text": "주문 999999"}))),
    "손님이 부름": _request(body_of(_command(caller={"type": "user", "id": "mgr-1"}))),
    "text 가 없음": _request(body_of(_command(params={"other": 1}))),
    "caller 가 null": _request(body_of({**_command(), "context": {"channel": {"id": _CHANNEL}, "caller": None}})),
    "caller 가 비었음": _request(body_of(_command(caller={}))),
}


@pytest.mark.parametrize("name", _CASES)
def test_command_answers_same(app: Any, caplog: Any, name: str) -> None:
    old, new = _both(app, caplog, _CASES[name])
    assert new == old


@pytest.mark.parametrize("kind, person", [("manager", "mgr-1"), ("user", None), (None, None)])
def test_only_a_manager_is_named_same(app: Any, monkeypatch: pytest.MonkeyPatch, kind: str | None, person: str | None) -> None:
    """손님이 부른 명령에는 번호가 적혀 있어도 직원으로 넘기지 않는다."""
    given: list[Any] = []
    monkeypatch.setattr(wam_functions, "handle", lambda *args, **_: given.append(args) or {"result": {}})
    request = _request(body_of(_command(sorted(wam_functions.METHODS)[0], {}, caller={"type": kind, "id": "mgr-1"})))
    for side in SIDES:
        ask(app, code("handle_function", side), **request)
    assert given[0] == given[1]
    assert ("mgr-1" in given[0]) is (person == "mgr-1")


@pytest.mark.parametrize("sent, status", [(123, 200), ("123", 200), (None, 401), (0, 401)])
def test_channel_number_same(app: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, sent: Any, status: int) -> None:
    """채널 번호가 숫자로 와도 글자로 온 것과 똑같이 견준다."""
    monkeypatch.setenv("CHANNEL_FUNCTION_CHANNEL_ID", "123")
    method = "extension.core.function.getFunctions"
    old, new = _both(app, caplog, _request(body_of(_command(method, channel={"id": sent}))))
    assert new == old and old[0][1][0] == status


@pytest.mark.parametrize("value", [None, "", "false", " TRUE ", "1"])
def test_switch_same(app: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, value: str | None) -> None:
    if value is None:
        monkeypatch.delenv("CHANNEL_FUNCTION_ENABLED")
    else:
        monkeypatch.setenv("CHANNEL_FUNCTION_ENABLED", value)
    old, new = _both(app, caplog, _CASES["명령 목록"])
    assert new == old
    assert old[0][1][0] == (200 if value == " TRUE " else 404)


@pytest.mark.parametrize("name, value", [
    ("CHANNEL_FUNCTION_SIGNING_KEY", ""), ("CHANNEL_FUNCTION_SIGNING_KEY", "zz"), ("CHANNEL_FUNCTION_SIGNING_KEY", "ab" * 31),
    ("CHANNEL_FUNCTION_SIGNING_KEY", f" {_KEY} "), ("CHANNEL_FUNCTION_CHANNEL_ID", ""), ("CHANNEL_FUNCTION_CHANNEL_ID", " c ")])
def test_missing_setting_same(app: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, name: str, value: str) -> None:
    monkeypatch.setenv(name, value)
    checked = [outcome(code("validate_function_config", side)) for side in SIDES]
    assert checked[0] == checked[1]
    old, new = _both(app, caplog, _CASES["명령 목록"])
    assert new == old


@pytest.mark.parametrize("method", sorted(wam_functions.METHODS))
@pytest.mark.parametrize("broken", [False, True])
def test_draft_window_is_handed_over_same(app: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, method: str, broken: bool) -> None:
    given: list[Any] = []

    def handle(*args: Any, session: Any, secret_key: Any, now: Any) -> dict[str, Any]:
        given.append((args, type(session), secret_key, now.tzinfo))
        if broken:
            raise RuntimeError("숨겨야 할 글")
        return {"result": {"ok": True}}

    monkeypatch.setattr(wam_functions, "handle", handle)
    old, new = _both(app, caplog, _request(body_of(_command(method, {"a": 1}))))
    assert new == old
    assert given[0] == given[1]
    assert "숨겨야 할 글" not in old[0][1][2]


def test_command_trouble_same(app: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(text: str, manager_id: str | None) -> None:
        raise RuntimeError("숨겨야 할 글")

    patch_both(monkeypatch, "process_foms_command", fail)
    old, new = _both(app, caplog, _CASES["없는 주문"])
    assert new == old
    assert "숨겨야 할 글" not in old[0][1][2]


_DETAILS: tuple[dict[str, Any] | None, ...] = (
    None, {}, {"schedule": {"measurement": {"date": "2027-01-05"}, "construction": {"date": "2027-01-09"}}},
    {"shipment": {"drawing_managers": ["김철수", "이영희"], "construction_workers": ["홍길동"]}},
    {"shipment": {"drawing_manager": "김철수", "construction_workers": []}})


@pytest.mark.parametrize("details", _DETAILS)
@pytest.mark.parametrize("role", ["ADMIN", "STAFF", "VIEWER", "꺼진 직원", "끊은 연결", "없는 매니저"])
def test_order_answer_same(app: Any, caplog: Any, role: str, details: dict[str, Any] | None) -> None:
    """볼 수 있는 직원에게만, 같은 글로 답한다."""
    with app.app_context():
        user = User(username="hong", password="x", name="홍길동", role=role if role.isupper() else "ADMIN",
                    is_active=role != "꺼진 직원")
        order = Order(customer_name="김철수", phone="010-0000-0000", address="서울 어딘가 1", product="책장",
                      status="RECEIVED", received_date="2027-01-04", structured_data=details)
        db_session.add_all([user, order])
        db_session.flush()
        if role != "없는 매니저":
            db_session.add(ChannelManagerLink(channel_manager_id="mgr-1", user_id=user.id, is_active=role != "끊은 연결"))
        db_session.commit()
        number = order.id
    for word in ("주문", "일정", "담당", "삭제"):
        for text in (f"{word} {number}", f"  {word}   {number} 더", f"{word} #{number}", word):
            old, new = _both(app, caplog, _request(body_of(_command(params={"text": text}))))
            assert new == old


@pytest.mark.parametrize("name", ["identity_session", "command_session"])
def test_database_trouble_same(app: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    def fail() -> None:
        raise RuntimeError("DB 고장")

    patch_both(monkeypatch, name, fail)
    if name == "command_session":
        patch_both(monkeypatch, "get_user_by_manager_id", lambda manager_id: object())
    old, new = _both(app, caplog, _CASES["없는 주문"])
    assert new == old


@pytest.mark.parametrize("asked, linked, working, found", [
    ("mgr-7", True, True, True), ("mgr-7", False, True, False), ("mgr-7", True, False, False),
    ("mgr-8", True, True, False), ("", True, True, False)])
def test_only_the_linked_working_staff_is_found_same(two_sessions: Any, monkeypatch: pytest.MonkeyPatch, asked: str,
                                                     linked: bool, working: bool, found: bool) -> None:
    """이어 둔 번호의 일하는 직원만 찾는다. 모르는 번호에 다른 직원을 내주면 주문이 새어 나간다."""
    session = two_sessions[0]
    staff = User(username=f"channel-same-{asked}-{linked}-{working}", password="x", name="홍길동", role="STAFF", is_active=working)
    session.add(staff)
    session.flush()
    link = ChannelManagerLink(channel_manager_id="mgr-7", user_id=staff.id, is_active=linked)
    session.add(link)
    session.commit()
    staff_id, link_id = staff.id, link.id
    closed: list[int] = []
    try:
        with monkeypatch.context() as patch:
            patch.setattr(session, "close", lambda: closed.append(1))
            for place in ("foms.services.channel_identity", "foms.areas.channel_inbound.queries.identity"):
                patch.setattr(f"{place}.db_session", lambda: session)
                user = importlib.import_module(place).get_user_by_manager_id(asked)
                assert (user.id if user else None) == (staff_id if found else None)
        assert len(closed) == (2 if asked else 0)
    finally:
        session.query(ChannelManagerLink).filter_by(id=link_id).delete()
        session.commit()
