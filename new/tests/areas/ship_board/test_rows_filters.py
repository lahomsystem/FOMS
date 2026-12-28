"""출고 일정판의 줄 꾸미기와 주소 읽기 — 옛 함수와 새 함수에 같은 값을 넣어 견준다."""

from __future__ import annotations

import copy
import datetime
import json
from types import SimpleNamespace
from typing import Any

import pytest
from flask import request

from foms.areas.ship_board.schemas.filters import parse_shipment_dashboard_filters
from foms.areas.ship_board.service.rows import enrich_shipment_rows
from foms.services.shipment_dashboard_display import enrich_shipment_rows as old_enrich
from foms.services.shipment_dashboard_filters import parse_shipment_dashboard_filters as old_parse

TODAY = datetime.date(2031, 5, 6)

AS_DATA = {
    "as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "received_date": "2031-05-02"}]},
    "schedule": {"as_visit": {"date": "2031-05-06", "shipment_recommendation": {
        "source": "shipment_dashboard_as_recommendation", "shipment_order_id": "77", "as_info_id": "3"}}},
    "shipment": {
        "as_note": {"text": "문짝 다시 달기", "cycle_id": "c1"},
        "as_log": [
            {"type": "memo", "text": "<b>경첩</b> 바꾸기", "ts": "2031-05-03T01:00:00", "cycle_id": "c1"},
            {"type": "material", "text": "경첩 <i>두 개</i>", "ts": "2031-05-03T02:00:00", "cycle_id": "c1"},
        ]},
}
TWO_FACTORIES = {
    "items": [{"product_name": "붙박이장", "spec_width": "2400", "uid": "00000000-0000-4000-8000-00000000000a"},
              {"product_name": "화장대", "spec_width": "1200", "uid": "00000000-0000-4000-8000-00000000000b"}],
    "drawing_current_files": [
        {"key": "orders/x/drawing/o1_0.png", "filename": "가-0.png", "sheet_id": "o1-s0",
         "item_uids": ["00000000-0000-4000-8000-00000000000a"]},
        {"key": "orders/x/drawing/o1_1.png", "filename": "가-1.png", "sheet_id": "o1-s1",
         "item_uids": ["00000000-0000-4000-8000-00000000000b"]}],
    "drawing_factory": {"sheets": {"o1-s1": 2}, "files": {}},
}


def _enriched(sd: Any, status: str = "CONSTRUCTION", **columns: Any) -> dict[str, Any]:
    """같은 줄을 옛 함수와 새 함수로 꾸며 붙은 칸이 모두 같은지 보고 새 줄의 칸을 돌려준다."""
    def _make() -> SimpleNamespace:
        data = copy.deepcopy(sd)
        items = data.get("items") if isinstance(data, dict) else None
        return SimpleNamespace(id=5, status=status, is_erp_order=True, structured_data=data,
                               shipment_visible_items=items, **columns)

    mine, theirs = _make(), _make()
    enrich_shipment_rows([mine])
    old_enrich([theirs])
    assert vars(mine) == vars(theirs)
    return vars(mine)


@pytest.mark.parametrize("sd", [None, {}, "글", json.dumps(TWO_FACTORIES), TWO_FACTORIES, AS_DATA])
@pytest.mark.parametrize("status", ["CONSTRUCTION", "AS_RECEIVED", "AS_COMPLETED"])
def test_row_same_as_old(sd: Any, status: str) -> None:
    _enriched(sd, status)


def test_every_row_is_enriched() -> None:
    rows = [SimpleNamespace(id=n, status="CONSTRUCTION", is_erp_order=True, structured_data=None) for n in (1, 2)]
    enrich_shipment_rows(rows)

    assert [row.is_production_approved for row in rows] == [False, False]


def test_load_fields_show_only_when_factories_are_mixed() -> None:
    mixed = _enriched(TWO_FACTORIES)

    assert mixed["shipment_load_text"] and mixed["shipment_item_factory"] == [{1: 1}, {2: 1}]
    assert mixed["load_places"] == [1, 2] and len(mixed["load_refs"]) == 2
    assert _enriched({"items": TWO_FACTORIES["items"]})["shipment_load_text"] is None


