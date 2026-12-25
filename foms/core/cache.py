"""Redis 에 잠깐 담아 두는 자료와, 자료가 바뀌었을 때 비우는 문."""

from __future__ import annotations

from foms.core.old_place import look_up_each_time
from foms.services.common import dashboard_cache
from foms.services.common.dashboard_cache import (
    ATTACHMENT_DASHBOARD_FAMILIES,
    DASHBOARD_FAMILY_CONSTRUCTION,
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_HISTORY,
    DASHBOARD_FAMILY_MEASUREMENT,
    DASHBOARD_FAMILY_ORDERS,
    DASHBOARD_FAMILY_PRODUCTION,
    DASHBOARD_FAMILY_SHIPMENT,
)

__all__ = [
    "ATTACHMENT_DASHBOARD_FAMILIES",
    "DASHBOARD_FAMILY_CONSTRUCTION",
    "DASHBOARD_FAMILY_DRAWING",
    "DASHBOARD_FAMILY_HISTORY",
    "DASHBOARD_FAMILY_MEASUREMENT",
    "DASHBOARD_FAMILY_ORDERS",
    "DASHBOARD_FAMILY_PRODUCTION",
    "DASHBOARD_FAMILY_SHIPMENT",
    "build_dashboard_cache_key",
    "cache_name",
    "get_dashboard_redis",
    "get_or_compute_dashboard_slice",
    "invalidate_dashboard_families",
    "invalidate_order_dashboard_families",
]

build_dashboard_cache_key = look_up_each_time(dashboard_cache, dashboard_cache.build_dashboard_cache_key)
get_dashboard_redis = look_up_each_time(dashboard_cache, dashboard_cache.get_dashboard_redis)
get_or_compute_dashboard_slice = look_up_each_time(dashboard_cache, dashboard_cache.get_or_compute_dashboard_slice)
invalidate_dashboard_families = look_up_each_time(dashboard_cache, dashboard_cache.invalidate_dashboard_families)
invalidate_order_dashboard_families = look_up_each_time(dashboard_cache, dashboard_cache.invalidate_order_dashboard_families)


def cache_name(*parts: str) -> str:
    """Redis 에 쓰는 이름을 짓는다.

    배포하는 동안에는 옛 서버와 새 서버가 같은 Redis 를 함께 쓴다. 이름이 한 글자라도 다르면
    서로의 자료와 잠금을 보지 못하므로 ``foms:`` 로 시작하는 꼴을 바꾸지 않는다.
    옛 이름이 ``foms:`` 로 시작하지 않으면(``foms.naver_settle_sync.run`` · ``foms-login``) 여기서 짓지 말고 옛 상수를 가져다 쓴다.
    """
    return ":".join(("foms", *parts))
