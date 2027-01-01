"""PostgreSQL 두 연결 — 새 코드의 [취소]도 누르는 순간에 다른 사람이 바꾼 것을 지우지 않는다."""

from __future__ import annotations

from collections.abc import Iterator
from types import ModuleType
from typing import Any

import pytest

from foms.areas.as_visits.routes import register
from foms.areas.construction_work.routes import fail, start_complete
from tests.postgres.test_undo_keeps_others_change_pg import (  # noqa: F401
    pg_app,
    test_undo_keeps_what_was_being_saved,
    test_undo_keeps_what_was_saved_after_closing_was_refused,
    told,
)


@pytest.fixture(autouse=True)
def _new_code(monkeypatch) -> Iterator[None]:
    """새 코드로 누르게 하고, 주문을 정말 새 코드가 잠갔는지 본다. ``told`` 보다 먼저 준비되어야 새 자리를 막는다."""
    monkeypatch.setenv("FOMS_NEW_AREAS", "as_visits,construction_work")
    locked: list[str] = []
    for route in (register, start_complete, fail):
        monkeypatch.setattr(route, "lock_order_row", _counted(route, locked))
    yield
    assert locked, "새 코드로 지나가지 않았다"


def _counted(route: ModuleType, locked: list[str]) -> Any:
    real = route.lock_order_row

    def lock(session: Any, order_id: int) -> Any:
        locked.append(route.__name__)
        return real(session, order_id)

    return lock


@pytest.fixture(name="register_route")
def _register_route() -> ModuleType:
    return register
