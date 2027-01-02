"""바뀐 내역에서 드물게 지나가는 갈래(파트 담당 기록 · 앞 값만 있는 줄 · 바꾼 사람이 없는 칸)를 옛 코드와 견준다."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import pytest

from db import db_session
from foms.areas.order_changes.service import event_description as new_text
from foms.services import order_event_display as old
from models import OrderFieldChange
from tests.areas.order_changes import test_same_g1a as g1a
from tests.areas.order_changes.test_same_g1a import both  # noqa: F401 — 견주는 준비물을 그대로 쓴다

CLAIMS: list[tuple[str, dict[str, Any]]] = [
    ("PRODUCTION_PART_MARKED", {"action": "takeover", "from_name": "홍길동", "by_name": "김철수"}),
    ("PRODUCTION_PART_MARKED", {"action": "takeover"}),
    ("PRODUCTION_PART_MARKED", {"action": "release", "holder_name": "이영희"}),
    ("PRODUCTION_PART_MARKED", {"action": "join"}),
    ("PRODUCTION_PART_MARKED", {"action": "remove", "target_name": "홍길동"}),
    ("PRODUCTION_STEP_CHECKED", {"via": "sheet", "key": "", "done": True}),
    ("PRODUCTION_STEP_CHECKED", {"via": "sheet", "done": False}),
]

ONE_SIDED: list[dict[str, Any]] = [
    {"from": "CS"}, {"before": "MEASURE"}, {"to": "PRODUCTION"}, {"after": "값"}, {"from": "CS", "to": None},
]


@pytest.mark.parametrize("event_type,payload", CLAIMS)
def test_part_records_are_described_the_same(event_type: str, payload: dict[str, Any]) -> None:
    was = old.generate_change_description(event_type, "칸", "앞", "뒤", payload)
    assert new_text.generate_change_description(event_type, "칸", "앞", "뒤", payload) == was
    assert was and was != "칸를 '앞'에서 '뒤'로 변경했습니다"


@pytest.mark.parametrize("payload", ONE_SIDED)
def test_line_with_one_side_is_the_same(payload: dict[str, Any]) -> None:
    made = datetime(2026, 1, 2, 3, 4)
    for event_type in ("STAGE_CHANGED", "OWNER_TEAM_CHANGED", "모르는종류"):
        was = old.format_timeline_meta(event_type, payload, actor_name="홍길동", created_at=made)
        assert new_text.format_timeline_meta(event_type, payload, actor_name="홍길동", created_at=made) == was


def test_rows_without_anyone_who_changed_them(both: g1a.Both, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    seed = g1a.seed

    def nobody_seed() -> None:
        seed()
        db_session.query(OrderFieldChange).update({OrderFieldChange.actor_user_id: None})
        db_session.commit()
        db_session.remove()

    monkeypatch.setattr(g1a, "seed", nobody_seed)
    ((body, status),), _ = both("api_order_field_changes", (g1a.ADMIN, g1a.ORDER, "", None))
    assert status == 200 and body["data"]["change_sets"]
    assert {line["actor"] for line in body["data"]["change_sets"]} == {None}
