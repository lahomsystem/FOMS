"""화면이나 뒷일이 저장해 둔 설정값과 서버에 넣어 둔 환경 값, 함께 배포되는 자료 파일을 찾는 문."""

from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, scoped_session
from sqlalchemy.orm.attributes import flag_modified

from foms.platform.sentry_setup import resolve_environment
from foms.services.feature_flags import env_bool
from models import SystemSetting

__all__ = [
    "SettingConflictError",
    "data_file",
    "env_bool",
    "env_text",
    "flag",
    "is_production",
    "locked_setting",
    "read_setting",
    "setting_version",
    "write_setting",
]

#: 기능 스위치를 읽을 때 쓰는 이름. `env_bool` 과 같은 함수다.
flag = env_bool

_DATA_FOLDER = Path(__file__).resolve().parents[2] / "data"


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


def read_setting(db: Session | scoped_session, key: str) -> dict[str, Any]:
    """설정 한 줄의 값을 돌려준다.

    Args:
        db: `foms.core.db.get_db` 가 내준 세션.
        key: `system_settings` 표의 이름.

    Returns:
        저장된 값의 사본. 줄이 없거나 저장된 모양이 dict 가 아니면 빈 dict.
    """
    row = db.get(SystemSetting, key)
    value = row.setting_value if row is not None else None
    return dict(value) if isinstance(value, dict) else {}


def setting_version(db: Session | scoped_session, key: str) -> int:
    """설정 한 줄의 판 번호. 화면이 읽어 갔다가 저장할 때 함께 보내, 그사이 남이 고쳤는지 견준다. 줄이 없으면 0 이다."""
    row = db.get(SystemSetting, key)
    return int(row.version or 0) if row is not None else 0


def locked_setting(db: Session | scoped_session, key: str) -> dict[str, Any]:
    """설정 한 줄을 잠그고 가장 최근 값을 돌려준다. 읽은 값을 고쳐 다시 쓸 때 쓴다.

    잠금은 부르는 쪽이 커밋하거나 되돌릴 때 풀린다. 줄이 없으면 빈 줄을 만들어 잠근다.

    Returns:
        저장된 값의 사본. 저장된 모양이 dict 가 아니면 빈 dict.
    """
    value = _locked_row(db, key).setting_value
    return copy.deepcopy(value) if isinstance(value, dict) else {}


def write_setting(
    db: Session | scoped_session, key: str, value: Any, *, expected_version: int | None = None
) -> None:
    """설정 한 줄의 값을 바꾸고 판 번호를 하나 올린다. 줄이 없으면 만든다.

    커밋도 되돌리기도 부르는 쪽이 한다. 다른 저장과 함께 되거나 함께 안 되게 하려는 것이다.

    Args:
        expected_version: 화면이 읽어 간 판 번호. 줄이 없을 때 읽었으면 0 이다.
            주지 않으면 견주지 않고 덮어쓴다.

    Raises:
        SettingConflictError: 지금 판 번호가 `expected_version` 과 다를 때. 값은 바뀌지 않는다.
    """
    row = _locked_row(db, key)
    current = int(row.version or 0)
    if expected_version is not None and expected_version != current:
        raise SettingConflictError(current)
    row.setting_value = copy.deepcopy(value)
    row.version = current + 1
    flag_modified(row, "setting_value")
    db.flush()  # 세션이 저절로 내려보내지 않아, 이어서 잠그고 읽으면 방금 쓴 값이 옛 값으로 덮인다.


def _locked_row(db: Session | scoped_session, key: str) -> SystemSetting:
    """줄을 잠가 돌려준다. 다른 요청이 같은 줄을 먼저 만들었으면 그 줄을 잠근다."""
    row = db.get(SystemSetting, key, populate_existing=True, with_for_update=True)
    if row is not None:
        return row
    row = SystemSetting(setting_key=key, setting_value={}, version=0)
    try:
        with db.begin_nested():
            db.add(row)
    except IntegrityError:
        return db.get_one(SystemSetting, key, populate_existing=True, with_for_update=True)
    return row


def data_file(name: str) -> Path:
    """저장소의 `data` 폴더에 있는 파일의 길. 서버를 어느 폴더에서 띄웠든 같다."""
    return _DATA_FOLDER / name


def env_text(name: str, default: str = "") -> str:
    """환경 값을 앞뒤 빈칸을 떼고 돌려준다. 없거나 빈칸뿐이면 `default` 다."""
    return (os.environ.get(name) or "").strip() or default


def is_production() -> bool:
    """직원과 손님이 쓰는 운영 서버인지 판정한다. 확실하지 않으면 아니라고 답한다.

    스테이징도 Railway 환경 이름이 production 이라서, 프로젝트 이름까지 운영일 때만 운영으로 본다.
    """
    return resolve_environment() == "production" and env_text("RAILWAY_PROJECT_NAME").endswith("-PRODUCTION")
