"""새 코드에서 오류가 이어지면 그 구역이 저절로 옛 코드로 돌아가는지. 완료 구역을 DB 의 스위치로 켜고 진짜 요청을 실패시켜 본다.

어느 오류를 누구 탓으로 세는지는 ``test_area_return_blame.py``, 서버 여럿이 함께 셀 때와 DB 연결이 모자랄 때는
``tests/postgres/test_area_return_pg.py`` 가 본다.
"""
from __future__ import annotations

import datetime
import logging
import sys
from collections.abc import Iterator
from threading import Lock

import pytest
from flask import Flask, g
from sqlalchemy import event, text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

import db
from db import db_session
from foms.areas.completion.routes import api
from foms.areas.notify.schemas import choices, push_rules
from foms.core.area import one_job, uses_new
from foms.platform import area_return, area_switch
from foms.platform.http import _INTERNAL_ERROR_MESSAGE
from foms.services.datetime_kst import now_kst
from foms.services.notifications import choice_catalog, push_sender
from models import NotificationUserState, SecurityLog, User
from tests.support.area_return import LIST, alerts, blow_up, break_list, failures, start_deaf, store, stored, switch_on


@pytest.fixture(autouse=True)
def deaf(monkeypatch) -> Iterator[None]:
    yield from start_deaf(monkeypatch)


@pytest.fixture()
def is_on(app, monkeypatch) -> None:
    switch_on(monkeypatch, {"completion": "all"})


@pytest.mark.parametrize("mode, was", [("all", "모두 새 코드"), ("admin", "관리자만 새 코드")])
def test_third_error_brings_back_the_old_code(monkeypatch, auth_client, mode, was) -> None:
    switch_on(monkeypatch, {"completion": mode, "history": "all"})
    calls = break_list(monkeypatch, lambda: KeyError("손님 이름"))

    answers = [auth_client.get(LIST) for _ in range(4)]

    assert [answer.status_code for answer in answers] == [500, 500, 500, 200]
    assert {answer.json["message"] for answer in answers[:3]} == {_INTERNAL_ERROR_MESSAGE}  # 답은 지금과 같다
    assert len(calls) == 3  # 실패한 요청을 다시 부르지 않고, 네 번째는 새 코드에 닿지 않는다
    assert stored(area_switch.SETTING_KEY) == {"completion": "old", "history": "all"}
    seen = stored(area_switch.FAILURES_KEY)["completion"]
    assert seen.keys() == {"returned"} and seen["returned"]["times"] == 3
    assert seen["returned"]["why"] == f"KeyError, {LIST}"
    message = db_session.query(SecurityLog).filter(SecurityLog.message.like("구역 스위치%")).one().message
    assert message == f"구역 스위치 completion: {was} → 옛 코드 (오류가 이어져 저절로)"


def test_reason_keeps_only_the_kind_of_error(monkeypatch, auth_client, is_on) -> None:
    """오류 글에는 저장하려던 손님 이름과 전화번호가 들어 있다."""
    break_list(monkeypatch, lambda: IntegrityError("INSERT INTO orders", {"name": "손님 이름"}, Exception("손님 이름")))
    auth_client.get(LIST)
    assert [seen["why"] for seen in failures()] == [f"IntegrityError, {LIST}"]


def test_every_admin_is_told_once(monkeypatch, auth_client, is_on) -> None:
    db_session.add_all([User(username="boss2", password="x", name="둘째", role="ADMIN", is_active=True),
                        User(username="staff", password="x", name="직원", role="STAFF", team="SALES", is_active=True)])
    db_session.commit()
    break_list(monkeypatch, lambda: KeyError("x"))
    for _ in range(6):
        auth_client.get(LIST)
    [alert] = alerts()
    assert alert.title == "옛 화면으로 되돌렸습니다" and not alert.is_urgent
    assert alert.message == ("완료 화면의 새 코드에서 1시간 안에 오류가 3번 나서 옛 코드로 되돌렸습니다. "
                             "쓰시던 일은 그대로 하시면 됩니다.")
    told = db_session.query(User.username).join(NotificationUserState, NotificationUserState.user_id == User.id).filter(
        NotificationUserState.notification_id == alert.id)
    assert sorted(name for (name,) in told) == ["boss2", "testadmin"]


