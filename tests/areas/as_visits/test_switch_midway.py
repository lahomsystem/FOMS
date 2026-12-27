"""구역 스위치를 바꾸는 사이에 이어서 저장해도, 한 코드로만 저장한 것과 똑같이 남는지 본다.

스위치를 켜고 끄는 동안에는 옛 코드가 접수한 건을 새 코드가 끝내고, 그 반대도 있다. 같은 요청을 두 번 받는 것도 마찬가지다.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from itertools import cycle
from typing import Any

import pytest

from db import db_session
from foms.api.cs import as_orders as old_module
from foms.areas.as_visits.routes import register as new_address
from foms.areas.as_visits.routes import register_run as new_run
from models import User
from tests.areas.as_visits.register_pair import Side, Step, _steady, _still, add_order, add_people, register
from tests.areas.as_visits.visit_pair import ask, watch
from tests.support.company_admin_compare import read_rows, restore_rows
from tests.support.session_login import login_user

OLD, NEW = "", "as_visits"
#: 단추를 누를 때마다 도는 코드의 차례. 첫째는 옛 코드만 도는 것이라 나머지를 여기에 견준다.
TURNS = {"옛 코드만": (OLD,), "새 코드만": (NEW,), "옛 코드부터 번갈아": (OLD, NEW), "새 코드부터 번갈아": (NEW, OLD)}
VISIT = {"visit_date": "2026-04-10", "visit_time": "14:00"}
RECEIVE = register(as_content="문이 안 닫힘", as_worker_names=["김철수"], billing_type="paid", amount=30000)
BEGIN = ask("start", reason="방문", description="문짝 조정")
VISITED = (ask("schedule", **VISIT), BEGIN,
           ask("log", type="memo", text="부품을 주문함"), ask("billing", type="free", reason="우리 잘못"),
           ask("complete", note="고침"))
AGAIN = register(as_content="또 안 닫힘", as_worker_names=["김철수"], recurrence=True)

Outcome = tuple[list[tuple[int, Any]], dict[str, list[dict[str, Any]]]]


@pytest.fixture
def by_turns(app, monkeypatch) -> Callable[[Sequence[Step]], dict[str, Outcome]]:
    """같은 요청들을 ``TURNS`` 마다 처음부터 보내고, 답과 남은 표를 돌려주는 함수."""
    app.config["PROPAGATE_EXCEPTIONS"] = False
    office = add_people()["office"]
    add_order(shipment={"construction_workers": ["김철수"]})
    start = read_rows()

    def send(steps: Sequence[Step], turn: Sequence[str]) -> Outcome:
        restore_rows(start)
        client = app.test_client()
        login_user(client, db_session.get(User, office))
        with monkeypatch.context() as patch:
            _still(patch, old_module, old_module, [])
            _still(patch, new_run, new_address, [])
            side = Side(app, client, new_run, patch, [])
            watch(side)
            answers = []
            for step, area in zip(steps, cycle(turn)):
                patch.setenv("FOMS_NEW_AREAS", area)
                answers.append(step(side))
        return _steady(answers), _steady(read_rows())

    return lambda steps: {name: send(steps, turn) for name, turn in TURNS.items()}


def assert_all_same(outcomes: dict[str, Outcome]) -> Outcome:
    """차례가 달라도 모두 같은지 보고, 옛 코드만 돈 것을 돌려준다."""
    first = outcomes["옛 코드만"]
    for name, (answers, rows) in outcomes.items():
        assert answers == first[0], name
        assert rows == first[1], name
    return first


@pytest.mark.parametrize("ending", [
    (ask("cancel", reason="잘못 접수함"),),
    (ask("close-no-visit", reason="전화로 해결함"),),
    (BEGIN, ask("complete", note="고침"), ask("reopen", reason="다시 고장")),
], ids=["취소", "방문 없이 종료", "완료 뒤 되돌림"])
def test_work_goes_on_across_the_switch(by_turns, ending):
    answers, rows = assert_all_same(by_turns([RECEIVE, *VISITED, AGAIN, *ending]))
    assert [status for status, _ in answers] == [200] * len(answers)
    cases = rows["orders"][0]["structured_data"]["as_lifecycle"]["cycles"]
    assert cases[0]["billing_snapshot"]["type"] == "free"


@pytest.mark.parametrize("path", ["schedule", "start", "cancel", "close-no-visit"])
def test_same_request_seen_by_both(by_turns, path):
    """한 코드가 받은 요청을 다른 코드가 또 받으면 다시 저장하지 않고, 내용이 다르면 똑같이 거절한다."""
    pressed = {"key": "same-key", "reason": "까닭", "description": "문짝 조정", **VISIT}
    answers, _rows = assert_all_same(by_turns([
        RECEIVE, ask(path, **pressed), ask(path, **pressed), ask(path, **{**pressed, "reason": "다른 까닭", "visit_date": "2026-04-11"})]))
    assert [status for status, _ in answers[:3]] == [200] * 3
    assert answers[3][0] == 409


def test_same_reception_seen_by_both(by_turns):
    receive = register(key="same-key", as_content="문이 안 닫힘")
    answers, rows = assert_all_same(by_turns([receive, receive, register(key="same-key", as_content="다른 글")]))
    assert [status for status, _ in answers] == [200, 200, 409]
    assert len(rows["orders"][0]["structured_data"]["as_lifecycle"]["cycles"]) == 1
