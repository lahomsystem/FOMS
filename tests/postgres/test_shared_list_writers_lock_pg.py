"""목록 하나를 읽어 한 건만 고치고 통째로 다시 쓰는 곳에서, 두 사람 것이 모두 남는지 본다.

AI 도면팀원 노트(설정 한 줄)와 견적 계산기 단가표(설정 한 줄, 목록 칸 넷)다. SQLite 는 행 잠금이 없어
진짜 PostgreSQL 에서만 겹친다.
"""
from __future__ import annotations

import copy
import threading
import time
from datetime import datetime
from types import SimpleNamespace
from typing import Any, Callable, NamedTuple

import pytest
from sqlalchemy import event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.security import generate_password_hash

from foms.services import drawing_agent_notes as old_notes
from models import Notification, SystemSetting, User
from tests.postgres._helpers import create_wd_tables, pg_session, wait_until_someone_waits
from tests.support.pg_row_lock_race import pg_app  # noqa: F401
from wdcalculator_db import wd_calculator_engine, wd_calculator_session
from wdcalculator_models import WDCalculatorProductSettings

NOW = datetime(2026, 3, 10, 1, 0, 0)
OTHERS = "남이 넣은 것"


def _run(pg_engine: Any, work: Callable[[Any], Any], out: dict[str, Any], name: str, before_commit=None) -> None:
    """앱처럼 저절로 내려보내지 않는 세션으로 ``work`` 를 하고 커밋한다. 답이나 오류를 ``out`` 에 적는다."""
    session = sessionmaker(bind=pg_engine, autoflush=False)()
    try:
        out[name] = work(session)
        if before_commit:
            session.flush()
            before_commit(session)
        session.commit()
    except Exception as error:  # 겹쳐서 난 오류를 시험이 읽어야 해서 담아 둔다.
        out[f"{name}_error"] = repr(error)
    finally:
        session.close()


def overlap(pg_engine: Any, first: Callable[[Any], Any], second: Callable[[Any], Any]) -> dict[str, Any]:
    """``first`` 를 적고 커밋하기 전에 ``second`` 를 시작한다. ``second`` 가 줄을 선 것을 보고 커밋한다."""
    out: dict[str, Any] = {}
    written = threading.Event()

    def hold(session: Any) -> None:
        written.set()
        out["blocked"] = wait_until_someone_waits(session)

    one = threading.Thread(target=_run, args=(pg_engine, first, out, "first", hold))
    one.start()
    assert written.wait(10.0), out
    two = threading.Thread(target=_run, args=(pg_engine, second, out, "second"))
    two.start()
    one.join(20.0)
    two.join(20.0)
    return out


# ── AI 도면팀원 노트 ─────────────────────────────────────────────


def _question(qid: str) -> dict[str, Any]:
    return {"id": qid, "a": {"mem": 1, "label": "문"}, "b": {"mem": 2, "label": "서랍"}}


def _reset_book(pg_engine: Any, value: dict[str, Any] | None) -> int:
    """노트 줄을 새로 놓고(``None`` 이면 없이) 지금까지의 노트 알림 수를 준다."""
    session = pg_session(pg_engine)
    try:
        session.query(SystemSetting).filter(SystemSetting.setting_key == old_notes.SETTING_KEY).delete()
        if value is not None:
            session.add(SystemSetting(setting_key=old_notes.SETTING_KEY, setting_value=value, version=1))
        session.commit()
    finally:
        session.close()
    return _notices(pg_engine)


def _notices(pg_engine: Any) -> int:
    session = pg_session(pg_engine)
    try:
        return session.query(Notification).filter(Notification.notification_type == old_notes.NOTIFICATION_TYPE).count()
    finally:
        session.close()


def _saved_book(pg_engine: Any) -> dict[str, Any]:
    session = pg_session(pg_engine)
    try:
        return old_notes.load_book(session)
    finally:
        session.close()


def check_both_answers_are_kept(pg_engine: Any, notes: Any) -> None:
    _reset_book(pg_engine, {"notes": [{"id": "W1", "questions": [_question("q1"), _question("q2")]}], "asked": []})
    user = SimpleNamespace(id=1, name="홍길동")

    out = overlap(pg_engine,
                  lambda db: notes.answer(db, "W1", "q1", "both", user),
                  lambda db: notes.answer(db, "W1", "q2", "both", user))

    assert "first_error" not in out and "second_error" not in out, out
    assert out["blocked"], "저장 중인 노트를 기다리지 않았다"
    questions = _saved_book(pg_engine)["notes"][0]["questions"]
    assert [q["id"] for q in questions if q.get("answer")] == ["q1", "q2"], "먼저 한 답이 없어졌다"


