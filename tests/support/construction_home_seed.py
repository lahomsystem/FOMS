"""시공 화면 준비물(tools/qa/fixtures/construction.py)을 시험 DB 에 심고, 끝나면 바꾼 설정을 되돌린다."""
from __future__ import annotations

import datetime as dt
import os
import tempfile
from collections.abc import Callable, Iterator
from types import SimpleNamespace
from typing import Any

import pytest
import time_machine
from flask import current_app
from sqlalchemy import text

from db import Base, db_session, engine
from foms.api.files import order_routes
from foms.services import storage
from models import Order, User
from tests.support.query_count import count_queries
from tools.qa.fixtures import _make_role_users, construction

#: 준비물이 '오늘'로 삼은 날.
TODAY = dt.date.fromisoformat(construction.TODAY)
#: 오늘 낮 두 시(한국 시각).
NOW = dt.datetime.combine(TODAY, dt.time(14), tzinfo=dt.timezone(dt.timedelta(hours=9)))
#: 오늘 · 내일 · 지난날 · 빈 날 · 해가 바뀐 날 · 재시공과 AS 가 겹친 주 · 쪽손님이 많은 달 · 날짜 없음 · 날짜가 아닌 글.
DAYS = ("2026-12-16", "2026-12-17", "2026-12-10", "2026-12-14", "2026-12-27", "2027-01-01", "2026-12-23", "2027-02-03",
        None, "모름")
#: (계정 이름표, '내 것만').
VIEWERS = (("admin", False), ("admin", True), ("installer", True), ("as_installer", True), ("sales", True),
           ("production", False), (None, False))

_INDEXES = "SELECT name, sql FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL"


def _index_sql() -> dict[str, str]:
    """시험 DB 의 색인마다 만든 문장."""
    with engine.begin() as conn:
        return {name: sql for name, sql in conn.execute(text(_INDEXES))}


def _restore_indexes(before: dict[str, str]) -> None:
    """준비물이 바꾼 유일 색인을 처음 꼴로 되돌린다. 심은 줄이 남아 있으면 다시 만들 수 없어 먼저 비운다."""
    changed = {name: sql for name, sql in _index_sql().items() if before.get(name) != sql}
    db_session.remove()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
        for name in changed:
            conn.execute(text(f"DROP INDEX {name}"))
            conn.execute(text(before[name]))


class Seeded:
    """심은 주문과 계정을 이름으로 찾는다."""

    def __init__(self, user_ids: dict[str, int]) -> None:
        self._user_ids = user_ids

    def user(self, label: str | None) -> Any:
        """이름표의 계정. None 이면 로그인하지 않은 사람."""
        return db_session.get(User, self._user_ids[label]) if label else None

    def orders(self) -> list[Order]:
        """쪽을 넘기려고 넣은 집을 뺀 모든 주문을 번호 차례로."""
        return db_session.query(Order).filter(~Order.customer_name.like("쪽손님%")).order_by(Order.id).all()

    def order(self, name: str) -> Order:
        """손님 이름으로 주문 하나."""
        return db_session.query(Order).filter_by(customer_name=name).one()


@pytest.fixture
def seeded(app: Any, monkeypatch: pytest.MonkeyPatch, tmp_path: Any) -> Iterator[Seeded]:
    """시공 화면의 갈래마다 주문 하나씩 있는 DB."""
    for name in ("FOMS_REMAKE_ENABLED", "FOMS_ITEM_CONSTRUCTION_DONE_ENABLED"):
        monkeypatch.setenv(name, "1")
    monkeypatch.setenv("UPLOAD_FOLDER", os.environ.get("UPLOAD_FOLDER", str(tmp_path)))
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setattr(storage, "_storage_instance", None)
    # 작은 그림은 뒤에서 따로 도는 일이 만든다. 시험이 끝난 뒤에 DB 를 건드리지 않게 만들지 않는다.
    monkeypatch.setattr(order_routes, "schedule_order_attachment_thumbnail_generation", lambda *_args: None)
    monkeypatch.setitem(app.config, "WRITE_GUARD_ENABLED", app.config.get("WRITE_GUARD_ENABLED", True))
    indexes = _index_sql()
    admin = User(username="qa_admin", password="x", role="ADMIN", name="시험관리", is_active=True)
    db_session.add(admin)
    db_session.commit()
    users = _make_role_users(User, db_session, construction.LOGINS)
    ids = {"admin": admin.id, **{label: user.id for label, user in users.items()}}
    construction.seed(SimpleNamespace(flask_app=app, db_session=db_session, user=admin, users=users))
    db_session.remove()
    with time_machine.travel(NOW, tick=False), app.app_context():
        yield Seeded(ids)
    _restore_indexes(indexes)


def _fresh(call: Callable[[], Any]) -> tuple[Any, int]:
    """새 요청에서 부른 답과 쿼리 수. 앞에서 읽어 둔 주문과 요청마다 기억하는 설정을 모두 잊고 부른다."""
    db_session.expunge_all()
    with current_app.test_request_context():
        return count_queries(call)


def same(old: Callable[[], Any], new: Callable[[], Any], case: Any = "") -> Any:
    """두 함수의 답과 쿼리 수가 같은지 보고, 답을 돌려준다.

    서버가 한 번만 읽고 기억하는 설정이 먼저 부른 쪽에만 더해지지 않게, 옛 함수를 한 번 미리 부른다.
    """
    _fresh(old)
    old_answer, old_count = _fresh(old)
    new_answer, new_count = _fresh(new)
    assert new_answer == old_answer, case
    assert new_count == old_count, case
    return new_answer
