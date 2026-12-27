"""믿지 못할 웹훅을 옛 코드와 똑같은 번호와 글로 거절하는지 본다."""

from __future__ import annotations

import importlib.util
import time
from typing import Any

import pytest

from tests.areas.channel_inbound.sides import SIDES, WEBHOOKS, ask, body_of, code, patch_both, said, set_signing_keys, sign

_URL = "/api/channel/webhooks"
_NOW = 1_800_000_000.0
_GOOD = body_of({"type": "message", "entity": {"id": "m1"}})


def _at(seconds: float) -> bytes:
    """``seconds`` 초 전에 쓴 글."""
    return body_of({"type": "message", "entity": {"id": "m1", "createdAt": (_NOW - seconds) * 1000}})


def _request(body: bytes, **more: Any) -> dict[str, Any]:
    return {"path": _URL, "method": "POST", "data": body, "content_type": "application/json", **more}


def _signed(body: bytes, key: str | None = None) -> dict[str, Any]:
    return _request(body, headers={"x-signature": sign(body, key) if key else sign(body)})


@pytest.fixture
def accepted(monkeypatch: pytest.MonkeyPatch, keys: None) -> list[Any]:
    """문을 지난 글을 모은다. 저장은 하지 않는다."""
    passed: list[Any] = []

    def accept(payload: Any, raw_body: bytes, *, dispatch: Any) -> tuple[int, dict[str, str]]:
        passed.append((payload, raw_body, dispatch.__name__))
        return 200, {"status": "accepted"}

    monkeypatch.setattr("foms.services.channel_security.accept_webhook", accept)
    monkeypatch.setattr("foms.areas.channel_inbound.routes.webhooks.accept_webhook", accept)
    monkeypatch.setattr(time, "time", lambda: _NOW)
    return passed


def _both(app: Any, accepted: list[Any], caplog: Any, request: dict[str, Any]) -> list[Any]:
    answers = []
    for view in WEBHOOKS:
        caplog.clear()
        answers.append((ask(app, view, **request), said(caplog), list(accepted)))
        accepted.clear()
    return answers


_CASES = {
    "서명이 맞음": (_signed(_GOOD), 200),
    "서명이 없음": (_request(_GOOD), 401),
    "서명이 빈 글자": (_request(_GOOD, headers={"x-signature": ""}), 401),
    "서명이 틀림": (_request(_GOOD, headers={"x-signature": "0" * 64}), 401),
    "다른 열쇠로 서명": (_signed(_GOOD, "another-made-up-key"), 401),
    "본문을 고침": (_request(_GOOD + b" ", headers={"x-signature": sign(_GOOD)}), 401),
    "토큰이 맞음": (_request(_GOOD, query_string={"token": "made-up-webhook-key"}), 200),
    "토큰이 틀림": (_request(_GOOD, query_string={"token": "wrong"}), 401),
    "서명이 틀리면 토큰이 맞아도": (
        _request(_GOOD, headers={"x-signature": "0"}, query_string={"token": "made-up-webhook-key"}), 401),
    "본문이 깨짐": (_signed(b'{"type":'), 200),
    "본문이 비었음": (_signed(b""), 200),
    "본문이 목록": (_signed(b"[1]"), None),
    "본문이 빈 목록": (_signed(b"[]"), 200),
    "entity 가 없음": (_signed(b'{"type":"x"}'), 200),
    "entity 가 null": (_signed(b'{"entity":null}'), None),
    "entity 가 글자": (_signed(b'{"entity":"x"}'), None),
    "시각이 글자": (_signed(b'{"entity":{"createdAt":"1"}}'), 200),
    "시각이 참": (_signed(b'{"entity":{"createdAt":true}}'), 403),
    "시각이 0": (_signed(b'{"entity":{"createdAt":0}}'), 200),
    "막 쓴 글": (_signed(_at(0)), 200),
    "딱 5분 전": (_signed(_at(300)), 200),
    "5분을 넘김": (_signed(_at(300.01)), 403),
    "5분을 조금 더 넘김": (_signed(_at(300.2)), 403),
    "1분 앞섬": (_signed(_at(-60)), 200),
    "1분을 0.0005초 넘게 앞섬": (_signed(_at(-60.0005)), 403),
    "1분 넘게 앞섬": (_signed(_at(-60.01)), 403),
}