def test_errors_older_than_an_hour_do_not_count(monkeypatch, auth_client, is_on) -> None:
    def ago(minutes: int) -> dict[str, str]:
        return {"at": (now_kst() - datetime.timedelta(minutes=minutes)).isoformat(), "why": "KeyError, /x"}

    break_list(monkeypatch, lambda: KeyError("x"))
    store(area_switch.FAILURES_KEY, {"completion": {"recent": [ago(61), ago(59)]}})
    auth_client.get(LIST)
    assert stored(area_switch.SETTING_KEY) == {"completion": "all"}
    assert len(failures()) == 2
    auth_client.get(LIST)
    assert stored(area_switch.SETTING_KEY) == {"completion": "old"}


def test_nothing_happens_while_all_switches_are_off(app, auth_client, monkeypatch) -> None:
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))
    auth_client.get(LIST)  # 서버가 뜨고 스위치를 처음 읽는 것은 지금도 하는 일이다
    asked: list[str] = []

    def watch(_connection, _cursor, statement, parameters, *_rest) -> None:
        asked.append(f"{statement} {parameters}")

    monkeypatch.setattr("foms.services.cs.completion_feed.completion_view_for", lambda *_a: {}["없는 칸"])
    event.listen(db.engine, "before_cursor_execute", watch)
    try:
        for _ in range(4):
            auth_client.get(LIST)
    finally:
        event.remove(db.engine, "before_cursor_execute", watch)
    assert area_return._ear not in logging.getLogger().handlers
    assert asked and not [line for line in asked if "area_" in line]


def test_trouble_while_counting_never_reaches_the_request(monkeypatch, auth_client, is_on, caplog) -> None:
    break_list(monkeypatch, lambda: KeyError("x"))

    def stuck(*_args: object) -> None:
        raise OperationalError("SELECT 1", {}, Exception("DB 가 멈췄다"))

    with monkeypatch.context() as patch:
        patch.setattr(area_return, "_count_locked", stuck)
        answers = [auth_client.get(LIST) for _ in range(3)]
    assert [answer.status_code for answer in answers] == [500, 500, 500]
    assert caplog.text.count("새 코드에서 난 오류를 세지 못했습니다") == 3
    auth_client.get(LIST)
    assert len(failures()) == 1  # 다음 오류부터 다시 센다


def test_new_code_still_runs_when_listening_fails(monkeypatch, auth_client, is_on) -> None:
    def deaf_forever() -> None:
        raise RuntimeError("귀를 달지 못했다")

    monkeypatch.setattr(area_return, "listen", deaf_forever)
    calls: list[str] = []
    monkeypatch.setattr(api, "completion_rows", lambda *_a, **_k: calls.append("새 코드") or [])
    assert auth_client.get(LIST).status_code == 200 and calls == ["새 코드"]


def test_only_one_error_is_counted_at_a_time(app, monkeypatch, is_on, caplog) -> None:
    """앞 오류를 세느라 바쁘면 조금만 기다리고 그만둔다. 관리자에게 알리는 동안에는 다음 오류를 막지 않는다."""
    monkeypatch.setattr(area_return, "_WAIT_FOR_TURN", 0.01)
    monkeypatch.setattr(area_return, "_one_at_a_time", Lock())
    assert uses_new("completion")
    count = lambda: area_return._quietly(area_return._count, "completion", "KeyError, /x")  # noqa: E731
    with area_return._one_at_a_time:
        count()
    assert caplog.text.count("새 코드에서 난 오류를 세지 못했습니다") == 1 and failures() == []
    told: list[bool] = []
    monkeypatch.setattr(area_return, "_tell_admins", lambda *_a: told.append(area_return._one_at_a_time.locked()))
    for _ in range(3):
        count()
    assert told == [False]


def test_phone_alert_is_sent_after_saving(app, monkeypatch) -> None:
    """Redis 가 느려도 DB 연결을 쥐고 기다리지 않는다."""
    sent: list[tuple[int, bool]] = []
    monkeypatch.setattr(area_return, "enqueue_push_for_notification",
                        lambda notice_id, *, db: sent.append((notice_id, db.in_transaction())))
    area_return._tell_admins("completion", "all")
    assert sent == [(alerts()[0].id, False)]


@pytest.mark.parametrize("module", [push_sender, push_rules])
def test_phone_alert_does_not_depend_on_the_setting(monkeypatch, module) -> None:
    monkeypatch.setenv("FOMS_PUSH_P1_TYPES", "URGENT_CALL")
    assert module._should_push_type(area_return.NOTIFICATION_TYPE, False)


