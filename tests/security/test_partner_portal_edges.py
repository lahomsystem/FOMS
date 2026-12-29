"""협력사 화면의 새 코드가 드문 값에서도 옛 코드와 같은지 본다.

`test_partner_portal_split.py` 의 장면이 지나가지 않던 갈래만 모았다. 옛 코드를 지울 때 이 파일도 함께 지운다.
"""

from __future__ import annotations

import copy
import datetime
from importlib import import_module
from types import SimpleNamespace
from typing import Any

import pytest

from db import db_session
from models import Order, OrderScheduleDate
from tests.security.partner_fixtures import _send_first_drawing
from tests.security.partner_fixtures import world  # noqa: F401 — 시험 준비물
from tests.security.test_partner_item_options import SHEET, _item
from tests.security.test_partner_portal_split import (  # noqa: F401 — _quiet 는 저절로 도는 준비물
    _compare, _edit, _order, _pair, _quiet, _user)


def test_stage_labels_match_old():
    old, new = _pair("orders")
    stages = ("RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CS", "COMPLETED", "AS",
              "AS_RECEIVED", "AS_COMPLETED", "as", "모르는 단계", "", None)
    for stage in stages:
        for rest in ((), ("RECEIVED",), ("IN_PROGRESS",), ("COMPLETED",), (None, False), (None, True), (None, False, True)):
            assert new.partner_stage_label(stage, *rest) == old.partner_stage_label(stage, *rest), (stage, rest)
    assert new.partner_stage_label("AS") == "AS 진행 중"


def test_drawing_helpers_take_an_order_without_a_document():
    old, new = _pair("drawing_confirm")
    for doc in (None, "글자", {}, {"drawing_current_files": [None, {}, {"key": None}, {"key": "orders/7/drawing/a.pdf"}]}):
        order = SimpleNamespace(id=7, partner_org_id=1, structured_data=doc)
        assert new.final_drawings_for_partner(order) == old.final_drawings_for_partner(order), doc


def test_pending_revision_matches_old():
    old, new = _pair("revision")
    ask = {"action": "REQUEST_REVISION", "note": " 문 폭 ", "partner_org_id": 1, "at": "2026-11-20T03:04:05+00:00"}
    logs = {"시각 있음": [ask], "시각 없음": [{**ask, "at": None}], "시각이 글자": [{**ask, "at": "어제"}],
            "우리가 낸 것": [{**ask, "partner_org_id": None}], "다른 회사": [{**ask, "partner_org_id": 2}], "빔": [], "없음": None}
    for name, log in logs.items():
        order = SimpleNamespace(id=7, partner_org_id=1,
                                structured_data={"drawing_status": "RETURNED", "drawing_transfer_history": log})
        assert new.pending_revision_for_partner(order) == old.pending_revision_for_partner(order), name
    no_time = SimpleNamespace(id=7, partner_org_id=1, structured_data={
        "drawing_status": "RETURNED", "drawing_transfer_history": logs["시각 없음"]})
    assert new.pending_revision_for_partner(no_time)["at"] == ""


def test_picked_option_name_matches_old():
    old, new = _pair("item_options")
    sheet = copy.deepcopy(SHEET)
    door = next(item for _cat, _row, item in new.iter_items(sheet) if item.get("role") != "product")
    door["pick_names"] = ["거울 도어", "유리 도어"]
    options, _ = new._index(sheet)
    two = [key for key, info in options.items() if len(info["names"]) > 1]
    assert two, "이름이 둘인 옵션이 있어야 이 시험이 뜻이 있다"
    for key in two:
        for name in (*options[key]["names"], "없는 이름", None):
            raw = {"state": "chosen", "lines": [{"key": key, "name": name, "qty": "2"}]}
            now = new.clean_item_options(raw, "슬라이딩", sheet, no=1)
            assert now == old.clean_item_options(raw, "슬라이딩", sheet, no=1), (key, name)
            assert now["lines"][0]["name"] == (name if name in options[key]["names"] else options[key]["names"][0])


def test_review_without_price_list_matches_old(app, world):  # noqa: F811 — 시험 준비물
    oid = _order(app, world)
    raw = {"아무 품목": {"state": "none", "reason": "까닭"}}
    kind = _compare("item_options", lambda m: m.prepare_review_options(db_session, db_session.get(Order, oid), raw), "단가표 없음")
    assert kind == "오류"


def test_one_box_of_order_info_matches_old(app, world):  # noqa: F811 — 시험 준비물
    early = _order(app, world, measured_done=False)
    closed = _order(app, world)
    _send_first_drawing(closed)
    no_stage = _order(app, world)
    db_session.get(Order, no_stage).erp_stage_code = None
    db_session.commit()
    boxes: dict[str, Any] = {"measured_time": "14:00", "measured_on": "2026-10-09", "customer_phone": "",
                             "requested_construction_time": "오전", "requested_construction_date": "2026-11-21"}
    for where, oid in (("실측 예정", early), ("도면 받음", closed), ("단계 없음", no_stage)):
        for key, value in boxes.items():
            _compare("info_edit", lambda m, o=oid, d={key: value}: m.update_partner_info(
                db_session, _user(world["partner_a"]), o, d), f"{where} · {key}")


@pytest.mark.parametrize("change", [{"partner_intake": None}, {"partner_intake": {}}, {"parties": None},
                                    {"parties": {"customer": None}}])
def test_drawing_request_with_missing_parts_matches_old(app, world, change):  # noqa: F811 — 시험 준비물
    oid = _order(app, world, measured_done=False)
    _edit(oid, **change)
    _compare("drawing_request", lambda m: m.request_partner_drawing(db_session, _user(world["partner_a"]), oid), str(change))


