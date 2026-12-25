"""단계가 나갈 때 표시 지우기 · 쓸 칸 만들기 · 손으로 끝낸 파트 풀어 적기를 옛것과 새것에 똑같이 시켜 견준다."""

from __future__ import annotations

import copy
import random
from typing import Any

import pytest

import foms.areas.drawing_fix.queries.transfer as new_reads
import foms.areas.drawing_fix.service.marks as new_marks
import foms.areas.drawing_fix.service.requests as new_requests
import foms.areas.drawing_fix.service.transfer as new_transfer
import foms.services.orders.drawing_fix_marks as old_marks
import foms.services.orders.drawing_fix_requests as old_requests
import foms.services.orders.drawing_fix_transfer as old_transfer
from db import db_session
from models import Order, OrderEvent, User
from tests.areas.drawing_fix.both_sides import BothSides
from tests.support.drawing_fix_transfer_seed import key, make_order, put_mark
from tests.support.drawing_new_names import in_code

FIXING = {"sheet:s1": {"no": 2, "by_user_id": 1, "by_name": "김도면", "at": "2026-11-25T05:10:00Z"}}
OPEN = {"id": "fr_a1", "targets": ["sheet:s0"], "numbers": [1], "note": "깊이", "state": "open", "resolved": []}


@pytest.mark.parametrize(("table", "empty"), [("requests", []), ("fixing", {})])
def test_writable_table(table: str, empty: Any) -> None:
    """칸이 없거나 엉뚱한 값이어도 같은 칸을 만들고, 받은 칸에 쓴 것이 주문에 그대로 남는다."""
    old, new = {"requests": (old_requests, new_requests), "fixing": (old_marks, new_marks)}[table]
    rnd = random.Random(19)
    inner = [None, [], {}, "글", 0, 3, [OPEN], FIXING, [None, OPEN], ["글"]]
    for _ in range(2000):
        whole = rnd.choice([None, [], "글", 3, {name: rnd.choice(inner) for name in ("fixing", "requests", "log", "etc") if rnd.random() < 0.6}])
        base = {"먼저": 1, **({"drawing_fix": whole} if rnd.random() < 0.9 else {}), "나중": 2}
        seen = []
        for module in (old, new):
            sd = copy.deepcopy(base)
            before = sd.get("drawing_fix")
            got = in_code(module, "_table")(sd)
            got[table].append("새 줄") if isinstance(empty, list) else got[table].update(새="줄")
            seen.append((repr(sd), repr(got), repr(before), got is sd["drawing_fix"], got is before))
        assert seen[0] == seen[1], base


@pytest.mark.parametrize("who", ["drawer", "text", "gone", "none", "odd"])
@pytest.mark.parametrize("name", [None, "", "적어 준 이름"])
@pytest.mark.parametrize("fix", [{"fixing": FIXING, "requests": [OPEN]}, {"fixing": FIXING}, {"requests": [OPEN]}, {}], ids=lambda f: "+".join(f) or "none")
def test_leaving_production(both: BothSides, team: Any, monkeypatch: Any, who: str, name: str | None, fix: dict[str, Any]) -> None:
    """생산에서 나가면 표시를 지우고 요청을 닫는다. 이름을 안 주면 그 사람을 찾아 적는다."""
    oid = make_order(3, extra={"drawing_fix": {"log": [], **fix}})
    user_id = {"drawer": team.drawer.id, "text": str(team.drawer.id), "gone": 987, "none": None, "odd": "x1"}[who]
    monkeypatch.setattr(old_marks, "STAGE_WRITE_HOOKS", old_marks.STAGE_WRITE_HOOKS)
    old_marks.STAGE_WRITE_HOOKS.append(lambda *args, **kw: both.trace.append(["hook", args[1], kw]))

    def run(module: Any, start: str, to: str, at: str | None) -> Any:
        db = db_session()
        sd = copy.deepcopy(db.get(Order, oid).structured_data)
        rows = module.release_on_stage_exit(db, oid, sd, from_stage=start, to_stage=to, user_id=user_id, at=at, by_name=name)
        db.commit()
        return rows, sd

    try:
        for start, to, at in (("PRODUCTION", "CONSTRUCTION", None), ("생산", "CONFIRM", "2026-11-28T00:00:00Z"),
                              ("PRODUCTION", "PRODUCTION", None), ("CONFIRM", "PRODUCTION", None)):
            events = len(db_session.query(OrderEvent).all())
            seen = both.compare(lambda: run(old_marks, start, to, at), lambda: run(new_marks, start, to, at))
            assert [step[0] for step in seen["trace"]].count("hook") == 1
            assert len(seen["tables"]["order_events"]) - events == ("fixing" in fix and to != "PRODUCTION")
            if seen["tables"]["order_events"] and who == "text" and name is None:
                assert seen["tables"]["order_events"][0]["payload"]["by_name"] == "김도면"
    finally:
        old_marks.STAGE_WRITE_HOOKS.pop()


@pytest.mark.parametrize("fixed", [("s0",), ("s0", "s1", "s2"), ()], ids=len)
@pytest.mark.parametrize("steps", [("cut", "inspect"), ("cut",), ()], ids=len)
@pytest.mark.parametrize("mark", [None, "NEED", "DONE"])
def test_hand_checked_parts(both: BothSides, team: Any, fixed: tuple[str, ...], steps: tuple[str, ...], mark: str | None) -> None:
    """손으로 끝낸 파트를 장마다 풀어 적는다. 모든 장을 고쳤으면 칸을 끄고 그 기록을 남긴다."""
    oid = make_order(3, steps_done=steps, step_by="박반장")
    if mark:
        put_mark(oid, key(oid, "s1"), "cut", mark, sheet_id="s1")

    def run(module: Any, load: Any) -> Any:
        db = db_session()
        order = db.get(Order, oid)
        sd = copy.deepcopy(order.structured_data)
        user = db.get(User, team.drawer.id)
        done = module.expand_hand_parts(db, order, sd, load(db, oid), new_keys={key(oid, name) for name in fixed}, user=user)
        for step in sd["production"]["steps"]:
            step["at"] = bool(step.get("at"))  # 칸을 끈 때는 실제 시계로 찍힌다
        db.commit()
        return done, sd

    seen = both.compare(lambda: run(old_transfer, old_transfer.load_marks), lambda: run(new_transfer, new_reads.load_marks))
    if len(fixed) == 3 and steps == ("cut", "inspect") and not mark:
        assert len(seen["tables"]["order_events"]) == 2
