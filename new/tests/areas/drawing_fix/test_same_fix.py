"""[수정 시작] · [수정 취소] · [요청 반려] · [반영 완료]를 옛 주소와 새 주소에 똑같이 시켜 견준다."""

from __future__ import annotations

import json
from typing import Any

import pytest
from sqlalchemy.exc import SQLAlchemyError

import foms.api.drawing.erp_orders_drawing_fix as old
import foms.areas.drawing_fix.routes.fix as new
from db import db_session
from foms.services.orders.revision import RevisionError, execute_single_order_write
from models import Order, User
from tests.areas.drawing_fix.both_sides import BothSides, change_order, names_in
from tests.support.drawing_fix_transfer_seed import key, make_order, make_user, put_mark
from tests.support.short_ids import short

FIXING = {"no": 2, "by_user_id": None, "by_name": "김도면", "at": "2026-11-25T05:10:00Z"}
PEOPLE = ["nobody", "drawer", "other", "sales", "admin", "viewer", "maker"]


def _who(team: Any, name: str) -> int | None:
    """시험에 나오는 사람의 번호. ``nobody`` 는 로그인하지 않은 것이다."""
    if name == "nobody":
        return None
    if name == "viewer":
        return make_user("보기만", team="DRAWING", role="VIEWER").id
    if name == "maker":
        return make_user("박반장", team="PRODUCTION", role="MANAGER").id
    return getattr(team, name).id


def _request(rid: str = "fr_a1", **more: Any) -> dict[str, Any]:
    """공장이 보낸 고침 요청 한 줄."""
    return {"id": rid, "from": "factory", "targets": ["sheet:s1"], "numbers": [2], "note": "상판 깊이가 달라요", "photos": [],
            "factory": 1, "by_user_id": None, "by_name": "김재단", "at": "2026-11-25T05:10:00Z", "state": "open",
            "checked": False, "checked_by_name": None, "checked_at": None, "resolved": [], "done_at": None,
            "rejected_by_name": None, "rejected_at": None, "reject_note": None, **more}


def _order(stage: str = "PRODUCTION", *, fixing: Any = None, requests: Any = None, **columns: Any) -> int:
    """고치는 중 표시와 공장 요청이 든 주문."""
    table = {"requests": requests if requests is not None else [], "log": [], **({"fixing": fixing} if fixing is not None else {})}
    oid = make_order(3, stage=stage, manual=(2,), extra={"drawing_fix": table})
    change_order(oid, **columns)
    return oid


def _press(both: BothSides, action: str, who: int | None, order_id: int, *bodies: Any, rid: str = "fr_a1",
           **send: Any) -> dict[str, Any]:
    """``action`` 단추를 몸마다 한 번씩 누른다."""
    name = f"api_drawing_fix_{action}"
    args = (order_id, rid) if action.startswith("request_") else (order_id,)
    sends = [{"method": "POST", "json": body} for body in bodies] or [{"method": "POST", **send}]
    return both.views(getattr(old, name), getattr(new, name), who, sends, *args)


@pytest.mark.parametrize("action", ["start", "stop", "request_reject", "request_check"])
@pytest.mark.parametrize("person", PEOPLE)
def test_who_may_press(both: BothSides, team: Any, person: str, action: str) -> None:
    """사람마다 되고 안 되는 것과 그때 남는 것이 같다. 안 되는 사람은 아무것도 바꾸지 못한다."""
    fixing = {} if action == "start" else {"sheet:s1": FIXING}
    oid = _order(fixing=fixing, requests=[_request()])
    body = {"targets": [{"sheet_id": "s1"}], "note": "도면대로 해 주세요", "checked": True}
    seen = _press(both, action, _who(team, person), oid, body)
    status, answer, _cache = seen["answer"][0]
    assert status == {"nobody": 401, "sales": 403, "viewer": 403, "maker": 403}.get(person, 200)
    assert ("commit" in seen["trace"]) is answer["success"]
    assert bool(seen["tables"]["order_events"]) is bool(seen["tables"]["security_logs"]) is answer["success"]