def test_calendar_stops_at_the_last_month(app, world):  # noqa: F811 — 시험 준비물
    day = datetime.date(2026, 11, 20)
    links = {}
    for month in ("2026-04", "2026-05", "2026-06", "2027-04", "2027-05", "2027-06"):
        _compare("construction_calendar", lambda m, mo=month: m.partner_construction_calendar(
            db_session, world["org_a"], mo, day), month)
        shown = _pair("construction_calendar")[1].partner_construction_calendar(db_session, world["org_a"], month, day)
        links[month] = (shown["prev"], shown["next"])
    assert links["2026-05"] == (None, "2026-06") and links["2027-05"] == ("2027-04", None)


def test_drawing_request_moves_the_stage_at_the_approved_time(app, world, monkeypatch):  # noqa: F811 — 시험 준비물
    oid = _order(app, world, measured_done=False)
    quest_approval = import_module("foms.areas.partner_portal.service.quest_approval")
    really, moved = quest_approval.advance_stage_on_quest_completion, []

    def note(*args, **kwargs):
        moved.append(kwargs["now"])
        return really(*args, **kwargs)

    monkeypatch.setattr(quest_approval, "advance_stage_on_quest_completion", note)
    _pair("drawing_request")[1].request_partner_drawing(db_session, _user(world["partner_a"]), oid)
    done = [q["completed_at"] for q in db_session.get(Order, oid).structured_data["quests"] if q.get("status") == "COMPLETED"]
    assert [at.isoformat() for at in moved] == done[-1:] and moved


def test_receipt_passes_over_empty_drawing_rows(app, world):  # noqa: F811 — 시험 준비물
    oid = _order(app, world)
    keys = [f"orders/{oid}/drawing/{n}.pdf" for n in "ab"]
    _send_first_drawing(oid)
    _edit(oid, drawing_current_files=[{}, None, *({"key": k, "filename": k[-5:]} for k in keys)])
    kind = _compare("drawing_confirm", lambda m: m.confirm_partner_drawing_receipt(
        db_session, _user(world["partner_a"]), oid, {"final_drawing_keys": keys[:1]}), "빈 줄이 섞임")
    assert kind == "답"


def test_every_item_attribute_is_kept(app, world):  # noqa: F811 — 시험 준비물
    extra = {"internal": "내부", "color": "흰색", "option_detail": "옵션", "handle": "손잡이", "misc": "설치"}
    oid = _order(app, world, items=[{**_item(), **extra}])
    saved = db_session.get(Order, oid).structured_data["items"][0]
    old, new = _pair("orders")
    cleaned = new._clean_item({**_item(), **extra}, "슬라이딩")
    assert cleaned == old._clean_item({**_item(), **extra}, "슬라이딩")
    assert {key: cleaned[key] for key in extra} == extra == {key: saved[key] for key in extra}


def test_option_without_a_unit_counts_in_pieces():
    old, new = _pair("item_options")
    sheet = copy.deepcopy(SHEET)
    options = [item for _cat, _row, item in new.iter_items(sheet) if item.get("role") != "product" and item.get("pickable") is not False]
    options[0].pop("unit", None)
    found = new._index(sheet)[0]
    assert found == old._index(sheet)[0]
    assert found[options[0]["key"]]["unit"] == "개"


def test_option_stages_are_the_saved_names():
    old, new = _pair("item_options")
    assert new.STAGES == old.STAGES == ("PARTNER", "CURRENT", "CONFIRMED")


def test_no_days_means_no_lookup():
    for module in _pair("schedule_request"):
        assert module.pending_request_rows(None, []) == [] == module.pending_request_orders(None, [])


def test_weather_cell_matches_old():
    old, new = _pair("construction_calendar")
    slots = ["맑음"] * 4
    for day in (None, {}, {"kind": "비"}, {"kind": "비", "t_max": 3, "t_min": -2, "slots": slots, "slot_detail": slots},
                {"t_max": 3, "t_min": -2, "slots": slots, "slot_detail": slots}, {"kind": "비", "t_max": 0, "t_min": 0}):
        assert new._weather_cell(day) == old._weather_cell(day), day
    assert new._weather_cell({"t_min": -2})["t_min_label"] == "" == new._weather_cell({"kind": "비"})["t_min_label"]


def test_wish_day_lookups_match_old(app, world):  # noqa: F811 — 시험 준비물
    wish, blank, odd, listed, early = (_order(app, world, requested_construction_date="2026-11-21") for _ in range(5))
    db_session.get(Order, wish).product = "슬라이딩 , 여닫이"
    db_session.get(Order, blank).erp_construction_date = ""
    db_session.add(OrderScheduleDate(order_id=listed, kind="construction", date="2026-11-25", source="beta_item"))
    db_session.add(OrderScheduleDate(order_id=early, kind="measurement", date="2026-11-05", source="beta_schedule"))
    db_session.commit()
    _edit(odd, partner_intake={"requested_construction": {"date": "언젠가", "time": "오전"}})
    query = db_session.query(Order)
    for module in _pair("schedule_request"):
        later = {row.id for row in query.filter(module.partner_request_after("2026-11-01"))}
        assert later == {wish, blank, early}, module.__name__
        assert {row["id"]: row["product"] for row in module.shipment_pending_requests(db_session)}[wish] == "슬라이딩"
        found = module.pending_request_orders(query, ["2026-11-21"])
        assert {(order.id, day) for order, day in found} == {(oid, "2026-11-21") for oid in (wish, blank, early)}
        assert module.pending_request_orders(query, []) == [] == module.pending_request_rows(query, [])
        assert module.pending_request_ids_by_date(query, []) == {}