def check_the_weekly_note_is_made_once(pg_engine: Any, notes: Any, value: dict[str, Any] | None) -> None:
    before = _reset_book(pg_engine, value)

    out = overlap(pg_engine,
                  lambda db: notes.create_weekly_note(db, NOW),
                  lambda db: notes.create_weekly_note(db, NOW))

    assert "first_error" not in out and "second_error" not in out, out
    assert out["blocked"], "만드는 중인 노트를 기다리지 않았다"
    assert out["first"] is not None and out["second"] is None, "같은 주 노트를 두 번 만들었다"
    assert _notices(pg_engine) - before == 1, "알림이 두 번 갔다"
    assert len(_saved_book(pg_engine)["notes"]) == 1


def test_two_answers_to_one_note_are_both_kept(pg_engine) -> None:
    check_both_answers_are_kept(pg_engine, old_notes)


@pytest.mark.parametrize("value", [{"notes": [], "asked": []}, None], ids=["줄 있음", "첫 줄"])
def test_overlapping_weekly_jobs_make_one_note(pg_engine, value) -> None:
    check_the_weekly_note_is_made_once(pg_engine, old_notes, value)


# ── 견적 계산기 단가표 ───────────────────────────────────────────


class Press(NamedTuple):
    """단가표를 고치는 주소 하나. 고치는 칸과, 누른 일이 그 칸에 남았는지 보는 방법."""

    method: str
    url: str
    body: dict[str, Any] | None
    column: str
    done: Callable[[Any], bool]


def _names(rows: list[dict[str, Any]]) -> list[str]:
    return [row["name"] for row in rows]


_PRODUCT = {"pricing_type": "30cm", "additional_options": [], "coupon_type": "percentage", "coupon_value": 0,
            "price_30cm": 1000, "price_1cm": 10}
_OPTIONS = "/api/wdcalculator/additional-options/categories"
_NOTES = "/api/wdcalculator/notes/categories"
_PRESETS = "/api/wdcalculator/spec-field-presets"

PRESSES = {
    "제품 저장": Press("post", "/api/wdcalculator/products", {"name": "새 제품", **_PRODUCT}, "products",
                   lambda v: "새 제품" in _names(v)),
    "제품 삭제": Press("delete", "/api/wdcalculator/products/1", None, "products",
                   lambda v: 1 not in [p["id"] for p in v]),
    "옵션 분류 저장": Press("post", _OPTIONS, {"name": "새 분류"}, "additional_options",
                      lambda v: "새 분류" in _names(v)),
    "옵션 분류 삭제": Press("delete", f"{_OPTIONS}/1", None, "additional_options",
                      lambda v: 1 not in [c["id"] for c in v]),
    "옵션 저장": Press("post", f"{_OPTIONS}/1/options", {"name": "새 옵션", "price": 100}, "additional_options",
                   lambda v: "새 옵션" in _names(v[0]["options"])),
    "옵션 삭제": Press("delete", f"{_OPTIONS}/1/options/10", None, "additional_options",
                   lambda v: v[0]["options"] == []),
    "비고 분류 저장": Press("post", _NOTES, {"name": "새 비고"}, "notes_categories",
                      lambda v: "새 비고" in _names(v)),
    "비고 분류 삭제": Press("delete", f"{_NOTES}/1", None, "notes_categories",
                      lambda v: 1 not in [c["id"] for c in v]),
    "비고 옵션 저장": Press("post", f"{_NOTES}/1/options", {"name": "새 문구"}, "notes_categories",
                      lambda v: "새 문구" in _names(v[0]["options"])),
    "비고 옵션 삭제": Press("delete", f"{_NOTES}/1/options/1", None, "notes_categories",
                      lambda v: v[0]["options"] == []),
    "규격 하나 저장": Press("post", _PRESETS, {"field": "color", "name": "검정"}, "spec_field_presets",
                      lambda v: "검정" in _names(v["color"])),
    "규격 한 칸 통째 저장": Press("post", _PRESETS, {"field": "color", "values": ["회색"]}, "spec_field_presets",
                          lambda v: _names(v["color"]) == ["회색"]),
    "규격 삭제": Press("delete", f"{_PRESETS}/color/1", None, "spec_field_presets",
                   lambda v: v["color"] == []),
}


@pytest.fixture
def catalog_app(pg_engine, pg_app):  # noqa: F811
    """견적 DB 도 시험 DB 에 묶은 앱."""
    create_wd_tables(pg_engine)
    wd_calculator_session.remove()
    wd_calculator_session.configure(bind=pg_engine)
    try:
        yield pg_app
    finally:
        wd_calculator_session.remove()
        wd_calculator_session.configure(bind=wd_calculator_engine)


