"""관리자 '다른 사용자로 전환' 목록 캐시(60초 · 프로세스)가 테스트 사이에 새지 않는다.

2026-12-01 CI 에서 ``test_production_flow_done_today.py::test_query_counts_stay_with_finished_orders_on_screen``
이 관리자 화면 SQL 수 9 → 10 으로 한 번 깨졌다가 다시 돌리니 통과했다. 까닭: 이 캐시는 프로세스에 남아 앞 테스트가
채운 때부터 60초를 잰다. 그 60초가 뒤 테스트의 '예열 요청'과 '세는 요청' 사이(약 10ms)에 끝나면 세는 요청만 사용자
목록을 한 번 더 읽는다. 테스트마다 비우면 한 테스트(60초 미만) 안에서는 수명이 끝나지 않는다.

되돌리면 실패: 앞 테스트가 채운 목록 · 시각이 다음 테스트에 남음.
이름은 지어낸 값이다(앞 테스트 사람).
"""
from __future__ import annotations

import time

import foms.services.context_processors as cp

AGE_AT_HANDOVER = 59.99  # 앞 테스트가 59.99초 전에 채웠다 — 수명 끝까지 0.01초


def _leave_a_nearly_expired_cache() -> None:
    cp._ADMIN_SWITCH_USERS_CACHE["ts"] = time.time() - AGE_AT_HANDOVER
    cp._ADMIN_SWITCH_USERS_CACHE["users"] = [cp.AdminSwitchUser(999, "앞 테스트 사람", "prev_test_user")]


def test_first_a_test_leaves_the_cache_filled(client):
    """앞 테스트 노릇 — 캐시를 거의 다 산 채로 남긴다(다음 테스트가 이것을 물려받으면 안 된다)."""
    _leave_a_nearly_expired_cache()
    assert cp._ADMIN_SWITCH_USERS_CACHE["users"]


def test_then_the_next_test_starts_with_an_empty_cache(client):
    assert cp._ADMIN_SWITCH_USERS_CACHE == {"ts": 0.0, "users": []}

