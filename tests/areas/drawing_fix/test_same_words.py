"""공장별 장 수 · 도면마다의 작업 진행 · 확인 창 글을 옛것과 새것에 똑같이 만들게 해 견준다."""

from __future__ import annotations

import itertools
import random
from typing import Any

import pytest

import foms.areas.drawing_fix.service.factory_view as new_view
import foms.areas.drawing_fix.service.marks as new_marks
import foms.areas.drawing_fix.service.progress as new_progress
import foms.services.drawing_fix_progress as old_progress
import foms.services.orders.drawing_factory_view as old_view
import foms.services.orders.drawing_fix_marks as old_marks
from models import ProductionPartMark
from tests.areas.drawing_fix.same_call import AT, ORDER_ID, ask, same, sheets_of

STAGES = [None, "", "없는 단계", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "COMPLETED"]


@pytest.mark.parametrize("stage", STAGES)
def test_factory_choice(stage: Any) -> None:
    """공장은 생산 단계까지만 옮긴다. 고를 수도 없고 2공장 도면도 없으면 아무것도 보이지 않는다."""
    can_move = same(old_view, new_view, "can_move_stage", stage)
    assert can_move is (stage not in ("CONSTRUCTION", "COMPLETED"))
    for can_set, second in itertools.product((True, False, None, 1), ((), ("s1",), ("s0", "s1"), ("gone",))):
        listed = sheets_of(second=second, drawing_wizard={"sheets": [{"id": "gone"}]})
        for sd in (sheets_of(second=second), listed, None, {}):
            shown = same(old_view, new_view, "wizard_factory_view", sd, can_set=can_set, stage=stage)
            same(old_view, new_view, "workbench_factory_view", sd, order_id=ORDER_ID, can_set=can_set, stage=stage)
            has_second = bool(sd and second) and (second != ("gone",) or sd is listed)
            assert (shown is not None) is (bool(can_set and can_move) or has_second)


def test_only_an_uploaded_file_in_the_second_factory() -> None:
    """직접 올린 파일만 2공장이면 마법사에는 안 보이고 작업실에는 보인다."""
    sd = sheets_of(second=())
    sd["drawing_factory"]["files"] = {sd["drawing_current_files"][2]["key"]: 2}
    options = {"can_set": False, "stage": "PRODUCTION"}
    assert same(old_view, new_view, "wizard_factory_view", sd, **options) is None
    assert same(old_view, new_view, "workbench_factory_view", sd, order_id=str(ORDER_ID), **options)["split_text"]


def test_sheet_counts() -> None:
    """공장별 장 수를 적은 글이 같다. 2공장 도면이 없으면 빈 글이다."""
    for second in ((), ("s0",), ("s0", "s1"), ("gone",)):
        text = same(old_view, new_view, "split_text", sheets_of(second=second))
        assert bool(text) is (second not in ((), ("gone",)))
    all_second = sheets_of(second=("s0", "s1"))
    all_second["drawing_current_files"].pop()
    assert "1공장" not in same(old_view, new_view, "split_text", all_second)
    by_sheet = {"s1": 2, "s2": 2}
    for count in range(4):
        for names in itertools.product(("s0", "s1", "", None), repeat=count):
            text = same(old_view, new_view, "pending_split_text", [{"sheet_id": name} for name in names], by_sheet)
            assert bool(text) is ("s1" in names)
    assert same(old_view, new_view, "pending_split_text", [{}, {"sheet_id": "s2"}], by_sheet).startswith("보낼 도면 2장")


HOLDERS = [None, [], [{"uid": 1, "name": "홍길동", "at": AT}], [{"uid": 1, "name": "홍길동"}, {"uid": 2, "name": "김철수"}, {"uid": 3, "name": "이영희"}],
           [{"uid": 1, "name": "홍길동", "done_at": AT, "done_uid": 2, "done_name": "김철수"}], [{"uid": None, "name": "홍길동"}]]


def _marks(rnd: random.Random, sd: dict[str, Any]) -> list[ProductionPartMark]:
    """도면과 파트마다 되는대로 지어낸 작업 표시."""
    rows = []
    for entry, part in itertools.product(sd["drawing_current_files"], ("cut", "edge", "assemble", "inspect")):
        if rnd.random() < 0.3:
            picked, done = rnd.choice([None, "", " ", "홍길동"]), rnd.choice([None, "", "김철수"])
            rows.append(ProductionPartMark(
                order_id=ORDER_ID, drawing_key=entry["key"], sheet_id=entry.get("sheet_id"), part=part,
                state=rnd.choice(["NONE", "NEED", "BASIC", "DONE"]), picked_by_name=picked, picked_by_user_id=rnd.choice([None, 1]),
                done_by_name=done, done_by_user_id=rnd.choice([None, 2]), holders=rnd.choice(HOLDERS)))
    return rows


ASKED = [None, "글", {"requests": None}, {"requests": [None, ask(), ask("b", state="done")]},
         {"requests": [ask("a", ("sheet:s0", "sheet:s1"), (1, 2), resolved=["sheet:s0"]), ask("b", **{"from": None, "checked": True})]},
         {"fixing": {"sheet:s0": {"no": 1}}, "requests": [ask(targets=("sheet:s0",))]}]


