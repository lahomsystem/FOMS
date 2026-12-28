"""계약: 파일 올리기 앞단 훅 ``release_tx_before_upload_body`` 는 앱 단위 before_request 의 맨 끝에 있다.

앞단 훅 순서가 곧 안전선이다. 이 훅은 본문을 읽으므로 권한 · CSRF · 정책 가드가 다 끝난 뒤여야 하고
(로그인 안 한 사람 · 막힌 사람의 본문을 받아 주면 안 된다), 사용자를 읽는 ``_set_current_user`` 보다 뒤여야
닫을 트랜잭션이 있다. 본문 크기 가드(``_enforce_request_body_limit``)는 입력 스트림을 감싸므로 이 훅보다 앞이다.
"""

from __future__ import annotations

from app import app
from db import release_tx_before_upload_body
from foms.platform.request_limits import _enforce_request_body_limit
from foms.services.orders.order_mutation_policy import enforce_order_mutation_policy
from foms.services.request_write_guard import enforce_csrf_origin


def _hooks() -> list:
    return list(app.before_request_funcs[None])


def _index(func_name: str) -> int:
    names = [f.__name__ for f in _hooks()]
    assert names.count(func_name) == 1, (func_name, names)
    return names.index(func_name)


def test_release_hook_is_registered_exactly_once_and_last() -> None:
    funcs = _hooks()
    assert funcs.count(release_tx_before_upload_body) == 1
    assert funcs[-1] is release_tx_before_upload_body, [f.__name__ for f in funcs]


def test_release_hook_runs_after_every_guard() -> None:
    funcs = _hooks()
    at = funcs.index(release_tx_before_upload_body)
    for guard in (enforce_csrf_origin, enforce_order_mutation_policy):
        assert funcs.index(guard) < at, guard.__name__
    for name in ("_set_current_user", "partner_gate", "freelancer_gate"):
        assert _index(name) < at, name


def test_body_limit_guard_wraps_stream_before_the_hook_reads_it() -> None:
    funcs = _hooks()
    assert funcs.index(_enforce_request_body_limit) < funcs.index(release_tx_before_upload_body)
    assert funcs.index(_enforce_request_body_limit) < _index("_set_current_user")
