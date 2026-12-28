"""목록 캐시가 쓰는 Redis 연결과 캐시 이름."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
from typing import Any, Final

from redis import Redis

logger = logging.getLogger("foms.services.common.dashboard_cache")
KEY_VERSION: Final[str] = "v1"
CACHE_KEY_PREFIX: Final[str] = f"foms:dashcache:{KEY_VERSION}"

# TTL 기본값(초) — mutation 후 family invalidation(invalidate_dashboard_family)이
# 신선도를 보장하므로, 조회-only 상황에서 TTL은 miss 빈도를 낮추는 쪽으로 넉넉히
# 둔다. 짧은 TTL은 잦은 만료 → read-model 재계산(2-phase 쿼리+DTO 직렬화) 반복으로
# 이어지므로, 쓰기 시 무효화가 있는 슬라이스는 상향해 재계산 비용을 줄인다.
TTL_SUMMARY_COUNTS: Final[int] = 300
TTL_PANEL_ROWS: Final[int] = 300
TTL_ATTACHMENT_COUNT_MAP: Final[int] = 120
TTL_ASSIGNEE_OPTIONS_LOOKUP: Final[int] = 180
TTL_PAYLOAD_ASSEMBLY: Final[int] = 90
_ENV_FLAG: Final[str] = "FOMS_DASHBOARD_MICRO_CACHE_ENABLED"
_REDIS_URL_ENV: Final[str] = "REDIS_URL"

#: Redis 클라이언트 초기화가 실패한 뒤 다시 시도하기까지 기다리는 시간(초).
#: 다시 시도하지 않으면 Redis 가 끊긴 사이에 뜬 프로세스는 회복 뒤에도 캐시 비우기와 표 버전
#: 올리기를 내내 건너뛴다. 기다리는 동안은 연결을 시도하지 않고 바로 None 을 돌려준다 — 장애
#: 중 요청마다 연결 상한 2초를 물지 않게 하려는 것이다.
REDIS_INIT_RETRY_SECONDS: Final[float] = 60.0
_redis_lock = threading.Lock()


class _Held:
    """이 프로세스가 붙들고 있는 연결 하나와, 실패했을 때 다시 시도할 때."""

    #: None: 아직 없음(미초기화 또는 실패 후 재시도 대기), False: REDIS_URL 없음(프로세스 내
    #: 바뀌지 않으므로 고정), 그 외: redis.Redis
    client: Any | None = None
    #: 초기화 실패 뒤 다음 시도가 허용되는 time.monotonic() 시각. 0.0 = 실패 기록 없음.
    retry_at: float = 0.0


_held = _Held()


def _env_truthy(name: str) -> bool:
    """환경변수가 켜짐으로 해석되는지 (1/true/yes/on, 대소문자 무시)."""
    raw = (os.environ.get(name) or "").strip().lower()
    return raw in ("1", "true", "yes", "on")


def is_dashboard_micro_cache_enabled() -> bool:
    """
    REDIS_URL 존재 + FOMS_DASHBOARD_MICRO_CACHE_ENABLED 가 truthy 일 때만 캐시 사용.

    그 외(플래그 미설정/거짓/Redis 없음)는 항상 bypass.
    """
    if not (os.environ.get(_REDIS_URL_ENV) or "").strip():
        return False
    return _env_truthy(_ENV_FLAG)


def get_dashboard_redis() -> Any | None:
    """
    대시보드 micro-cache 전용 Redis 클라이언트.

    연결 실패 시 경고 로그 후 None (호출부는 compute로 fallback).
    성공하면 프로세스당 클라이언트 하나를 계속 쓴다. 실패하면
    :data:`REDIS_INIT_RETRY_SECONDS` 동안은 연결을 시도하지 않고 바로 None 을 주고, 그 뒤
    첫 호출이 다시 시도한다(경고 로그도 그 시도 때만 1건). 이미 만든 클라이언트는 Redis 가
    잠깐 끊겨도 명령마다 다시 연결하므로 여기서 다시 만들 일이 없다.
    """
    if _settled():
        return _usable()
    retrying = bool(_held.retry_at)
    # 재시도 중에 다른 요청이 들어오면 기다리게 하지 않는다(장애 중이면 연결 상한 2초를
    # 줄줄이 물게 된다) — 직전까지와 같은 답(None)을 준다. 첫 초기화는 기다린다:
    # 정상 기동 직후 표 버전 올리기가 None 때문에 빠지면 안 되기 때문이다.
    if not _redis_lock.acquire(blocking=not retrying):
        return None
    try:
        if not _settled():
            _connect(retrying)
        return _usable()
    finally:
        _redis_lock.release()


def _settled() -> bool:
    """연결을 시도하지 않고 바로 답해도 되는지. 이미 정해졌거나, 실패한 뒤 아직 기다리는 중이다."""
    if _held.client is not None:
        return True
    return bool(_held.retry_at) and time.monotonic() < _held.retry_at


def _usable() -> Any | None:
    return None if _held.client is False else _held.client


def _connect(retrying: bool) -> None:
    """연결을 한 번 시도해 결과를 적어 둔다. 자물쇠를 쥔 채 부른다."""
    redis_url = (os.environ.get(_REDIS_URL_ENV) or "").strip()
    if not redis_url:
        _held.client = False
        return
    try:
        # socket_timeout: Redis 응답 지연 시 요청이 무한 대기하지 않도록 상한.
        client = Redis.from_url(
            redis_url,
            decode_responses=True,
            socket_timeout=2,
            socket_connect_timeout=2,
        )
        # from_url 은 연결하지 않으므로 ping 으로 확인한다.
        client.ping()
    except Exception as exc:  # noqa: BLE001 — 어떤 까닭으로 못 붙어도 화면은 캐시 없이 떠야 한다
        logger.warning(
            "[DashCache] Redis client init failed, cache bypass (retry in %ss): %s",
            int(REDIS_INIT_RETRY_SECONDS),
            exc,
            exc_info=True,
        )
        _held.retry_at = time.monotonic() + REDIS_INIT_RETRY_SECONDS
        return
    _held.client = client
    _held.retry_at = 0.0
    if retrying:
        logger.info("[DashCache] Redis client recovered after init failure")


def reset_dashboard_cache_runtime_for_tests() -> None:
    """단위 테스트 전용: Redis 클라이언트 캐시와 재시도 대기 시각을 초기화."""
    _held.client = None
    _held.retry_at = 0.0


def _fingerprint_hash(fingerprint: dict[str, Any]) -> str:
    """정규 JSON → SHA-256 hex 앞 20자."""
    canonical = json.dumps(fingerprint, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:20]


def build_dashboard_cache_key(page: str, slice_name: str, fingerprint: dict[str, Any]) -> str:
    """
    캐시 키 문자열 생성.

    Args:
        page: ``orders`` | ``measurement`` | ``shipment`` 등.
        slice_name: summary_counts, panel_rows, attachment_map 등.
        fingerprint: 사용자/가시성/필터 등 변동 요소 (JSON 직렬화 가능한 dict).
    """
    page_n = str(page).strip()
    slice_n = str(slice_name).strip()
    if not page_n or not slice_n:
        raise ValueError("page and slice_name must be non-empty")
    h = _fingerprint_hash(fingerprint)
    return f"{CACHE_KEY_PREFIX}:{page_n}:{slice_n}:{h}"
