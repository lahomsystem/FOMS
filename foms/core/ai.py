"""AI 를 부르는 문. 클로드와 Voyage 로 나가는 길은 여기 하나다."""

from __future__ import annotations

import logging
import os
import ssl

import anthropic
import httpx2
import requests
from anthropic import (
    AnthropicError,
    APIConnectionError,
    APIError,
    APIResponseValidationError,
    APIStatusError,
    APITimeoutError,
    DeadlineExceededError,
    RateLimitError,
)

from foms.core.settings import env_text
from foms.persistence.brain.vectors import DIMENSION

__all__ = [
    "API_URL", "MODEL", "NEVER_SENT", "APIConnectionError", "APIError", "APIResponseValidationError", "APIStatusError",
    "APITimeoutError", "AnthropicError", "DeadlineExceededError", "EmbedUnavailable", "RateLimitError", "body_logging_on", "has_key",
    "new_client", "voyage_embedder",
]

#: 손님 글이 담긴 요청 본문을 디버그 로그에 쓸 수 있는 로거. 본문은 ``anthropic._base_client`` 가,
#: 연결 내용은 ``httpcore2`` 아래 로거가 쓴다.
SDK_BODY_LOGGERS: tuple[str, ...] = ("anthropic", "anthropic._base_client", "httpx2", "httpcore2", "httpx", "httpcore")

#: 요청이 한 글자도 나가지 않은 것이 확실한 오류. SDK 가 낸 오류의 ``__cause__`` 가 이것이면 돈이 들지 않았다.
NEVER_SENT = (httpx2.ConnectError, httpx2.ConnectTimeout, httpx2.PoolTimeout)


def has_key() -> bool:
    """클로드를 부를 열쇠가 있나."""
    return bool(env_text("ANTHROPIC_API_KEY"))


def body_logging_on() -> bool:
    """요청 본문이 로그에 남을 수 있나. 이미 만들어진 아래 로거까지 본다."""
    children = tuple(f"{name}." for name in SDK_BODY_LOGGERS)
    names = {*SDK_BODY_LOGGERS, *(n for n in list(logging.Logger.manager.loggerDict) if n.startswith(children))}
    return any(logging.getLogger(name).isEnabledFor(logging.DEBUG) for name in names)


def _gevent_ssl() -> bool:
    """``ssl`` 을 gevent 가 바꿔 놓았나(웹 서버는 그렇고 워커는 아니다)."""
    try:
        from gevent import monkey  # noqa: PLC0415 — gevent 는 웹 서버에만 필요해 없을 수도 있다
    except ImportError:
        return False
    return bool(monkey.is_module_patched("ssl"))


def new_client() -> anthropic.Anthropic:
    """클로드에 물어볼 클라이언트를 새로 만든다. 다 쓰면 부른 쪽이 닫는다. 자격을 못 읽으면 ``AnthropicError`` 가 난다.

    SDK 의 기본 SSL(truststore)은 ``do_handshake(block)`` 을 부르는데, gevent 가 바꾼 소켓은 인자를 받지 않아 모든 호출이
    연결 오류로 죽는다. 그래서 gevent 에서는 표준 SSL 문맥을 넘긴다. 이 문맥도 시스템 인증서로 똑같이 확인한다.
    """
    if _gevent_ssl():
        return anthropic.Anthropic(http_client=anthropic.DefaultHttpxClient(verify=ssl.create_default_context()))
    return anthropic.Anthropic()


MODEL = "voyage-4"
API_URL = "https://api.voyageai.com/v1/embeddings"
VOYAGE_KEY_ENV = "VOYAGE_API_KEY"


class EmbedUnavailable(RuntimeError):
    """벡터를 만들지 못했다. 보낸 글과 열쇠가 새지 않게 ``code`` 만 담는다.

    ``foms.services.brain.embeddings`` 에도 이름이 같은 다른 클래스가 있다. 부르는 함수가 있는 자리의 것을 잡아야 한다.
    """

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def voyage_embedder(texts: list[str], input_type: str, timeout: float) -> tuple[list[list[float]], int]:
    """Voyage 를 한 번만 불러 (벡터들, 토큰 수)를 준다. 실패하면 :class:`EmbedUnavailable` 을 낸다."""
    key = (os.environ.get(VOYAGE_KEY_ENV) or "").strip()
    if not key:
        raise EmbedUnavailable("no_key")
    try:
        response = requests.post(API_URL, timeout=timeout, headers={"Authorization": f"Bearer {key}"},
                                 json={"input": texts, "model": MODEL, "input_type": input_type,
                                       "output_dimension": DIMENSION})
    except requests.Timeout:
        raise EmbedUnavailable("timeout") from None
    except requests.RequestException:
        raise EmbedUnavailable("network") from None
    if response.status_code != 200:
        raise EmbedUnavailable(f"http_{response.status_code}")
    try:
        body = response.json()
        rows = sorted(body["data"], key=lambda d: int(d["index"]))
        return [list(map(float, r["embedding"])) for r in rows], int(body["usage"]["total_tokens"])
    except (ValueError, KeyError, TypeError):
        raise EmbedUnavailable("bad_response") from None