@pytest.mark.parametrize("module", [choice_catalog, choices])
def test_last_admin_cannot_turn_the_alert_off(module) -> None:
    assert "area_returned" in module.ADMIN_GUARDED_KEYS


def test_errors_are_counted_after_the_connection_is_returned_and_before_last_seen(app) -> None:
    """정리 함수는 등록한 차례의 거꾸로 돈다. 접속 시각을 적다 실패해도 오류는 이미 센 뒤여야 한다."""
    order = [work.__name__ for work in reversed(app.teardown_appcontext_funcs)]
    assert order.index("close_db") < order.index("count_noted") < order.index("write_last_seen")


def test_noted_errors_are_counted_once_per_request(app, monkeypatch) -> None:
    found: list[tuple[str, str]] = []
    monkeypatch.setattr(area_return, "_count", lambda *what: found.append(what))
    with app.app_context():
        g.setdefault(area_return._NOTED, {})["요청", "completion"] = "KeyError, /x"
        area_return.count_noted()
        area_return.count_noted()
        assert found == [("completion", "KeyError, /x")]


def test_one_request_counts_once(monkeypatch, auth_client, is_on) -> None:
    """한 요청이 여러 번 기록해도 한 번이다. 바깥에 앱 문맥이 있어 g 를 함께 쓰는 요청들은 저마다 센다."""
    def noisy(*_args: object, **_kwargs: object) -> None:
        for name in ("하나", "둘", "셋"):
            try:
                raise KeyError(name)
            except KeyError:
                logging.getLogger("x").exception("계속한다")
        raise KeyError("넷")

    monkeypatch.setattr(api, "completion_rows", noisy)
    auth_client.get(LIST)
    assert len(failures()) == 1
    with auth_client.application.app_context():
        auth_client.get(LIST)
        auth_client.get(LIST)
    assert stored(area_switch.SETTING_KEY) == {"completion": "old"}


@pytest.fixture()
def counted(monkeypatch) -> list[tuple[str, str]]:
    """앱 없이 도는 일에서 센 (구역, 까닭)."""
    monkeypatch.setattr(area_switch, "_read", lambda: {"completion": "all"})
    monkeypatch.setattr(area_switch, "_remembered", area_switch.Remembered(float("-inf"), {}))
    found: list[tuple[str, str]] = []
    monkeypatch.setattr(area_return, "_count", lambda *what: found.append(what))
    return found


def test_wrapped_job_that_logs_after_it_ended_is_counted_once(counted) -> None:
    log, error = logging.getLogger("x"), blow_up("foms/areas/completion/queries.py")
    with one_job():
        assert uses_new("completion")
    log.error("실패", exc_info=error)
    log.error("같은 오류를 한 번 더 적는다", exc_info=error)
    assert counted == [("completion", "KeyError, 저절로 도는 일")]


def test_side_of_the_last_job_is_kept_but_never_lent_to_a_request(counted) -> None:
    """아무 구역도 묻지 않은 일이 사이에 끝나도 앞 일의 쪽은 남는다. 요청은 제가 고른 쪽만 본다."""
    with one_job():
        assert uses_new("completion")
    with one_job():
        pass
    with Session(db.engine) as session:
        session.execute(text("select 1"))
    error = blow_up("foms/areas/completion/queries.py")
    with Flask("x").test_request_context("/"):
        area_return.note(error)
        assert not g.get(area_return._NOTED)
    area_return.note(error)
    assert counted == [("completion", "KeyError, 저절로 도는 일")]


def test_unwrapped_job_that_logs_after_rollback_is_counted(counted) -> None:
    with Session(db.engine) as session:
        session.execute(text("select 1"))
        assert uses_new("completion")
        session.rollback()
        logging.getLogger("x").error("실패", exc_info=blow_up("foms/areas/completion/queries.py"))
    assert counted == [("completion", "KeyError, 저절로 도는 일")]


def test_error_met_while_counting_is_not_counted_again(counted, monkeypatch) -> None:
    """세다가 난 오류도 새 구역을 지나온 길 위에 있다. 그것까지 세면 DB 가 멈춘 동안 끝없이 자기를 다시 부른다."""
    def count(*what: object) -> None:
        counted.append(what)
        if len(counted) < 5:
            logging.getLogger("x").error("세다가 실패", exc_info=blow_up("foms/areas/completion/queries.py"))

    monkeypatch.setattr(area_return, "_count", count)
    with one_job():
        assert uses_new("completion")
        area_return.note(blow_up("foms/areas/completion/queries.py"))
    assert len(counted) == 1


