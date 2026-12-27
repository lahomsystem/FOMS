"""도면마다 공장 고르기와 바로 반영할 때 함께 고르는 공장을 옛것과 새것에 똑같이 시켜 견준다."""

from __future__ import annotations

import copy
import random
from typing import Any, Callable

import pytest
from sqlalchemy.exc import SQLAlchemyError

import foms.api.drawing.erp_orders_sheet_factory as old
import foms.areas.drawing_fix.routes.sheet_factory as new_routes
import foms.areas.drawing_fix.service.hotfix_factory as new_hotfix
import foms.areas.drawing_fix.service.sheet_factory as new
import foms.services.orders.drawing_hotfix_factory as old_hotfix
from db import db_session
from foms.services.orders.drawing_factory import apply_factory_changes
from foms.services.orders.revision import RevisionError
from models import Order, User
from tests.areas.drawing_fix.both_sides import NOW, BothSides, change_order, names_in
from tests.support.drawing_fix_transfer_seed import key, make_order, make_user, manual_key, put_mark
from tests.support.drawing_new_names import in_code

S1_TO_2 = [{"sheet_id": "s1", "factory": 2}]


def _order(stage: str = "PRODUCTION", *, sheets: dict[str, int] | None = None, files: dict[str, int] | None = None,
           **more: Any) -> int:
    """몇 장이 이미 2공장인 주문."""
    oid = make_order(3, stage=stage, manual=(2,), extra={"drawing_factory": {"sheets": sheets or {}, "files": files or {}}, **more})
    change_order(oid)
    return oid


def _press(both: BothSides, who: int | None, oid: int, *bodies: Any, headers: dict[str, str] | None = None) -> dict[str, Any]:
    """몸마다 한 번씩 공장을 고른다."""
    sends = [{"method": "POST", "json": body, "headers": headers} for body in bodies]
    return both.views(old.api_order_sheet_factory, new_routes.api_order_sheet_factory, who, sends, oid)


@pytest.mark.parametrize(("team_code", "role", "status"), [
    (None, None, 401), ("DRAWING", "STAFF", 200), ("DRAWING", "MANAGER", 200), ("CS", "ADMIN", 200), ("DRAWING", "VIEWER", 403),
    ("PRODUCTION", "MANAGER", 403), ("SALES", "STAFF", 403)])
def test_who_may_choose(both: BothSides, team_code: str | None, role: str | None, status: int) -> None:
    """사람마다 되고 안 되는 것이 같고, 막힌 사람은 거절 기록 한 줄만 남긴다."""
    who = make_user("이영희", team=team_code, role=role).id if role else None
    seen = _press(both, who, _order(), {"items": S1_TO_2})
    assert seen["answer"][0][0] == status
    assert len(seen["tables"]["order_events"]) == (status == 200)
    assert [row["action"] for row in seen["tables"]["security_logs"]] == (
        {200: [old.SHEET_FACTORY_EVENT], 403: [old.SHEET_FACTORY_REFUSED], 401: []}[status])


@pytest.mark.parametrize("gate", ["can_set_sheet_factory", "evaluate_policy"])
def test_each_gate_alone_blocks(both: BothSides, team: Any, gate: str) -> None:
    """두 권한 확인은 하나만 막아도 막힌다."""
    from types import SimpleNamespace

    both.everywhere(gate, lambda *args: False if gate == "can_set_sheet_factory" else SimpleNamespace(allowed=False))
    seen = _press(both, team.admin.id, _order(), {"items": S1_TO_2})
    assert seen["answer"][0][0] == 403 and not seen["tables"]["order_events"]


@pytest.mark.parametrize("body", [{}, [], [1], {"items": []}, {"items": "s1"}, {"items": S1_TO_2 * 101}, {"items": [None]},
                                  {"items": [{"sheet_id": "s1", "factory": 3}]}, {"items": [{"factory": 2}]}], ids=lambda b: str(b)[:40])
def test_bad_body(both: BothSides, team: Any, body: Any) -> None:
    """모양이 틀리면 400 이고 주문을 건드리지 않는다. 권한이 없으면 403 이 먼저다."""
    oid = _order()
    assert _press(both, team.drawer.id, oid, body)["answer"][0][0] == 400
    assert _press(both, team.sales.id, oid, body)["answer"][0][0] == 403


