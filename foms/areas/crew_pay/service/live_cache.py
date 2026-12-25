"""마감 전 달의 셈 결과를 잠깐 기억한다."""

from __future__ import annotations

import copy
import logging
import threading
import time
from typing import Any, Optional

from foms.areas.crew_pay.service.month_view import month_view
from foms.areas.crew_pay.service.settings import load_settings

logger = logging.getLogger(__name__)
TTL_SECONDS = 300.0
_LOCK = threading.Lock()
_GEN = [0]   # drop 횟수 — 셈 도중 지워졌으면 낡은 결과를 넣지 않는다
_CACHE: dict[tuple[str, int], tuple[float, dict[str, Any]]] = {}


def _now() -> float:
    return time.monotonic()


def month(db: Any, month: str) -> dict[str, Any]:
    """그 달 전체 결과(5분 안이면 기억한 것). 마감된 달은 기억하지 않고 매번 읽는다."""
    version, _settings = load_settings(db)
    key = (month, int(version))
    now = _now()
    with _LOCK:
        hit = _CACHE.get(key)
        if hit is not None and now - hit[0] < TTL_SECONDS:
            return copy.deepcopy(hit[1])
        gen = _GEN[0]
    started = _now()
    view = month_view(db, month)
    ms = int((_now() - started) * 1000)
    logger.info("[INSTALLER_PAY] my live month=%s ms=%d", month, ms)
    if not view.get("closed"):
        with _LOCK:
            if gen != _GEN[0]:
                return view
            for old_key, (at, _value) in list(_CACHE.items()):   # 낡은 것 치우기
                if now - at >= TTL_SECONDS or (old_key[0] == month and old_key != key):
                    _CACHE.pop(old_key, None)
            _CACHE[key] = (_now(), copy.deepcopy(view))
    return view


def drop(month: Optional[str] = None) -> None:
    """그 달 기억을 지운다. 달을 모르면(``None``) 전부 지운다."""
    with _LOCK:
        _GEN[0] += 1
        if month is None:
            _CACHE.clear()
            return
        for key in [k for k in _CACHE if k[0] == month]:
            _CACHE.pop(key, None)
