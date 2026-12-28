"""두 연결이 같은 설정을 함께 고칠 때 한쪽 저장이 말없이 사라지지 않는지 확인한다."""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from foms.core import settings
from foms.core.db import is_lock_wait_timeout
from foms.services.installer_pay import settings as pay
from models import SystemSetting
from tests.postgres._helpers import wait_until_someone_waits

KEY = pay.SETTINGS_KEY
OLD = "000-1111"  # 옛 코드가 저장하는 값. 옛 코드는 전화번호 모양만 받는다.


@pytest.fixture
def connect(pg_engine):
    """앱과 같은 설정의 세션을 여는 함수. 시험이 끝나면 모두 닫고 설정 줄을 지운다."""
    opened = []

    def open_one():
        opened.append(sessionmaker(bind=pg_engine, autoflush=False)())
        return opened[-1]

    yield open_one
    for session in opened:
        session.rollback()
        session.close()
    with pg_engine.begin() as conn:
        conn.execute(SystemSetting.__table__.delete().where(SystemSetting.setting_key == KEY))


@pytest.fixture
def pool():
    with ThreadPoolExecutor(4) as threads:
        yield threads


def _saved(connect):
    now = settings.saved_setting(connect(), KEY)
    return now.value, now.version


def _put(connect, value):
    session = connect()
    settings.write_setting(session, KEY, value)
    session.commit()


def _add_name(session, name):
    """읽은 값에 이름 하나를 더해 다시 쓴다."""
    now = settings.locked_setting(session, KEY)
    settings.write_setting(session, KEY, {"이름": [*(now.value or {"이름": []})["이름"], name]})
    session.commit()
    return now.version


@pytest.mark.parametrize("there", [False, True])
@pytest.mark.parametrize("first_ends", ["commit", "rollback"])
def test_the_second_one_waits_and_reads_again(connect, pool, there, first_ends):
    if there:
        _put(connect, {"이름": ["처음"]})
    first, second = connect(), connect()
    now = settings.locked_setting(first, KEY)
    assert now.version == int(there)
    waiting = pool.submit(_add_name, second, "둘째")

    assert wait_until_someone_waits(first)
    names = [*(now.value or {"이름": []})["이름"], "첫째"]
    settings.write_setting(first, KEY, {"이름": names})
    getattr(first, first_ends)()

    kept = names if first_ends == "commit" else names[:-1]
    assert waiting.result(20) == int(there) + (first_ends == "commit")
    assert _saved(connect) == ({"이름": [*kept, "둘째"]}, int(there) + 1 + (first_ends == "commit"))


@pytest.mark.parametrize("version", [0, 1])
def test_only_one_of_many_screens_with_the_same_version_is_saved(connect, pool, version):
    if version:
        _put(connect, {"누가": "처음"})
    gate = threading.Barrier(4)

    def save(number):
        session = connect()
        gate.wait(20)
        try:
            settings.write_setting(session, KEY, {"누가": number}, expected_version=version)
        except settings.SettingConflictError as refused:
            session.rollback()
            return refused.current_version
        session.commit()
        return "저장"

    answers = list(pool.map(save, range(4)))

    assert sorted(answers, key=str) == [version + 1] * 3 + ["저장"]
    assert _saved(connect) == ({"누가": answers.index("저장")}, version + 1)


def _old_save(session, version):
    return pay.save_settings(session, {"office_phone": OLD}, base_version=version, actor_user_id=None)


def test_old_code_saving_between_our_read_and_write_is_not_overwritten(connect):
    new, old = connect(), connect()
    assert settings.locked_setting(new, KEY).version == 0
    _old_save(old, 0)
    old.commit()

    with pytest.raises(settings.SettingConflictError) as refused:
        settings.write_setting(new, KEY, {"office_phone": "새 코드"})
    new.rollback()

    assert refused.value.current_version == 1
    assert _saved(connect)[0]["office_phone"] == OLD


@pytest.mark.parametrize("old_ends", ["commit", "rollback"])
def test_old_code_creating_the_row_at_the_same_time(connect, pool, old_ends):
    new, old = connect(), connect()
    _old_save(old, 0)
    waiting = pool.submit(settings.write_setting, new, KEY, {"office_phone": "새 코드"}, expected_version=0)
    assert wait_until_someone_waits(old)
    getattr(old, old_ends)()

    if old_ends == "commit":
        with pytest.raises(settings.SettingConflictError) as refused:
            waiting.result(20)
        assert refused.value.current_version == 1
        assert new.execute(text("SELECT 1")).scalar() == 1  # 거절된 뒤에도 바깥 트랜잭션은 이어서 쓸 수 있다.
        new.rollback()
    else:
        waiting.result(20)
        new.commit()

    value, version = _saved(connect)
    assert (value["office_phone"], version) == (OLD if old_ends == "commit" else "새 코드", 1)


def test_old_code_waits_for_us_and_is_refused(connect, pool):
    _put(connect, {"office_phone": "처음"})
    new, old = connect(), connect()
    settings.write_setting(new, KEY, {"office_phone": "새 코드"}, expected_version=1)
    waiting = pool.submit(_old_save, old, 1)
    assert wait_until_someone_waits(new)
    new.commit()

    with pytest.raises(pay.InstallerPaySettingsError) as refused:
        waiting.result(20)

    assert refused.value.status == 409
    assert _saved(connect) == ({"office_phone": "새 코드"}, 2)


def test_waiting_for_a_missing_setting_also_gives_up_in_time(connect):
    first, second = connect(), connect()
    settings.locked_setting(first, KEY)
    second.execute(text("SET LOCAL lock_timeout = '200ms'"))

    with pytest.raises(OperationalError) as gave_up:
        settings.locked_setting(second, KEY)

    assert is_lock_wait_timeout(gave_up.value)
