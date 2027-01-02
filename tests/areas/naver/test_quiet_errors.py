"""네이버 쪽에서 드물게 타는 갈래를 옛 코드와 견준다.

답과 남은 줄은 견줌 틀이 보고, 서버 기록은 여기서 따로 견준다.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from typing import Any

import pytest
from sqlalchemy import event, insert, select
from sqlalchemy.exc import OperationalError

from db import db_session
from models import NaverSettleSyncRun, SystemSetting, User
from tests.areas.naver.samples import link, order
from tests.areas.naver.test_twin_s1 import _sync, seeded  # noqa: F401 - seeded 는 이름으로 가져다 쓴다
from tests.support.naver_twin import DB

SAVE = "naver_ingest:naver_ingest_save_reject_templates"
KEY = "naver_reject_templates"
ITEMS = [{"label": "늦은 반품", "text": "기간이 지나 반품이 어렵습니다."}]


@pytest.fixture
def boss(app, monkeypatch) -> int:
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_ENABLED", "1")
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_COHORT", "all")
    user = User(username="quiet_naver", password="x", role="ADMIN", name="홍길동")
    db_session.add(user)
    db_session.commit()
    return user.id


def _post(**body: Any) -> dict[str, Any]:
    return {"path": "/admin/naver-ingest/reject-templates", "method": "POST", "json": body}


def _notes(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str, bool]]:
    return [(one.levelname, one.getMessage(), bool(one.exc_info))
            for one in caplog.records if one.getMessage().startswith("[NAVER]")]


def _same_notes(caplog: pytest.LogCaptureFixture) -> list[tuple[str, str, bool]]:
    """옛것이 먼저 돌고 새것이 돈다. 앞 절반과 뒤 절반이 같아야 한다."""
    notes = _notes(caplog)
    half = len(notes) // 2
    assert notes[:half] == notes[half:]
    return notes[:half]


def test_스위치가_꺼져_있으면_저장을_거절하는_것이_같다(twin, boss, monkeypatch) -> None:
    monkeypatch.delenv("FOMS_NAVER_WORKBENCH_ENABLED")
    seen = twin.same(SAVE, request=_post(templates=ITEMS), user_id=boss)
    assert seen.result.status_code == 403


@pytest.mark.parametrize("version", ["abc", [], {}, "", "1.5", "0", 0, 3, None])
def test_판_번호가_이상해도_답이_같다(twin, boss, version) -> None:
    seen = twin.same(SAVE, request=_post(templates=ITEMS, version=version), user_id=boss)
    assert seen.result.status_code == (409 if version == 3 else 200)


@pytest.fixture
def broken_save(request, boss) -> Iterator[None]:
    """설정 줄을 DB 에 내려보내는 순간 실패한다."""

    def fail(*_args: Any) -> None:
        raise request.param

    event.listen(db_session, "before_flush", fail)
    yield
    event.remove(db_session, "before_flush", fail)


@pytest.mark.parametrize("broken_save", [
    OperationalError("INSERT", {}, Exception("disk full")),
    RuntimeError("저장 공간이 없습니다"),
    RuntimeError("'홍길동' is not in list"),
], indirect=True)
def test_저장이_터지면_답과_기록이_같다(twin, boss, broken_save, caplog) -> None:
    with caplog.at_level(logging.WARNING):
        seen = twin.same(SAVE, request=_post(templates=ITEMS), user_id=boss)
    assert seen.result.status_code == 400
    assert [(level, trace) for level, _message, trace in _same_notes(caplog)] == [("WARNING", True)]


def test_읽은_뒤에_옛_서버가_먼저_만들면_새_코드는_충돌로_알린다(app, boss, monkeypatch) -> None:
    """옛 코드는 이때 까닭 없는 400 을 준다. 새 코드는 설정 문의 규칙대로 409 를 주고 앞사람 글을 둔다."""
    from flask import g, session

    from foms.areas.naver.routes import admin
    from foms.areas.naver.service import reject_templates

    locked = reject_templates.locked_setting

    def lock_then_other_writes(db: Any, key: str) -> Any:
        found = locked(db, key)
        db.execute(insert(SystemSetting).values(setting_key=key, setting_value=ITEMS, version=1))
        return found

    monkeypatch.setattr(reject_templates, "locked_setting", lock_then_other_writes)
    with app.test_request_context(**_post(templates=ITEMS)):
        g.current_user = db_session.get(User, boss)
        session["user_id"] = boss
        answer = app.make_response(admin.naver_ingest_save_reject_templates())
    assert answer.status_code == 409
    assert json.loads(answer.get_data())["data"] == {"version": 1}
    assert db_session.execute(select(SystemSetting).where(SystemSetting.setting_key == KEY)).first() is None


def test_되돌리려는_주문이_사라졌으면_같은_글로_거절한다(twin) -> None:
    owner = order()
    row = link(owner, "O-1", "1")
    row.order_id = 999999
    db_session.commit()
    seen = twin.same("promotion:undo_created_order", DB, link_id=row.id, actor_user_id=1, is_admin=True,
                     error="PromotionError")
    assert "999999" in str(seen.error)


@pytest.fixture
def progress_fails(app) -> Iterator[None]:
    """진행 상황을 적는 문장만 실패한다."""
    from db import engine

    def fail(_conn: Any, _cursor: Any, statement: str, parameters: Any, *_rest: Any) -> None:
        if statement.startswith("UPDATE naver_settle_sync_runs") and '{"progress"' in str(parameters):
            raise RuntimeError("진행 칸 잠김")

    event.listen(engine, "before_cursor_execute", fail)
    yield
    event.remove(engine, "before_cursor_execute", fail)


def test_진행_적기가_실패해도_정산은_같게_끝난다(seeded, progress_fails, caplog) -> None:  # noqa: F811
    with caplog.at_level(logging.WARNING):
        assert _sync(seeded)["답"]["status"] == "OK"
    notes = _same_notes(caplog)
    assert any("진행 상황 기록 실패" in message for _level, message, _trace in notes)


def test_실행_기록을_닫지_못해도_답과_기록이_같다(seeded, caplog) -> None:  # noqa: F811
    def refuse(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("기록 줄 잠김")

    seeded.swap("settle_sync:_close_run", refuse)
    with caplog.at_level(logging.ERROR):
        assert _sync(seeded)["답"]["ok"]
    assert [(level, trace) for level, _message, trace in _same_notes(caplog)] == [("ERROR", True)]
    assert seeded.session.query(NaverSettleSyncRun).one().finished_at is None
