"""한도(limiter) 시험 환경 도우미 — RUM · WAM 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

import os


def reset_limiter(app):
    """Clear all limiter buckets so rate tests do not leak state across tests."""
    for lim in app.extensions.get("limiter", set()):
        try:
            lim.reset()
        except Exception:  # test-only cleanup; storage may not support reset
            pass


def trusted_hops():
    raw = os.environ.get("FOMS_TRUSTED_PROXY_HOPS", "1") or "1"
    try:
        return max(1, int(raw))
    except ValueError:
        return 1