def test_failure_written_as_text_is_counted(counted) -> None:
    """워커(rq)는 실패한 잡을 예외를 붙이지 않고 글로만 적는다. 그때 처리하던 예외로 센다."""
    with one_job():
        assert uses_new("completion")
        try:
            raise blow_up("foms/areas/completion/queries.py")
        except KeyError:
            logging.getLogger("rq.worker").error("[Job 1] 실패")
    assert counted == [("completion", "KeyError, 저절로 도는 일")]


def test_rehearsal_and_local_switch_are_not_counted(counted, monkeypatch) -> None:
    error = lambda: blow_up("foms/areas/completion/queries.py")  # noqa: E731
    monkeypatch.setenv(area_switch.LOCAL_ENV, "completion")
    with one_job():
        assert uses_new("completion")
        area_return.note(error())
    monkeypatch.delenv(area_switch.LOCAL_ENV)
    area_switch.pretend({"completion": "all"})
    with one_job():
        assert uses_new("completion")
        area_return.note(error())
    assert counted == []


def test_alert_goes_out_through_the_old_code_of_the_broken_area(app, monkeypatch) -> None:
    """알림을 보내는 길에 방금 되돌린 구역이 있어도 알림은 옛 코드로 나간다. 감싼 일 안에서도 새로 정한다."""
    db_session.add(User(username="boss", password="x", name="대표", role="ADMIN", is_active=True))
    switch_on(monkeypatch, {"completion": "all"})
    sides: list[bool] = []
    send = area_return.fan_out_new_notification

    def watched(*args: object, **kwargs: object) -> object:
        sides.append(uses_new("completion"))
        return send(*args, **kwargs)

    monkeypatch.setattr(area_return, "fan_out_new_notification", watched)
    with one_job():
        assert uses_new("completion")
        for _ in range(3):
            area_return.note(blow_up("foms/areas/completion/queries.py"))
        assert uses_new("completion")  # 하던 일은 끝까지 한쪽으로 간다
    assert sides == [False] and stored(area_switch.SETTING_KEY) == {"completion": "old"}
    assert len(alerts()) == 1


def test_turning_on_again_starts_from_zero(monkeypatch, auth_client, is_on) -> None:
    break_list(monkeypatch, lambda: KeyError("x"))
    store(area_switch.FAILURES_KEY, {"history": {"recent": []}})
    for _ in range(3):
        auth_client.get(LIST)
    auth_client.post("/admin/area-switches", data={"area": "completion", "mode": "old"})
    assert "returned" in stored(area_switch.FAILURES_KEY)["completion"]  # 옛 코드로 둔 채면 까닭이 남는다
    auth_client.post("/admin/area-switches", data={"area": "completion", "mode": "all"})
    assert stored(area_switch.FAILURES_KEY) == {"history": {"recent": []}}
    for _ in range(2):
        auth_client.get(LIST)
    assert stored(area_switch.SETTING_KEY) == {"completion": "all"}


def test_page_tells_when_and_why(auth_client) -> None:
    def page(at: str) -> str:
        store(area_switch.FAILURES_KEY, {"history": {"recent": []}, "completion": {
            "returned": {"at": at, "why": "KeyError, /api/orders/<번호>/structured", "times": 3}}})
        return auth_client.get("/admin/area-switches").text

    first = page("2027-01-10T09:12:30+09:00")
    assert ("1월 10일 오전 9시 12분에 저절로 옛 코드로 돌아갔습니다. "
            "까닭: KeyError, /api/orders/&lt;번호&gt;/structured (1시간에 3번)") in first
    assert first.count("저절로 옛 코드로 돌아갔습니다") == 1
    assert "1월 10일 오후 12시에 저절로" in page("2027-01-10T12:00:00+09:00")


def test_address_keeps_no_number_or_name() -> None:
    small = Flask(__name__)
    small.add_url_rule("/api/orders/<int:order_id>/files/<path:name>/<day>", "x", lambda **_: "")
    with small.test_request_context("/api/orders/7/files/a/b.png/2027-01-02"):
        assert area_return._address() == "/api/orders/<번호>/files/<값>/<값>"


def test_area_name_reads_naturally(app, monkeypatch) -> None:
    monkeypatch.setattr(sys.modules["foms.services.notifications.recipients"], "users_who_turned_off", lambda *_a: set())
    area_return._tell_admins("as_board", "all")
    assert alerts()[0].message.startswith("AS 화면의 새 코드에서 ")
