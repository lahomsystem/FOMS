"""옛 코드와 새 코드를 같은 자료 위에서 차례로 돌려 견주는 도우미."""

from __future__ import annotations

import itertools
import json
import uuid
from collections.abc import Callable
from datetime import datetime
from typing import Any

import app as _app  # noqa: F401 — 구역 코드를 혼자 불러오면 서로 물고 도니 앱을 먼저 불러온다
from db import Base, db_session
from models import Order, SystemSetting
from tests.support.users import create_user

NOW = datetime(2026, 3, 10, 1, 0, 0)
_SEQ = itertools.count(1)


def person(role: str = "STAFF", team: str | None = "DRAWING") -> Any:
    """지어낸 직원. 세션이 닫혀도 쓸 수 있는 값만 담는다."""
    number = next(_SEQ)
    return create_user(f"same-wizard-{number}", f"지어낸 직원 {number}", role=role, team=team, returns="snapshot")


def order(structured: Any = None, *, name: str = "지어낸 손님", **changed: Any) -> int:
    """지어낸 주문. `CLAUDE-TEST-` 로 시작하는 이름은 조각 기억이 세지 않아서, 세어야 하는 주문은 다른 이름을 쓴다."""
    values = {"received_date": "2026-03-02", "phone": "010-0000-0000", "address": "지어낸 주소", "product": "붙박이장",
              "status": "DRAWING", "is_erp_order": True, **changed}
    row = Order(customer_name=name, structured_data=structured, **values)
    db_session.add(row)
    db_session.commit()
    return row.id


def store(key: str, value: Any, version: int = 3) -> None:
    """설정 한 줄을 미리 넣는다."""
    db_session.add(SystemSetting(setting_key=key, setting_value=value, version=version, description="지어낸 설명"))
    db_session.commit()


def _shown(value: Any) -> Any:
    """때는 있는지만, 바이트는 글자로, 나머지는 그대로 적는다."""
    if isinstance(value, datetime):
        return "<때>"
    return value.hex() if isinstance(value, bytes) else str(value)


def text(value: Any) -> str:
    """키 차례까지 견주려고 글자로 바꾼다."""
    return json.dumps(value, ensure_ascii=False, default=_shown)


def saved() -> dict[str, str]:
    """줄이 하나라도 있는 모든 표의 지금 값."""
    db_session.flush()
    rows = {table.name: [dict(row) for row in db_session.execute(table.select()).mappings()]
            for table in Base.metadata.sorted_tables}
    return {name: text(found) for name, found in rows.items() if found}


def _shape(answer: Any) -> Any:
    """결과 객체는 담긴 값으로 푼다."""
    return vars(answer) if type(answer).__name__ == "PresetUpdateResult" else answer


def tried(run: Callable[[], Any]) -> list[Any]:
    """부른 결과. 오류가 나면 이름 · 글 · 답에 쓰는 값들을 적는다."""
    try:
        return ["답", text(_shape(run()))]
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        extra = [getattr(error, name, None) for name in ("status_code", "error_code", "current_version")]
        return [type(error).__name__, str(error), *extra]


def same(monkeypatch: Any, old: Callable[[], Any], new: Callable[[], Any]) -> tuple[Any, dict[str, Any]]:
    """옛것과 새것을 차례로 돌려 답과 모든 표가 같은지 보고, (답, 표)를 풀어서 준다. 저장은 그때마다 되돌린다."""
    seen = []
    for run in (old, new):
        numbers = itertools.count(1)
        monkeypatch.setattr(uuid, "uuid4", lambda numbers=numbers: uuid.UUID(int=next(numbers)))
        answer = tried(run)
        seen.append((answer, saved()))
        db_session.rollback()
        db_session.expire_all()
    assert seen[1] == seen[0]
    answer, tables = seen[0]
    return (json.loads(answer[1]) if answer[0] == "답" else answer), {name: json.loads(rows) for name, rows in tables.items()}
