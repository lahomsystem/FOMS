"""저절로 옛 코드로 돌아가는 장치를 진짜 잠금과 진짜 연결 풀로 본다.

서버 둘이 동시에 세 번째 오류를 내도 한 번만 되돌리는지, 연결이 모자랄 때 오류가 몰려도 요청이 서로 기다리다 멈추지 않는지.
"""
from __future__ import annotations

import logging
import threading
import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from types import SimpleNamespace

import pytest
from flask import Flask
from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import QueuePool

from foms.areas.completion.routes import api
from foms.platform import area_return, area_switch
from foms.services.datetime_kst import now_kst
from models import Notification, SecurityLog, SystemSetting, User

LIST, BADGE = "/api/orders/completion", "/erp/api/notifications/badge"


@pytest.fixture()
def use(pg_test_database, pg_engine, monkeypatch) -> Iterator[object]:
    """전역 DB 를 연결 수가 정해진 풀에 묶고, 완료 구역을 켠 채 시작한다."""
    import db
    from app import app as flask_app

    opened: list[Engine] = []
    default_engine = db.engine

    def connect(connections: int) -> object:
        engine = create_engine(pg_test_database, connect_args={"client_encoding": "utf8"}, poolclass=QueuePool,
                               pool_size=connections, max_overflow=0, pool_timeout=5)
        opened.append(engine)
        monkeypatch.setattr(db, "engine", engine)
        db.db_session.remove()
        db.db_session.configure(bind=engine)
        area_switch._modes()  # 스위치를 읽는 데도 연결이 하나 든다. 여기서 볼 것은 오류를 세는 쪽이라 미리 읽어 둔다
        return flask_app

    with Session(pg_engine) as s:
        s.execute(delete(SystemSetting).where(SystemSetting.setting_key.in_([area_switch.SETTING_KEY, area_switch.FAILURES_KEY])))
        s.execute(delete(Notification).where(Notification.notification_type == area_return.NOTIFICATION_TYPE))
        s.execute(delete(SecurityLog))
        s.add(SystemSetting(setting_key=area_switch.SETTING_KEY, setting_value={"completion": "all"}))
        s.commit()
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))
    monkeypatch.setattr(area_switch, "_is_listening", False)
    flask_app.config["TESTING"] = True
    yield connect
    logging.getLogger().removeHandler(area_return._ear)
    db.db_session.remove()
    db.db_session.configure(bind=default_engine)
    for engine in opened:
        engine.dispose()


@pytest.fixture()
def admin(pg_engine) -> dict[str, object]:
    with Session(pg_engine) as s:
        user = s.scalar(select(User).filter_by(username="area_return_boss"))
        if user is None:
            user = User(username="area_return_boss", password="x", role="ADMIN", name="대표", is_active=True)
            s.add(user)
            s.commit()
        return {"user_id": user.id, "username": user.username, "role": user.role}


def _stored(pg_engine: Engine, key: str) -> dict:
    with Session(pg_engine) as s:
        return s.scalar(select(SystemSetting.setting_value).filter_by(setting_key=key)) or {}


def _how_many(pg_engine: Engine) -> tuple[int, int]:
    """(되돌렸다는 알림, 되돌렸다는 보안 기록)의 수."""
    with Session(pg_engine) as s:
        alerts = s.scalars(select(Notification).filter_by(notification_type=area_return.NOTIFICATION_TYPE)).all()
        logs = s.scalars(select(SecurityLog).where(SecurityLog.message.like("구역 스위치%"))).all()
        return len(alerts), len(logs)


def _warnings(caplog) -> list[str]:
    return [record.getMessage() for record in caplog.records if "세지 못했습니다" in record.getMessage()]


def _ask(app: Flask, admin: dict[str, object], url: str) -> tuple[int, float]:
    """(답 번호, 걸린 초)."""
    client = app.test_client()
    with client.session_transaction() as saved:
        saved.update(admin)
    started = time.monotonic()
    return client.get(url).status_code, time.monotonic() - started


def test_two_servers_meeting_the_third_error_together_return_once(use, pg_engine, admin, monkeypatch, caplog) -> None:
    use(4)
    seen = {"at": now_kst().isoformat(), "why": "KeyError, /x"}
    with Session(pg_engine) as s:
        s.add(SystemSetting(setting_key=area_switch.FAILURES_KEY, setting_value={"completion": {"recent": [seen, seen]}}))
        s.commit()
    together, count, write = threading.Barrier(2), area_return._count_locked, area_return._write

    def count_together(*args: object) -> object:
        together.wait(timeout=10)  # 둘 다 아직 켜져 있다고 본 뒤다
        return count(*args)

    def write_slowly(*args: object) -> None:
        time.sleep(0.1)
        write(*args)

    monkeypatch.setattr(area_return, "_one_at_a_time", SimpleNamespace(acquire=lambda timeout: True, release=lambda: None))  # 서버가 다르면 자물쇠도 따로다
    monkeypatch.setattr(area_return, "_count_locked", count_together)
    monkeypatch.setattr(area_return, "_write", write_slowly)
    with ThreadPoolExecutor(2) as servers:
        list(servers.map(lambda why: area_return._quietly(area_return._count, "completion", why), ["KeyError, /a", "KeyError, /b"]))

    assert _warnings(caplog) == []
    assert _stored(pg_engine, area_switch.SETTING_KEY) == {"completion": "old"}
    assert _stored(pg_engine, area_switch.FAILURES_KEY)["completion"]["returned"]["times"] == 3
    assert _how_many(pg_engine) == (1, 1)


