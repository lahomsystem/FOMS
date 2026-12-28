"""한 작업은 끝까지 한쪽 코드로만 가는지, 스위치를 바꾸거나 DB 가 끊겨도 다른 구역이 흔들리지 않는지."""

from __future__ import annotations

import logging
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
import rq
from flask import Flask, g, has_app_context
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import db
from db import db_session
from foms.core.area import one_job, uses_new
from foms.platform import area_job, area_switch
from foms.services import sidefx_worker
from tools.ops.run_rq_worker import HeartbeatWorker


@pytest.fixture(autouse=True)
def fresh(monkeypatch) -> None:
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 3.0)  # 시험 바탕은 도중에 다시 읽지 않게 길게 늘려 둔다
    monkeypatch.setattr(area_switch, "_broken", set())
    monkeypatch.setattr(area_job, "_job", area_job._Job())
    monkeypatch.delenv(area_switch.LOCAL_ENV, raising=False)


@pytest.fixture()
def clock(monkeypatch) -> list[float]:
    now = [1000.0]
    monkeypatch.setattr(area_switch.time, "monotonic", lambda: now[0])
    return now


@pytest.fixture()
def stored(monkeypatch) -> dict[str, str]:
    """DB 에 적힌 스위치. 바꾸면 다음에 묻는 작업부터 바로 먹는다."""
    modes: dict[str, str] = {}
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_read", lambda: dict(modes))
    return modes


@pytest.fixture()
def no_context(stored) -> None:
    assert not has_app_context(), "이 시험은 앱 문맥이 없는 곳을 흉내 낸다"


@pytest.fixture()
def session() -> Iterator[Session]:
    with Session(create_engine("sqlite://")) as opened:
        yield opened


@pytest.fixture()
def pair() -> Flask:
    """구역이 둘인 작은 앱. ``/x`` 는 x 구역, ``/y`` 는 y 구역이 답한다."""
    small = Flask(__name__)
    for name in ("x", "y"):
        small.add_url_rule(f"/{name}", name, lambda: "old")
        area_switch.install(small, name, name, {name: lambda: "new"})
    return small


def ask(small: Flask, area: str) -> str:
    return small.test_client().get(f"/{area}").text


def broken_engine() -> SimpleNamespace:
    def connect() -> None:
        raise OperationalError("select", {}, Exception("끊김"))

    return SimpleNamespace(connect=connect)


def test_turning_one_area_leaves_the_others_alone(app, monkeypatch, pair) -> None:
    """바꾼 뒤 처음 온 요청이 DB 를 읽는 동안에도, 다른 요청이 옛 코드로 새지 않는다."""
    reading, go_on = threading.Event(), threading.Event()
    with pair.app_context():
        area_switch.turn(db_session, "x", "all")
        area_switch.turn(db_session, "y", "old")

    def slow() -> dict[str, str]:
        reading.set()
        go_on.wait(5)
        return {"x": "all", "y": "old"}

    monkeypatch.setattr(area_switch, "_read", slow)
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(ask, pair, "x")
        assert reading.wait(5)
        monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 60)
        meanwhile = ask(pair, "x")
        go_on.set()
    assert (meanwhile, first.result()) == ("new", "new")


def test_slow_read_does_not_undo_a_turn(app, monkeypatch, pair) -> None:
    """읽는 사이에 누가 스위치를 바꾸면, 먼저 읽기 시작한 옛 값이 덮지 않는다."""
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(0.0, {}))

    def read_then_someone_turns() -> dict[str, str]:
        with pair.app_context():
            area_switch.turn(db_session, "x", "all")
        return {}

    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 0)
    monkeypatch.setattr(area_switch, "_read", read_then_someone_turns)
    ask(pair, "y")
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 60)
    assert ask(pair, "x") == "new"


