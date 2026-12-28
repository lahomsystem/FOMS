"""생산 · 시공 단계의 고친 도면과 고객컨펌 뒤의 최종 도면을 옛 주소와 새 주소에 똑같이 보내고 견준다."""

from __future__ import annotations

from typing import Any

import pytest

from tests.areas.drawing_confirm.revision_sides import asked, row, steps
from tests.areas.drawing_fix.both_sides import names_in
from tests.areas.drawing_handoff.transfer_sides import crew, drawn_order, sheets, transfer, upload  # noqa: F401 — 준비물
from tests.support.drawing_fix_transfer_seed import STEP_AT, key, manual_key, patch, put_mark

NOTE = {"note": "상판 깊이 600 → 580"}
FIX = {"at": "2026-11-26T00:00:00+00:00", "by_name": "이영희", "no": 2}
STEPS = [{"key": k, "label": k, "done": k == "cut", "at": STEP_AT if k == "cut" else None,
          "by_name": "김철수" if k == "cut" else None} for k in ("cut", "edge", "assemble", "inspect")]


def _status(seen: dict[str, Any], at: int = -1) -> int:
    return seen["answer"][at][0]


def _body(seen: dict[str, Any], at: int = -1) -> dict[str, Any]:
    return seen["answer"][at][1]


def _made(*drawers: Any, stage: str = "PRODUCTION", **more: Any) -> int:
    return drawn_order("CONFIRMED", *drawers, stage=stage, **{"sheets": 3, **more})


def _request(state: str, **more: Any) -> dict[str, Any]:
    return {"requests": [{"id": "fr_1", "from": "factory", "targets": ["sheet:s1"], "numbers": [2], "note": "측판 길이",
                          "factory": 1, "by_name": "김철수", "state": state, **more}]}


@pytest.mark.parametrize("stage", ["PRODUCTION", "CONSTRUCTION"])
@pytest.mark.parametrize("extra", [
    {}, {"drawing_factory": {"sheets": {"s1": 2}, "files": {}}}, {"production": {"steps": STEPS}},
    {"drawing_fix": {"fixing": {"sheet:s1": FIX, "sheet:s2": {**FIX, "no": 3}}}}, {"drawing_fix": _request("open", checked=True)},
    {"channeltalk_push_drawing": {"pushed": True, "at": "2026-11-20"}}, {"source": "PARTNER"}])
def test_fixed_sheet(transfer: Any, crew: Any, stage: str, extra: dict[str, Any]) -> None:
    oid = _made(stage=stage, extra=extra)
    body = {"files": sheets(oid, "s1"), **NOTE, "ack_order_made": True, "ack_worked": ["sheet:s1"]}
    seen = transfer.send(crew.drawer, oid, body)
    assert _status(seen) == 200 and _body(seen)["changed"] == {"replaced": [2], "added": [], "removed": []}
    assert row(seen, oid)["drawing_status"] == "CONFIRMED"
    names = names_in(seen)
    assert names.index("commit") < names.index("emit_production_drawing_changed") < names.index("emit_erp_notification_to_users")
    assert seen["tables"]["order_events"] and "log" not in names


@pytest.mark.parametrize("body", [
    {"note": " "}, {}, {"files": []}, {"mode": "REPLACE_ALL"}, {"mode": "APPEND"}, {"replace_of": "NEW"}, {"replace_of": "s1"},
    {"replace_of": "s2", "with_sheet": "s2"}, {"replace_of": "없는 도면"}, {"replace_of": "up0", "mode": "REPLACE_ALL"}])
def test_picking_which_drawing_to_replace(transfer: Any, crew: Any, body: dict[str, Any]) -> None:
    oid = _made()
    target = body.pop("replace_of", None)
    target = key(oid, target) if target in ("s1", "s2") else target
    more = sheets(oid, body.pop("with_sheet")) if "with_sheet" in body else []
    seen = transfer.send(crew.drawer, oid, {"files": [*more, upload(oid, "a", target)], **NOTE, **body})
    assert _status(seen) == (200 if target in ("NEW", key(oid, "s1")) else 400 if "files" not in body else _status(seen))


def test_first_drawing_arrives_at_factory(transfer: Any, crew: Any) -> None:
    oid = _made(extra={"drawing_current_files": [], "production": {"steps": STEPS}})
    put_mark(oid, "@order", "cut", "DONE", name="김철수")
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0", "s1"), **NOTE})
    assert _status(seen) == 200


