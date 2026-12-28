"""이미 나간 짧은 링크와 봉투를 어느 코드로도 풀 수 있는지, 켜질 때 하는 확인이 같은지 본다."""

from __future__ import annotations

import logging
import time
from typing import Any

import pytest

from foms.api.channel import channel_wam
from foms.areas.channel_inbound.routes import short_link
from tests.areas.channel_inbound.sides import NEW, OLD, SIDES, ask, code, outcome, said, set_signing_keys

_KINDS = ("launch", "entry", "shortlink", "session")
_CONTENTS: tuple[Any, ...] = (
    12, "12", "x", "", None, [], 0, {"o": 12}, {"o": "12", "m": "mgr-1"}, {"o": "x"}, {"o": None}, {"m": "mgr-1"},
    {"o": 5, "s": "page", "a": ["site", "", None, 3], "t": "none", "u": "7"}, {"o": 5, "s": [], "a": "", "t": "", "u": "x"},
    {"o": 5, "s": ["page"], "u": ""}, {"order_id": 9, "nonce": 3, "scopes": ["attachments"]},
    {"order_id": 9, "token_type": "t", "source": "s", "extra": 1}, {"order_id": True}, {"order_id": 9, "nonce": 0},
    {"order_id": 9, "attachment_scope": "page"}, {"order_id": 9, "attachment_scope": 7})


@pytest.mark.parametrize("content", _CONTENTS)
def test_short_link_opens_same(app: Any, caplog: Any, content: Any) -> None:
    """어느 코드가 만든 토큰이든 두 코드가 똑같이 푼다."""
    with app.app_context():
        for maker in SIDES:
            token = code("_wam_serializer", maker)("shortlink").dumps(content)
            answers = []
            for side in SIDES:
                caplog.clear()
                answers.append((outcome(code("verify_wam_short_link_token", side), token), said(caplog)))
            assert answers[NEW] == answers[OLD]


@pytest.mark.parametrize("kind", _KINDS)
def test_each_kind_opens_across(app: Any, kind: str) -> None:
    """종류마다 옛 코드로 만든 것을 새 코드가, 새 코드로 만든 것을 옛 코드가 풀고, 다른 종류로는 풀리지 않는다."""
    with app.app_context():
        for maker, reader in ((OLD, NEW), (NEW, OLD)):
            token = code("_wam_serializer", maker)(kind).dumps({"order_id": 1})
            for other in _KINDS:
                opened = outcome(code("_wam_serializer", reader)(other).loads, token)
                assert (opened == ("답", {"order_id": 1})) is (other == kind)


@pytest.mark.parametrize("days, opens", [(0, True), (29.99, True), (30.01, False)])
def test_old_link_same(app: Any, caplog: Any, monkeypatch: pytest.MonkeyPatch, days: float, opens: bool) -> None:
    made = time.time()
    with app.app_context():
        token = code("_wam_serializer", OLD)("shortlink").dumps(3)
        monkeypatch.setattr(time, "time", lambda: made + days * 86400)
        answers = []
        for side in SIDES:
            caplog.clear()
            answers.append((outcome(code("verify_wam_short_link_token", side), token), said(caplog)))
    assert answers[NEW] == answers[OLD]
    assert bool(answers[OLD][0][1]) is opens


def test_short_link_pages_same(app: Any) -> None:
    with app.app_context():
        good = code("_wam_serializer", OLD)("shortlink").dumps(12)
    for token in (good, good + "x", "x", "가"):
        old, new = (ask(app, lambda view=view: view(token), path=f"/w/{token}")
                    for view in (channel_wam.redirect_short_wam_link, short_link.redirect_short_wam_link))
        assert new == old
    old, new = (ask(app, view, path="/channel/wam/") for view in (channel_wam.wam_retired, short_link.wam_retired))
    assert new == old
    assert old[1][0] == 410


def test_envelope_opens_across(keys: None) -> None:
    """옛 코드가 잠근 봉투를 새 코드가, 새 코드가 잠근 봉투를 옛 코드가 푼다. 손댄 봉투는 둘 다 똑같이 거절한다."""
    for maker in SIDES:
        sealed = code("encrypt_webhook_payload", maker)(b"\x00raw", content_hash="h", source="channeltalk")
        for changed, content_hash in ((sealed, "h"), (sealed, "other"), ({**sealed, "version": 2}, "h"), ("x", "h"),
                                      ({**sealed, "alg": "x"}, "h"), ({**sealed, "nonce_b64url": "A" * 16}, "h")):
            old, new = (outcome(code("decrypt_webhook_payload", side), changed, content_hash=content_hash, source="channeltalk")
                        for side in SIDES)
            assert new == old
            assert (old == ("답", b"\x00raw")) is (changed is sealed and content_hash == "h")


@pytest.mark.parametrize("payload", [{"b": 1, "a": {"d": "가", "c": [1.0, None]}}, [], "글", 0])
def test_letter_mark_same(payload: Any) -> None:
    assert code("webhook_content_hash", OLD)(payload) == code("webhook_content_hash", NEW)(payload)


@pytest.mark.parametrize("flag", [None, "", "true", " TRUE ", "false"])
@pytest.mark.parametrize("envelope", ["", "zz", "11" * 32])
@pytest.mark.parametrize("signing", ["", "made-up"])
@pytest.mark.parametrize("program", ["/usr/local/bin/gunicorn", "worker.py", None])
def test_check_at_start_same(monkeypatch: pytest.MonkeyPatch, caplog: Any, flag: str | None, envelope: str, signing: str,
                             program: str | None) -> None:
    """켜 두고 열쇠가 없으면 서버가 뜨지 않고, 비워 두었으면 고장으로 적기만 한다."""
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "made-up")
    monkeypatch.setattr("sys.argv", [program] if program else [])
    monkeypatch.setenv("CHANNEL_WEBHOOK_ENVELOPE_KEY", envelope)
    monkeypatch.setenv("CHANNEL_SIGNING_KEY", signing)
    set_signing_keys(monkeypatch, signing)
    if flag is None:
        monkeypatch.delenv("CHANNEL_INBOUND_ENABLED", raising=False)
    else:
        monkeypatch.setenv("CHANNEL_INBOUND_ENABLED", flag)
    answers = []
    for side in SIDES:
        with caplog.at_level(logging.INFO):
            caplog.clear()
            answers.append((outcome(code("validate_webhook_config", side)), said(caplog)))
    assert answers[NEW] == answers[OLD]


@pytest.mark.parametrize("place", [None, "", " "])
def test_no_warning_outside_the_server_same(monkeypatch: pytest.MonkeyPatch, caplog: Any, place: str | None) -> None:
    """개발 컴퓨터에서는 받기 설정과 열쇠가 없어도 고장으로 적지 않는다."""
    for name in ("RAILWAY_ENVIRONMENT", "CHANNEL_INBOUND_ENABLED", "CHANNEL_WEBHOOK_ENVELOPE_KEY", "CHANNEL_SIGNING_KEY"):
        monkeypatch.delenv(name, raising=False)
    if place is not None:
        monkeypatch.setenv("RAILWAY_ENVIRONMENT", place)
    monkeypatch.setattr("sys.argv", ["/usr/local/bin/gunicorn"])
    set_signing_keys(monkeypatch, "")
    answers = []
    for side in SIDES:
        caplog.clear()
        answers.append((outcome(code("validate_webhook_config", side)), said(caplog)))
    assert answers[NEW] == answers[OLD] == (("답", None), [])
