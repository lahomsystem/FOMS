"""AI 를 부르는 문. 바깥으로는 아무것도 보내지 않고, 옛 코드와 같은 답을 내는지 견준다."""

from __future__ import annotations

import logging
import ssl
import subprocess
import sys

import anthropic
import httpx2
import pytest
import requests

from foms.core import ai
from foms.services.brain import embeddings
from foms.services.cs_agent import brain


@pytest.fixture
def http_clients(monkeypatch):
    """SDK 에 따로 넘기려고 만든 http 클라이언트의 설정을 모은다."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-key")
    real, made = anthropic.DefaultHttpxClient, []

    def spy(**settings):
        made.append(settings)
        return real(**settings)

    monkeypatch.setattr(anthropic, "DefaultHttpxClient", spy)
    return made


def test_worker_uses_the_sdk_default_connection(monkeypatch, http_clients):
    monkeypatch.setattr(ai, "_gevent_ssl", lambda: False)
    with ai.new_client() as client:
        assert isinstance(client, anthropic.Anthropic)
    assert http_clients == []


def test_gevent_web_gets_a_standard_ssl_context_that_still_verifies(monkeypatch, http_clients):
    monkeypatch.setattr(ai, "_gevent_ssl", lambda: True)
    with ai.new_client() as client:
        assert isinstance(client, anthropic.Anthropic)
    (settings,) = http_clients
    assert list(settings) == ["verify"]
    context = settings["verify"]
    assert type(context) is ssl.SSLContext  # truststore 문맥은 이것을 흉내 낸 다른 클래스다
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname is True


def test_gevent_is_noticed_only_in_a_patched_process():
    assert ai._gevent_ssl() is False  # noqa: SLF001 — 시험 프로세스는 gevent 로 바꾸지 않는다
    pytest.importorskip("gevent")
    code = "from gevent import monkey; monkey.patch_all(); from foms.core import ai; print(ai._gevent_ssl())"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert out.stdout.strip().splitlines()[-1:] == ["True"], out.stderr[-400:]


def test_unreadable_credentials_raise_the_sdk_error(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("ANTHROPIC_PROFILE", "no-such-profile")
    with pytest.raises(ai.AnthropicError):
        ai.new_client()
    with pytest.raises(brain.BrainNotReady):  # 옛 코드도 같은 때에 멈춘다
        brain._default_client()  # noqa: SLF001


@pytest.mark.parametrize(("value", "expected"), [(None, False), ("", False), ("  \n", False), (" synthetic-key ", True)])
def test_has_key_agrees_with_the_old_ready_check(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    else:
        monkeypatch.setenv("ANTHROPIC_API_KEY", value)
    try:
        brain._check_environment(need_key=True)  # noqa: SLF001
        old = True
    except brain.BrainNotReady:
        old = False
    assert ai.has_key() is old is expected


@pytest.mark.parametrize("name", ["anthropic", "anthropic._base_client", "httpx2", "httpcore2", "httpx", "httpcore",
                                  "httpcore2.connection"])
def test_body_logging_is_noticed_for_each_logger_and_its_children(name):
    logger = logging.getLogger(name)
    before = logger.level
    assert ai.body_logging_on() is brain._body_logging_on() is False  # noqa: SLF001
    logger.setLevel(logging.DEBUG)
    try:
        assert ai.body_logging_on() is brain._body_logging_on() is True  # noqa: SLF001
    finally:
        logger.setLevel(before)


def test_error_names_are_the_sdk_own_classes():
    for name in ("APIError", "APIStatusError", "APITimeoutError", "APIConnectionError", "RateLimitError",
                 "DeadlineExceededError", "APIResponseValidationError", "AnthropicError"):
        assert getattr(ai, name) is getattr(anthropic, name)


@pytest.mark.parametrize(("failure", "never_sent"), [
    (httpx2.ConnectError, True), (httpx2.ConnectTimeout, True), (httpx2.PoolTimeout, True),
    (httpx2.ReadTimeout, False), (httpx2.WriteError, False), (httpx2.RemoteProtocolError, False),
])
def test_never_sent_tells_apart_failures_the_sdk_raises(failure, never_sent):
    def fail(request):
        raise failure("가짜 연결 오류", request=request)

    connection = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(fail))
    with anthropic.Anthropic(api_key="synthetic-key", http_client=connection, max_retries=0) as client:
        with pytest.raises(ai.APIConnectionError) as caught:
            client.models.list()
    assert isinstance(caught.value.__cause__, ai.NEVER_SENT) is never_sent
    assert isinstance(caught.value.__cause__, brain._NEVER_SENT) is never_sent  # noqa: SLF001


class FakeReply:
    """Voyage 가 돌려준 답인 척한다."""

    def __init__(self, status_code=200, body=None):
        self.status_code, self._body = status_code, body

    def json(self):
        if self._body is None:
            raise ValueError("JSON 이 아니다")
        return self._body


def _ask_voyage(module, monkeypatch, outcome, key="synthetic-key"):
    """가짜 Voyage 에 한 번 묻고 (보낸 것들, 답 또는 오류 이름)을 준다."""
    sent = []

    def post(url, **settings):
        sent.append((url, settings))
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    monkeypatch.setenv("VOYAGE_API_KEY", key)
    monkeypatch.setattr(requests, "post", post)
    try:
        return sent, module.voyage_embedder(["첫 글", "둘째 글"], "document", 5.0)
    except module.EmbedUnavailable as error:
        assert str(error) == error.code
        assert error.__context__ is None or error.__suppress_context__  # 열쇠가 든 원래 오류를 달고 나오지 않는다
        return sent, error.code


def test_voyage_gets_the_same_request_and_vectors_come_back_in_order(monkeypatch):
    reply = FakeReply(body={"data": [{"index": 1, "embedding": [2, 3]}, {"index": 0, "embedding": [0, 1]}],
                            "usage": {"total_tokens": 7}})
    sent, answer = _ask_voyage(ai, monkeypatch, reply)
    assert (sent, answer) == _ask_voyage(embeddings, monkeypatch, reply)
    assert answer == ([[0.0, 1.0], [2.0, 3.0]], 7)
    assert sent == [("https://api.voyageai.com/v1/embeddings", {
        "timeout": 5.0, "headers": {"Authorization": "Bearer synthetic-key"},
        "json": {"input": ["첫 글", "둘째 글"], "model": "voyage-4", "input_type": "document", "output_dimension": 1024}})]


@pytest.mark.parametrize(("outcome", "code"), [
    (requests.ReadTimeout(), "timeout"),
    (requests.ConnectionError(), "network"),
    (FakeReply(429), "http_429"),
    (FakeReply(500), "http_500"),
    (FakeReply(), "bad_response"),
    (FakeReply(body={"data": []}), "bad_response"),
    (FakeReply(body={"data": None, "usage": {"total_tokens": 1}}), "bad_response"),
])
def test_voyage_failures_keep_their_names_and_are_not_retried(monkeypatch, outcome, code):
    new = _ask_voyage(ai, monkeypatch, outcome)
    assert new == _ask_voyage(embeddings, monkeypatch, outcome)
    assert new[1] == code and len(new[0]) == 1


def test_voyage_is_not_called_without_a_key(monkeypatch):
    assert _ask_voyage(ai, monkeypatch, FakeReply(), key="  ") == ([], "no_key")
    assert _ask_voyage(embeddings, monkeypatch, FakeReply(), key="  ") == ([], "no_key")
