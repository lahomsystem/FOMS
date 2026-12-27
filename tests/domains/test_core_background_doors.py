"""뒤에서 도는 일이 쓰는 문: 따로 커밋하는 세션, 뒷일의 기록 줄, 실시간 연결, 세션에 적힌 사용자 번호."""

from __future__ import annotations

from typing import Any

import pytest
from flask import session as web_session
from sqlalchemy.dialects import postgresql

from db import db_session
from foms.core import auth, realtime, settings
from foms.core.company import company_id
from foms.core.db import new_session
from models import SystemSetting

KEY = "core_background_doors_test"


@pytest.mark.usefixtures("app")
def test_a_new_session_commits_on_its_own():
    db_session.add(SystemSetting(setting_key=KEY, setting_value={"n": 1}))
    db_session.commit()

    with new_session() as mine:
        assert mine is not db_session()
        settings.job_record(mine, KEY).setting_value = {"n": 2}
        mine.commit()

    db_session.expire_all()
    assert settings.job_record(db_session, KEY).setting_value == {"n": 2}


def test_an_unknown_company_gets_no_session():
    token = company_id.set(999)
    try:
        with pytest.raises(LookupError):
            new_session()
    finally:
        company_id.reset(token)


@pytest.mark.usefixtures("app")
def test_job_record_is_made_once_and_keeps_its_version():
    assert settings.job_record(db_session, KEY) is None
    assert settings.locked_job_record(db_session, KEY) is None

    settings.new_job_record(db_session, KEY, "뒷일 기록").setting_value = {"보냄": 1}
    db_session.commit()
    row = settings.locked_job_record(db_session, KEY)
    row.setting_value = {"보냄": 2}
    db_session.commit()

    row = settings.job_record(db_session, KEY)
    assert (row.setting_value, row.version, row.description) == ({"보냄": 2}, 1, "뒷일 기록")


@pytest.mark.usefixtures("app")
def test_locked_job_record_reads_what_someone_else_just_saved():
    settings.new_job_record(db_session, KEY, "뒷일 기록").setting_value = {"n": 1}
    db_session.commit()
    assert settings.job_record(db_session, KEY).setting_value == {"n": 1}

    with new_session() as other:
        settings.job_record(other, KEY).setting_value = {"n": 2}
        other.commit()

    assert settings.locked_job_record(db_session, KEY).setting_value == {"n": 2}


def test_locked_job_record_asks_for_a_row_lock():
    asked: list[Any] = []

    class Session:
        def get(self, model: Any, key: str, **options: Any) -> None:
            asked.append((model, key, options))

    settings.locked_job_record(Session(), KEY)
    settings.job_record(Session(), KEY)

    assert asked == [(SystemSetting, KEY, {"populate_existing": True, "with_for_update": True}), (SystemSetting, KEY, {})]
    assert "FOR UPDATE" in str(db_session.query(SystemSetting).with_for_update().statement.compile(dialect=postgresql.dialect()))


@pytest.mark.parametrize("written", [None, "", "글자", " 12 ", 12])
def test_signed_in_value_is_given_as_written(app: Any, written: Any):
    with app.test_request_context("/"):
        web_session["user_id"] = written
        assert auth.signed_in_value() == written
    assert auth.signed_in_value() is None


def test_live_socket_is_what_the_app_was_started_with(app: Any, monkeypatch: pytest.MonkeyPatch):
    socket = object()
    monkeypatch.setitem(app.config, "_SOCKETIO_INSTANCE", socket)
    with app.app_context():
        assert realtime.has_app_context() and realtime.live_socket() is socket
        monkeypatch.delitem(app.config, "_SOCKETIO_INSTANCE")
        assert realtime.live_socket() is None
    assert not realtime.has_app_context()
    with pytest.raises(RuntimeError):
        realtime.live_socket()
