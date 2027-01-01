"""PostgreSQL 두 연결 — 새 코드도 시공시간을 맞추면서, 그사이 저장된 예약금을 되돌리지 않는다."""

from __future__ import annotations

import pytest

from tests.postgres.test_construction_time_mirror_lock_pg import (  # noqa: F401
    test_a_save_that_changes_the_document_still_fills_the_other_time,
    test_a_save_that_leaves_the_document_alone_keeps_the_new_deposit,
    test_a_save_waits_for_a_deposit_that_is_being_saved,
)


@pytest.fixture(autouse=True)
def _new_code(monkeypatch) -> None:
    monkeypatch.setenv("FOMS_NEW_AREAS", "order_rules")
