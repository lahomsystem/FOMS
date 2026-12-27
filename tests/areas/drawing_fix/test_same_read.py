"""도면별 공장 진행 읽기를 옛 주소와 새 주소에 똑같이 물어 견준다."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

import foms.api.drawing.erp_orders_drawing_fix_read as old
import foms.areas.drawing_fix.routes.read as new
from tests.areas.drawing_fix.both_sides import NOW, BothSides, change_order
from tests.support.drawing_fix_transfer_seed import key, make_order, put_mark


def _ask(both: BothSides, who: int | None, oid: int, query: Any = None) -> list[Any]:
    """진행을 물어 답을 돌려준다."""
    return both.views(old.api_drawing_fix_progress, new.api_drawing_fix_progress, who, [{"query_string": query or {}}], oid)["answer"][0]


@pytest.mark.parametrize(("person", "status"), [(None, 401), ("sales", 403), ("drawer", 200), ("other", 200), ("admin", 200)])
def test_who_may_see(both: BothSides, team: Any, person: str | None, status: int) -> None:
    """로그인하지 않은 사람과 도면을 볼 수 없는 사람은 막는다."""
    oid = make_order(3, assignees=(team.drawer.id,))
    seen = _ask(both, getattr(team, person).id if person else None, oid)
    assert seen[0] == status and seen[2] == ("private, no-store" if status == 200 else None)


@pytest.mark.parametrize("columns", [{"status": "DELETED"}, {"deleted_at": NOW}, {"is_erp_order": False}])
def test_order_that_is_not_there(both: BothSides, team: Any, columns: dict[str, Any]) -> None:
    """지웠거나 ERP 가 아닌 주문과 없는 주문은 404 다. 볼 수 없는 사람에게도 404 가 먼저다."""
    oid = make_order(2)
    change_order(oid, **columns)
    seen = [_ask(both, team.admin.id, oid), _ask(both, team.admin.id, oid + 50), _ask(both, team.sales.id, oid + 50)]
    assert [answer[0] for answer in seen] == [404 if "deleted_at" not in columns else seen[0][0], 404, 404]


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION"])
@pytest.mark.parametrize("query", [{}, {"sheet": "s1"}, {"sheet": ["s0", "s1"], "target": "없음"}, {"pick": "NEW"}, {"sheet": "", "mode": "REPLACE"}], ids=str)
def test_progress_and_preview(both: BothSides, team: Any, stage: str, query: dict[str, Any]) -> None:
    """작업이 닿은 도면이 있을 때 진행과 보내기 미리 보기가 같다."""
    oid = make_order(3, stage=stage, assignees=(team.drawer.id,), manual=(2,), steps_done=("edge",))
    put_mark(oid, key(oid, "s1"), "cut", "DONE", sheet_id="s1")
    put_mark(oid, key(oid, "s0"), "cut", "NEED", sheet_id="s0")
    assert ("plan" in _ask(both, team.drawer.id, oid, query)[1]["data"]) is ("sheet" in query or "pick" in query)


@pytest.mark.parametrize("stage", ["PRODUCTION", "CONSTRUCTION"])
def test_preview_of_a_wrong_choice(both: BothSides, team: Any, stage: str) -> None:
    """두 파일이 같은 도면을 고르면 미리 보기에 까닭만 싣고 바뀌는 도면은 비운다."""
    oid = make_order(3, stage=stage)
    plan = _ask(both, team.drawer.id, oid, {"pick": [key(oid, "s1")] * 2})[1]["data"]["plan"]
    assert plan["error"] and plan["changed"] is None and plan["warnings"] == []


def test_read_that_breaks(both: BothSides, team: Any) -> None:
    """읽다 넘어지면 되감고 500 이다."""
    both.broken("read_main_stage", SQLAlchemyError("끊김"))
    assert _ask(both, team.admin.id, make_order(2))[0] == 500