@pytest.mark.parametrize("name", _CASES)
def test_gate_answers_same(app: Any, accepted: list[Any], caplog: Any, name: str) -> None:
    """답의 번호 · 머리글 · 글, 남긴 기록, 다음으로 넘긴 것이 모두 같다."""
    request, status = _CASES[name]

    old, new = _both(app, accepted, caplog, request)

    assert new == old
    if status is None:
        assert old[0][0] == "오류"
    else:
        assert old[0][1][0] == status
        assert bool(old[2]) is (status == 200)


@pytest.mark.parametrize("seconds, late, status", [
    ("10", 9, 200), ("10", 11, 403), ("0", 299, 200), ("0", 301, 403), ("-5", 299, 200), (" 20 ", 19, 200), ("x", 1, None)])
def test_window_setting_same(app: Any, accepted: list[Any], caplog: Any, monkeypatch: pytest.MonkeyPatch,
                             seconds: str, late: float, status: int | None) -> None:
    monkeypatch.setenv("CHANNEL_REPLAY_WINDOW_SECONDS", seconds)
    old, new = _both(app, accepted, caplog, _signed(_at(late)))
    assert new == old
    assert old[0][1][0] == status if status else old[0][0] == "오류"


@pytest.mark.parametrize("value, status", [("false", 404), (" FALSE ", 404), ("true", 401), ("", 401), ("0", 401)])
def test_switch_off_answers_before_signature(app: Any, accepted: list[Any], caplog: Any, monkeypatch: pytest.MonkeyPatch,
                                             value: str, status: int) -> None:
    monkeypatch.setenv("CHANNEL_INBOUND_ENABLED", value)
    old, new = _both(app, accepted, caplog, _request(_GOOD))
    assert new == old
    assert old[0][1][0] == status


@pytest.mark.parametrize("held", [("", "h-key", ""), ("", "", "l-key"), ("m-key", "h-key", "l-key"), ("", "", "")])
@pytest.mark.parametrize("used", ["m-key", "h-key", "l-key"])
def test_each_brand_key_same(monkeypatch: pytest.MonkeyPatch, held: tuple[str, str, str], used: str) -> None:
    set_signing_keys(monkeypatch, *held)
    for side in SIDES:
        assert code("verify_channel_signature", side)(_GOOD, sign(_GOOD, used)) is (used in held)
        assert code("verify_channel_webhook_token", side)(used) is (used in held)
        assert code("verify_channel_signature", side)(_GOOD, "") is False
        assert code("verify_channel_webhook_token", side)("") is False


def test_empty_key_opens_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    """채우지 않은 열쇠로 만든 서명은 누구나 만들 수 있으니 받으면 안 된다."""
    set_signing_keys(monkeypatch, "", "h-key", "")
    for side in SIDES:
        assert code("verify_channel_signature", side)(_GOOD, sign(_GOOD, "")) is False


@pytest.mark.parametrize("name", ["CHANNEL_SIGNING_KEY", "CHANNEL_SIGNING_KEY_HAUD", "CHANNEL_SIGNING_KEY_LAHOM"])
def test_keys_are_read_from_the_same_settings(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    """서버가 켜질 때 읽는 환경값의 이름이 같다. 모듈을 딴 이름으로 새로 읽어 본다."""
    for other in ("CHANNEL_SIGNING_KEY", "CHANNEL_SIGNING_KEY_HAUD", "CHANNEL_SIGNING_KEY_LAHOM"):
        monkeypatch.setenv(other, "made-up" if other == name else "")
    for side in SIDES:
        spec = importlib.util.spec_from_file_location("fresh_signing", code("signing", side).__file__)
        fresh = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fresh)
        assert fresh.verify_channel_webhook_token("made-up") is True
        assert getattr(fresh, name) == "made-up"


def test_address_gives_the_same_answer_when_new_code_is_on(client: Any, keys: None, monkeypatch: pytest.MonkeyPatch) -> None:
    """실제 주소로 불러도 새 코드가 답하고, 거절은 옛 답과 같다."""
    patch_both(monkeypatch, "enqueue", lambda log_id: True)
    refused, passed = [], []
    for area in ("", "channel_inbound"):
        monkeypatch.setenv("FOMS_NEW_AREAS", area)
        refused.append((lambda r: (r.status_code, r.get_json()))(client.open(**_request(_GOOD))))
        body = body_of({"type": "message", "entity": {"id": f"address-{area}"}})
        passed.append((lambda r: (r.status_code, sorted(r.get_json())))(client.open(**_signed(body))))
    assert refused[0] == refused[1] == (401, {"error": "unauthorized", "message": "Missing x-signature"})
    assert passed[0] == passed[1] == (200, ["receipt_id", "status"])
