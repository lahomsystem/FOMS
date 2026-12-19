"""기사님 폰 시공비 — 마감 전 달 전체 결과를 한 프로세스 안에서 5분 기억한다(설계서 §3.2).

열쇠는 (달, 설정 버전), 값은 :func:`month_view` 의 달 전체 결과다. 한 사람 몫은 부르는 쪽이 거른다.
고침 · 추가 · 확인 끝 · 마감 · 재시공을 저장한 뒤에는 :func:`drop` 으로 그 달 기억을 지운다. 마감된 달은 기억하지 않는다.
넘겨 주는 결과는 깊은 복사본이라 부르는 쪽이 고쳐도 기억은 그대로다.
"""
from __future__ import annotations

import copy
import logging
import threading
import time
from typing import Any, Optional

from foms.services.installer_pay.month_view import month_view
from foms.services.installer_pay.settings import load_settings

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
