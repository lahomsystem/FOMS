"""빠른 길 한 차례 · 대표 잠금 · 비슷한 사례의 SQL · 수정 기록 읽기가 옛것과 새것에서 같은지 견준다."""

from __future__ import annotations

import contextlib
import datetime
import functools
import itertools
import logging
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import OperationalError

from foms.areas.assistant.service import knowledge as new_knowledge
from foms.areas.assistant.service import loop as new_loop
from foms.areas.assistant.service import realtime as new_tick
from foms.areas.assistant.service import receipts
from foms.areas.assistant.service.case import material as new_material
from foms.services.cs_agent import (
    case_material as old_material,
)
from foms.services.cs_agent import (
    knowledge as old_knowledge,
)
from foms.services.cs_agent import (
    loop as old_loop,
)
from foms.services.cs_agent import (
    panel as old_panel,
)
from foms.services.cs_agent import (
    realtime as old_tick,
)
from tests.areas.assistant.old_and_new import outcome, plain

NOW = datetime.datetime(2026, 11, 2, 10, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
STEPS = ["_prepare", "run_rewrites", "run_drafting", "_pause_if_halted", "attach_staff_replies", "reconcile_sends"]


def _shown(value):
    """부를 때 넘긴 값을 두 쪽에서 견줄 수 있게 푼다."""
    if isinstance(value, functools.partial):
        return value.func.__name__, value.args, value.keywords
    if isinstance(value, SimpleNamespace):
        return sorted(vars(value))
    if type(value).__module__.startswith("foms."):
        return type(value).__name__
    return value.__name__ if callable(value) else value


def _tick(monkeypatch, module, *, mode, picks, paused, stops_at, given, leader=True):
    """일 여섯을 가짜로 바꾸고 한 차례를 돌린다. 부른 차례와 넘긴 값, 결과를 돌려준다."""
    seen = []
    given = {name: f"준 {name}" for name in given}

    def fake(step, answer):
        def run(*args, **how):
            seen.append((step, [_shown(arg) for arg in args], {key: _shown(value) for key, value in how.items()}))
            if step == stops_at:
                raise module.PassStopped()
            return answer
        monkeypatch.setattr(module, step, run)

    answers = [picks, {"다시": 1}, None, None, SimpleNamespace(counts=lambda: {"사례": 2}), {"보냄": 3}]
    for step, answer in zip(STEPS, answers):
        fake(step, answer)

    @contextlib.contextmanager
    def lock(bind, key):
        seen.append(("잠금", bind, key))
        yield leader
        seen.append(("풀기",))

    monkeypatch.setattr(module, "leader_lock", lock)
    monkeypatch.setattr(module, "read_settings", lambda _s, log: SimpleNamespace(get=lambda _name: True, version=7))
    monkeypatch.setattr(module, "draft_mode", lambda _s: mode)
    monkeypatch.setattr(module, "read_switch", lambda _s: True)
    monkeypatch.setattr(module, "claim_ttl", lambda _cfg: "ttl")
    monkeypatch.setattr(module, "_daytime", lambda now, cal: ("낮", now, _shown(cal)))
    session = SimpleNamespace(commit=lambda: seen.append("commit"), rollback=lambda: seen.append("rollback"),
                              get_bind=lambda: "bind")
    memory = SimpleNamespace(follow_settings=lambda version: seen.append(("설정", version)),
                             paused=lambda now: seen.append(("쉼", now)) or paused)
    result = outcome(module.run_tick, session, memory=memory, now=NOW, clock="clock", **given)
    return result, seen


@pytest.mark.parametrize("stops_at", [None, *STEPS])
def test_a_tick_does_the_same_work_in_the_same_order(monkeypatch, stops_at):
    names = ["reader", "is_business_day", "brain", "poster", "ready", "memo_remover", "turn_end"]
    modes = sorted(old_tick.DRAFT_WORKING)
    assert old_tick.DRAFT_LEARN in modes
    for mode, picks, paused, given in itertools.product(modes, [[], [1, 2]], [None, "credit"], [[], names]):
        case = {"mode": mode, "picks": picks, "paused": paused, "stops_at": stops_at, "given": given}
        old, new = [_tick(monkeypatch, module, **case) for module in (old_tick, new_tick)]
        assert old == new, case
        assert old[0][0] == "답"


def test_a_tick_without_the_lock_does_nothing(monkeypatch):
    case = {"mode": old_tick.DRAFT_LEARN, "picks": [1], "paused": None, "stops_at": None, "given": [], "leader": False}
    old, new = [_tick(monkeypatch, module, **case) for module in (old_tick, new_tick)]
    assert old == new
    assert len(old[1]) == 3  # 읽기 닫기 · 잠금 · 풀기


class Connection:
    """보낸 SQL 과 값을 차례로 적는 가짜 연결. ``answers`` 는 답을 차례로, 오류면 그대로 낸다."""

    def __init__(self, answers):
        self.answers, self.seen = iter(answers), []

    def execute(self, statement, values=None):
        self.seen.append((" ".join(str(statement).split()), values))
        answer = next(self.answers)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(scalar=lambda: answer)

    def commit(self):
        self.seen.append("commit")

    def invalidate(self):
        self.seen.append("invalidate")


@pytest.mark.parametrize("inside_fails", [False, True])
@pytest.mark.parametrize("answers", [
    [None, True, True], [None, True, False], [None, True, None], [None, False], [None, None],
    [None, True, OperationalError("x", {}, Exception("끊김"))], [OperationalError("x", {}, Exception("끊김"))],
    [None, OperationalError("x", {}, Exception("끊김"))],
])
def test_the_leader_lock_sends_the_same_sql(caplog, answers, inside_fails):
    def use(module):
        conn = Connection(answers)
        bind = SimpleNamespace(dialect=SimpleNamespace(name="postgresql"), connect=lambda: contextlib.nullcontext(conn))

        def hold():
            with module.leader_lock(bind, "foms:cs_agent_loop") as got:
                conn.seen.append(("쥠", got))
                if inside_fails:
                    raise RuntimeError("바퀴가 터졌다")
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            result = outcome(hold)
        return result, conn.seen, [record.getMessage() for record in caplog.records]

    old, new = [use(module) for module in (old_loop, new_loop)]
    assert old == new
    assert "tcp_keepalives_idle" in old[1][0][0]


@pytest.mark.parametrize("splits", [["{가}"], [], None])
def test_the_similar_case_search_prepares_with_the_same_sql(monkeypatch, caplog, splits):
    def search(module):
        monkeypatch.setitem(module._CHECKED, "trgm", False)
        conn = Connection([splits, None, None, None])
        monkeypatch.setattr(module, "_pg_statement", lambda *args: ("고르기", args))
        monkeypatch.setattr(conn, "execute", functools.partial(_rows, conn.execute))
        caplog.clear()
        found = outcome(module._pg_cases, conn, "LAHOM", "합성장", 3, None)
        return found, conn.seen, [record.getMessage() for record in caplog.records]

    old, new = [search(module) for module in (old_material, new_material)]
    assert old == new
    assert [values for _sql, values in old[1][:2]] == [{"probe": old_material.TRGM_PROBE},
                                                       {"value": str(old_material.CASE_MIN_SIMILARITY)}]
    assert len(old[2]) == (0 if splits else 1)


def _rows(execute, statement, values=None):
    """고르기 질의에는 빈 줄 목록을, 나머지에는 적어 둔 답을 준다."""
    answer = execute(statement, values)
    return [] if isinstance(statement, tuple) else answer


@pytest.mark.parametrize("body", [None, [], "글", {}, {"data": None}, {"data": []}, {"data": {}}, {"data": {"field": "mode"}}])
def test_a_receipt_body_of_any_shape_reads_the_same(body):
    receipt = SimpleNamespace(response_body=body)
    assert receipts.receipt_data(receipt) == old_panel._data(receipt) == old_knowledge._body_data(receipt)
    assert plain(new_knowledge.receipt_data(receipt)) == plain(old_panel._data(receipt))
