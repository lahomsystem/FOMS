"""메뉴에 붙는 남은 일 수를 세고 잠깐 기억한다."""

from __future__ import annotations

import logging
import time
from typing import Any

from flask import g, has_request_context
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver_desk.service.rows import _actionable_count
from foms.areas.naver_desk.service.work_groups import _work_groups
from foms.core.cache import cache_name, get_dashboard_redis
from foms.core.threads import Lock

logger = logging.getLogger("foms.services.integrations.naver_commerce.triage_count")

#: 배지 숫자를 기억하는 시간(초).
TRIAGE_COUNT_CACHE_TTL_SEC = 30

#: Redis 에 넣는 이름의 앞부분. 주문을 저장할 때 비우는 이름들과 겹치지 않아야 배지를 자꾸 다시 세지 않는다.
SHARED_KEY_PREFIX = cache_name("naver-triage-count", "v1", "")

_CACHE_KEY = f"{CHANNEL}:work"

#: 아래 두 자리를 지킨다. 잠깐만 잡고, 잡은 채로 세지 않는다.
_lock = Lock()
_cache: dict[str, tuple[float, int]] = {}  # noqa: FOMS1 — Redis 가 고장 났을 때 쓰는 값이라 이 서버 안에 있어야 한다

#: 기억한 값이 사라진 순간 여러 요청이 와도 하나만 세고 나머지는 기다리게 하는 잠금.
_compute_locks: dict[str, Lock] = {}  # noqa: FOMS1 — 자료가 아니라 잠금이다


def _workbench_group_count(db: Any) -> int:
    """처리 탭에 나오는 집 가운데 손댈 수 있는 집을 센다.

    목록을 만드는 함수로 그대로 센다. SQL 로 따로 세면 취소 · 반품 집을 가리지 못해 메뉴와 탭의 숫자가 어긋난다.
    배지는 모든 화면에 나오므로 네이버 원본을 통째로 읽지 않는다(``display=False``). 세는 집은 똑같다.
    처리 화면이 같은 요청에서 이미 센 수를 ``g`` 에 넣어 두면 그 수를 쓴다.
    """
    if has_request_context():
        cached = getattr(g, "wb_actionable_count", None)
        if isinstance(cached, int):
            return cached
    groups, _truncated = _work_groups(db, display=False)
    return _actionable_count(groups)


def compute_triage_pending_count(db: Any) -> int:
    """배지 숫자를 센다. 실패하면 0 이다."""
    try:
        return _workbench_group_count(db)
    except SQLAlchemyError as exc:
        logger.warning("[NAVER] 트리아지 대기 집 수 조회 실패: %s", exc)
        return 0
    except Exception as exc:  # noqa: BLE001 — 메뉴는 모든 화면에 있어 여기서 터지면 모든 화면이 죽는다
        logger.warning("[NAVER] 트리아지 대기 집 수 계산 실패(뱃지 0 으로 진행): %s", exc)
        return 0


def get_triage_pending_count(db: Any) -> int:
    """배지 숫자를 준다. 30초 안에 센 것이 있으면 그 값을 쓴다."""
    cached = _read_cache(_CACHE_KEY)
    if cached is not None:
        return cached

    # 기다리는 동안 앞선 요청이 넣어 두었을 수 있어 잠금을 잡은 뒤 다시 본다.
    with _compute_lock(_CACHE_KEY):
        cached = _read_cache(_CACHE_KEY)
        if cached is not None:
            return cached
        value = compute_triage_pending_count(db)
        _write_cache(_CACHE_KEY, value)
        return value


def remember_triage_pending_count(value: int) -> None:
    """처리 화면이 같은 방법으로 이미 센 수를 넣어 둔다. 바로 뒤의 배지 요청이 다시 세지 않는다."""
    _write_cache(_CACHE_KEY, int(value))


def _shared_redis() -> Any | None:
    """여러 서버가 함께 쓰는 Redis. 없거나 연결하지 못하면 None."""
    try:
        return get_dashboard_redis()
    except Exception:  # noqa: BLE001 — Redis 가 고장 나도 배지는 나와야 한다
        logger.debug("[NAVER] 배지 공유 캐시 클라이언트 없음", exc_info=True)
        return None


def _read_cache(key: str) -> int | None:
    """기억해 둔 수. 없거나 오래됐으면 None.

    Redis 가 있으면 Redis 만 본다. 이 서버에 있는 값은 다른 서버가 새로 센 값보다 낡았을 수 있어서 Redis 가 고장 났을 때만
    쓴다.
    """
    client = _shared_redis()
    if client is not None:
        try:
            raw = client.get(SHARED_KEY_PREFIX + key)
        except Exception as exc:  # noqa: BLE001 — Redis 가 고장 나면 이 서버에 기억한 값을 쓴다
            logger.warning("[NAVER] 배지 공유 캐시 읽기 실패(프로세스 캐시로): %s", exc)
        else:
            if raw is None:
                return None
            try:
                return int(raw)
            except (TypeError, ValueError):
                return None
    now = time.monotonic()
    with _lock:
        entry = _cache.get(key)
        return entry[1] if entry and entry[0] > now else None


def _write_cache(key: str, value: int) -> None:
    """Redis 와 이 서버 양쪽에 넣는다. Redis 가 고장 나도 곧바로 다시 세지 않게 한다."""
    with _lock:
        _cache[key] = (time.monotonic() + TRIAGE_COUNT_CACHE_TTL_SEC, value)
    client = _shared_redis()
    if client is None:
        return
    try:
        client.setex(SHARED_KEY_PREFIX + key, max(int(TRIAGE_COUNT_CACHE_TTL_SEC), 1),
                     str(int(value)))
    except Exception as exc:  # noqa: BLE001 — Redis 가 고장 나도 배지는 나와야 한다
        logger.warning("[NAVER] 배지 공유 캐시 쓰기 실패(프로세스 캐시만): %s", exc)


def _compute_lock(key: str) -> Lock:
    """이름마다 하나씩 있는 세는 잠금."""
    with _lock:
        lock = _compute_locks.get(key)
        if lock is None:
            lock = Lock()
            _compute_locks[key] = lock
        return lock


def reset_triage_count_cache_for_tests() -> None:
    """시험 사이에 이 서버에 기억한 값만 비운다. 시험이 진짜 Redis 를 지우지 않도록 Redis 는 건드리지 않는다."""
    with _lock:
        _cache.clear()
