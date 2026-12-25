"""로그인한 계정이 어느 기사님 줄에 붙었는지 찾는다."""

from __future__ import annotations

import time
from typing import Any, Optional

from flask import g

from foms.areas.crew_pay.service.settings_phone import linked_names_from_value, phone_is_hidden
from foms.core.db import get_db
from foms.services.installer_pay import phone_view

_G_LINKED_ATTR = "_installer_pay_linked_worker"

# --------------------------------------------------------------------------
# 본인 판정 · 템플릿 전역 함수
# --------------------------------------------------------------------------
_settings_value = phone_view.settings_value


def _linked_keys(db, user_id: int, linked_name: Optional[str]) -> Optional[frozenset[str]]:
    """지금 이 계정이 붙은 기사님의 이름 · 옛 이름 맞춤 열쇠 묶음(정본 :func:`phone_view.linked_keys`)."""
    return phone_view.linked_keys(db, linked_name)


def _linked_names(db) -> dict[int, str]:
    """지금 시공비 설정에서 계정이 붙은 기사님 — {계정 번호: 이름}. 폰을 막아 두었으면 빈 표. 설정 값 한 칸만 읽는다."""
    value = _settings_value(db)
    return {} if phone_is_hidden(value) else linked_names_from_value(value)


# 서랍 링크는 모든 화면 · 모든 사람에게 그려지므로 화면마다 설정을 읽으면 쿼리가 하나씩 는다(생산 · 시공 화면 쿼리 수
# 시험이 막는다). 그래서 서랍은 프로세스 안에 60초 담아 둔 표를 본다 — 사무실에서 계정을 붙이면 길어야 1분 뒤 보인다.
# 명세서 화면 자체는 이 표를 쓰지 않고 바로 읽는다. 시험은 DB 를 비울 때 ``reset_linked_cache_for_tests`` 로 같이 비운다.
_LINKED_CACHE_TTL_SEC = 60.0
_LINKED_CACHE: dict[str, Any] = {"ts": 0.0, "names": {}}


def reset_linked_cache_for_tests() -> None:
    _LINKED_CACHE.update(ts=0.0, names={})


def _cached_linked_names() -> dict[int, str]:
    now = time.monotonic()
    if _LINKED_CACHE["ts"] <= 0.0 or now - _LINKED_CACHE["ts"] > _LINKED_CACHE_TTL_SEC:
        _LINKED_CACHE.update(ts=now, names=_linked_names(get_db()))
    return _LINKED_CACHE["names"]


def _current_linked_name(fresh: bool = False) -> Optional[str]:
    """로그인한 계정이 붙은 기사님 이름(요청당 한 번). ``fresh`` 면 설정을 바로 읽고, 아니면 60초 표를 본다.

    협력사 계정 · 비로그인은 읽지 않고 None.
    """
    user = getattr(g, "current_user", None)
    if user is None or getattr(user, "partner_org_id", None) is not None:
        return None
    cached = getattr(g, _G_LINKED_ATTR, None)
    if cached is None:
        names = _linked_names(get_db()) if fresh else _cached_linked_names()
        cached = (names.get(int(user.id)),)
        setattr(g, _G_LINKED_ATTR, cached)
    return cached[0]
