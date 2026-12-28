"""시공 처리 취소가 옛 코드와 새 코드에서 똑같고, 한쪽이 적은 취소 기록을 다른 쪽이 되돌린다.

옛 코드로 누르고 옛 코드로 취소한 결과를 기준으로 답, 모든 표의 줄, 저장과 알림의 차례를 견준다.
"""
from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from datetime import timedelta
from typing import Any

import pytest

import foms.api.cs.as_construction_push as old_push
import foms.areas.construction_work.service.as_room_push as new_push
import foms.areas.construction_work.service.undo as new_undo
import foms.services.construction.undo as old_undo
from db import db_session
from foms.core.clock import get_today_kst
from foms.services.orders import remake_state
from foms.services.orders.order_transition_service import TransitionError
from models import InstallerPayStatement, Order, OrderConstructionAttempt, OrderEvent, User
from tests.domains.test_item_construction_done_api import visit_history  # noqa: F401 - 준비물
from tests.support.construction_undo_press import AS_DONE, FIRST, PRESSES, SECOND, Player, change_order, undo_rows
from tests.support.construction_work_compare import (
    Ask,
    Both,
    ask_about_order,
    installer,
    make_order,
    split_items,
    today,
)
from tests.support.construction_work_paths import patch_target
from tests.support.users import make_user

pytestmark = pytest.mark.usefixtures("visit_history")

KEY = "11111111-2222-4333-8444-555555555555"
Tamper = Callable[[Order, dict[str, Any]], None]


