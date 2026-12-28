"""마법사 화면의 새 주소가 옛 주소와 같은 사람에게 열리고 같은 화면을 주는지 견준다."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest

from db import db_session
from foms.web.drawing import wizard as old
from models import Order
from tests.areas.drawing_wizard import world
from tests.areas.drawing_wizard.moved_html import without_moved
from tests.support.session_login import login_user

from foms.areas.drawing_wizard.routes import page as new  # isort: skip

ENDPOINT = "erp_drawing_workbench.erp_drawing_workbench_wizard"
WHO = [("STAFF", "DRAWING"), ("VIEWER", "DRAWING"), ("MANAGER", "CS"), ("STAFF", "PRODUCTION"), ("ADMIN", None), None]
SHEETS = {"drawing_wizard": {"v": 1, "sheets": [{"id": "s-1", "name": "도면 1", "form": {}, "objects": []}]},
          "parties": {"customer": {"name": "지어낸 손님"}}}


@pytest.fixture
def ask(client: Any, monkeypatch: pytest.MonkeyPatch) -> Callable[..., Any]:
    """같은 주소를 옛 함수와 새 함수로 열어 답이 같은지 보고, 새 함수의 답을 준다."""
    def run(url: str, who: tuple[str, str | None] | None) -> Any:
        if who is not None:
            login_user(client, world.person(role=who[0], team=who[1]))
        seen = []
        for code in (old, new):
            monkeypatch.setitem(client.application.view_functions, ENDPOINT, code.erp_drawing_workbench_wizard)
            with client.session_transaction() as box:
                box.pop("_flashes", None)
            answer = client.get(url)
            with client.session_transaction() as box:
                notes = list(box.get("_flashes", []))
            db_session.rollback()
            # 요청마다 새로 뽑는 보안 글자만 가린다.
            page = re.sub(r'(nonce|name="csrf-token" content|name="csrf_token" value)="[^"]*"', r'\1=""', answer.get_data(as_text=True))
            seen.append((answer.status_code, answer.headers.get("Location"), notes, without_moved(page), world.saved()))
        for was, now in zip(*seen, strict=True):
            assert now == was
        return answer, notes

    return run


@pytest.mark.parametrize("who", WHO)
@pytest.mark.parametrize("query", ["", "?ui=v2", "?ui=엉뚱"])
def test_page(ask: Any, who: Any, query: str) -> None:
    number = world.order(SHEETS)
    answer, _ = ask(f"/erp/drawing-workbench/{number}/wizard{query}", who)
    assert answer.status_code == (302 if who is None else 200)


@pytest.mark.parametrize("changed", [{"status": "PRODUCTION"}, {"status": "AS"}, {"status": "COMPLETED"}, {"structured_data": None}])
def test_other_orders(ask: Any, changed: dict[str, Any]) -> None:
    number = world.order(SHEETS)
    row = db_session.get(Order, number)
    for name, value in changed.items():
        setattr(row, name, value)
    db_session.commit()
    assert ask(f"/erp/drawing-workbench/{number}/wizard", ("STAFF", "DRAWING"))[0].status_code == 200


def test_switches_reach_the_page(ask: Any) -> None:
    world.store("drawing_part_memory", {"follow": False})
    answer, _ = ask(f"/erp/drawing-workbench/{world.order(SHEETS)}/wizard", ("ADMIN", None))
    page = answer.get_data(as_text=True).replace("&#34;", '"').replace("&quot;", '"')
    found = re.search(r'"part_memory":\s*(\{[^}]*\})', page)
    assert found and json.loads(found[1]) == {"store": True, "follow": False, "spread": True}


@pytest.mark.parametrize("deleted", [False, True])
def test_no_order(ask: Any, deleted: bool) -> None:
    number = world.order(SHEETS, status="DELETED", deleted_at=datetime(2026, 3, 1)) if deleted else 987654
    answer, notes = ask(f"/erp/drawing-workbench/{number}/wizard", ("STAFF", "DRAWING"))
    assert answer.status_code == 302 and notes == [("warning", "주문을 찾을 수 없습니다.")]
