"""날짜를 나눈 생산 완료가 거절하는 길에서 새 코드가 옛 코드와 같은 답을 내는지 견준다."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app import app
from foms.areas.production_base.service import date_complete as new
from foms.areas.production_base.service.date_groups import DateGroup
from foms.services.orders.order_transition_service import TransitionError
from foms.services.production import date_complete as old
from foms.services.production.date_groups import DateGroup as OldDateGroup

FIXING = {"workflow": {"stage": "PRODUCTION"}, "drawing_status": "CONFIRMED",
          "drawing_current_files": [{"key": "a.png", "filename": "a.png"}, {"key": "b.png", "filename": "b.png"}],
          "drawing_fix": {"fixing": {"file:a.png": {"by": 1, "name": "홍길동"}}}}
HALF_STEPS = {"workflow": {"stage": "PRODUCTION"}, "drawing_status": "CONFIRMED", "production": {"steps": [{"key": "cut", "done": True}]},
              "drawing_current_files": FIXING["drawing_current_files"]}


def _plain(answer):
    """응답을 ``(상태, 몸)`` 으로."""
    body, status = answer if isinstance(answer, tuple) else (answer, 200)
    return status, body.get_json() if hasattr(body, "get_json") else body


def _group(cls, need: tuple, last: bool):
    return cls(day="2027-03-12", uids=("u1",), keys=need, names=("옷장",), need_keys=need, last=last)


@pytest.mark.parametrize("need,last", [(("a.png",), False), (("b.png",), True)])
def test_fixing_drawing_blocks_the_day_like_old_code(need: tuple, last: bool) -> None:
    with app.test_request_context("/"):
        want = _plain(old._revising_fail(FIXING, _group(OldDateGroup, need, last)))
        got = _plain(new._revising_fail(FIXING, _group(DateGroup, need, last)))
    assert got == want
    assert got[0] == 409


def test_last_day_with_unfinished_steps_is_refused_like_old_code() -> None:
    order = SimpleNamespace(id=1, structured_data=HALF_STEPS)
    user = SimpleNamespace(id=1, name="홍길동")
    with app.test_request_context("/"):
        want = _plain(old._final_complete(None, order, user, _group(OldDateGroup, (), True), HALF_STEPS, [], {}, None, None))
        got = _plain(new._final_complete(None, order, user, _group(DateGroup, (), True), HALF_STEPS, [], {}, None, None))
    assert got == want
    assert got[0] == 409


def test_repeat_of_final_day_that_fails_rolls_back_like_old_code(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args, **_kwargs):
        raise TransitionError("단계가 이미 바뀌었어요.")

    monkeypatch.setattr(old, "_transition_complete", refuse)
    monkeypatch.setattr(new, "transition_complete", refuse)
    order = SimpleNamespace(id=1, structured_data={"workflow": {"stage": "CONSTRUCTION"}})
    answers = []
    for module in (old, new):
        calls: list[str] = []
        db = SimpleNamespace(rollback=lambda: calls.append("rollback"), commit=lambda: calls.append("commit"))
        with app.test_request_context("/"):
            answers.append((_plain(module._final_replay(db, order, SimpleNamespace(id=1), {}, "k1")), calls))
    assert answers[1] == answers[0]
    assert answers[1][1] == ["rollback"]
