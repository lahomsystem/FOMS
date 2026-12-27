"""마법사의 새 템플릿이 옛 템플릿과 같은 화면을 그리는지, 화면과 주문과 사람마다 견준다."""

from __future__ import annotations

import re
from typing import Any

import pytest

from db import db_session
from foms.web.drawing import wizard as old
from tests.areas.drawing_wizard import world
from tests.areas.drawing_wizard.moved_html import ASSETS, WIZARD, head_url, loaded, styles, without_moved
from tests.support.session_login import login_user

from foms.areas.drawing_wizard.routes import page as new  # isort: skip

ENDPOINT = "erp_drawing_workbench.erp_drawing_workbench_wizard"
SHEETS = {"v": 1, "sheets": [{"id": f"s-{n}", "name": f"도면 {n}", "form": {}, "objects": []} for n in (1, 2)]}
_AS_ROUND = {"current_round_id": "r-1", "rounds": [{"round_id": "r-1", "status": "WAITING", "opened_at": "2026-03-05T00:00:00", "memo": "문 <교체>"}]}
_REMAKE = {"current_cycle_id": "c-1", "cycles": [{"cycle_id": "c-1", "status": "DRAWING", "items": [{"name": "문짝"}]}]}
#: 주문마다 (단계, 주문에 더 적은 것).
ORDERS: dict[str, tuple[str, dict[str, Any]]] = {
    "도면": ("DRAWING", {}),
    "생산": ("PRODUCTION", {}),
    "생산의 2공장 도면": ("PRODUCTION", {"drawing_factory": {"sheets": {"s-2": 2}, "files": {}}}),
    "시공의 2공장 도면": ("CONSTRUCTION", {"drawing_factory": {"sheets": {"s-1": 2}, "files": {}}}),
    "끝난 주문": ("COMPLETED", {}),
    "AS 도면": ("COMPLETED", {"as_drawing": _AS_ROUND, "schedule": {"construction": {"date": "2026-02-01"}}}),
    "재시공": ("PRODUCTION", {"remake": _REMAKE}),
}
WHO = {"도면팀": ("STAFF", "DRAWING"), "관리자": ("ADMIN", None), "도면팀의 VIEWER": ("VIEWER", "DRAWING"), "영업": ("STAFF", "SALES"), "생산": ("MANAGER", "PRODUCTION")}


@pytest.fixture
def both(client: Any, monkeypatch: pytest.MonkeyPatch) -> Any:
    """옛 화면과 새 화면을 차례로 그려, 일부러 바꾼 자리만 맞추고 글자까지 견준다. 새 화면의 글을 준다."""
    def run(kind: str, who: str, ui: str) -> str:
        stage, more = ORDERS[kind]
        number = world.order({"drawing_wizard": SHEETS, "workflow": {"stage": stage}, "parties": {"customer": {"name": "지어낸 <손님>"}}, **more},
                             status=stage)
        role, team = WHO[who]
        login_user(client, world.person(role=role, team=team))
        pages = []
        for code in (old, new):
            monkeypatch.setitem(client.application.view_functions, ENDPOINT, code.erp_drawing_workbench_wizard)
            answer = client.get(f"/erp/drawing-workbench/{number}/wizard?ui={ui}")
            assert answer.status_code == 200
            pages.append(re.sub(r'(nonce|name="csrf-token" content|name="csrf_token" value)="[^"]*"', r'\1=""', answer.get_data(as_text=True)))
            db_session.rollback()
        was, now = pages
        assert without_moved(now) == without_moved(was)
        assert styles(now) == styles(was) and head_url(now) == head_url(was) and len(head_url(now)) == 1
        _same_scripts(was, now)
        return now

    return run


def _same_scripts(was: str, now: str) -> None:
    """싣는 스크립트가 같은지 본다. 함께 쓰는 묶음은 마법사 바로 앞에 옛 차례대로 온다."""
    before, after = loaded(was), loaded(now)
    assert sorted(after) == sorted(before)
    assert [name for name in after if name != WIZARD] == [name for name in before if name != WIZARD]
    shared = [name for name in after if name.startswith("dist/")]
    assert shared[-1] == WIZARD and after[:len(shared) + 1] == ["vendor/konva.min.js", *shared]
    tags = re.findall(r'<script[^>]*/static/dist/[^>]*>', now)
    assert len(tags) == len(shared) and all(tag.startswith('<script type="module" src="') for tag in tags)


@pytest.mark.parametrize("ui", ["v1", "v2"])
@pytest.mark.parametrize("who", WHO)
@pytest.mark.parametrize("kind", ORDERS)
def test_every_page(both: Any, kind: str, who: str, ui: str) -> None:
    page = both(kind, who, ui)
    assert ('id="dws-v2-left"' in page, 'class="dws-v2-slots"' in page) == (ui == "v2", ui == "v2")
    assert ("drawing-wizard-as.css" in page) is (ORDERS[kind][0] == "COMPLETED")
    is_drawer = who in ("도면팀", "관리자")
    assert ("data-hfp-rows" in page) is (is_drawer and ORDERS[kind][0] in ("PRODUCTION", "CONSTRUCTION"))
    assert ("drawing-base-sheet-factory.js" in page) is (is_drawer and ORDERS[kind][0] in ("DRAWING", "PRODUCTION"))
    assert ('"round_id": "r-1"' in page) is (kind == "AS 도면")
    assert ("&lt;손님&gt;" in page, "<손님>" in page) == (True, False)


def test_no_old_wizard_files_left(both: Any) -> None:
    """새 화면은 옛 마법사 스크립트와 모양을 하나도 싣지 않는다."""
    page = both("AS 도면", "관리자", "v2") + both("생산의 2공장 도면", "관리자", "v1")
    assert not [name for name in ASSETS if f"/static/{name}" in page]
    assert not re.search(r"\s(?:style|on\w+)=", page.partition("<body>")[2])


@pytest.mark.parametrize("deleted_factory", [None, {}, {"sheets": {}}])
def test_factory_left_empty(both: Any, monkeypatch: pytest.MonkeyPatch, deleted_factory: Any) -> None:
    """공장을 적어 둔 적이 없는 주문을 영업이 열면 공장 모양도 스크립트도 싣지 않는다."""
    monkeypatch.setitem(ORDERS, "빈 공장", ("PRODUCTION", {"drawing_factory": deleted_factory}))
    page = both("빈 공장", "영업", "v1")
    assert '"factory": null' in page and "sheet-factory" not in page and "foms-factory-chip" not in page


def test_way_to_the_new_screen(both: Any) -> None:
    """고칠 수 있는 사람의 예전 화면에만 새 화면으로 가는 단추가 있다."""
    assert ('data-dws-ui-switch="v2"' in both("도면", "관리자", "v1")) is True
    assert ('data-dws-ui-switch="v2"' in both("도면", "영업", "v1")) is False