def test_db_blip_keeps_the_last_value(monkeypatch, pair, clock, caplog) -> None:
    stored = {"x": "all"}
    monkeypatch.setattr(area_switch, "_stored", lambda _source: dict(stored))
    assert ask(pair, "x") == "new"
    engine = db.engine
    monkeypatch.setattr(db, "engine", broken_engine())
    clock[0] += 4
    assert ask(pair, "x") == "new"
    assert "앞에 읽은 값을 그대로 씁니다" in caplog.text
    monkeypatch.setattr(db, "engine", engine)
    stored["x"] = "old"
    clock[0] += 4
    assert ask(pair, "x") == "old"


def test_first_requests_wait_for_the_first_read(monkeypatch, pair) -> None:
    reading, go_on, reads = threading.Event(), threading.Event(), []

    def slow() -> dict[str, str]:
        reads.append(1)
        reading.set()
        go_on.wait(5)
        return {"x": "all"}

    monkeypatch.setattr(area_switch, "_read", slow)
    with ThreadPoolExecutor(3) as pool:
        first = pool.submit(ask, pair, "x")
        assert reading.wait(5)
        others = [pool.submit(ask, pair, "x") for _ in range(2)]
        assert not any(other.done() for other in others)
        go_on.set()
    assert [one.result() for one in (first, *others)] == ["new"] * 3
    assert len(reads) == 1


def test_never_read_means_old_code(monkeypatch, pair) -> None:
    monkeypatch.setattr(db, "engine", broken_engine())
    assert ask(pair, "x") == "old"


def test_waiting_for_the_first_read_has_an_end(monkeypatch, pair) -> None:
    monkeypatch.setattr(area_switch, "FIRST_READ_SECONDS", 0.05)
    monkeypatch.setattr(area_switch, "_read", lambda: {"x": "all"})
    with area_switch._first_read:
        assert ask(pair, "x") == "old"
    assert ask(pair, "x") == "new"


def test_each_request_decides_for_itself(pair, stored) -> None:
    """바깥 앱 문맥 하나를 여러 요청이 함께 써도 앞 요청의 판정이 남지 않는다."""
    with pair.app_context():
        answers = []
        for mode in ("old", "all", "old"):
            stored["x"] = mode
            answers.append(ask(pair, "x"))
    assert answers == ["old", "new", "old"]


def test_one_request_stays_on_one_side(pair, stored) -> None:
    stored["x"] = "all"
    with pair.test_request_context("/x"):
        before = uses_new("x")
        stored["x"] = "old"
        db_session.rollback()
        with one_job():
            assert (before, uses_new("x")) == (True, True)


def test_broken_area_never_counts_as_on(app, no_context, stored, session, monkeypatch) -> None:
    stored["x"] = "all"
    monkeypatch.setattr(area_switch, "_stored", lambda _source: dict(stored))
    area_switch.mark("x", broken=True)
    assert not area_switch.uses_new_offline("x", session)
    assert not uses_new("x")
    area_switch.mark("x", broken=False)
    assert area_switch.uses_new_offline("x", session)


@pytest.mark.parametrize(("mode", "answer"), [("old", False), ("admin", False), ("all", True)])
def test_without_a_request_only_all_means_new(no_context, stored, pair, mode, answer) -> None:
    stored["x"] = mode
    assert uses_new("x") is answer
    with pair.app_context():
        g.current_user = SimpleNamespace(role="ADMIN")
        assert uses_new("x") is answer


def test_asking_does_not_touch_the_callers_transaction(app, monkeypatch) -> None:
    """읽다가 난 오류가 부르는 쪽의 저장을 망치지 않는다."""
    monkeypatch.setattr(db, "engine", broken_engine())
    with Session(create_engine("sqlite://")) as session:
        session.execute(text("create table notes (line text)"))
        session.execute(text("insert into notes values ('적음')"))
        assert not uses_new("x")
        session.commit()
        assert session.execute(text("select count(*) from notes")).scalar() == 1


def test_one_save_stays_on_one_side(no_context, stored, session) -> None:
    session.execute(text("select 1"))
    before = uses_new("x")
    stored["x"] = "all"
    assert (before, uses_new("x")) == (False, False)
    session.commit()
    assert uses_new("x")


