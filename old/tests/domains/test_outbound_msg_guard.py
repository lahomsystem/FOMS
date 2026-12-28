"""시험 서버 발송 막이 — 허용 목록에 없는 번호로는 SOLAPI 요청이 나가지 않는다."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import solapi

from foms.api import share
from foms.services import kakao_alimtalk as ka
from foms.services.outbound_msg_guard import ALLOWLIST_ENV, BLOCKED_ERROR_CODE, OutboundMessageBlocked

ALLOWED = "01000000000"
OTHER = "01011112222"


@pytest.fixture
def sent(monkeypatch):
    """SDK 를 가짜로 바꿔 실제 요청이 몇 번 나가려 했는지 센다."""
    requests: list = []

    class _FakeService:
        def __init__(self, *args) -> None:
            pass

        def send(self, message):
            requests.append(message)
            return SimpleNamespace(message_list=[SimpleNamespace(message_id="MSG-1")], group_info=None)

    monkeypatch.setattr(solapi, "SolapiMessageService", _FakeService)
    for name in (ALLOWLIST_ENV, "RAILWAY_PROJECT_NAME", "RAILWAY_ENVIRONMENT", "FOMS_ENV"):
        monkeypatch.delenv(name, raising=False)
    return requests


def _alimtalk(to: str):
    return ka._solapi_send(to=to, from_="0212345678", pf_id="PF", template_id="TPL", variables={})


def _text(to: str):
    return ka._solapi_send_text(to=to, from_="0212345678", text="안내")


@pytest.mark.parametrize("send", [_alimtalk, _text])
def test_listed_number_is_sent_and_others_are_not(sent, monkeypatch, caplog, send):
    monkeypatch.setenv(ALLOWLIST_ENV, " 010-0000-0000 , 01099999999")

    assert send(ALLOWED) == "MSG-1"
    with pytest.raises(OutboundMessageBlocked):
        send(OTHER)

    assert len(sent) == 1
    assert "2222" in caplog.text
    assert OTHER not in caplog.text


@pytest.mark.parametrize("send", [_alimtalk, _text])
def test_without_allowlist_production_sends_as_before(sent, monkeypatch, send):
    monkeypatch.setenv("RAILWAY_PROJECT_NAME", "FOMS-PRODUCTION")
    monkeypatch.setenv("RAILWAY_ENVIRONMENT", "production")

    assert send(OTHER) == "MSG-1"
    assert len(sent) == 1


@pytest.mark.parametrize("env", [
    {"RAILWAY_PROJECT_NAME": "FOMS-DEV", "RAILWAY_ENVIRONMENT": "production"},
    {"RAILWAY_PROJECT_NAME": "FOMS-DEV", "FOMS_ENV": "production"},
    {"FOMS_ENV": "staging"},
])
def test_test_server_without_allowlist_sends_nothing(sent, monkeypatch, env):
    for name, value in env.items():
        monkeypatch.setenv(name, value)

    with pytest.raises(OutboundMessageBlocked):
        _text(OTHER)

    assert sent == []


def test_manual_share_text_path_reports_not_sent(sent, monkeypatch):
    monkeypatch.setenv(ALLOWLIST_ENV, ALLOWED)

    error, attempts = share._send_sms_with_fallback(
        share_id=1, to_phone=OTHER, text="안내", from_phone="0212345678",
        sender_source="manager", brand="HAUD")

    assert error == BLOCKED_ERROR_CODE
    assert [attempt["error"] for attempt in attempts] == [BLOCKED_ERROR_CODE]
    assert not ka.is_alimtalk_retryable_error(error)
    assert sent == []