@pytest.mark.parametrize("action", ["start", "stop", "request_reject", "request_check"])
@pytest.mark.parametrize("change", [{"status": "DELETED"}, {"deleted_at": True}, {"is_erp_order": False}, {"missing": True}])
def test_order_that_is_not_there(both: BothSides, team: Any, action: str, change: dict[str, Any]) -> None:
    """없거나 지웠거나 ERP 주문이 아니면 404 다."""
    from tests.areas.drawing_fix.both_sides import NOW

    columns = {name: NOW if name == "deleted_at" else value for name, value in change.items() if name != "missing"}
    oid = _order(fixing={"sheet:s1": FIXING}, requests=[_request()], **columns)
    body = {"targets": [{"sheet_id": "s0"}], "note": "사유", "checked": True}
    seen = _press(both, action, team.drawer.id, oid + 50 if "missing" in change else oid, body)
    assert seen["answer"][0][0] == 404
    assert names_in(seen) == ["lock_order_row", "rollback"]


@pytest.mark.parametrize("action", ["start", "stop", "request_reject", "request_check"])
@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "COMPLETED"])
def test_stage(both: BothSides, team: Any, action: str, stage: str) -> None:
    """단계마다 되고 안 되는 것이 같다."""
    oid = _order(stage, fixing={"sheet:s1": FIXING}, requests=[_request()])
    _press(both, action, team.other.id, oid, {"targets": [{"sheet_id": "s1"}, {"sheet_id": "s0"}], "note": "사유", "checked": True})


BODIES = [
    {"targets": [{"sheet_id": "s1"}]}, {"targets": [{"sheet_id": "s2"}, {"sheet_id": "s0"}]}, {"targets": [{"sheet_id": "없음"}]},
    {"targets": []}, {"targets": "s1"}, {"targets": [None]}, {"targets": [{"sheet_id": "s0"}] * 101}, {}, [], [1], "글", 3,
    {"targets": [{"sheet_id": "s0"}, {"sheet_id": "s0"}, {"sheet_id": "s1"}]}, {"targets": [{"key": " 자리 "}]},
]


@pytest.mark.parametrize("action", ["start", "stop"])
@pytest.mark.parametrize("body", BODIES, ids=short)
def test_picked_drawings(both: BothSides, team: Any, action: str, body: Any) -> None:
    """고른 도면이 맞든 틀리든 같다. 두 번 눌러도 한 번만 쓴다."""
    seen = _press(both, action, team.drawer.id, _order(fixing={"sheet:s1": FIXING}), body, body)
    assert len(seen["answer"]) == 2 and len(seen["tables"]["order_events"]) <= 1


@pytest.mark.parametrize("action", ["start", "stop", "request_reject", "request_check"])
def test_body_that_is_not_json(both: BothSides, team: Any, action: str) -> None:
    """몸이 없거나 깨졌을 때도 같다."""
    oid = _order(fixing={"sheet:s1": FIXING}, requests=[_request(checked=True)])
    _press(both, action, team.drawer.id, oid, data="{깨짐", content_type="application/json")


def test_start_by_file_key_and_working_people_hear(both: BothSides, team: Any) -> None:
    """파일 이름으로 골라도 같고, 그 도면을 작업하던 사람에게 가는 알람도 같다."""
    oid = _order()
    put_mark(oid, key(oid, "s1"), "cut", "NEED", sheet_id="s1")
    db_session.query(User).filter_by(team="PRODUCTION").update({"production_parts": ["cut"], "production_part": "cut"})
    db_session.commit()
    seen = _press(both, "start", team.drawer.id, oid, {"targets": [{"key": key(oid, "s1")}]})
    assert seen["answer"][0][1]["data"]["fixing"][0]["no"] == 2
    order = names_in(seen)
    assert order.index("note") < order.index("commit") < order.index("flush") < order.index("invalidate_order_dashboard_families")
    assert "emit_erp_notification_to_users" in order and seen["tables"]["notifications"]


@pytest.mark.parametrize("action", ["start", "stop", "request_reject", "request_check"])
@pytest.mark.parametrize("error", [SQLAlchemyError("끊김"), RevisionError("어긋남"), RuntimeError("뜻밖"), LookupError("없음")], ids=repr)
def test_save_that_breaks(both: BothSides, team: Any, action: str, error: Exception) -> None:
    """저장하다 넘어지면 되감고 같은 답을 한다. 모르는 예외는 그대로 올라간다."""
    oid = _order(fixing={"sheet:s1": FIXING}, requests=[_request(by_user_id=team.sales.id)])
    both.broken("execute_single_order_write", error)
    target = "s0" if action == "start" else "s1"
    seen = _press(both, action, team.drawer.id, oid, {"targets": [{"sheet_id": target}], "note": "사유", "checked": True})
    assert "commit" not in seen["trace"] and not seen["tables"]["order_events"]


