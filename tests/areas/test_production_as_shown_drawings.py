"""새 코드도 옛 코드와 똑같이 이번 차수의 AS 도면만 고른다(생산-006)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from foms.areas.production_base.service import as_row, as_sheet
from foms.areas.production_floor.service import revisit_rows
from foms.services.production import as_row as old_row
from foms.services.production import as_sheet as old_sheet
from foms.services.production import revisit_rows as old_revisit_rows
from tests.support.production_as_drawings import CASES


@pytest.mark.parametrize("name", CASES)
def test_new_code_shows_the_same_drawings(name: str) -> None:
    sd, atts, want = CASES[name]
    order = SimpleNamespace(status="AS_RECEIVED")
    assert [f["key"] for f in as_sheet.as_sheet_items(sd, atts)] == [f"as/{k}.png" for k in want]
    assert as_sheet.as_sheet_items(sd, atts) == old_sheet.as_sheet_items(sd, atts)
    assert as_sheet.as_sheet_fields(order, sd, atts) == old_sheet.as_sheet_fields(order, sd, atts)
    assert as_row.as_row_fields(order, sd, atts) == old_row.as_row_fields(order, sd, atts)
    assert revisit_rows.as_drawing(sd, atts) == old_revisit_rows.as_drawing(sd, atts)