def _reset_catalog(pg_engine: Any, *, with_row: bool = True) -> None:
    session = pg_session(pg_engine)
    try:
        session.query(WDCalculatorProductSettings).delete()
        if with_row:
            session.add(WDCalculatorProductSettings(
                id=1,
                products=[{"id": 1, "name": "처음 제품", **_PRODUCT}],
                additional_options=[{"id": 1, "name": "기본 분류",
                                     "options": [{"id": 10, "name": "기본 옵션", "price": 5000}]}],
                notes_categories=[{"id": 1, "name": "기본 비고",
                                   "options": [{"id": 1, "name": "기본 문구", "price": 0}]}],
                spec_field_presets={"color": [{"id": 1, "name": "흰색"}], "handle": [], "internal": [], "misc": []},
            ))
        session.commit()
    finally:
        session.close()


def _column(pg_engine: Any, name: str) -> Any:
    session = pg_session(pg_engine)
    try:
        return getattr(session.get(WDCalculatorProductSettings, 1), name)
    finally:
        session.close()


def _client(pg_engine: Any, app: Any) -> Any:
    session = pg_session(pg_engine)
    try:
        user = User(username=f"catalog_{time.time_ns()}", password=generate_password_hash("pw"), role="ADMIN",
                    team="CS", name="홍길동", is_active=True)
        session.add(user)
        session.commit()
        login = {"user_id": user.id, "username": user.username, "role": user.role}
    finally:
        session.close()
    client = app.test_client()
    with client.session_transaction() as saved:
        saved.update(login)
    return client


def _press(client: Any, press: Press, out: dict[str, Any], name: str = "answer") -> None:
    sent = {} if press.body is None else {"json": press.body}
    out[name] = getattr(client, press.method)(press.url, **sent).get_json()


def _add_others(value: Any) -> Any:
    """다른 사람이 같은 칸에 하나를 더 넣은 모양."""
    value = copy.deepcopy(value)
    if isinstance(value, dict):
        value["handle"].append({"id": 50, "name": OTHERS})
    else:
        value.append({"id": 50, "name": OTHERS, "options": [], **_PRODUCT})
    return value


def check_both_changes_are_kept(pg_engine: Any, app: Any, press: Press) -> None:
    _reset_catalog(pg_engine)
    client = _client(pg_engine, app)
    out: dict[str, Any] = {}
    holding = threading.Event()

    def someone_saves() -> None:
        session = pg_session(pg_engine)
        try:
            row = session.query(WDCalculatorProductSettings).filter_by(id=1).with_for_update().one()
            setattr(row, press.column, _add_others(getattr(row, press.column)))
            flag_modified(row, press.column)
            session.flush()
            holding.set()
            out["blocked"] = wait_until_someone_waits(session)
            session.commit()
        finally:
            session.close()

    saving = threading.Thread(target=someone_saves)
    saving.start()
    assert holding.wait(10.0)
    pressing = threading.Thread(target=_press, args=(client, press, out))
    pressing.start()
    pressing.join(20.0)
    saving.join(20.0)

    assert out["answer"]["success"], out
    assert out["blocked"], "저장 중인 단가표를 기다리지 않았다"
    saved = _column(pg_engine, press.column)
    assert press.done(saved), f"누른 일이 남지 않았다: {saved}"
    assert OTHERS in str(saved), "다른 사람이 넣은 것이 없어졌다"


def check_both_first_saves_are_kept(pg_engine: Any, app: Any) -> None:
    """설정 줄이 아직 없을 때 둘이 함께 제품을 저장해도 둘 다 남는다."""
    _reset_catalog(pg_engine, with_row=False)
    first, second = _client(pg_engine, app), _client(pg_engine, app)
    out: dict[str, Any] = {}
    written = threading.Event()

    def hold(session: Any) -> None:
        if threading.current_thread().name == "first" and not written.is_set():
            session.flush()
            written.set()
            out["blocked"] = wait_until_someone_waits(session)

    def product(name: str) -> Press:
        return PRESSES["제품 저장"]._replace(body={"name": name, **_PRODUCT})

    event.listen(wd_calculator_session, "before_commit", hold)
    try:
        one = threading.Thread(target=_press, args=(first, product("먼저 제품"), out, "first"), name="first")
        one.start()
        assert written.wait(10.0), out
        two = threading.Thread(target=_press, args=(second, product("나중 제품"), out, "second"))
        two.start()
        one.join(20.0)
        two.join(20.0)
    finally:
        event.remove(wd_calculator_session, "before_commit", hold)

    assert out["first"]["success"] and out["second"]["success"], out
    assert out["blocked"], "먼저 저장하는 쪽을 기다리지 않았다"
    assert {"먼저 제품", "나중 제품"} <= set(_names(_column(pg_engine, "products"))), "한 사람 제품이 없어졌다"


@pytest.mark.parametrize("name", PRESSES)
def test_catalog_change_keeps_what_another_person_is_saving(pg_engine, catalog_app, name) -> None:
    check_both_changes_are_kept(pg_engine, catalog_app, PRESSES[name])


def test_two_first_catalog_saves_are_both_kept(pg_engine, catalog_app) -> None:
    check_both_first_saves_are_kept(pg_engine, catalog_app)