def test_as_fields_are_filled_only_on_as_orders() -> None:
    row = _enriched(AS_DATA, "AS_RECEIVED")
    assert row["as_note_text"] == "문짝 다시 달기" and row["as_note_choices"]
    assert row["as_content_text"] == "경첩 바꾸기" and row["as_material_text"] == "경첩 두 개"
    assert row["shipment_as_recommendation_link"] == {
        "shipment_order_id": 77, "as_order_id": 5, "as_info_id": 3, "applied_date": "2031-05-06"}

    plain = _enriched(AS_DATA)
    assert (plain["as_note_text"], plain["as_note_choices"], plain["as_content_text"], plain["as_material_text"],
            plain["shipment_as_recommendation_link"]) == ("", [], "", "", None)


@pytest.mark.parametrize(("quests", "approved"), [
    (None, False),
    ([{"stage": "DRAWING", "status": "COMPLETED"}], False),
    ([{"stage": "PRODUCTION", "status": "COMPLETED"}], True),
    ([{"stage": "생산", "status": "COMPLETED"}], True),
    ([{"stage": "PRODUCTION"}], False),
    ([{"stage": "PRODUCTION", "status": "OPEN", "team_approvals": {"A": True}}], False),
    ([{"stage": "PRODUCTION", "required_approvals": ["A", "B"], "team_approvals": {"A": True, "B": {"approved": True}}}], True),
    ([{"stage": "PRODUCTION", "required_approvals": ["A", "B"], "team_approvals": {"A": True, "B": {"approved": False}}}], False),
    ([{"stage": "PRODUCTION", "required_approvals": ["A", "B"], "team_approvals": {"A": True}}], False),
    ([{"stage": "PRODUCTION", "required_approvals": ["A"], "team_approvals": None}], False),
    ([{"stage": "PRODUCTION", "required_approvals": ["A"], "team_approvals": {"A": {}}}], False),
    ([{"stage": "PRODUCTION"}, {"stage": "PRODUCTION", "status": "COMPLETED"}], False),
])
def test_production_approval(quests: Any, approved: bool) -> None:
    assert _enriched({"quests": quests})["is_production_approved"] is approved


def _parsed(app: Any, query: str, team: str | None = None) -> Any:
    """같은 주소를 옛 함수와 새 함수로 읽어 칸이 모두 같은지 본다."""
    user = SimpleNamespace(team=team) if team else None
    with app.test_request_context(f"/erp/shipment?{query}"):
        answer = parse_shipment_dashboard_filters(request, user, TODAY)
        assert vars(answer) == vars(old_parse(request, user, TODAY))
    return answer


@pytest.mark.parametrize("team", [None, "CS", "CONSTRUCTION"])
@pytest.mark.parametrize("query", [
    "", "mine=1", "q=가온", "search=나래", "manager=다솜", "date=2031-05-09", "date=%202031-05-09%20", "date=틀린날", "date=2031-13-01",
    "date_from=2031-05-01", "date_to=2031-05-03", "date_from=2031-05-01&date_to=2031-05-03",
    "date_from=%202031-05-01&date_to=2031-05-03%20&date=2031-05-09", "date_from=2031-05-01&date_to=2031-05-03&date=틀린날",
    "date_from=틀린날&date_to=2031-05-03", "date_from=2031-05-01&date_to=틀린날&date=2031-05-09",
    "date_from=2031-05-01&date_to=틀린날&date=틀린날", "date_from=2031-05-05&date_to=2031-05-01",
])
def test_filters_same_as_old(app: Any, query: str, team: str | None) -> None:
    _parsed(app, query, team)


def test_no_day_or_bad_day_opens_today(app: Any) -> None:
    assert _parsed(app, "").req_date == _parsed(app, "date=틀린날").req_date == "2031-05-06"
    assert _parsed(app, "date=틀린날").user_locked_calendar_date is True
    ranged = _parsed(app, "date_from=2031-05-01&date_to=2031-05-03")
    assert (ranged.use_range, ranged.use_single_day, ranged.req_date) == (True, False, "")
