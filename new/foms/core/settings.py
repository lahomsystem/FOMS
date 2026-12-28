"""화면이나 뒷일이 저장해 둔 설정값과 서버에 넣어 둔 환경 값, 함께 배포되는 자료 파일을 찾는 문."""

from __future__ import annotations

import copy
import os
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, scoped_session
from sqlalchemy.orm.attributes import flag_modified

from foms.platform.sentry_setup import resolve_environment
from foms.services.feature_flags import env_bool
from models import SystemSetting

__all__ = [
    "JobRecord",
    "SavedSetting",
    "SettingConflictError",
    "data_file",
    "env_bool",
    "env_is_set",
    "env_text",
    "flag",
    "is_production",
    "job_record",
    "locked_job_record",
    "locked_setting",
    "new_job_record",
    "read_setting",
    "saved_setting",
    "saved_settings",
    "write_setting",
]

#: 기능 스위치를 읽을 때 쓰는 이름. `env_bool` 과 같은 함수다.
flag = env_bool

#: 뒷일이 어디까지 했는지 적어 두는 줄. 적은 것은 `setting_value` 에 있다.
JobRecord = SystemSetting

_DATA_FOLDER = Path(__file__).resolve().parents[2] / "data"

#: 판 번호를 아예 적지 않았다는 표. 화면이 빠뜨려 None 이 넘어온 것과 가른다.
_NOT_GIVEN: Any = object()

#: 세션의 `info` 에 '이번 트랜잭션에서 잠갔는데 줄이 없던 설정'을 적어 두는 자리.
_SEEN_ABSENT = "settings_seen_absent"


@dataclass(frozen=True)
class SavedSetting:
    """저장된 설정 한 줄. 값과 판 번호를 한 번에 읽어 서로 어긋나지 않는다.

    Attributes:
        value: 저장된 모양 그대로의 사본. 줄이 없으면 None 이다.
        version: 판 번호. 줄이 없으면 0 이다.
    """

    value: Any
    version: int


class SettingConflictError(RuntimeError):
    """화면이 읽어 간 뒤에 다른 사람이 설정을 먼저 바꿨다.

    Attributes:
        status_code: 화면에 줄 HTTP 상태.
        error_code: 화면이 까닭을 알아보는 글자.
        current_version: 지금 저장돼 있는 판 번호.
    """

    status_code = 409
    error_code = "REVISION_CONFLICT"

    def __init__(self, current_version: int) -> None:
        super().__init__(f"settings_version mismatch; current={current_version}")
        self.current_version = current_version


def saved_setting(db: Session | scoped_session, key: str, *, fresh: bool = False) -> SavedSetting:
    """설정 한 줄의 값과 판 번호를 함께 읽는다. 화면에 판 번호를 내줄 때는 반드시 이것을 쓴다.

    Args:
        db: `foms.core.db.get_db` 가 내준 세션.
        key: `system_settings` 표의 이름.
        fresh: 이 세션이 먼저 읽어 둔 것을 쓰지 않고 DB 에서 다시 읽는다. 잠그지는 않으니, 고쳐 쓸 때는
            `locked_setting` 을 쓴다. 이 줄을 고치기 전에 읽는다. 고쳐 놓고 아직 DB 에 내려보내지 않은 것은 사라진다.
    """
    return _saved(db.get(SystemSetting, key, populate_existing=fresh))


def saved_settings(db: Session | scoped_session, keys: Iterable[str]) -> dict[str, SavedSetting]:
    """이름을 여럿 주면 저장된 줄만 골라 한 번에 읽는다. 날마다 한 줄씩 쌓이는 기록을 한 달 치 읽을 때 쓴다.

    Returns:
        이름 → 값과 판 번호. 줄이 없는 이름은 들어 있지 않다.
    """
    rows = db.query(SystemSetting).filter(SystemSetting.setting_key.in_(list(keys))).all()
    return {row.setting_key: _saved(row) for row in rows}


def read_setting(db: Session | scoped_session, key: str) -> dict[str, Any]:
    """dict 로 저장해 둔 설정의 값을 돌려준다.

    Returns:
        저장된 값의 사본. 줄이 없거나 값이 비었으면 빈 dict.

    Raises:
        TypeError: 목록처럼 dict 가 아닌 것이 저장돼 있을 때. 빈 값으로 알고 덮어쓰지 않게 멈춘다.
    """
    value = saved_setting(db, key).value
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise TypeError(f"설정 {key!r} 에는 dict 가 아니라 {type(value).__name__} 가 저장돼 있습니다. saved_setting 으로 읽으세요.")
    return value


def locked_setting(db: Session | scoped_session, key: str) -> SavedSetting:
    """설정 한 줄을 잠그고 가장 최근 값과 판 번호를 돌려준다. 읽은 값을 고쳐 다시 쓸 때 쓴다.

    잠금은 부르는 쪽이 커밋하거나 되돌릴 때 풀린다. 줄이 없어도 잠기지만 줄을 만들지는 않는다.
    """
    row = _locked_row(db, key)
    if row is None:
        _seen_absent(db).add(key)
    else:
        _seen_absent(db).discard(key)
    return _saved(row)


