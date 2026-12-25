"""작업판의 '생산 중' 줄과 상세의 '공장 진행' 칸이 옛것과 같은 SQL 로 같은 값을 내는지 견준다."""

from __future__ import annotations

from typing import Any

import pytest

import foms.services.drawing_workbench_production as old
from db import db_session
from models import Order, User
from tests.areas.drawing_workbench.board_sides import changed_order, same
from tests.areas.drawing_workbench.drawer_world import at, factory, revision

import foms.areas.drawing_workbench.service.production as new  # isort: skip

FILES = [{"key": f"orders/1/drawing/{n}.png", "filename": f"{n}.png", "sheet_id": f"s-{n}"} for n in (1, 2)]


@pytest.fixture(autouse=True)
def _app(client: Any) -> None:
    """DB 를 쓸 수 있게 앱을 띄운다."""


def _scene(staff: Any, name: str) -> dict[str, Any]:
    """누가 무엇을 고쳐 달라고 했고 누가 고치는 중인지."""
    fixing = {"sheet:s-1": {"no": 1, "by_name": "홍길동", "at": at(5).isoformat()}}
    asked = [factory("r1", staff.maker, 10, targets=["sheet:s-2"])]
    sales = {"drawing_status": "RETURNED", "drawing_transfer_history": [revision(staff.sales, 20)]}
    return {
        "아무 일 없음": {}, "고치는 중": {"drawing_fix": {"fixing": fixing}}, "공장 요청": {"drawing_fix": {"requests": asked}},
        "영업 요청": sales, "모두": {**sales, "drawing_fix": {"fixing": fixing, "requests": asked}}, "도면 없음": {"drawing_current_files": []},
    }[name]


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION", "CONSTRUCTION"])
@pytest.mark.parametrize(("name", "marks"), [
    ("아무 일 없음", []), ("고치는 중", ["도면 고치는 중"]), ("공장 요청", ["수정 요청 · 공장"]), ("영업 요청", ["수정 요청 · 영업"]),
    ("모두", ["수정 요청 · 영업", "수정 요청 · 공장", "도면 고치는 중"]), ("도면 없음", []),
])
def test_production_marks(staff: Any, name: str, marks: list[str], stage: str) -> None:
    pieces = {"drawing_status": "CONFIRMED", "drawing_current_files": FILES, **_scene(staff, name)}
    number = changed_order(5, staff.me, stage=stage, **pieces)

    def run(code: Any, who: Any) -> Any:
        row, user = db_session.get(Order, number), db_session.get(User, who.id)
        line = code.production_row_fields(row, row.structured_data)
        page = [{"id": number, **line}]
        code.attach_progress_lines(db_session, page, {number: row.structured_data})
        return line, page, code.fix_progress_view(db_session, row, row.structured_data, user)

    for who in (staff.me, staff.sales):
        (line, _, view), _ = same(lambda: run(old, who), lambda: run(new, who))
        assert [mark["text"] for mark in line["prod_markers"]] == marks
        assert (view is None) == (stage == "DRAWING" or name == "도면 없음")
