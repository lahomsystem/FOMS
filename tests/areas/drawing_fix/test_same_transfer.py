"""생산 · 시공 단계에서 고친 도면을 다시 보낼 때의 권한 · 확인 · 쓰기를 옛것과 새것에 똑같이 시켜 견준다."""

from __future__ import annotations

import copy
import itertools
from typing import Any

import pytest
from sqlalchemy import inspect

import foms.areas.drawing_fix.queries.transfer as new_reads
import foms.areas.drawing_fix.service.transfer as new
import foms.areas.drawing_handoff.service.transfer_plan as new_plan
import foms.services.orders.drawing_fix_transfer as old
import foms.services.orders.drawing_transfer_plan as old_plan
from db import db_session
from foms.services.orders import remake_service
from foms.services.production import order_card_carry, part_steps_sync
from foms.services.production.part_constants import ORDER_CARD_KEY
from models import Order, User
from tests.areas.drawing_fix.both_sides import NOW, BothSides
from tests.areas.drawing_fix.same_call import AT, PEOPLE, UPLOADED, ask, drawing, order_of, person, same, sheets_of
from tests.support.drawing_fix_transfer_seed import key, make_order, manual_key, put_mark
from tests.support.short_ids import short

STAGES = ["DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "COMPLETED"]


@pytest.mark.parametrize("name", PEOPLE)
def test_who_may_send(name: str) -> None:
    """생산 · 시공 단계의 수정본과 고객컨펌 단계의 최종 도면은 도면팀과 관리자만 보낸다."""
    user, team = person(name), name in ("admin", "drawer")
    calls = ("can_fix_production_drawing", "can_upload_final_drawing", "can_send_drawing")
    for stage, status, assigned in itertools.product(STAGES, ("CONFIRMED", "TRANSFERRED", None), ([], [3])):
        sd = sheets_of(stage=stage, drawing_status=status, assignments={"drawing_assignee_user_ids": assigned})
        fix, final, _send = (same(old, new, call, user, order_of(sd, stage)) for call in calls)
        assert fix is (team and stage in ("PRODUCTION", "CONSTRUCTION"))
        assert final is (team and stage == "CONFIRM" and status == "CONFIRMED")
    for call, order in itertools.product(calls, (None, order_of(None), order_of("글"), order_of(None, "CONFIRM"), order_of("글", "CONFIRM"),
                                                order_of(["글"], "CONFIRM"))):
        same(old, new, call, user, order)


@pytest.mark.parametrize("raw", [None, [], [None, "글", {}, {"key": "a"}, {"replace_of": "b"}], [{"key": " a ", "replace_of": " NEW "}, {"key": 3, "replace_of": 4}],
                                 [{"key": "a", "replace_of": "b"}, {"key": "a", "replace_of": "c"}], [" a ", "", 3, "b", "a"], "글", True, {"a": 1}, ("a",)], ids=short)
def test_reading_the_body(raw: Any) -> None:
    """파일마다 고른 도면과 확인한 도면 목록을 같게 읽는다."""
    same(old, new, "collect_picks", raw)
    found = same(old, new, "ack_idents", raw)
    assert found == ({one.strip() for one in raw if isinstance(one, str)} - {""} if isinstance(raw, list) else set())


def test_checks_before_sending() -> None:
    """메모 · 바꿀 도면 · 열린 공장 요청을 이 차례로 본다."""
    files = [drawing("s0"), UPLOADED]
    manual = {"key": "new.pdf", "filename": "new.pdf"}
    asked = {"none": {}, "open": {"requests": [ask()]}, "checked": {"requests": [ask(checked=True)]}}
    for note, sent, target, block in itertools.product((None, "", "  ", "깊이"), ([], [drawing("s0")], [manual, drawing("s1")]),
                                                       (None, "NEW", UPLOADED["key"], "없는 도면", ""), asked):
        picks = {} if target is None else {"new.pdf": target, "딴 파일": "NEW", drawing("s0")["key"]: "NEW"}
        stopped = same(old, new, "precheck", sheets_of(drawing_fix=asked[block]), note=note, new_files=sent, picks=picks,
                       old_files=[*files, None, "글"])
        for shown in ([*files, None, "글"], [drawing("s1")], []):
            kept = same(old, new, "manual_picks", sent, picks, shown)
            assert set(kept) == {one["key"] for one in sent if one["key"] in picks} - {one["key"] for one in shown if isinstance(one, dict)}
        want = "NOTE_REQUIRED" if note != "깊이" else "FACTORY_REQUEST_OPEN" if block == "open" else None
        if note == "깊이" and manual in sent and target in (None, "없는 도면"):
            want = "PICK_TARGET"
        if target != "":  # 빈 이름은 이름 없는 옛 줄이 있을 때만 맞는 것으로 친다
            assert (stopped[0]["data"]["code"] if stopped else None) == want


def test_hand_finished_steps() -> None:
    """손으로 켠 공정 칸과 그때를 같게 읽는다. 때는 시간대를 떼어 적는다."""
    step = {"key": "cut", "at": AT}
    for sd in (None, "글", {}, {"production": None}, {"production": "글"}, {"production": {}}, {"production": {"steps": None}},
               {"production": {"steps": [None, "글", {}, step, {"key": 3}, {**step, "at": None}]}}):
        same(old, new, "_step_rows", sd)
    for raw in (None, "", "깨진 때", AT, "2026-11-24T01:30:00+09:00", "2026-11-24 01:30:00", NOW, 5):
        found = same(old, new, "_naive_utc", raw)
        assert found is None or isinstance(found, tuple) or found.tzinfo is None


@pytest.mark.parametrize("by_name", [None, "", " 박반장 "])
@pytest.mark.parametrize("at", [None, "", AT, "2026-11-24T01:30:00+09:00"])
def test_who_finished_and_when(both: BothSides, team: Any, by_name: Any, at: Any) -> None:
    """풀어 적을 때 완료한 사람과 때는 칸에 적힌 그대로다. 때가 없으면 지금이다. 쥐고 있던 표시 줄은 다시 읽게 한다."""
    oid = make_order(2, steps_done=("cut",))
    put_mark(oid, key(oid, "s1"), "edge", "NEED", sheet_id="s1")
    both.everywhere("expand_hand_step", lambda *args, **told: both.trace.append([told["done_by_name"], str(told["done_at"])]) or ["쓴 줄"])

    def run(module: Any, load: Any) -> Any:
        """한쪽을 돌린다."""
        db = db_session()
        order = db.get(Order, oid)
        sd = copy.deepcopy(order.structured_data)
        sd["production"]["steps"][0].update(by_name=by_name, at=at)
        marks = load(db, oid)
        return module.expand_hand_parts(db, order, sd, marks, new_keys=set(), user=None), [inspect(row).expired for row in marks]

    seen = both.compare(lambda: run(old, old.load_marks), lambda: run(new, new_reads.load_marks))
    want = {AT: "2026-11-25 05:10:00", "2026-11-24T01:30:00+09:00": "2026-11-23 16:30:00"}.get(at, str(NOW))
    assert [(by_name or "").strip(), want] in seen["trace"] and seen["answer"] == [["cut"], [True]]


def _send(both: BothSides, who: int, oid: int, sent: list[dict[str, Any]], picks: dict[str, str], *, read_first: bool = True,
          acked: Any = "모두") -> dict[str, Any]:
    """전달이 하는 차례대로 자리를 잡고, 확인을 받고, 적는다. ``acked`` 가 ``모두`` 이면 물어본 도면을 다 확인한 것이다."""
    def run(module: Any, plans: Any, load: Any) -> Any:
        """한쪽을 돌린다."""
        db = db_session()
        order, user = db.get(Order, oid), db.get(User, who)
        sd = copy.deepcopy(order.structured_data)
        files = copy.deepcopy(sd["drawing_current_files"])
        plan = plans.plan_transfer_files(files, sent, sd, drawing_status="CONFIRMED", hotfix=True, mode="APPEND", replace_target_keys=[],
                                         is_retransfer=False, picks=module.manual_picks(sent, picks, files))
        assert not plan.error, plan.error
        everything = {f"sheet:s{no}" for no in range(5)} | {f"file:{one['key']}" for one in files}
        stopped, marks = module.worked_refusal(db, order, sd, plan, files, acked=everything if acked == "모두" else acked, ack_order_made=acked == "모두")
        if stopped:
            return stopped, marks is not None
        sd["drawing_current_files"] = plan.updated_files
        result = module.apply_fix_writes(db, order, sd, plan=plan, old_files=files, picks=picks, marks=marks if read_first else None,
                                         user=user, by_name="홍길동", at_iso=AT)
        order.structured_data = sd
        db.commit()
        return result, marks is not None

    return both.compare(lambda: run(old, old_plan, old.load_marks), lambda: run(new, new_plan, new_reads.load_marks))


@pytest.fixture(autouse=True)
def still_clock(monkeypatch: Any) -> None:
    """옛 자리에서 빌려 쓰는 함수들의 시계도 멈춘다."""
    for module in (remake_service, order_card_carry):
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
    real = part_steps_sync.apply_part_step_changes
    for module in (old, new):
        monkeypatch.setattr(module, "apply_part_step_changes", lambda sd, changes, at_iso: real(sd, changes, at_iso=at_iso and AT))


def _new_sheet(oid: int, name: str) -> dict[str, Any]:
    """그 시트의 새 판."""
    return {"key": key(oid, f"{name}-v2"), "filename": f"{name}-v2.png", "sheet_id": name}


def _fix_table(oid: int) -> dict[str, Any]:
    """시트 하나와 직접 올린 파일이 고치는 중이고, 확인을 마친 공장 요청 둘이 열려 있다."""
    up = f"file:{manual_key(oid, 'up2')}"
    return {"fixing": {"sheet:s1": {"no": 2}, up: {"no": 3}},
            "requests": [ask("a", checked=True), ask("b", ("sheet:s1", "sheet:s0"), (2, 1), checked=True)], "log": []}


def _seed(stage: str = "PRODUCTION", *, count: int = 3, steps: tuple[str, ...] = (), **more: Any) -> int:
    """막힌 도면과 체크한 패킹 줄이 든 주문."""
    oid = make_order(count, stage=stage, manual=(2,), steps_done=steps, extra=more)
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["drawing_fix"] = _fix_table(oid)
    sd["drawing_factory"] = {"sheets": {}, "files": {manual_key(oid, "up2"): 2}}
    sd["shipment"] = {"packing": {"items": [{"key": f"sheet:s{no}", "checked": True, "at": AT, "by_name": "김철수"} for no in range(3)]}}
    order.structured_data = sd
    db_session.commit()
    return oid


@pytest.mark.parametrize("stage", ["PRODUCTION", "CONSTRUCTION"])
@pytest.mark.parametrize("steps", [(), ("cut",), ("cut", "edge")], ids=len)
@pytest.mark.parametrize("sheets", [("s1",), ("s0", "s1"), ("s4",), ()], ids="+".join)
@pytest.mark.parametrize("target", [None, "NEW", "up2", "s0"])
def test_sending_a_fixed_drawing(both: BothSides, team: Any, stage: str, steps: tuple[str, ...], sheets: tuple[str, ...], target: Any) -> None:
    """보낸 도면의 막힘 · 공장 요청 · 패킹 체크만 풀리고, 직접 올린 파일은 고른 도면의 공장을 잇는다."""
    if target == "s0" and "s0" in sheets:
        target = "up2"  # 이미 새 판이 온 도면은 고를 수 없다
    oid = _seed(stage, steps=steps)
    put_mark(oid, key(oid, "s0"), "cut", "DONE", sheet_id="s0")
    sent, picks = [_new_sheet(oid, name) for name in sheets], {}
    if target:
        picks[manual_key(oid, "fresh")] = {"up2": manual_key(oid, "up2"), "s0": key(oid, "s0")}.get(target, target)
        sent.append({"key": manual_key(oid, "fresh"), "filename": "fresh.pdf"})
    result, had_marks = _send(both, team.drawer.id, oid, sent, picks)["answer"]
    assert had_marks is (stage == "PRODUCTION" and (bool({"s0", "s1"} & set(sheets)) or target in ("up2", "s0")))
    assert result["released_numbers"] == [3] * (target == "up2") + [2] * ("s1" in sheets)
    assert ("a" in result["closed_requests"]) is ("s1" in sheets)
    assert ("sheet:s1" in result["packing_released"]) is ("s1" in sheets)
    assert bool(result["expanded_parts"]) is (stage == "PRODUCTION" and "edge" in steps and bool(sent))


@pytest.mark.parametrize("acked", [set(), {"sheet:s0"}, {"sheet:s0", "sheet:s1"}, {"sheet:s2"}], ids=lambda a: "+".join(sorted(a)) or "none")
@pytest.mark.parametrize("stage", ["CONFIRM", "PRODUCTION", "CONSTRUCTION"])
def test_worked_drawing_asks_first(both: BothSides, team: Any, stage: str, acked: set[str]) -> None:
    """작업이 닿은 도면을 하나라도 확인하지 않았으면 막는다. 시공 단계는 이미 만든 주문이라고 막는다."""
    oid = _seed(stage)
    for name in ("s0", "s1"):
        put_mark(oid, key(oid, name), "cut", "DONE" if name == "s0" else "NEED", sheet_id=name)
    seen = _send(both, team.drawer.id, oid, [_new_sheet(oid, "s0"), _new_sheet(oid, "s1")], {}, acked=acked)
    stopped = seen["answer"][0]
    if stage == "CONFIRM" or (stage == "PRODUCTION" and len(acked) == 2):
        assert "released_numbers" in stopped
        return
    assert stopped[1] == 409 and "commit" not in seen["trace"]
    assert stopped[0]["data"]["code"] == ("ORDER_MADE" if stage == "CONSTRUCTION" else "WORKED_DRAWING")
    assert len(stopped[0]["data"]["warnings"]) == (1 if stage == "CONSTRUCTION" or acked == {"sheet:s0"} else 2)


@pytest.mark.parametrize("stage", ["PRODUCTION", "CONSTRUCTION", "CONFIRM"])
@pytest.mark.parametrize("count", [0, 2])
@pytest.mark.parametrize("card", [None, "NEED", "DONE", "NONE"])
@pytest.mark.parametrize("read_first", [True, False])
def test_first_drawings_after_the_order_card(both: BothSides, team: Any, stage: str, count: int, card: Any, read_first: bool) -> None:
    """도면이 없던 주문에 도면이 처음 오거나 주문 카드의 작업이 남아 있으면, 그 작업을 도면마다 옮겨 적는다."""
    oid = _seed(stage, count=count, steps=("edge",))
    if card:
        put_mark(oid, ORDER_CARD_KEY, "cut", card)
    result = _send(both, team.drawer.id, oid, [_new_sheet(oid, "s0"), _new_sheet(oid, "s4")], {}, read_first=read_first)["answer"][0]
    arrived, left = count == 0 and stage != "CONFIRM", card in ("NEED", "DONE")
    assert result["order_card_parts"] == (["cut"] * left + ["edge"] if arrived or left else [])
    assert bool(result["expanded_parts"]) is (stage == "PRODUCTION" and not arrived and not left)


@pytest.mark.parametrize("sheets", [("s0",), ("s0", "s1")], ids=len)
@pytest.mark.parametrize("status", ["DRAWING_FIX", "RECEIVED", "CLOSED"])
@pytest.mark.parametrize("whole", [False, True])
def test_remake_goes_back_to_the_factory(both: BothSides, team: Any, sheets: tuple[str, ...], status: str, whole: bool) -> None:
    """재시공 도면은 막힌 것이 다 풀렸을 때만 공장으로 넘어간다."""
    cycle = {"cycle_id": "c1", "status": status, "transitions": []}
    oid = _seed(remake={"current_cycle_id": "c1", "cycles": [cycle]}, **({"drawing_status": "RETURNED"} if whole else {}))
    sent = [*(_new_sheet(oid, name) for name in sheets), {"key": manual_key(oid, "fresh"), "filename": "fresh.pdf"}]
    seen = _send(both, team.drawer.id, oid, sent, {manual_key(oid, "fresh"): manual_key(oid, "up2")})
    goes = status == "DRAWING_FIX" and len(sheets) == 2 and not whole
    assert seen["answer"][0]["remake_to_factory"] is goes
    assert (seen["tables"]["orders"][0]["remake_status"] == "TO_FACTORY") is goes
