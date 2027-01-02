"""달력 칸 색 저장에 읽지 못하는 버전 값이 올 때를 옛 코드와 견준다."""
from __future__ import annotations

import logging

import pytest

from db import db_session
from models import SecurityLog, SystemSetting
from tests.areas.ship_assign.conftest import modes  # noqa: F401
from tests.support.session_login import login_new_user

PATH = "/erp/dashboard/calendar-colors"


def _saved() -> list:
    db_session.rollback()
    db_session.expire_all()
    rows = db_session.query(SystemSetting).order_by(SystemSetting.setting_key).all()
    return [(row.setting_key, row.setting_value, row.version) for row in rows]


def _clear() -> None:
    db_session.rollback()
    db_session.query(SystemSetting).delete()
    db_session.query(SecurityLog).delete()
    db_session.commit()


def _logged() -> list:
    return [row.message for row in db_session.query(SecurityLog).order_by(SecurityLog.id)]


@pytest.mark.parametrize("version", ["abc", [1], {"a": 1}, "", "1.5", None, 0, 7])
def test_unreadable_version_is_treated_the_same(client, modes, caplog, version):  # noqa: F811
    login_new_user(client, "qa_admin", "ADMIN")
    payload = {"enabled": True, "yellow_from": 2500, "pink_from": 3000, "settings_version": version}
    answers = []
    for mode in ("off", "all"):
        modes["board"] = mode
        _clear()
        caplog.clear()
        response = client.post(PATH, json=payload)
        answers.append((response.status_code, response.get_json(), _saved(), _logged(),
                        [(r.levelno, r.getMessage()) for r in caplog.records if r.levelno >= logging.WARNING]))
    assert answers[1] == answers[0]
    assert answers[0][0] == (200 if version == 0 else 409), answers[0]