def test_only_the_copy_is_changed(both: BothSides, team: Any) -> None:
    """공장을 적은 뒤에도 읽은 주문은 그대로다. 고친 것은 사본에만 있다."""
    oid = _order()
    stored = copy.deepcopy(db_session.get(Order, oid).structured_data)
    kept: list[bool] = []

    def apply(sd: Any, changes: Any, **kwargs: Any) -> None:
        """진짜로 적고, 읽은 주문이 그대로인지 본다."""
        apply_factory_changes(sd, changes, **kwargs)
        kept.append(sd != stored and db_session.get(Order, oid).structured_data == stored)

    both.everywhere("apply_factory_changes", apply)
    assert _press(both, team.drawer.id, oid, {"items": S1_TO_2})["answer"][0][0] == 200
    assert kept == [True, True]


@pytest.mark.parametrize("version", ["0", '"0"', " 7 ", "글", "", "²"])
def test_seen_version(both: BothSides, team: Any, version: str) -> None:
    """화면이 본 버전이 맞든 틀리든, 숫자가 아니든 같다."""
    wsgi = {"HTTP_IF_MATCH": version.encode().decode("latin-1")}
    send = {"method": "POST", "json": {"items": S1_TO_2}, "environ_overrides": wsgi}
    both.views(old.api_order_sheet_factory, new_routes.api_order_sheet_factory, team.drawer.id, [send], _order())


@pytest.mark.parametrize("where", ["body", "header", "both", "long"])
def test_sent_twice(both: BothSides, team: Any, where: str) -> None:
    """같은 중복 막이 번호로 다시 보내면 한 번만 쓰고, 다른 것을 실어 보내면 막는다."""
    idem = {"body": "k1", "both": "k1", "long": "k" * 90}.get(where)
    headers = {"header": {"Idempotency-Key": " h1 "}, "both": {"Idempotency-Key": "h1"}}.get(where)
    body = {"items": S1_TO_2, **({"idempotency_key": idem} if idem else {})}
    other = {**body, "items": [{"sheet_id": "s0", "factory": 2}]}
    seen = _press(both, team.drawer.id, _order(), body, body, other, headers=headers)
    assert [answer[0] for answer in seen["answer"][:2]] == [200, 200] and seen["answer"][2][0] >= 400
    assert seen["answer"][1][1]["data"]["changed"] == [] and len(seen["tables"]["order_events"]) == 1


@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "COMPLETED"])
@pytest.mark.parametrize("confirmed", [None, False, True, 0])
def test_confirm_window(both: BothSides, team: Any, stage: str, confirmed: Any) -> None:
    """확인 창이 필요한지와 단계 막힘이 같다. 확인 물음은 거절 기록을 남기지 않는다."""
    body = {"items": S1_TO_2, **({} if confirmed is None else {"confirmed": confirmed})}
    seen = _press(both, team.drawer.id, _order(stage), body)
    if stage == "PRODUCTION" and confirmed is False:
        assert seen["answer"][0][1]["data"]["code"] == "CONFIRM_REQUIRED" and not seen["tables"]["security_logs"]


def test_choices(both: BothSides, team: Any) -> None:
    """여러 장 · 직접 올린 파일 · 같은 값 · 지금 도면에 없는 장 · 되돌리기가 같다."""
    for items in ([{"sheet_id": "s0", "factory": 2}, {"sheet_id": "s1", "factory": 1}], [{"sheet_id": "s1", "factory": 2}],
                  [{"sheet_id": "없는 장", "factory": 2}], [{"sheet_id": "s0", "factory": 1}, {"sheet_id": "s0", "factory": 2}]):
        _press(both, team.drawer.id, _order(sheets={"s1": 2}), {"items": items})
    oid = _order(sheets={"s1": 2})
    seen = _press(both, team.drawer.id, oid, {"items": [{"key": manual_key(oid, "up2"), "factory": 2}]})
    order = names_in(seen)
    assert order.index("note") < order.index("commit") < order.index("flush") < order.index("invalidate_order_dashboard_families")


@pytest.mark.parametrize("columns", [{"status": "DELETED"}, {"deleted_at": NOW}, {"is_erp_order": False}, {}])
def test_order_that_is_not_there(both: BothSides, team: Any, columns: dict[str, Any]) -> None:
    """지웠거나 ERP 가 아닌 주문, 없는 주문의 답과 거절 기록이 같다."""
    oid = _order()
    change_order(oid, **columns)
    target = oid if columns else oid + 50
    assert _press(both, team.drawer.id, target, {"items": S1_TO_2})["answer"][0][0] == 404
    assert _press(both, team.sales.id, target, {"items": S1_TO_2})["answer"][0][0] == 403