def write_setting(
    db: Session | scoped_session,
    key: str,
    value: Any,
    *,
    expected_version: int | None = _NOT_GIVEN,
    description: str | None = None,
) -> None:
    """설정 한 줄의 값을 바꾸고 판 번호를 하나 올린다. 줄이 없으면 1판으로 만든다.

    커밋도 되돌리기도 부르는 쪽이 한다. 다른 저장과 함께 되거나 함께 안 되게 하려는 것이다.

    Args:
        expected_version: 화면이 읽어 간 판 번호. 줄이 없을 때 읽었으면 0 이다. 화면이 빠뜨려 None 이면 거절한다.
            화면 없이 도는 뒷일만 이 칸을 아예 적지 않는다. 그러면 견주지 않고 저장한다.
        description: 무슨 설정인지 적은 글. 줄을 새로 만들 때만 적힌다.

    Raises:
        SettingConflictError: 판 번호가 다르거나, 줄이 없다고 본 뒤에 다른 쪽이 먼저 만들었을 때. 값은 바뀌지 않는다.
    """
    row = _locked_row(db, key)
    current = _saved(row).version
    made_by_other = row is not None and key in _seen_absent(db)
    if made_by_other or (expected_version is not _NOT_GIVEN and expected_version != current):
        raise SettingConflictError(current)
    kept = copy.deepcopy(value)
    if row is None:
        _add_row(db, SystemSetting(setting_key=key, setting_value=kept, version=1, description=description))
        _seen_absent(db).discard(key)
        return
    row.setting_value = kept
    row.version = current + 1
    flag_modified(row, "setting_value")
    db.flush()  # 세션이 저절로 내려보내지 않아, 이어서 잠그고 읽으면 방금 쓴 값이 옛 값으로 덮인다.


def job_record(db: Session | scoped_session, key: str) -> JobRecord | None:
    """뒷일이 어디까지 했는지 적어 둔 줄을 그대로 준다. 아직 없으면 None 이다.

    사람이 화면에서 고치는 설정에는 쓰지 않는다. 판 번호를 견주지도 올리지도 않아, 둘이 함께 고치면 하나가 사라진다.
    """
    return db.get(JobRecord, key)


def locked_job_record(db: Session | scoped_session, key: str) -> JobRecord | None:
    """뒷일의 기록 줄을 잠그고 가장 최근 값으로 읽는다. 다른 서버가 쥐고 있으면 끝날 때까지 기다린다.

    줄이 아직 없으면 잠그지 못한다. 처음 만드는 일이 겹치지 않게 하는 것은 부르는 쪽이 맡는다.
    """
    return db.get(JobRecord, key, populate_existing=True, with_for_update=True)


def new_job_record(db: Session | scoped_session, key: str, description: str) -> JobRecord:
    """뒷일의 기록 줄을 새로 만들어 세션에 넣는다. 값을 적고 커밋하는 것은 부르는 쪽이 한다."""
    row = JobRecord(setting_key=key, description=description, version=1)
    db.add(row)
    return row


def _saved(row: SystemSetting | None) -> SavedSetting:
    if row is None:
        return SavedSetting(None, 0)
    return SavedSetting(copy.deepcopy(row.setting_value), int(row.version or 0))


def _locked_row(db: Session | scoped_session, key: str) -> SystemSetting | None:
    """줄을 잠가 돌려준다. 줄이 없으면 이름으로 잠그고, 기다리는 사이에 생겼는지 다시 본다.

    SQLite 는 쓰는 쪽이 하나뿐이라 이름으로 잠그지 않는다.
    """
    row = db.get(SystemSetting, key, populate_existing=True, with_for_update=True)
    if row is None and db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": f"foms:setting:{key}"})
        row = db.get(SystemSetting, key, populate_existing=True, with_for_update=True)
    return row


def _seen_absent(db: Session | scoped_session) -> set[str]:
    """이번 트랜잭션에서 잠갔을 때 줄이 없던 설정 이름들.

    옛 코드는 이름으로 거는 잠금을 모른 채 줄을 만든다. 그 줄을 못 본 채 덮지 않으려고 적어 둔다.
    """
    now = db.connection().get_transaction()
    seen_in, keys = db.info.get(_SEEN_ABSENT, (None, set()))
    if seen_in is not now:
        keys = set()
        db.info[_SEEN_ABSENT] = (now, keys)
    return keys


def _add_row(db: Session | scoped_session, row: SystemSetting) -> None:
    """새 줄을 넣는다. 옛 코드가 먼저 만들어 둔 줄이 있으면 덮지 않고 거절한다."""
    key = row.setting_key
    db.flush()  # 부르는 쪽이 넣어 둔 다른 줄의 오류를 아래에서 설정이 겹친 것으로 잘못 보지 않게 한다.
    try:
        with db.begin_nested():
            db.add(row)
    except IntegrityError as error:
        made = db.get(SystemSetting, key, populate_existing=True)
        raise SettingConflictError(_saved(made).version) from error


def data_file(name: str) -> Path:
    """저장소의 `data` 폴더에 있는 파일의 길. 서버를 어느 폴더에서 띄웠든 같다."""
    return _DATA_FOLDER / name


def env_text(name: str, default: str = "") -> str:
    """환경 값을 앞뒤 빈칸을 떼고 돌려준다. 없거나 빈칸뿐이면 `default` 다."""
    return (os.environ.get(name) or "").strip() or default


def env_is_set(name: str) -> bool:
    """환경 값이 적혀 있는지. `env_text` 와 달리 빈칸만 적혀 있어도 적힌 것으로 본다."""
    return bool(os.environ.get(name))


def is_production() -> bool:
    """직원과 손님이 쓰는 운영 서버인지 판정한다. 확실하지 않으면 아니라고 답한다.

    스테이징도 Railway 환경 이름이 production 이라서, 프로젝트 이름까지 운영일 때만 운영으로 본다.
    """
    return resolve_environment() == "production" and env_text("RAILWAY_PROJECT_NAME").endswith("-PRODUCTION")
