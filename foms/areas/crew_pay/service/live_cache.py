"""마감 전 달의 셈 결과를 잠깐 기억한다."""

from __future__ import annotations

import copy
import logging
import time
from typing import Any

from foms.areas.crew_pay.service.month_view import month_view
from foms.areas.crew_pay.service.settings import load_settings
from foms.core.company import company_id
from foms.core.memo import TimedMemo
from foms.services.installer_pay import live_cache as old_screen_cache

logger = logging.getLogger(__name__)
TTL_SECONDS = 300.0
#: 한 달치가 3MB 쯤이라 서버 메모리를 아끼려고 여섯 달만 기억한다.
MONTHS_KEPT = 6
#: 열쇠는 (달, 설정 판, 옛 기억을 지운 횟수), 값은 그 달 전체 결과.
_LIVE: TimedMemo[dict[str, Any]] = TimedMemo(TTL_SECONDS, MONTHS_KEPT)
#: 회사마다 지난번에 본, 옛 기억을 지운 횟수.
_SEEN_OLD_DROPS: dict[int, int] = {}


def month(db: Any, month: str) -> dict[str, Any]:
    """그 달 전체 결과(5분 안이면 기억한 것). 마감된 달은 기억하지 않고 매번 읽는다.

    재시공 화면처럼 아직 옛 코드인 곳은 저장한 뒤 옛 기억만 지운다. 그 횟수가 달라졌으면 여기 기억도 비운다.
    셈하는 사이에 지워진 것도 다시 쓰지 않게 그 횟수를 열쇠에도 넣는다.
    """
    key = (month, int(load_settings(db)[0]), _old_drops())
    view = _LIVE.get_or_compute(key, lambda: _computed(db, month), keep=lambda made: not made.get("closed"))
    return copy.deepcopy(view)


def _old_drops() -> int:
    """옛 기억을 지운 횟수. 지난번보다 늘었으면 여기 기억은 다시 쓰일 일이 없으니 비워 메모리를 돌려준다."""
    drops, company = old_screen_cache._GEN[0], company_id.get()
    if drops > _SEEN_OLD_DROPS.get(company, 0):
        _SEEN_OLD_DROPS[company] = drops
        _LIVE.forget_company()
    return drops


def _computed(db: Any, month: str) -> dict[str, Any]:
    started = time.monotonic()
    view = month_view(db, month)
    ms = int((time.monotonic() - started) * 1000)
    logger.info("[INSTALLER_PAY] my live month=%s ms=%d", month, ms)
    return view


def drop() -> None:
    """기억을 모두 지운다. 옛 화면이 쓰는 기억도 함께 지운다."""
    _LIVE.forget_company()
    old_screen_cache.drop()