def test_drawing_with_work(both: BothSides, team: Any) -> None:
    """일이 시작된 장은 409 이고 거절 기록 한 줄만 남는다. 기록에 실패해도 답은 같다."""
    oid = _order()
    put_mark(oid, key(oid, "s1"), "cut", "NEED", sheet_id="s1")
    seen = _press(both, team.drawer.id, oid, {"items": S1_TO_2})
    assert seen["answer"][0][0] == 409 and [row["action"] for row in seen["tables"]["security_logs"]] == [old.SHEET_FACTORY_REFUSED]
    both.broken("order_audit_context", RuntimeError("기록 못 함"))
    assert _press(both, team.drawer.id, oid, {"items": S1_TO_2})["answer"][0][0] == 409


@pytest.mark.parametrize("error", [SQLAlchemyError("끊김"), RuntimeError("뜻밖"), RevisionError("어긋남")], ids=repr)
def test_save_that_breaks(both: BothSides, team: Any, error: Exception) -> None:
    """저장하다 넘어지면 되감고 같은 답을 한다."""
    both.broken("execute_order_mutation", error)
    assert _press(both, team.drawer.id, _order(), {"items": S1_TO_2})["answer"][0][0] >= 400


def test_commit_that_breaks(both: BothSides, team: Any) -> None:
    """커밋하다 넘어지면 500 이고 캐시를 비우지 않는다."""
    both.fail_commit = True
    seen = _press(both, team.drawer.id, _order(), {"items": S1_TO_2})
    assert seen["answer"][0][0] == 500 and names_in(seen)[-1] == "log"


def _shape(call: Callable[[Any], Any], raw: Any) -> Any:
    """모양을 확인한 답이나 거절의 모든 칸."""
    raw = copy.deepcopy(raw)
    try:
        return call(raw), raw
    except Exception as stop:  # noqa: BLE001 — 멈추는 것까지 같아야 한다
        return type(stop).__name__, str(stop), {k: v for k, v in vars(stop).items()}, raw


def test_row_shapes() -> None:
    """되는대로 지어낸 줄 3,000 벌의 확인 결과가 두 쪽 모두 같다."""
    rnd = random.Random(19)
    texts = [None, "", " ", "s1", 3, True, "k" * 600, ["s1"]]
    passed = 0
    for _ in range(3000):
        rows = [rnd.choice([None, "글", 5]) if rnd.random() < 0.05 else
                {name: rnd.choice(values) for name, values in (("sheet_id", texts), ("key", texts), ("factory", [1, 2, 1, 2, 1.0, True, "1", 3, None]))
                 if rnd.random() < 0.95} for _ in range(rnd.choice([0, 1, 1, 2, 3, 100, 101]) if rnd.random() < 0.2 else 1)]
        for raw in (rows, None if rnd.random() < 0.1 else tuple(rows) if rnd.random() < 0.1 else rows):
            want = _shape(old._items, {"items": raw})
            assert _shape(new.asked_items, {"items": raw}) == want
            assert _shape(new_hotfix._items, raw) == _shape(old_hotfix._items, raw)
            passed += isinstance(want[0], list)
    assert 300 < passed < 5700


HOTFIX = [None, [], "글", [{"sheet_id": "s1", "factory": 5}], S1_TO_2, [{"sheet_id": "s1", "factory": 1}], [{"sheet_id": "없는 장", "factory": 2}],
          [{"sheet_id": "s0", "factory": 2}, {"sheet_id": "s1", "factory": 2}], S1_TO_2 * 101]


def _hotfix(module: Any, who: int, oid: int, raw: Any) -> Any:
    """바로 반영 전달이 하는 차례대로 확인하고 적는다."""
    db = db_session()
    order, user = db.get(Order, oid), db.get(User, who)
    sd = copy.deepcopy(order.structured_data)
    files = sd["drawing_current_files"]
    fresh = [files[0], {**files[1], "key": key(oid, "s1-v2")}, files[2]]
    stopped, items = module.check_hotfix_factory(db, order, sd, user, raw, updated_files=fresh, old_files=files,
                                                 pairs={key(oid, "s1-v2"): files[1]["key"]})
    if stopped:
        return stopped, items, sd
    sd["drawing_current_files"] = fresh
    rows = module.apply_hotfix_factory(db, order, sd, user, items)
    db.commit()
    return items, rows, sd


