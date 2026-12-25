"""화면이 만든 그림을 10분 동안 맡아 둔다."""

from __future__ import annotations

import logging
import re
import secrets

from foms.core.cache import RedisError, cache_name
from foms.services import image_handoff

logger = logging.getLogger("foms.services.image_handoff")
TTL_SECONDS = 600
MAX_BYTES = 10 * 1024 * 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{32}$")


def _client():
    """그림 바이트를 그대로 주고받는 Redis 연결. 옛 코드가 연 것을 함께 쓴다. 주소가 없으면 ``None``."""
    return image_handoff._client()


def _key(user_id: int, token: str) -> str:
    return cache_name("image_handoff", str(user_id), token)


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

    읽어도 지우지 않는다. 앱은 같은 주소를 화면과 내려받기 도구에서 한 번씩, 두 번 부른다.
    """
    client = _client()
    if client is None or not _TOKEN_RE.match(token):
        return None
    try:
        return client.get(_key(user_id, token))
    except (RedisError, OSError):
        logger.warning("image_handoff 꺼내기 실패", exc_info=True)
        return None