@pytest.mark.parametrize("connections", [1, 2])
def test_burst_of_failures_never_waits_for_a_second_connection(use, pg_engine, admin, monkeypatch, caplog, connections) -> None:
    """요청이 제 연결을 쥔 채 셀 연결을 하나 더 기다리면, 실패가 몰릴 때 모두가 서로 기다리다 시간이 다 간다."""
    app = use(connections)
    calls: list[int] = []

    def broken(*_args: object, **_kwargs: object) -> None:
        calls.append(1)
        raise KeyError("x")

    monkeypatch.setattr(api, "completion_rows", broken)

    with ThreadPoolExecutor(6) as people:
        answers = list(people.map(partial(_ask, app, admin), [LIST, BADGE] * 6))

    assert _warnings(caplog) == [] and "QueuePool limit" not in caplog.text
    assert [status for status, _took in answers[1::2]] == [200] * 6
    assert max(took for _status, took in answers) < 5
    assert len(calls) >= 3 and _stored(pg_engine, area_switch.SETTING_KEY) == {"completion": "old"}
    assert _how_many(pg_engine) == (1, 1)


def test_busy_switch_row_is_not_waited_for_long(use, pg_engine, monkeypatch, caplog) -> None:
    use(2)
    with Session(pg_engine) as holder:
        holder.get(SystemSetting, area_switch.SETTING_KEY, with_for_update=True)
        counting = threading.Thread(target=area_return._quietly, args=(area_return._count, "completion", "KeyError, /a"))
        counting.start()
        counting.join(timeout=3)
        gave_up = not counting.is_alive()
        holder.rollback()
    counting.join(timeout=10)
    assert gave_up and len(_warnings(caplog)) == 1
    assert _stored(pg_engine, area_switch.SETTING_KEY) == {"completion": "all"}


def test_burst_while_the_switch_row_is_busy_leaves_connections_for_others(use, pg_engine, admin, monkeypatch, caplog) -> None:
    """잠긴 줄을 저마다 연결을 쥐고 기다리면 풀이 바닥나, 오류와 상관없는 화면까지 실패한다."""
    app = use(10)
    monkeypatch.setattr(api, "completion_rows", lambda *_args, **_kwargs: {}["x"])
    ask = partial(_ask, app, admin)
    with ThreadPoolExecutor(40) as people, Session(pg_engine) as holder:  # 시험이 실패하면 줄부터 놓아야 기다리던 요청이 끝난다
        holder.get(SystemSetting, area_switch.SETTING_KEY, with_for_update=True)
        failed = [people.submit(ask, LIST) for _ in range(30)]
        time.sleep(0.5)  # 실패가 줄을 기다리기 시작한 뒤에 다른 화면을 연다
        others = [people.submit(ask, BADGE) for _ in range(8)]
        answers, slowest = [other.result(timeout=20) for other in others], max(fail.result(timeout=20)[1] for fail in failed)
        holder.rollback()
    assert [status for status, _took in answers] == [200] * 8 and "QueuePool limit" not in caplog.text
    assert max(took for _status, took in answers) < 4 and slowest < 5


def test_phone_alert_holds_no_connection_and_the_short_wait_does_not_stay(use, pg_engine, admin, monkeypatch) -> None:
    """Redis 가 느린 동안 DB 연결을 쥐지 않고, 1초만 기다리게 한 설정이 다음 요청이 받을 연결에 남지 않는다."""
    import db

    use(1)
    sent: list[tuple[bool, int]] = []
    monkeypatch.setattr(area_return, "enqueue_push_for_notification",
                        lambda _id, *, db: sent.append((db.in_transaction(), db.get_bind().pool.checkedout())))
    for _ in range(3):
        area_return._quietly(area_return._count, "completion", "KeyError, /a")
    assert sent == [(False, 0)]
    with db.engine.connect() as connection:
        assert connection.execute(text("SHOW lock_timeout")).scalar() == "0"


def test_alert_gives_up_when_the_admin_row_is_busy(use, pg_engine, admin, caplog) -> None:
    """관리자 줄을 쥔 일이 오류를 내도, 그 일이 제 잠금을 끝없이 기다리지 않는다."""
    use(4)
    with Session(pg_engine) as job:
        job.get(User, admin["user_id"], with_for_update=True)
        telling = threading.Thread(target=area_return._quietly, args=(area_return._tell_admins, "completion", "all"))
        telling.start()
        telling.join(timeout=4)
        gave_up = not telling.is_alive()
        job.rollback()
    telling.join(timeout=10)
    assert gave_up and _how_many(pg_engine) == (0, 1)  # 알리지 못해도 되돌렸다는 기록은 남는다