def test_finished_save_is_forgotten_without_waiting(no_context, session) -> None:
    session.execute(text("select 1"))
    area_job.sides(float("inf"))["x"] = True
    assert area_job.sides(float("inf")) == {"x": True}
    session.commit()
    assert area_job.sides(float("inf")) == {}


def test_save_inside_a_save_does_not_end_the_job(no_context, stored, session) -> None:
    session.execute(text("select 1"))
    assert not uses_new("x")
    stored["x"] = "all"
    with session.begin_nested():
        session.execute(text("select 1"))
    with Session(create_engine("sqlite://")) as other:
        other.execute(text("select 1"))
        other.commit()
    assert not uses_new("x")
    session.rollback()
    assert uses_new("x")


def test_wrapped_job_stays_on_one_side_across_saves(no_context, stored, session) -> None:
    with one_job():
        assert not uses_new("x")
        stored["x"] = "all"
        session.execute(text("select 1"))
        session.commit()
        with one_job():
            assert not uses_new("x")
        assert not uses_new("x")
    assert uses_new("x")


def test_job_that_fails_is_over_too(no_context, stored) -> None:
    with pytest.raises(RuntimeError), one_job():
        assert not uses_new("x")
        stored["x"] = "all"
        raise RuntimeError
    assert uses_new("x")


def test_each_app_context_is_one_job(stored, pair) -> None:
    with pair.app_context():
        assert not uses_new("x")
        stored["x"] = "all"
        assert not uses_new("x")
    with pair.app_context():
        assert uses_new("x")


def test_worker_that_never_saves_still_follows_the_switch(no_context, stored, monkeypatch, clock) -> None:
    monkeypatch.setattr(area_switch, "REMEMBER_SECONDS", 3)
    assert not uses_new("x")
    stored["x"] = "all"
    clock[0] += 59
    assert not uses_new("x")
    clock[0] += 1
    assert uses_new("x")


def test_threads_do_not_share_a_job(no_context, stored) -> None:
    with one_job(), ThreadPoolExecutor(1) as pool:
        assert not uses_new("x")
        stored["x"] = "all"
        assert pool.submit(uses_new, "x").result()


def test_outbox_row_is_one_job(no_context, stored, session, monkeypatch) -> None:
    answers = []

    def handler(_row: object) -> None:
        answers.append(uses_new("x"))
        stored["x"] = "all"
        session.execute(text("select 1"))
        session.commit()
        answers.append(uses_new("x"))

    monkeypatch.setitem(sidefx_worker._HANDLERS, "SAMPLE", handler)
    sidefx_worker.dispatch(SimpleNamespace(effect_type="SAMPLE"))
    sidefx_worker.dispatch(SimpleNamespace(effect_type="SAMPLE"))
    assert answers == [False, False, True, True]


def test_queued_task_is_one_job(no_context, stored, session, monkeypatch) -> None:
    answers = []

    def work(_worker: object) -> None:
        answers.append(uses_new("x"))
        stored["x"] = "all"
        session.execute(text("select 1"))
        session.commit()
        answers.append(uses_new("x"))

    monkeypatch.setattr(rq.Worker, "main_work_horse", work)
    monkeypatch.setattr("tools.ops.run_rq_worker.drop_inherited_storage_connections", lambda: None)
    monkeypatch.setattr("tools.ops.run_rq_worker.engine", SimpleNamespace(dispose=lambda **_: None))  # 메모리 DB 는 연결을 닫으면 표까지 사라진다
    HeartbeatWorker.main_work_horse(HeartbeatWorker.__new__(HeartbeatWorker))
    assert answers == [False, False]


def test_reading_failure_is_not_silent(monkeypatch, caplog) -> None:
    monkeypatch.setattr(db, "engine", broken_engine())
    with caplog.at_level(logging.ERROR):
        uses_new("x")
    assert "구역 스위치를 읽지 못해" in caplog.text