@pytest.fixture
def scene(app: Any, monkeypatch: Any) -> Any:
    """주문 하나와 누르는 사람을 만들고, 할 일을 두 코드에 시켜 똑같은지 확인한다."""
    monkeypatch.setenv("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "1")

    def play(asks: Callable[[Player], list[Ask]], *, codes: tuple[str, str] = ("new", "new"), doc: Any = None,
             status: str = "CONSTRUCTION", who: Any = None, arrange: Any = None, fail_commit: int = 0) -> Both:
        worker = installer()
        shipment = {"construction_workers": [worker.name]}
        order = make_order(status, "CONSTRUCTION", {"shipment": shipment, **(doc or {})})
        player = Player(app, order.id, worker.id, *codes)

        def prepare(patch: Any) -> None:
            player.arrange(patch)
            if arrange:
                arrange(patch)

        return ask_about_order(app, monkeypatch, asks(player), order=order, user=who or worker, arrange=prepare,
                               fail_commit=fail_commit)

    return play


def _undo(player: Player, action: str, tamper: Callable[[], None] = lambda: None, key: Any = None) -> Ask:
    """처리를 누르고, 그사이 생긴 일(`tamper`)을 만든 뒤 취소하는 요청."""
    def body(_doc: dict[str, Any]) -> dict[str, str]:
        undo_id = player.press(*PRESSES[action])
        tamper()
        return {"undo_id": undo_id}

    return Ask("undo", body, key)


def _last(player: Player) -> Ask:
    """맨 뒤에 남은 기록을 취소하는 요청."""
    return Ask("undo", lambda _doc: {"undo_id": undo_rows(player.order_id)[-1]["id"]})


def _code(both: Both) -> Any:
    status, body = both.old.replies[-1]
    return status, body.get("code")


def _notices(both: Both) -> list[str]:
    return [step[0] for step in both.old.steps if isinstance(step, list)]


# ── 서로 되돌리기 ──────────────────────────────────────────
TOLD = {
    "start": [], "visit": [], "fail": [], "as": ["as_room_send"],
    "complete": ["complete_notify_partner", "complete_notify_done", "undo_notify_partner", "undo_notify_done"],
    "as_again": ["complete_notify_partner", "complete_notify_done", "as_room_send"],
}


@pytest.mark.parametrize("codes", [("new", "new"), ("old", "new"), ("new", "old")],
                         ids=["새것끼리", "옛 기록을 새 코드로", "새 기록을 옛 코드로"])
@pytest.mark.parametrize("action", list(PRESSES))
def test_undo_either_way(scene: Any, action: str, codes: tuple[str, str]) -> None:
    doc = split_items(FIRST, SECOND) if action == "visit" else None
    both = scene(lambda player: [_undo(player, action)], codes=codes, doc=doc)
    status, body = both.old.replies[0]
    assert (status, body["data"]["action"]) == (200, action)
    assert _notices(both) == TOLD[action]
    [order] = both.old.rows["orders"]
    left = order["structured_data"]
    assert order["erp_stage_code"] == ("COMPLETED" if action == "as_again" else "CONSTRUCTION")
    assert len(left["construction"]["undo"]) == {"start": 0, "as": 1, "as_again": 3}.get(action, 1)


@pytest.mark.parametrize("codes", [("new", "new"), ("old", "new"), ("new", "old")])
def test_undo_steps_one_by_one(scene: Any, codes: tuple[str, str]) -> None:
    """완료와 시작을 차례로 취소하면 올린 사진이 남고, 다시 시작해도 지워지지 않는다."""
    both = scene(lambda player: [_undo(player, "complete"), _last(player), Ask("start")], codes=codes)
    assert [status for status, _body in both.old.replies] == [200, 200, 200]
    [order] = both.old.rows["orders"]
    assert order["structured_data"]["construction"]["evidence"]["after"] == [9001, 9002]


@pytest.mark.parametrize("codes", [("new", "new"), ("old", "new"), ("new", "old")])
@pytest.mark.parametrize("action", ["complete", "as"])
def test_undo_brings_shipping_state_back(scene: Any, action: str, codes: tuple[str, str]) -> None:
    """출고 상태가 주문 상태에만 적힌 주문은 완료하면 그 값이 사라진다. 취소하면 되살린다."""
    both = scene(lambda player: [_undo(player, action)], codes=codes, status="SHIPPED_PENDING")
    [order] = both.old.rows["orders"]
    assert order["structured_data"]["shipment"]["logistics_status"] == "SHIPPED_PENDING"


@pytest.mark.parametrize("codes", [("new", "new"), ("old", "new"), ("new", "old")])
def test_undo_opens_remake_again(scene: Any, monkeypatch: Any, codes: tuple[str, str]) -> None:
    """재시공까지 마친 완료를 취소하면 재시공 건도 다시 열린다."""
    monkeypatch.setenv(remake_state.FLAG, "true")
    cycle = {"cycle_id": "r1", "no": 1, "status": remake_state.MADE, "item_refs": [],
             "visit": {"date": today(), "workers": ["이영희"]}}
    pressed: list[str] = []

    def look(player: Player) -> None:
        change_order(player.order_id, lambda _order, doc: pressed.append(doc["remake"]["cycles"][0]["status"]))

    both = scene(lambda player: [_undo(player, "complete", lambda: look(player))], codes=codes,
                 doc={"remake": {"current_cycle_id": "r1", "cycles": [cycle]}})
    assert _code(both) == (200, None)
    assert len(pressed) == 2 and remake_state.MADE not in pressed
    [order] = both.old.rows["orders"]
    assert order["structured_data"]["remake"]["cycles"][0]["status"] == remake_state.MADE


# ── 막히는 길 ──────────────────────────────────────────────
def _yesterday(_order: Order, doc: dict[str, Any]) -> None:
    doc["construction"]["undo"][-1]["at"] = (get_today_kst() - timedelta(days=1)).isoformat() + "T10:00:00+09:00"


def _by_other(_order: Order, doc: dict[str, Any]) -> None:
    doc["construction"]["undo"][-1]["by_id"] = 987654


def _stage_moved(order: Order, doc: dict[str, Any]) -> None:
    order.status = order.erp_stage_code = doc["workflow"]["stage"] = "MEASURE"


def _later_as(_order: Order, doc: dict[str, Any]) -> None:
    doc["as_lifecycle"] = {"current_cycle_id": "c9", "cycles": [{"cycle_id": "c9", "status": "RECEIVED", "transitions": []}]}


def _later_remake(_order: Order, doc: dict[str, Any]) -> None:
    doc["remake"] = {"current_cycle_id": "r9", "cycles": [{"cycle_id": "r9", "no": 1, "status": remake_state.MADE}]}


def _drawing_left(_order: Order, doc: dict[str, Any]) -> None:
    doc["as_drawing"] = {"current_round_id": "d1", "rounds": [{"round_id": "d1", "status": "WAITING"}]}


def _new_visit(order: Order, _doc: dict[str, Any]) -> None:
    db_session.add(OrderConstructionAttempt(id="99999999-0000-4000-8000-000000000009", order_id=order.id,
                                            status="IN_PROGRESS", is_current=True))


def _visit_gone(order: Order, _doc: dict[str, Any]) -> None:
    db_session.query(OrderConstructionAttempt).filter_by(order_id=order.id).update({"is_current": False})


def _receiver_started(order: Order, _doc: dict[str, Any]) -> None:
    db_session.add(OrderEvent(order_id=order.id, event_type="PRODUCTION_STARTED", payload={}))


def _month_closed(_order: Order, _doc: dict[str, Any]) -> None:
    db_session.add(InstallerPayStatement(month=today()[:7], worker_key="이영희", worker_name="이영희", status="CLOSED"))


def _scheduled_month_closed(_order: Order, doc: dict[str, Any]) -> None:
    doc["schedule"]["construction"]["date"] = "2026-03-05"
    db_session.add(InstallerPayStatement(month="2026-03", worker_key="이영희", worker_name="이영희", status="CLOSED"))


def _as_cancelled(_order: Order, doc: dict[str, Any]) -> None:
    doc["as_lifecycle"] = {"current_cycle_id": None, "cycles": []}


@pytest.mark.parametrize(("action", "tamper", "answer"), [
    ("complete", _yesterday, (403, "UNDO_FORBIDDEN")),
    ("complete", _by_other, (403, "UNDO_FORBIDDEN")),
    ("as", _yesterday, (403, "UNDO_FORBIDDEN")),
    ("complete", _stage_moved, (409, "STAGE_MOVED")),
    ("complete", _later_as, (409, "AS_CHANGED")),
    ("complete", _later_remake, (409, "REMAKE_CHANGED")),
    ("as", _drawing_left, (409, "AS_DRAWING_OPEN")),
    ("complete", _new_visit, (409, "VISIT_CHANGED")),
    ("start", _visit_gone, (409, "VISIT_CHANGED")),
    ("fail", _receiver_started, (409, "RECEIVER_STARTED")),
    ("complete", _month_closed, (409, "MONTH_CLOSED")),
    ("complete", _scheduled_month_closed, (409, "MONTH_CLOSED")),
    ("visit", _month_closed, (409, "MONTH_CLOSED")),
    ("as", _month_closed, (409, "MONTH_CLOSED")),
    ("as", _as_cancelled, (200, None)),
])
def test_blocked(scene: Any, action: str, tamper: Tamper, answer: tuple[int, Any]) -> None:
    """그사이 생긴 일마다 같은 까닭으로 막힌다. AS 접수만 먼저 취소된 때는 남은 시공 완료를 취소한다."""
    doc = split_items(FIRST, SECOND) if action == "visit" else None
    both = scene(lambda player: [_undo(player, action, lambda: change_order(player.order_id, tamper))], doc=doc)
    assert _code(both) == answer


def test_as_already_done(scene: Any) -> None:
    """기사가 AS 를 마쳤으면 접수를 취소할 수 없다."""
    both = scene(lambda player: [Ask("undo", lambda _doc: {"undo_id": player.press(*PRESSES["as"], *AS_DONE)})])
    assert _code(both) == (409, "AS_STARTED")


@pytest.mark.parametrize(("role", "team", "status"), [("ADMIN", "CS", 200), ("STAFF", "PRODUCTION", 403)])
@pytest.mark.parametrize("action", ["complete", "as"])
def test_who_may_undo_later(scene: Any, action: str, role: str, team: str, status: int) -> None:
    """사무실은 날이 지나도 취소할 수 있고, 시공을 맡지 않는 팀은 누를 수 없다."""
    both = scene(lambda player: [_undo(player, action, lambda: change_order(player.order_id, _yesterday))],
                 who=make_user("other", role=role, team=team))
    assert both.old.replies[0][0] == status


@pytest.mark.parametrize("body", [{}, {"undo_id": "  "}, ["목록"]])
def test_no_undo_id(scene: Any, body: Any) -> None:
    assert _code(scene(lambda _player: [Ask("undo", body)])) == (400, "")


@pytest.mark.parametrize("gone", [{"order_id": 987654}, {"deleted": True}])
def test_no_order(app: Any, monkeypatch: Any, gone: dict[str, Any]) -> None:
    assert _code(ask_about_order(app, monkeypatch, [Ask("undo", {"undo_id": "x"})], **gone)) == (404, "")


def test_nothing_to_undo(scene: Any) -> None:
    assert _code(scene(lambda _player: [Ask("undo", {"undo_id": "x"})])) == (409, "UNDO_STALE")


def _twice(key: Any) -> Callable[[Player], list[Ask]]:
    seen: list[str] = []

    def asks(player: Player) -> list[Ask]:
        def first(_doc: dict[str, Any]) -> dict[str, str]:
            seen.append(player.press(*PRESSES["complete"]))
            return {"undo_id": seen[-1]}

        return [Ask("undo", first, key), Ask("undo", lambda _doc: {"undo_id": seen[-1]}, key)]

    return asks


def test_same_undo_twice(scene: Any) -> None:
    """이미 취소한 것을 다시 누르면 막고, 같은 열쇠로 다시 보낸 것이면 처음 결과로 답한다. 알림은 한 번이다."""
    assert _code(scene(_twice(None))) == (409, "UNDO_STALE")


def test_same_key_twice(scene: Any) -> None:
    both = scene(_twice(KEY))
    assert both.old.replies[1] == [200, {"success": True, "data": {"replayed": True}, "error": None}]
    assert _notices(both).count("undo_notify_done") == 1


@pytest.mark.parametrize(("error", "answer"), [
    (TransitionError("단계가 바뀌었습니다"), (409, "UNDO_CONFLICT")),
    (ValueError("AS 건이 바뀌었습니다"), (409, "UNDO_CONFLICT")),
    (KeyError("없는 칸"), (500, None)),
])
def test_error_while_undoing(scene: Any, error: Exception, answer: tuple[int, Any]) -> None:
    """되돌리다 오류가 나면 아무것도 남기지 않고, 속 글은 화면에 내보내지 않는다."""
    def fail(*_args: Any, **_named: Any) -> None:
        raise error

    both = scene(lambda player: [_undo(player, "complete")],
                 arrange=lambda patch: patch.setattr(*patch_target("undo_save"), fail))
    assert _code(both) == answer
    assert str(error) not in both.old.replies[0][1]["error"]
    assert len(both.old.rows["orders"][0]["structured_data"]["construction"]["undo"]) == 2


def test_save_error(scene: Any) -> None:
    """저장하지 못하면 알리지 않는다. 다시 누르면 취소된다."""
    both = scene(lambda player: [_undo(player, "start"), _last(player)], fail_commit=2)
    assert [status for status, _body in both.old.replies] == [500, 200]
    assert both.old.steps.count("저장 오류") == 1


# ── 화면에 그릴 단추 ───────────────────────────────────────
@pytest.mark.parametrize("action", list(PRESSES))
def test_undo_button(app: Any, scene: Any, action: str) -> None:
    """누른 사람 · 다른 기사 · 사무실에게 두 코드가 같은 단추를 그린다."""
    others = [make_user("mate", role="STAFF", team="CONSTRUCTION").id, make_user("boss", role="ADMIN", team="CS").id]
    seen: list[Any] = []

    def look(player: Player) -> None:
        order = db_session.get(Order, player.order_id)
        for user_id in [player.user_id, *others]:
            user = db_session.get(User, user_id)
            for day in (get_today_kst(), get_today_kst() + timedelta(days=1)):
                old, new = (code.undo_view(order, user, day) for code in (old_undo, new_undo))
                assert old == new
                seen.append(old and old["action"])
        db_session.remove()

    doc = split_items(FIRST, SECOND) if action == "visit" else None
    scene(lambda player: [_undo(player, action, lambda: look(player))], doc=doc)
    assert seen[:6] == [action, None, None, None, action, action]


# ── AS방 알림과 명령 등록 ──────────────────────────────────
@pytest.mark.parametrize(("reply", "gone", "sent"), [
    (({"success": True}, 200), False, True),
    (({"success": False, "message": "보낼 방이 없습니다"}, 400), False, False),
    (RuntimeError("보내지 못했습니다"), False, False),
    (({"success": True}, 200), True, False),
])
def test_tell_as_room_after_register(monkeypatch: Any, reply: Any, gone: bool, sent: bool) -> None:
    """AS 접수를 알리는 글이 두 코드에서 같고, 보내지 못해도 오류를 내지 않는다."""
    order_id = make_order("DELETED" if gone else "AS", "COMPLETED", {}).id
    results = []
    for room in (old_push, new_push):
        asked: list[Any] = []

        def send(_db: Any, payload: Any, _user: Any, asked: list[Any] = asked) -> Any:
            asked.append(payload)
            if isinstance(reply, Exception):
                raise reply
            return reply

        monkeypatch.setattr(room, "run_manual_push", send)
        results.append((room.push_as_room_after_register(db_session, None, order_id), asked))
    assert results[0] == results[1]
    assert (results[0][0]["sent"], len(results[0][1])) == (sent, 0 if gone else 1)


def test_as_room_error_after_cancel(monkeypatch: Any) -> None:
    """취소를 알리지 못해도 오류를 내지 않는다."""
    order = make_order("CONSTRUCTION", "CONSTRUCTION", {old_push.PUSH_HISTORY_KEY: {"pushed": True, "as_cycle_id": "c1"}})

    def fail(*_args: Any, **_named: Any) -> None:
        raise RuntimeError("보내지 못했습니다")

    for room in (old_push, new_push):
        monkeypatch.setattr(room, "dispatch_order_event", fail)
        assert room.push_as_room_after_cancel(order, None, "c1") is False


def test_command_registered_with_new_code_only() -> None:
    """새 코드를 켜고 앱을 띄워도 취소 명령이 등록되어 있다."""
    code = ("import app; from foms.services.orders.order_transition_service import COMMAND_REGISTRY as R; "
            "print('등록', 'CONSTRUCTION_UNDO' in R)")
    env = {**os.environ, "FOMS_NEW_AREAS": "construction_work", "PYTHONIOENCODING": "utf-8"}
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", env=env,
                          timeout=180, check=False)
    assert "등록 True" in done.stdout, done.stderr[-2000:]
