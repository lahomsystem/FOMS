"""PostgreSQL 두 연결 — 새 저장 코드도 저장 중인 주문을 기다렸다가 그 위에 입금 확인을 적는다."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from foms.areas.order_save.service import payment_confirm
from tests.postgres.test_payment_confirm_row_lock_pg import (  # noqa: F401 — 같은 시험을 새 코드로 한 번 더 돌린다
    pg_app,
    test_confirming_payment_keeps_what_another_person_is_saving,
)


@pytest.fixture(autouse=True)
def new_code(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """새 저장 코드를 켜고, 시험이 정말 새 코드로 지나갔는지 끝에 확인한다."""
    read = payment_confirm.lock_active_order
    seen: list[int] = []

    def counted(db: object, order_id: int) -> object:
        seen.append(order_id)
        return read(db, order_id)

    monkeypatch.setenv("FOMS_NEW_AREAS", "order_save")
    monkeypatch.setattr(payment_confirm, "lock_active_order", counted)
    yield
    assert len(seen) == 1
