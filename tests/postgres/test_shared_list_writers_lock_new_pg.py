"""옛 코드에서 본 것과 같은 겹침을 새 코드(`foms/areas`)에서 본다."""
from __future__ import annotations

from typing import Any

import pytest

from foms.areas.drawing_agent.service import notes as new_notes
from foms.areas.estimate_catalog.queries import settings as new_settings
from tests.postgres.test_shared_list_writers_lock_pg import (  # noqa: F401 — fixture 를 가져다 쓴다
    PRESSES,
    catalog_app,
    check_both_answers_are_kept,
    check_both_changes_are_kept,
    check_both_first_saves_are_kept,
    check_the_weekly_note_is_made_once,
    pg_app,
)


def test_two_answers_to_one_note_are_both_kept(pg_engine) -> None:
    check_both_answers_are_kept(pg_engine, new_notes)


@pytest.mark.parametrize("value", [{"notes": [], "asked": []}, None], ids=["줄 있음", "첫 줄"])
def test_overlapping_weekly_jobs_make_one_note(pg_engine, value) -> None:
    check_the_weekly_note_is_made_once(pg_engine, new_notes, value)


@pytest.fixture
def new_code_saves(monkeypatch) -> list[str]:
    """견적 구역 스위치를 켜고, 새 코드가 저장한 칸을 적어 둔다."""
    saved: list[str] = []
    real = new_settings._save

    def counted(column: Any, value: Any) -> bool:
        saved.append(column.name)
        return real(column, value)

    monkeypatch.setenv("FOMS_NEW_AREAS", "estimate_catalog")
    monkeypatch.setattr(new_settings, "_save", counted)
    return saved


@pytest.mark.parametrize("name", PRESSES)
def test_new_catalog_change_keeps_what_another_person_is_saving(pg_engine, catalog_app, new_code_saves, name) -> None:  # noqa: F811
    check_both_changes_are_kept(pg_engine, catalog_app, PRESSES[name])

    assert new_code_saves == [PRESSES[name].column], "새 코드로 지나가지 않았다"


def test_two_first_new_catalog_saves_are_both_kept(pg_engine, catalog_app, new_code_saves) -> None:  # noqa: F811
    check_both_first_saves_are_kept(pg_engine, catalog_app)

    assert new_code_saves == ["products", "products"], "새 코드로 지나가지 않았다"
