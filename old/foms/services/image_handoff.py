"""화면이 만든 PNG 를 잠깐 맡아 두는 자리 — 태블릿 기존 앱(0.4.2)의 [이미지 저장]용(설계서 2026-12-23).

기존 앱은 https 주소만 내려받고 화면 안에서 만든 그림(``blob:``)은 버린다. 그래서 화면이 그림을 여기에 맡기고 https 주소로 다시 받는다.
Redis 에 :data:`TTL_SECONDS` 동안만 두고 저절로 지워진다. DB · R2 에는 남기지 않는다. 열쇠에 계정 번호가 들어 있어 맡긴 본인만 찾는다.
"""

from __future__ import annotations

import logging
import os
import re
import secrets
from typing import Any, Optional

from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

KEY_PREFIX = "foms:image_handoff:"
TTL_SECONDS = 600
MAX_BYTES = 10 * 1024 * 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32}$")
_CLIENTS: dict[str, Any] = {}


def _client() -> Optional[Any]:
    """바이트를 그대로 주고받는 Redis 클라이언트(프로세스마다 하나). ``REDIS_URL`` 이 없으면 ``None``."""
    url = (os.environ.get("REDIS_URL") or "").strip()
    if not url:
        return None
    client = _CLIENTS.get(url)
    if client is None:
        from redis import Redis

        client = _CLIENTS[url] = Redis.from_url(url, socket_connect_timeout=2, socket_timeout=5)
    return client


def _key(user_id: int, token: str) -> str:
    return f"{KEY_PREFIX}{user_id}:{token}"


def put_image(user_id: int, data: bytes) -> str | None:
    """PNG 를 맡고 무작위 열쇠를 돌려준다. Redis 가 없거나 실패하면 ``None``."""
    client = _client()
    if client is None:
        return None
    token = secrets.token_urlsafe(24)
    try:
        client.set(_key(user_id, token), data, ex=TTL_SECONDS)
    except (RedisError, OSError):
        logger.warning("image_handoff 맡기기 실패", exc_info=True)
        return None
    return token


def get_image(user_id: int, token: str) -> bytes | None:
    """맡긴 본인의 PNG. 남의 열쇠 · 시간이 지난 열쇠 · Redis 실패는 ``None``.

    읽어도 지우지 않는다 — 앱은 같은 주소를 화면과 내려받기 도구에서 한 번씩, 두 번 부른다.
    """
    client = _client()
    if client is None or not _TOKEN_RE.match(token):
        return None
    try:
        return client.get(_key(user_id, token))
    except (RedisError, OSError):
        logger.warning("image_handoff 꺼내기 실패", exc_info=True)
        return None
