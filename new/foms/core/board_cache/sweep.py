"""Redis 에서 목록 묶음 하나의 캐시를 지운다."""

from __future__ import annotations

import logging
from typing import Any, Final

from foms.core.board_cache.connection import CACHE_KEY_PREFIX

logger = logging.getLogger("foms.services.common.dashboard_cache")

# family 무효화: SCAN 한 번에 훑는 힌트 수 · UNLINK 한 번에 지우는 키 수 · 한 family 상한.
_INVALIDATE_SCAN_COUNT: Final[int] = 500
_INVALIDATE_DELETE_BATCH: Final[int] = 500
_INVALIDATE_MAX_KEYS: Final[int] = 10000


def clear_family(r: Any, family: str) -> int:
    """``foms:dashcache:v1:<family>:*`` 키를 모아 묶음째 지우고 지운 개수(대략치)를 돌려준다.

    키마다 따로 지우면 저장 요청 하나가 Redis 를 키 수만큼 왕복한다.
    """
    deleted = 0
    batch: list[str] = []
    try:
        keys = r.scan_iter(match=f"{CACHE_KEY_PREFIX}:{family}:*", count=_INVALIDATE_SCAN_COUNT)
        for scanned, key in enumerate(keys, start=1):
            batch.append(key)
            if len(batch) >= _INVALIDATE_DELETE_BATCH:
                deleted += _delete(r, batch)
                batch = []
            if scanned >= _INVALIDATE_MAX_KEYS:
                logger.warning("[DashCache] invalidate_family cap reached for %s", family)
                break
        if batch:
            deleted += _delete(r, batch)
    except Exception as exc:  # noqa: BLE001 — 저장은 이미 끝났다. 캐시를 못 비운 일로 되돌리지 않는다
        logger.warning("[DashCache] scan/invalidate failed: %s", exc, exc_info=True)
    if deleted:
        logger.info("[DashCache] invalidated family=%s keys=%s", family, deleted)
    return deleted


def _delete(r: Any, keys: list[str]) -> int:
    """UNLINK 를 알면 그것으로 지운다(값을 푸는 일을 Redis 가 뒤에서 한다)."""
    try:
        unlink = getattr(r, "unlink", None)
        removed = unlink(*keys) if callable(unlink) else r.delete(*keys)
        return removed if isinstance(removed, int) else len(keys)
    except Exception as exc:  # noqa: BLE001 — 한 묶음을 못 지워도 나머지 묶음은 지운다
        logger.warning("[DashCache] delete batch failed during invalidate: %s", exc, exc_info=True)
        return 0
