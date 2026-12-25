"""하루치 상차 셈과 출고 칸 적기: 나눠 쓴 새 함수가 옛 함수와 같은 값을 준다."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest

from foms.areas.ship_assign.service import item_load as new_load
from foms.areas.ship_assign.service import load_view as new_view
from foms.areas.ship_assign.service import writer as new_writer
from foms.services.shipment import day_load as old_view
from foms.services.shipment import item_load as old_load
from foms.services.shipment import writer as old_writer
from tests.areas.ship_assign.both_ways import first_differences, run_once
from tests.areas.ship_assign.seeds import OURS, OURS_2, OUTSOURCE, U1, U2, U3, add_settings, item

CANCELLED = {"cancel": {"at": "2026-12-10"}}
NOTHING = {"homes": 0, "items": 0, "one": 0, "two": 0, "both": 0}


def _home(load: Any = None, *, items: list | None = None, show: list[int] | None = None, name: Any = "가짜손님",
          status: str = "CONSTRUCTION", **shipment: Any) -> SimpleNamespace:
    """출고 줄 하나. ``show`` 를 주면 그 자리의 품목만 그날 보인다."""
    items = [item(U1, "4410"), item(U2, "2550"), item(U3, "900")] if items is None else items
    sd = {"items": items, "workflow": {"stage": status}, "shipment": {"item_load": load, **shipment}}
    home = SimpleNamespace(customer_name=name, status=status, erp_stage_code=status, structured_data=sd)
    if show is not None:
        home.shipment_visible_items = [items[i] for i in show]
    return home


HOMES: dict[str, list[SimpleNamespace]] = {
    "품목마다_다른_곳": [_home({U1: 1, U2: 2, U3: 2})],
    "두_곳에서_싣는_품목": [_home({U1: 12, U2: 1, U3: 1}), _home({U1: "12"}, items=[item(U1)])],
    "글자와_틀린_값": [_home({U1: "2", U2: "셋", U3: True}), _home("모양이 다름"), _home({U1: 2, 3: 1})],
    "그날_보이는_품목만": [_home({U1: 1, U2: 2, U3: 2}, show=[1]), _home({U1: 12}, show=[0, 2]), _home({U2: 2}, show=[])],
    "보이는_품목이_목록이_아님": [_home({U2: 2})],
    "취소_품목은_뺀다": [_home({U1: 2, U2: 2}, items=[{**item(U1), **CANCELLED}, item(U2), item(U3)]),
                  _home({U1: 2}, items=[{**item(U1), **CANCELLED}])],
    "협력사_품목은_뺀다": [_home({U1: 2, U2: 1}, item_workers={U1: [OUTSOURCE], U2: [OURS]}),
                   _home({U1: 2}, items=[item(U1)], item_workers={U1: [OUTSOURCE]}),
                   _home({U1: 2}, construction_workers=[OUTSOURCE])],
    "AS_줄은_뺀다": [_home({U1: 2}, status="AS_RECEIVED"), _home({U1: 2})],
    "번호_없는_품목": [_home({"idx:1": 2}, items=[item(None), item(None), "글자 품목"])],
    "품목_없음": [_home(items=[]), _home({U1: 1}, items="목록 아님"), _home(items=7, show=[]), SimpleNamespace(structured_data=None, status="CONSTRUCTION"),
              SimpleNamespace(structured_data=["목록"], status="CONSTRUCTION", customer_name="가")],
    "이름_없음": [_home(name=None), _home(name="  "), _home(name=" 가짜 "), _home(name=7)],
    "하루에_여러_집": [_home({U1: 2, U2: 2, U3: 2}), _home({U1: 1, U2: 2}), _home(), _home({U1: 12, U2: 12, U3: 12})],
}
HOMES["보이는_품목이_목록이_아님"][0].shipment_visible_items = "전부"


def _loads(orders: Any, load: Any, view: Any) -> dict[str, Any]:
    return {"day": load.day_load_summary(orders), "plan": load.today_load_plan(orders), "summary": view.day_summary(orders),
            "lines": [(view.day_load_lines(o), view.day_places_refs(o)) for o in orders or []]}


@pytest.fixture()
def both_loads(app, monkeypatch):
    """요청 안에서 옛 셈과 새 셈을 돌려 읽은 SQL 까지 같은지 보고, 새 값을 준다."""
    def compare(orders: Any) -> dict[str, Any]:
        def act(load: Any, view: Any):
            def run(_seed: Any) -> dict[str, Any]:
                with app.test_request_context("/"):
                    return _loads(orders, load, view)
            return run

        _, old = run_once(monkeypatch, add_settings, act(old_load, old_view))
        got, new = run_once(monkeypatch, add_settings, act(new_load, new_view))
        assert first_differences(old, new) == []
        return got

    return compare


@pytest.mark.parametrize("name", HOMES)
def test_하루치_상차가_옛것과_같다(both_loads, name) -> None:
    both_loads(HOMES[name])


@pytest.mark.parametrize("orders", [None, [], ()])
def test_집이_없으면_모두_0이다(both_loads, orders) -> None:
    got = both_loads(orders)
    assert got["day"] == got["summary"] == NOTHING and got["plan"] == []


def test_두_곳을_들르는_집과_그날_몫(both_loads) -> None:
    """옛것과 견주는 값이 빈 값끼리의 같음이 아닌지 한 번 눈으로 확인한 숫자."""
    got = both_loads(HOMES["그날_보이는_품목만"])
    assert got["day"] == {"homes": 3, "items": 9, "one": 3, "two": 3, "both": 3}
    assert got["summary"] == {"homes": 2, "items": 3, "one": 1, "two": 2, "both": 1}
    assert [stop["count"] for place in got["plan"] for stop in place["stops"]] == [2, 1, 1]


def test_협력사_품목은_요청_안에서만_빠진다(both_loads) -> None:
    orders = HOMES["협력사_품목은_뺀다"]
    assert both_loads(orders)["summary"]["items"] == 2
    assert _loads(orders, new_load, new_view) == _loads(orders, old_load, old_view)
    assert new_view.day_summary(orders)["items"] == 7


def _received(**shipment: Any) -> dict[str, Any]:
    """본 시공을 마친 뒤 AS 를 받은 주문 문서."""
    return {
        "items": [item(U1), item(U2)], "schedule": {"construction": {"date": "2026-12-01"}},
        "shipment": {"construction_workers": [OURS], **shipment},
        "as_lifecycle": {"current_cycle_id": "c1", "cycles": [
            {"cycle_id": "c1", "received_date": "2026-12-10",
             "transitions": [{"to": "RECEIVED", "at": "2026-12-10T00:00:00"}]}]},
    }


SPLIT = {"items": [item(U1), item(U2), {**item(U3), **CANCELLED}],
         "shipment": {"construction_workers": [OURS, OUTSOURCE], "item_workers": {U1: [OURS], U2: [OUTSOURCE]}}}
PLAIN = {"items": [item(U1), item(None)], "shipment": {"construction_workers": [OURS], "as_note": {"text": "앞 글"},
                                                      "as_seq": {"date": "2026-12-17", "n": 3}}}
DOCUMENTS = {"보통": PLAIN, "나눈_주문": SPLIT, "AS_받은_주문": _received(), "빈_문서": {}, "문서_없음": None, "문서가_목록": [],
             "출고_칸이_글자": {"shipment": "글자", "items": [item(U1)]}}
COLORS = ("black", "red", "blue", "green", "orange", "purple", "brown", "navy")
PAYLOADS: dict[str, Any] = {
    "없음": None, "빈_것": {}, "목록": ["글"],
    "현장_글": {"site_extra": ["  앞  ", "", None, {"text": "가" * 600, "color": " RED "}, {"text": "나", "color": "#fff"},
                            {"color": "red"}, 7, *[f"글{i}" for i in range(30)]]},
    "현장_글이_글자": {"site_extra": "글자"},
    "시간": {"construction_time": f"  {'오' * 250} "}, "시간_비움": {"construction_time": None},
    "시공자": {"construction_workers": [OURS_2, f" {OURS_2} ", "", None, {"name": OURS}, {"text": "가짜우리C"}, {"id": 3}]},
    "시공자_열둘": {"construction_workers": [f"가짜{chr(0xAC00 + i)}" for i in range(12)]},
    "시공자_비움": {"construction_workers": []}, "시공자가_글자": {"construction_workers": OURS},
    "품목_시공자": {"item_workers": {U1: [OURS_2], f" {U2} ": [OUTSOURCE], " ": [OURS], "idx:1": [OURS_2]}},
    "품목_시공자_비움": {"item_workers": {U1: "글자", U2: []}}, "품목_시공자가_목록": {"item_workers": [OURS]},
    "둘_다": {"construction_workers": [OURS_2, OUTSOURCE], "item_workers": {U1: [OURS]}},
    "현장_글_모양": {"site_extra": ["나" * 600, {"text": "  앞뒤  ", "color": 3}, {"text": 12}, *[{"text": one, "color": one.upper()} for one in COLORS]]},
    "시간이_숫자": {"construction_time": 9},
    "시공자_모양": {"construction_workers": ["  " + "다" * 250, {"name": "  가짜앞빈칸 "}, {"name": 5}, 7]},
    "담당자와_모르는_칸": {"drawing_manager": "가짜도면", "measurement_managers": ["가짜"], "모름": 1},
    "AS_글": {"as_note": "  첫 줄\r\n둘째 줄  "}, "AS_글_길이": {"as_note": "가" * 2100}, "AS_글_비움": {"as_note": " \r\n "},
    "AS_글_없음": {"as_note": None}, "AS_글이_숫자": {"as_note": 0}, "AS_글이_다른_숫자": {"as_note": 7},
    "AS_차례": {"as_seq": {"date": " 2026-12-18 ", "n": "7"}},
}
BAD_SEQ = [None, "글자", {}, {"date": "2026-12-18"}, {"date": "2026-12-18", "n": 0}, {"date": "2026-12-18", "n": 1000},
           {"date": "2026-12-18", "n": "셋"}, {"date": "2026/12/18", "n": 1}, {"date": "2026-1218-", "n": 1},
           {"date": "2026-12-1", "n": 1}, {"date": "2026-12-가나", "n": 1}, {"date": None, "n": 1},
           {"date": 2026121800, "n": 1}, {"date": "2026012-18", "n": 1}]


@pytest.fixture()
def both_settings(app, monkeypatch):
    """출고 칸을 옛 함수와 새 함수로 적어 같은지 보고, 새 문서를 준다. 받은 문서는 그대로여야 한다."""
    def compare(document: Any, payload: Any, **more: Any) -> dict[str, Any]:
        def act(module: Any):
            def run(_seed: Any) -> Any:
                given, sent = copy.deepcopy(document), copy.deepcopy(payload)
                out = module.apply_shipment_settings(given, sent, **more)
                assert (given, sent) == (document, payload)
                return out
            return run

        _, old = run_once(monkeypatch, lambda: None, act(old_writer))
        got, new = run_once(monkeypatch, lambda: None, act(new_writer))
        assert first_differences(old, new) == []
        return got

    return compare


@pytest.mark.parametrize("document", DOCUMENTS)
def test_출고_칸_적기가_옛것과_같다(both_settings, document) -> None:
    for payload in PAYLOADS.values():
        both_settings(DOCUMENTS[document], payload, sep_map={OUTSOURCE: "outsource"}, actor={"id": 7, "name": "가짜출고담당"})


def test_출고_칸의_약속은_옛것과_같다() -> None:
    names = [name for name in vars(old_writer) if name.isupper()]
    assert {"ALLOWED_SETTINGS_KEYS", "NON_SETTINGS_ASSIGNMENT_KEYS", "SITE_EXTRA_COLORS"} <= set(names)
    assert [(name, getattr(new_writer, name, None)) for name in names] == [(name, getattr(old_writer, name)) for name in names]


def test_별도_상자나_누른_사람이_없어도_같다(both_settings) -> None:
    for name in ("시공자", "품목_시공자", "둘_다"):
        for document in (SPLIT, DOCUMENTS["AS_받은_주문"]):
            both_settings(document, PAYLOADS[name])
            both_settings(document, PAYLOADS[name], actor={})
            both_settings(document, PAYLOADS[name], actor={"id": 7, "name": 7})


def test_품목_시공자는_글로_된_번호만_받는다() -> None:
    raw = {f" {U1} ": [OURS, OURS], "": [OURS], "  ": [OURS], 3: [OURS], None: [OURS], U2: "글자"}
    for sent in (raw, None, [OURS], {}):
        assert new_writer.normalize_item_workers_payload(sent) == old_writer.normalize_item_workers_payload(sent)
    assert new_writer.normalize_item_workers_payload(raw) == {U1: [OURS], U2: []}


def test_AS_글은_지금_AS_건_번호와_함께_적힌다(both_settings) -> None:
    got = both_settings(_received(), PAYLOADS["AS_글"])
    assert got["shipment"]["as_note"] == {"text": "첫 줄\n둘째 줄", "cycle_id": "c1"}
    assert both_settings(PLAIN, PAYLOADS["AS_글_길이"])["shipment"]["as_note"] == {"text": "가" * 2000, "cycle_id": None}
    assert "as_note" not in both_settings(PLAIN, PAYLOADS["AS_글_비움"])["shipment"]


def test_AS_차례는_모양이_맞을_때만_적힌다(both_settings) -> None:
    assert both_settings(PLAIN, PAYLOADS["AS_차례"])["shipment"]["as_seq"] == {"date": "2026-12-18", "n": 7}
    for n in (1, 999):
        assert both_settings({}, {"as_seq": {"date": "2026-12-18", "n": n}})["shipment"]["as_seq"]["n"] == n
    for raw in BAD_SEQ:
        assert "as_seq" not in both_settings(PLAIN, {"as_seq": raw})["shipment"]


def test_AS_받은_주문의_시공자를_바꾸면_맡은_기사가_이어_적힌다(both_settings) -> None:
    got = both_settings(_received(), PAYLOADS["시공자"], actor={"id": 7, "name": "가짜출고담당"})
    assert got["shipment"]["main_installers"] == [OURS]
    entry, = got["as_lifecycle"]["cycles"][0]["assignees"]
    assert (entry["by_id"], entry["by"], entry["via"]) == (7, "가짜출고담당", "shipment")
    silent = both_settings(_received(), PAYLOADS["시공자"])
    assert "assignees" not in silent["as_lifecycle"]["cycles"][0]