@pytest.mark.parametrize("extra", [{}, {"production": {"steps": STEPS}}])
@pytest.mark.parametrize("sent", [("s0",), ("s0", "s1", "s2")])
def test_already_started_drawing(transfer: Any, crew: Any, extra: dict[str, Any], sent: tuple[str, ...]) -> None:
    oid = _made(extra=extra)
    put_mark(oid, key(oid, "s0"), "edge", "DONE", name="김철수", sheet_id="s0")
    body = {"files": sheets(oid, *sent), **NOTE}
    seen = transfer.send(crew.drawer, oid, body, {**body, "ack_worked": ["sheet:s1"]},
                         {**body, "ack_worked": ["sheet:s0", "sheet:s1", "sheet:s2"]})
    assert _status(seen, 0) == 409 and _status(seen) == 200


def test_order_waiting_for_install(transfer: Any, crew: Any) -> None:
    oid = _made(stage="CONSTRUCTION")
    body = {"files": sheets(oid, "s1"), **NOTE}
    seen = transfer.send(crew.drawer, oid, body, {**body, "ack_order_made": True})
    assert [_status(seen, 0), _status(seen)] == [409, 200]


@pytest.mark.parametrize("state,checked", [("open", False), ("open", True), ("done", True), ("rejected", False)])
def test_open_factory_request(transfer: Any, crew: Any, state: str, checked: bool) -> None:
    oid = _made(extra={"drawing_fix": _request(state, checked=checked)})
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s1"), **NOTE})
    assert (_status(seen) == 400) is (state == "open" and not checked)


@pytest.mark.parametrize("done", [False, True])
def test_sales_request_on_made_order(transfer: Any, crew: Any, done: bool) -> None:
    line = asked(crew.sales.id, **({"review_check": {"checked": True}} if done else {}))
    oid = drawn_order("RETURNED", crew.drawer, stage="PRODUCTION", requests=[line])
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s1"), **NOTE})
    assert _status(seen) == (200 if done else 400)
    if done:
        assert any("수정 요청" in (n["message"] or "") for n in seen["tables"]["notifications"])


@pytest.mark.parametrize("items", [
    [{"sheet_id": "s1", "factory": 1}], [{"sheet_id": "s1", "factory": 2}], [{"sheet_id": "s1", "factory": 3}], "글자",
    [{"sheet_id": "s2", "factory": 2}, {"sheet_id": "s0", "factory": 2}], [{"sheet_id": "없는 시트", "factory": 1}], []])
def test_two_factories(transfer: Any, crew: Any, items: Any) -> None:
    oid = _made(crew.drawer, extra={"drawing_factory": {"sheets": {"s1": 2}, "files": {}}})
    put_mark(oid, key(oid, "s0"), "cut", "DONE", name="김철수", sheet_id="s0")
    transfer.send(crew.drawer, oid, {"files": sheets(oid, "s1"), **NOTE, "sheet_factories": items})


def test_uploaded_file_takes_over_the_factory(transfer: Any, crew: Any) -> None:
    oid = _made(crew.drawer, sheets=1)
    old = manual_key(oid, "up1")
    patch(oid, drawing_current_files=[{"key": old, "filename": "up1.pdf"}], drawing_factory={"sheets": {}, "files": {old: 2}})
    seen = transfer.send(crew.drawer, oid, {"files": [upload(oid, "a", old)], **NOTE,
                                            "sheet_factories": [{"key": manual_key(oid, "a"), "factory": 1}]})
    assert _status(seen) == 200 and row(seen, oid)["drawing_fix"]["file_successor"] == {manual_key(oid, "a"): old}


@pytest.mark.parametrize("items", [[{"name": "붙박이장"}, "글자", {"name": None}], None])
@pytest.mark.parametrize("broken", [False, True])
def test_remake_goes_back_to_factory(transfer: Any, crew: Any, items: Any, broken: bool) -> None:
    cycle = {"cycle_id": "c1", "no": 1, "status": "DRAWING_FIX", "items": items, "transitions": []}
    oid = _made(crew.drawer, extra={"remake": {"current_cycle_id": "c1", "cycles": [cycle]}}, remake_status="DRAWING_FIX")
    if broken:
        def crash(*_args: Any, **_kwargs: Any) -> None:
            raise RuntimeError("알리지 못함")
        transfer.patch.setattr("foms.services.notifications.remake_notice.notify", crash)
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s1"), **NOTE})
    saved = next(line for line in seen["tables"]["orders"] if line["id"] == oid)
    assert _status(seen) == 200 and saved["remake_status"] == "TO_FACTORY" and bool(steps(seen, "log")) is broken


@pytest.mark.parametrize("name", ["drawer", "admin", "sales", "chief", "viewer"])
@pytest.mark.parametrize("stage", ["PRODUCTION", "CONFIRM"])
def test_any_drawer_may_send_fixed_drawing(transfer: Any, crew: Any, name: str, stage: str) -> None:
    oid = _made(stage=stage)
    transfer.send(getattr(crew, name), oid, {"files": sheets(oid, "s1"), **NOTE})