@pytest.mark.parametrize("raw", HOTFIX, ids=lambda raw: str(raw)[:40])
@pytest.mark.parametrize("stage", ["PRODUCTION", "CONSTRUCTION", "COMPLETED"])
@pytest.mark.parametrize("person", ["drawer", "sales"])
def test_hotfix(both: BothSides, team: Any, raw: Any, stage: str, person: str) -> None:
    """바로 반영할 때 고른 공장의 확인 · 쓰기 · 기록이 같다."""
    who, oid = getattr(team, person).id, _order(stage, sheets={"s0": 2})
    seen = both.compare(lambda: _hotfix(old_hotfix, who, oid, raw), lambda: _hotfix(new_hotfix, who, oid, raw))
    if person == "sales":
        assert not seen["tables"]["order_events"]


@pytest.mark.parametrize("broken", [None, "order_audit_context"])
def test_hotfix_refusal_is_written_down(both: BothSides, team: Any, broken: str | None) -> None:
    """일이 시작된 장이면 거절 기록 한 줄을 남긴다. 주문이 없거나 기록에 실패해도 멈추지 않는다."""
    oid, who = _order(), team.drawer.id
    put_mark(oid, key(oid, "s1"), "cut", "DONE", sheet_id="s1")
    if broken:
        both.broken(broken, RuntimeError("기록 못 함"))
    seen = both.compare(lambda: _hotfix(old_hotfix, who, oid, S1_TO_2), lambda: _hotfix(new_hotfix, who, oid, S1_TO_2))
    assert seen["answer"][0][1] == 409 and len(seen["tables"]["security_logs"]) == (broken is None)
    for number in (oid, oid + 50):
        both.compare(*(lambda m=m: in_code(m, "_refusal_audit")(db_session(), db_session.get(User, who), number,
                                                    old_hotfix.SheetFactoryRefusal(409, "X", "막힘")) for m in (old_hotfix, new_hotfix)))


@pytest.mark.parametrize("factory", [1, 2])
@pytest.mark.parametrize("before", [None, "sheet", "file", "fresh"])
@pytest.mark.parametrize("pair", ["s0", "up2", "없는 도면", None])
def test_uploaded_file_takes_over_the_factory(both: BothSides, team: Any, factory: int, before: str | None, pair: str | None) -> None:
    """직접 올린 새 파일은 바꾼 옛 도면의 공장에서 옮긴 것으로 친다. 이미 제 공장이 적혀 있으면 그것이 먼저다."""
    oid = _order(sheets={"s0": 2} if before == "sheet" else {})
    fresh = {"key": manual_key(oid, "fresh"), "filename": "fresh.pdf"}
    olds = {"s0": key(oid, "s0"), "up2": manual_key(oid, "up2"), "없는 도면": "없는 도면"}
    written = {"file": {olds["up2"]: 2}, "fresh": {fresh["key"]: 2}}.get(before or "", {})

    def run(module: Any) -> Any:
        """고른 공장이 지금과 다른지 확인만 한다."""
        db = db_session()
        order = db.get(Order, oid)
        sd = copy.deepcopy(order.structured_data)
        sd["drawing_factory"]["files"] = written
        files = sd["drawing_current_files"]
        planned = in_code(module, "_planned_changes")(sd, [{"key": fresh["key"], "factory": factory}], updated_files=[*files[:2], fresh],
                                                      old_files=files, pairs={fresh["key"]: olds[pair]} if pair else {})
        return [vars(change) for change in planned]

    changes = both.compare(lambda: run(old_hotfix), lambda: run(new_hotfix))["answer"]
    now = 2 if before == "fresh" or (before, pair) in (("sheet", "s0"), ("file", "up2")) else 1
    assert [(change["before"], change["after"]) for change in changes] == ([(now, factory)] if now != factory else [])


@pytest.mark.parametrize("press", [1, 2])
def test_order_gone_right_after_saving(both: BothSides, team: Any, press: int) -> None:
    """저장한 바로 뒤에 주문이 사라졌으면 버전 없이 답한다. 다시 보낸 것이라 쓴 것도 없었으면 빈 값이다."""
    from foms.services.production import floor_alarm

    oid, count = _order(), []

    def flush(db: Any) -> None:
        """``press`` 번째로 저장한 뒤 그 주문을 지운다."""
        count.append(1)
        if (len(count) - 1) % press == press - 1:
            db.execute(Order.__table__.delete().where(Order.id == oid))
            db.commit()
            db.expire_all()

    both.patch.setattr(floor_alarm, "flush", flush)
    body = {"items": S1_TO_2, "idempotency_key": "k1"}
    seen = _press(both, team.drawer.id, oid, *[body] * press)
    status, answer, _cache = seen["answer"][-1]
    assert status == 200 and len(count) == press * 2
    assert "mutation_version" not in answer["data"] and bool(answer["data"]) is (press == 1)