@pytest.mark.parametrize("action", ["start", "stop", "request_reject", "request_check"])
def test_only_the_copy_is_changed(both: BothSides, team: Any, action: str) -> None:
    """저장을 맡기는 순간까지 읽은 주문은 그대로다. 고친 것은 사본에만 있다."""
    oid = _order(fixing={"sheet:s1": FIXING}, requests=[_request(by_user_id=team.sales.id)])
    stored = json.dumps(db_session.get(Order, oid).structured_data, sort_keys=True)
    seen_at_save: list[str] = []

    def save(db: Any, **kwargs: Any) -> Any:
        """저장하기 바로 앞의 주문을 적어 두고 진짜로 저장한다."""
        seen_at_save.append(json.dumps(db.get(Order, oid).structured_data, sort_keys=True))
        return execute_single_order_write(db, **kwargs)

    both.everywhere("execute_single_order_write", save)
    target = "s0" if action == "start" else "s1"
    seen = _press(both, action, team.drawer.id, oid, {"targets": [{"sheet_id": target}], "note": "사유", "checked": True})
    assert "commit" in seen["trace"]
    assert seen_at_save == [stored, stored]


@pytest.mark.parametrize("action", ["start", "stop", "request_reject", "request_check"])
def test_commit_that_breaks(both: BothSides, team: Any, action: str) -> None:
    """커밋하다 넘어지면 500 이고, 알림도 캐시 비우기도 없다."""
    oid = _order(fixing={"sheet:s1": FIXING}, requests=[_request(by_user_id=team.sales.id)])
    both.fail_commit = True
    target = "s0" if action == "start" else "s1"
    seen = _press(both, action, team.drawer.id, oid, {"targets": [{"sheet_id": target}], "note": "사유", "checked": True})
    assert seen["answer"][0][:2] == [500, {"success": False, "data": {"code": "SAVE_FAILED"}, "error": old._SAVE_FAILED}]
    assert not {"flush", "emit_erp_notification_to_users", "invalidate_order_dashboard_families"} & set(names_in(seen))


@pytest.mark.parametrize("action", ["request_reject", "request_check"])
@pytest.mark.parametrize("state", ["open", "done", "rejected", "이상함"])
@pytest.mark.parametrize("checked", [True, False])
def test_request_state(both: BothSides, team: Any, action: str, state: str, checked: bool) -> None:
    """요청이 열렸든 닫혔든, 이미 표시했든 아니든 같다. 거듭 눌러도 한 번만 쓴다."""
    oid = _order(requests=[_request("fr_b2", targets=["sheet:s0"]), _request(state=state, checked=checked)])
    bodies = [{"note": " 사유 ", "checked": True}, {"note": "사유", "checked": True}, {"note": "다시", "checked": False}]
    _press(both, action, team.other.id, oid, *bodies)


@pytest.mark.parametrize("body", [{"note": "  "}, {}, {"note": 3}, {"note": None}, ["사유"], {"note": "가" * 3000}, {"checked": "true"}], ids=short)
@pytest.mark.parametrize("rid", ["fr_a1", "없는 요청"])
def test_request_body(both: BothSides, team: Any, body: Any, rid: str) -> None:
    """사유가 비었거나 없는 요청이면 같은 글로 막는다."""
    for action in ("request_reject", "request_check"):
        _press(both, action, team.drawer.id, _order(requests=[_request()]), body, rid=rid)


@pytest.mark.parametrize("asker", ["sales", "off", "self", "gone", "none", "true", "text"])
def test_who_hears_the_reject(both: BothSides, team: Any, asker: str) -> None:
    """반려 알림은 요청한 사람에게만 간다. 본인이거나 계정이 없거나 꺼졌으면 가지 않는다."""
    off = make_user("쉬는이", team="PRODUCTION")
    db_session.get(User, off.id).is_active = False
    db_session.commit()
    uid = {"sales": team.sales.id, "off": off.id, "self": team.drawer.id, "gone": 987, "none": None, "true": True, "text": "3"}[asker]
    seen = _press(both, "request_reject", team.drawer.id, _order(requests=[_request(by_user_id=uid)]), {"note": "도면대로"})
    told = [step for step in seen["trace"] if step[0] == "enqueue_push_for_notification"]
    rejected = [row for row in seen["tables"]["notifications"] if row["title"] == old.REJECTED_TITLE]
    assert len(rejected) == (asker == "sales")
    if asker == "sales":
        order = names_in(seen)
        assert told and "invalidate_badge_cache_for_user_ids" in order
        assert order.index("commit") < order.index("enqueue_push_for_notification")
        assert order[-1] == "invalidate_order_dashboard_families" and rejected[0]["target_user_id"] == uid