@pytest.mark.parametrize("sent", [("s0",), ("s0", "s1", "s2")])
def test_final_drawing(transfer: Any, crew: Any, sent: tuple[str, ...]) -> None:
    oid = _made(stage="CONFIRM", extra={"drawing_factory": {"sheets": {"s1": 2}, "files": {}}})
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, *sent), "mode": "APPEND"})
    assert _body(seen)["final_upload"] and _body(seen)["final_progress"]["ready"] is (len(sent) == 3)
    assert row(seen, oid)["drawing_status"] == "CONFIRMED" and not seen["tables"]["notifications"]


@pytest.mark.parametrize("target", [None, "s1", "NEW", "없는 도면"])
def test_final_drawing_from_file(transfer: Any, crew: Any, target: str | None) -> None:
    oid = _made(stage="CONFIRM")
    picked = key(oid, target) if target == "s1" else target
    transfer.send(crew.drawer, oid, {"files": [upload(oid, "a", picked)], "mode": "APPEND"},
                  {"files": [upload(oid, "b", picked), upload(oid, "c", picked)], "mode": "APPEND"})


@pytest.mark.parametrize("stage", ["CONFIRM", "DRAWING", "PRODUCTION"])
@pytest.mark.parametrize("sheets_count", [0, 2])
def test_keeping_current_drawing(transfer: Any, crew: Any, stage: str, sheets_count: int) -> None:
    oid = _made(crew.drawer, stage=stage, sheets=sheets_count)
    body = {"files": [], "keep_current": True, **NOTE}
    seen = transfer.send(crew.drawer, oid, body, body)
    if stage == "CONFIRM" and sheets_count:
        assert row(seen, oid)["last_drawing_transfer"]["keep_current"] is True and _status(seen) == 400


FIRST, SECOND = (f"00000000-0000-4000-8000-{n:012d}" for n in (1, 2))


@pytest.mark.parametrize("links", [None, {}, {"a": [SECOND]}, {"a": [FIRST, SECOND], "up0": [FIRST]}, {"a": ["없는 제품"]}])
@pytest.mark.parametrize("stage", ["CONFIRM", "PRODUCTION", "DRAWING"])
def test_products_with_different_install_days(transfer: Any, crew: Any, links: Any, stage: str) -> None:
    transfer.patch.delenv("FOMS_PRODUCTION_DATE_SPLIT_ENABLED", raising=False)
    items = [{"uid": uid, "product_name": name, "spec_width": "1200", "quantity": 1, "construction_date": day}
             for uid, name, day in ((FIRST, "붙박이장", "2026-12-28"), (SECOND, "신발장", "2026-12-30"))]
    oid = _made(crew.drawer, stage=stage, extra={
        "items": items, "schedule": {"construction": {"date": "2026-12-28, 2026-12-30"}}})
    found = links and {manual_key(oid, name): picked for name, picked in links.items()}
    seen = transfer.send(crew.drawer, oid, {"files": [upload(oid, "a", "NEW")], **NOTE, "mode": "APPEND", "item_links": found})
    if links == {"a": [SECOND]}:
        assert _status(seen) == 200, _body(seen)


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
def test_regional_order(transfer: Any, crew: Any, stage: str) -> None:
    transfer.patch.setattr("foms.services.orders.regional_auto_share.is_enabled", lambda _db: True)
    oid = drawn_order(None if stage == "DRAWING" else "CONFIRMED", crew.drawer, stage=stage, is_regional=True)
    body = {"files": sheets(oid, "s0"), **NOTE, "mode": "APPEND"}
    seen = transfer.send(crew.drawer, oid, body, {**body, "files": sheets(oid, "s0", version="v3")})
    assert _status(seen) == 200 and steps(seen, "after_drawing_transfer")
    assert bool(steps(seen, "enqueue_auto_bundle_send")) is (stage == "DRAWING")


@pytest.mark.parametrize("name", ["note", "_hotfix_production_detail", "_notify_remake_to_factory", "log_access", "make_facts"])
def test_something_breaks_on_fixed_drawing(transfer: Any, crew: Any, name: str) -> None:
    if name == "note":
        def crash(*_args: Any, **_kwargs: Any) -> None:
            raise RuntimeError("알람을 적지 못함")
        transfer.patch.setattr("foms.services.production.floor_alarm.note", crash)
    else:
        transfer.broken(name, TypeError("넘어짐"))
    oid = _made(crew.drawer)
    transfer.send(crew.drawer, oid, {"files": sheets(oid, "s1"), **NOTE})


def test_fixed_drawing_is_not_saved(transfer: Any, crew: Any) -> None:
    transfer.fail_commit = True
    oid = _made(crew.drawer)
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s1"), **NOTE})
    assert _status(seen) == 500 and not steps(seen, "emit_production_drawing_changed", "enqueue_push_for_notification")
