"""잠금 대기 시간 초과는 503 + 한글 안내, 그 밖의 실패는 한글 안내(원문은 로그에만).

대상: 판정 함수 ``is_lock_wait_timeout`` · 초안 만들기/자동저장 · AS 첨부 위치 라우트.
"""

from __future__ import annotations

import logging

import pytest
from sqlalchemy.exc import DBAPIError, OperationalError

from foms.platform.db_lock_timeout import (
    LOCK_WAIT_MESSAGE,
    SAVE_FAILED_MESSAGE,
    is_lock_wait_timeout,
)

_CONTAINED_MESSAGE = "요청을 처리하는 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요."
_RAW = "SECRET raw english failure text"


class _Orig(Exception):
    def __init__(self, sqlstate: str | None) -> None:
        super().__init__("canceling statement due to statement timeout")
        self.sqlstate = sqlstate


def _dbapi(sqlstate: str | None, cls=DBAPIError) -> DBAPIError:
    return cls("SELECT pg_advisory_xact_lock(1)", {}, _Orig(sqlstate))


@pytest.mark.parametrize("state", ["55P03", "57014"])
def test_lock_wait_sqlstates_are_timeouts(state: str) -> None:
    assert is_lock_wait_timeout(_dbapi(state)) is True
    assert is_lock_wait_timeout(_dbapi(state, OperationalError)) is True


@pytest.mark.parametrize("state", ["23505", "40001", None])
def test_other_db_errors_are_not_timeouts(state) -> None:
    assert is_lock_wait_timeout(_dbapi(state)) is False


def test_non_db_errors_are_not_timeouts() -> None:
    assert is_lock_wait_timeout(RuntimeError(_RAW)) is False
    assert is_lock_wait_timeout(None) is False


def test_wrapped_timeout_is_found_in_cause_chain() -> None:
    try:
        try:
            raise _dbapi("57014")
        except DBAPIError as inner:
            raise RuntimeError("wrapped") from inner
    except RuntimeError as outer:
        assert is_lock_wait_timeout(outer) is True


def _raise(exc: BaseException):
    def _fn(*_a, **_k):
        raise exc

    return _fn


_DRAFT_ROUTES = [
    ("/api/orders/erp/draft", {"draft_token": "tok-1"}),
    ("/api/orders/erp/draft/autosave", {"draft_token": "tok-1", "structured_data": {}}),
]


@pytest.mark.parametrize(("url", "body"), _DRAFT_ROUTES)
def test_draft_routes_lock_timeout_is_503_korean(auth_client, monkeypatch, url, body) -> None:
    monkeypatch.setattr(
        "foms.api.erp_orders_structured._lock_draft_token_if_supported", _raise(_dbapi("57014"))
    )
    res = auth_client.post(url, json=body)
    assert res.status_code == 503
    data = res.get_json()
    assert data["success"] is False
    assert data["message"] == LOCK_WAIT_MESSAGE
    assert data["error"] == LOCK_WAIT_MESSAGE


@pytest.mark.parametrize(("url", "body"), _DRAFT_ROUTES)
def test_draft_routes_other_failure_hides_raw_text(auth_client, monkeypatch, caplog, url, body) -> None:
    monkeypatch.setattr(
        "foms.api.erp_orders_structured._lock_draft_token_if_supported", _raise(RuntimeError(_RAW))
    )
    with caplog.at_level(logging.WARNING):
        res = auth_client.post(url, json=body)
    assert res.status_code == 500
    # 전역 500 가림막이 문구를 한 번 더 바꿀 수 있어 둘 중 하나의 한글 안내만 본다.
    assert res.get_json()["message"] in (SAVE_FAILED_MESSAGE, _CONTAINED_MESSAGE)
    assert _RAW not in res.get_data(as_text=True)
    assert _RAW in caplog.text


def test_as_upload_anchor_lock_timeout_is_503_korean(auth_client, monkeypatch) -> None:
    from tests.support.as_visits_paths import patch_target

    monkeypatch.setattr(*patch_target("_load_active_order"), lambda db, oid: (object(), None))
    monkeypatch.setattr(*patch_target("get_user_by_id"), lambda uid: None)
    monkeypatch.setattr(*patch_target("ensure_as_upload_anchor_on_order"), _raise(_dbapi("55P03")))
    res = auth_client.post("/api/orders/1/as/upload-anchor")
    assert res.status_code == 503
    assert res.get_json()["message"] == LOCK_WAIT_MESSAGE
