"""새 코드로 켜도 겹친 저장이 남는다(시험 내용은 옛 코드 시험과 같다)."""

from __future__ import annotations

import pytest

from foms.areas.order_list.service import bulk
from tests.postgres import test_order_overlap_writers_pg as old_code
from tests.support.pg_row_lock_race import pg_app  # noqa: F401

pytestmark = pytest.mark.postgres


def test_new_as_intake_on_draft_keeps_other_save(pg_engine, pg_app, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setenv("FOMS_NEW_AREAS", "as_visits")
    old_code.test_as_intake_on_draft_keeps_other_save(pg_engine, pg_app)


def test_new_bulk_status_on_held_order_keeps_other_save(pg_engine, pg_app, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setenv("FOMS_NEW_AREAS", "order_list")
    old_code.test_bulk_status_on_held_order_keeps_other_save(pg_engine, pg_app, monkeypatch)


def test_new_bulk_status_holds_every_order_until_the_end(pg_engine, pg_app, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setenv("FOMS_NEW_AREAS", "order_list")
    monkeypatch.setattr(old_code, "listing_page", bulk)
    old_code.test_bulk_status_holds_every_order_until_the_end(pg_engine, pg_app, monkeypatch)


def test_new_blueprint_complete_retry_keeps_other_save(pg_engine, pg_app, monkeypatch) -> None:  # noqa: F811
    monkeypatch.setenv("FOMS_NEW_AREAS", "drawing_detail")
    old_code.test_blueprint_complete_retry_keeps_other_save(pg_engine, pg_app)
