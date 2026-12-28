"""SIDEFX readiness 시험 — outbox 3종이 건강한 관측치 만들기(두 시험 파일의 같은 복사본을 모았다)."""

from __future__ import annotations

from foms.services.sidefx_worker import (
    WORKER_KIND_DELIVERY,
    WORKER_KIND_EXPIRY_SCAN,
    WORKER_KIND_RETENTION,
)


def healthy_obs(**over):
    """outbox 3종이 건강한 관측치. ``over`` 로 필요한 축만 갈아 끼운다."""
    base = {
        "heartbeats": {
            WORKER_KIND_DELIVERY: {"age_seconds": 5, "oldest_lag_seconds": 2},
            WORKER_KIND_EXPIRY_SCAN: {"age_seconds": 5, "oldest_lag_seconds": 30},
            WORKER_KIND_RETENTION: {"age_seconds": 5, "oldest_lag_seconds": 100},
        },
        "oldest_pending_lag": 4,
        "dead_count": 0,
    }
    base.update(over)
    return base
