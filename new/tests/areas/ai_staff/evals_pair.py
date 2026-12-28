"""평가 코드의 옛 자리와 새 자리를 같은 자료로 돌려 견줄 때 쓰는 도우미."""

from __future__ import annotations

import contextlib
import importlib.util
import logging
from types import ModuleType
from typing import Any, Iterator

import pytest
from sqlalchemy import event, select

from db import db_session, engine
from models import AiStaffEvalMark, CsAgentTurn, SecurityLog, SystemSetting
from tests.support.area_paths import AREAS_ENV


def on_the_old_side(name: str) -> ModuleType:
    """시험 재료 모듈을 스위치를 끈 채 따로 한 벌 불러온다. 어느 스위치를 켜고 돌려도 재료가 옛 자리의 클래스로 만들어진다."""
    spec = importlib.util.find_spec(name)
    assert spec is not None and spec.loader is not None, name
    copy = importlib.util.module_from_spec(spec)
    with pytest.MonkeyPatch.context() as patch:
        patch.delenv(AREAS_ENV, raising=False)
        spec.loader.exec_module(copy)
    return copy


def share_imports(monkeypatch: pytest.MonkeyPatch, old: ModuleType, new: ModuleType) -> None:
    """새 모듈이 다른 곳에서 가져온 것을 옛 모듈이 가져온 것으로 맞춘다. 그러면 두 모듈의 다른 점은 제 본문뿐이다.

    옮기는 동안에는 예외 같은 클래스가 옛 자리와 새 자리에 따로 있어, 맞추지 않으면 한쪽이 던진 것을 다른 쪽이 잡지 못한다."""
    for name, value in list(vars(new).items()):
        borrowed = isinstance(value, ModuleType) or getattr(value, "__module__", None) not in (None, new.__name__)
        if not name.startswith("__") and borrowed and hasattr(old, name):
            monkeypatch.setattr(new, name, getattr(old, name))


class Handler(logging.Handler):
    """남긴 기록의 정도와 글만 모은다(로거 이름은 자리마다 다르다)."""

    def __init__(self, names: tuple[str, ...], seen: list[Any]) -> None:
        super().__init__()
        self.names, self.seen = names, seen

    def emit(self, record: logging.LogRecord) -> None:
        if record.name in self.names:
            self.seen.append(("기록", record.levelname, record.getMessage()))


@contextlib.contextmanager
def watched(*modules: ModuleType) -> Iterator[list[Any]]:
    """안에서 보낸 SQL 글, 커밋, 되돌리기, 두 모듈이 남긴 기록을 일어난 차례로 모은다.

    설정 표를 읽고 쓰는 SQL 과 저장점은 뺀다. 새 코드는 설정 문으로 써서 잠그고 읽는 횟수가 다르고, 줄을 만들 때 저장점을 쓴다. 저장된 값은 `stored` 가 견준다.
    """
    seen: list[Any] = []

    def sql(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        if "system_settings" not in statement and "SAVEPOINT" not in statement:
            seen.append(("SQL", statement))

    def commit(_conn: Any) -> None:
        seen.append("커밋")

    def rollback(_conn: Any) -> None:
        seen.append("되돌림")

    handler = Handler(tuple(module.__name__ for module in modules), seen)
    loggers = [logging.getLogger(module.__name__) for module in modules]
    levels = [logger.level for logger in loggers]
    hooks = (("before_cursor_execute", sql), ("commit", commit), ("rollback", rollback))
    for name, hook in hooks:
        event.listen(engine, name, hook)
    for logger in loggers:
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    try:
        yield seen
    finally:
        for name, hook in hooks:
            event.remove(engine, name, hook)
        for logger, level in zip(loggers, levels):
            logger.removeHandler(handler)
            logger.setLevel(level)


def clear() -> None:
    """앞 자리가 남긴 줄을 지워 두 자리가 같은 바닥에서 시작하게 한다."""
    db_session.rollback()
    for model in (AiStaffEvalMark, SecurityLog, SystemSetting, CsAgentTurn):
        db_session.query(model).delete()
    db_session.commit()
    db_session.remove()


def stored() -> dict[str, Any]:
    """저장된 설정 줄, 감사 줄, 채점 줄."""
    db_session.rollback()
    settings = db_session.scalars(select(SystemSetting).order_by(SystemSetting.setting_key)
                                  .execution_options(populate_existing=True))
    logs = db_session.scalars(select(SecurityLog).order_by(SecurityLog.id))
    marks = db_session.scalars(select(AiStaffEvalMark).order_by(AiStaffEvalMark.id))
    skip = ("id", "created_at", "updated_at")  # 돌린 때에 따라 달라지는 칸
    columns = [column.name for column in AiStaffEvalMark.__table__.columns if column.name not in skip]
    return {"설정": [(row.setting_key, row.setting_value, row.version, row.description) for row in settings],
            "감사": [(row.action, row.user_id, row.message, row.detail) for row in logs],
            "채점": [{name: getattr(row, name) for name in columns} for row in marks]}
