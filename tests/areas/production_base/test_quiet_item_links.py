"""고른 제품을 확인하는 함수가 새 코드와 옛 코드에서 같은 거절과 같은 고름을 돌려주는지 견준다."""
from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.production_base.service import drawing_item_link as new
from foms.services.production import drawing_item_link as old

U1, U2, U3 = (f"00000000-0000-4000-8000-{n:012d}" for n in (1, 2, 3))
SHEET = {"key": "새/시트.png", "sheet_id": "s1"}
MANUAL = {"key": "새/직접.pdf"}


def _sd(*days: str) -> dict[str, Any]:
    items = [{"uid": uid, "product_name": name, "construction_date": day}
             for uid, name, day in zip((U1, U2, U3), ("붙박이장", "신발장", "화장대"), days)]
    return {"items": items, "schedule": {"construction": {"date": ", ".join(sorted(set(days)))}},
            "drawing_current_files": [{"key": "옛/도면.pdf", "item_uids": [U1]}]}


ONE_DAY = _sd("2027-03-11", "2027-03-11")
SPLIT = _sd("2027-03-11", "2027-03-11", "2027-03-12")


@pytest.mark.parametrize("sd, raw", [
    (ONE_DAY, None),
    (ONE_DAY, ["s1"]),
    (_sd("2027-03-11"), {MANUAL["key"]: [U1]}),
    (ONE_DAY, {}),
    (SPLIT, {}),
    (ONE_DAY, {"s1": [U1, U1, "", 3], MANUAL["key"]: [U2]}),
    (ONE_DAY, {"s1": "붙박이장", MANUAL["key"]: [U2], "없는/파일.pdf": [U1]}),
    (ONE_DAY, {MANUAL["key"]: ["없는-제품"]}),
    (SPLIT, {MANUAL["key"]: [U3]}),
    (ONE_DAY, {"s1": [U1]}),
])
def test_item_picks_are_checked_like_old_code(sd: dict[str, Any], raw: Any) -> None:
    order = SimpleNamespace(structured_data=sd, is_regional=False, shipping_scheduled_date=None)
    files = [dict(SHEET), dict(MANUAL)]
    answers = [module.check_item_links(order, sd, raw, new_files=files, updated_files=files) for module in (old, new)]
    assert answers[1] == answers[0]