def test_progress_of_each_drawing() -> None:
    """되는대로 지어낸 작업 표시 1,500벌에서 도면마다의 진행과 보내기 전 경고가 같다."""
    rnd, seen = random.Random(19), set()
    for _ in range(1500):
        steps = [None, *({"key": key, "done": rnd.random() < 0.3, "by_name": rnd.choice([None, "이영희"])} for key in ("cut", "edge", "assemble"))]
        fix = rnd.choice(ASKED)
        sd = sheets_of(stage=rnd.choice(["PRODUCTION", "PRODUCTION", "CONSTRUCTION", "CONFIRM"]), drawing_status=rnd.choice(["CONFIRMED", "RETURNED"]),
                       production=rnd.choice([None, {"steps": steps}, {"steps": steps}]), **({} if fix is None else {"drawing_fix": fix}))
        rows, entries = _marks(rnd, sd), sd["drawing_current_files"]
        warnings = _both_progress(sd, rows, entries)
        seen.update(info["state"] for one in warnings for info in one["parts"].values())
        seen.update("요청" for one in warnings if one["requests"])
    assert seen == {"done", "basic", "working", "none", "요청"}


def _both_progress(sd: dict[str, Any], rows: list[ProductionPartMark], entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """진행과 경고를 두 쪽에 물어 견주고 진행을 돌려준다. 표시 줄은 물건 그대로 넘기므로 답만 견준다."""
    changed = list(enumerate(entries, 1))
    want, got = (module.worked_warnings(sd, rows, changed) for module in (old_progress, new_progress))
    assert repr(got) == repr(want)
    want, got = (module.drawings_progress(sd, rows, entries) for module in (old_progress, new_progress))
    assert repr(got) == repr(want)
    return want


def test_warning_sentence() -> None:
    """경고 글은 끝난 것이 있으면 그것을, 없으면 작업하는 사람을 말한다. 작업이 닿지 않았으면 빈 글이다."""
    for no, states in itertools.product((1, 2, 10), itertools.product(("done", "basic", "working", "none"), repeat=2)):
        for name in ("", "홍길동", "김철수 · 이영희"):
            parts = {part: {"state": state, "name": name} for part, state in zip(("cut", "edge"), states)}
            for people in (None, {}, {"cut": []}, {"cut": ["홍길동"], "edge": ["홍길동", "김철수", "이영희"]}):
                text = same(old_progress, new_progress, "worked_sentence", no, parts, people)
                assert bool(text) is (set(states) != {"none"})
            same(old_progress, new_progress, "progress_line", no, parts)


def test_already_made_warning() -> None:
    """이미 만든 주문을 고칠 때의 경고가 같다."""
    assert same(old_progress, new_progress, "order_made_warning")[0]["order_made"] is True


@pytest.mark.parametrize("numbers", [[no] for no in range(11)] + [[1, 2], [2, 3], []], ids=str)
def test_confirm_window_words(numbers: list[int]) -> None:
    """확인 창 글과 숫자 뒤 토씨가 같다. 고른 도면이 없으면 똑같이 멈춘다."""
    for starting in (True, False):
        text = same(old_marks, new_marks, "confirm_text", numbers, starting=starting)
        assert ("멈춤" in text) is (not numbers)


def test_left_by_the_same_stage_move() -> None:
    """그 줄이 지금 단계로 옮길 때 함께 남은 것인지 가린다."""
    payloads = [None, "글", {}, *({"via": via, "to": to} for via in (None, "stage_exit", "x") for to in (None, "", "CONSTRUCTION", "시공"))]
    found = {(repr(payload), stage) for payload in payloads for stage in (None, "", "CONSTRUCTION", "시공", "CONFIRM")
             if same(old_marks, new_marks, "written_by_current_stage_move", payload, stage)}
    assert found and all("'stage_exit', 'to': 'CONSTRUCTION'" in payload for payload, _stage in found)
    assert all(stage in ("CONSTRUCTION", "시공") for _payload, stage in found)


@pytest.mark.parametrize("start", ["PRODUCTION", "생산", "CONFIRM", None])
@pytest.mark.parametrize("to", ["PRODUCTION", "CONSTRUCTION", "고객컨펌", None])
def test_clearing_marks(start: Any, to: Any) -> None:
    """생산에서 나갈 때만 고치는 중 표시를 지운다. 지울 것이 없으면 아무것도 쓰지 않는다."""
    fixing = {"sheet:s1": {"no": 9, "by_name": "홍길동", "at": AT}, "sheet:gone": {"no": 4}, "sheet:odd": "글"}
    for table in (None, {}, {"fixing": {}}, {"fixing": fixing}, {"fixing": fixing, "log": ["글", *([{"act": "start"}] * 50)]}):
        rows = same(old_marks, new_marks, "clear_fixing_on_stage_exit", sheets_of(drawing_fix=table), from_stage=start, to_stage=to,
                    by_name="홍길동", at=AT)
        leaves = start in ("PRODUCTION", "생산") and to != "PRODUCTION"
        assert [row["no"] for row in rows] == ([2, 4, None] if leaves and table and table["fixing"] else [])
