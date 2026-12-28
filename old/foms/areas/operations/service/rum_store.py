"""측정값을 날짜마다 정해진 칸에 나누어 센다."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Final

from foms.core.cache import cache_name, get_dashboard_redis

logger = logging.getLogger("foms.rum")

#: 칸을 나누는 기준을 바꾸면 이 값도 올린다. 그래야 옛 기준으로 센 값과 섞이지 않는다.
KEY_VERSION: Final[str] = "v2"
#: 측정값을 남겨 두는 기간. 35일이 지나면 저절로 지워진다.
TTL_SECONDS: Final[int] = 35 * 24 * 3600

#: 세는 측정값의 이름. LCP 는 가장 큰 내용이 보일 때까지, INP 는 누른 뒤 화면이 바뀔 때까지,
#: LOAD 는 화면이 다 열릴 때까지, SWAP 은 탭을 바꿀 때 걸린 시간이다.
#: 누구나 보낼 수 있는 값이라 이 넷이 아니면 Redis 에 이름을 만들지 않는다.
ALLOWED_METRICS: Final[frozenset[str]] = frozenset({"LCP", "INP", "LOAD", "SWAP"})

#: 칸마다의 위쪽 끝(ms). 마지막 칸에는 5초를 넘은 값이 모두 들어간다.
#: 칸이 넓으면 느린 값 몇 개만으로 p95 가 두 배로 튀므로 촘촘하게 나눈다.
BUCKET_UPPER_BOUNDS_MS: Final[tuple[int, ...]] = (
    50, 100, 150, 200, 300, 400, 500, 600, 800, 1000, 1500, 2000, 5000,
)
BUCKET_COUNT: Final[int] = len(BUCKET_UPPER_BOUNDS_MS) + 1

_KST: Final[timezone] = timezone(timedelta(hours=9))


def bucket_index(value_ms: float) -> int:
    """걸린 시간이 몇 번째 칸에 드는지 돌려준다."""
    for i, upper in enumerate(BUCKET_UPPER_BOUNDS_MS):
        if value_ms < upper:
            return i
    return BUCKET_COUNT - 1


def today_kst_str() -> str:
    """한국 시각으로 오늘 날짜."""
    return datetime.now(_KST).strftime("%Y-%m-%d")


def recent_kst_dates(days: int) -> list[str]:
    """오늘부터 거꾸로 ``days`` 일의 날짜. 최근 날짜가 앞이다."""
    today = datetime.now(_KST).date()
    return [(today - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(max(1, days))]


def build_rum_key(date_str: str, metric: str) -> str:
    """그날 그 측정값을 세어 두는 Redis 이름."""
    return cache_name("rum", KEY_VERSION, date_str, metric)


def record_metric(
    metric: Any,
    value: Any,
    *,
    redis_client: Any | None = None,
    date_str: str | None = None,
) -> bool:
    """측정값 하나를 그날의 칸에 더한다.

    세지 못해도 오류를 내지 않는다. 받지 않는 이름이거나, 숫자로 읽을 수 없거나, Redis 가 없으면 그냥 넘어간다.

    Args:
        metric: 측정값의 이름.
        value: 걸린 시간(ms).
        redis_client: 쓸 Redis 연결. 비우면 화면들이 함께 쓰는 연결을 쓴다.
        date_str: 어느 날에 더할지. 비우면 한국 시각으로 오늘이다.

    Returns:
        더했으면 True, 넘어갔으면 False.
    """
    if not isinstance(metric, str) or metric not in ALLOWED_METRICS:
        return False
    try:
        v = float(value)
    except (TypeError, ValueError):
        return False
    # 숫자가 아님을 뜻하는 NaN 은 자기 자신과도 같지 않다.
    if v < 0 or v != v:
        return False

    if redis_client is None:
        redis_client = _shared_redis()
    if redis_client is None:
        return False

    key = build_rum_key(date_str or today_kst_str(), metric)
    idx = bucket_index(v)
    try:
        pipe = redis_client.pipeline()
        pipe.hincrby(key, str(idx), 1)
        pipe.expire(key, TTL_SECONDS)
        pipe.execute()
        return True
    except Exception as exc:  # noqa: BLE001 — Redis 가 어떻게 고장 나도 측정값을 보낸 화면에는 영향을 주지 않는다
        logger.warning("[RUM] aggregate skip: %s", exc)
        return False


def _shared_redis() -> Any | None:
    try:
        return get_dashboard_redis()
    except Exception:  # noqa: BLE001 — 연결을 얻지 못하면 측정값을 세지 않고 넘어간다
        logger.warning("[RUM] Redis 연결을 얻지 못했다", exc_info=True)
        return None
