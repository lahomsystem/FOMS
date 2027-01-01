"""휴대폰에서 지우고 되살리는 일이 옛 코드와 같은지 본다. 같은 이야기를 두 벌로 차례로 돌려 견준다."""

from __future__ import annotations

import datetime
import logging
import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask, Request, g, make_response, session
from sqlalchemy import event, text

from db import db_session, engine
from foms.api.orders import mobile_delete as old
from foms.areas.order_trash.routes import mobile as new_views
from foms.areas.order_trash.service import mobile_delete as new
from foms.areas.order_trash.service import trash_mirror as new_mirror
from foms.core import cache as new_cache
from foms.core.area import one_job
from foms.services.common import dashboard_cache as old_cache
from foms.services.orders import trash_mirror as old_mirror
from foms.services.orders.revision import RevisionError
from models import Base, Order, User
from tests.support.graft_char import fresh_tick

FIRST_ORDER, FIRST_USER, MISSING = 1_160_001, 1_060_001, 1_169_999
_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_WHEN = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?|datetime\.datetime\([^)]*\)")
GONE = {"deleted_at": datetime.datetime(2026, 1, 2)}
WHY = {"reason_code": "customer_request"}


def plain(value: Any) -> str:
    """돌릴 때마다 달라지는 때와 임의 번호만 지운 글자."""
    return _WHEN.sub("<때>", _UUID.sub("<임의 번호>", repr(value)))


class Desk:
    """빈 DB 에 자료를 심고 주소를 부르는 자리. 옛 코드와 새 코드가 같은 번호의 주문 · 사람을 쓴다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch) -> None:
        self.app, self.is_new, self.patch = app, is_new, patch
        self.module = new if is_new else old
        self.mirror = new_mirror if is_new else old_mirror
        self.next_order, self.next_user = FIRST_ORDER, FIRST_USER
        self.log: list[str] = []
        self.emptied: list[Any] = []
        read_json = Request.get_json

        def noted(request: Request, *args: Any, **kwargs: Any) -> Any:
            self.log.append("본문 읽음")
            return read_json(request, *args, **kwargs)

        patch.setattr(Request, "get_json", noted)
        patch.setattr(self.module, "invalidate_dashboard_caches_after_delete_transition", self.emptied.append)

    def user(self, role: str = "ADMIN", team: str | None = None, name: str = "홍길동") -> int:
        number, self.next_user = self.next_user, self.next_user + 1
        db_session.add(User(id=number, username=f"same-x1a-{number}", password="x", name=name, role=role, team=team,
                            is_active=True))
        db_session.commit()
        return number

    def order(self, stage: str | None = "RECEIVED", **columns: Any) -> int:
        number, self.next_order = self.next_order, self.next_order + 1
        values = {"received_date": "2026-01-01", "customer_name": "김철수", "phone": "010-0000-0000", "address": "서울",
                  "product": "장", "status": stage or "RECEIVED", "is_erp_order": True, "erp_stage_code": stage,
                  "structured_data": {"workflow": {"stage": stage}}, **columns}
        db_session.add(Order(id=number, **values))
        db_session.commit()
        return number

    def press(self, what: str, order_id: int, user_id: int | None, body: Any = None) -> tuple[Any, int]:
        """주소를 한 번 부르고 ``(본문, 상태 번호)`` 를 돌려준다. 나간 SQL 과 커밋 자리도 적어 둔다."""
        db_session.remove()
        sent = {"data": body} if isinstance(body, str) else {"json": body} if body is not None else {}
        with self.app.test_request_context(f"/api/orders/{order_id}/mobile-{what}", method="POST", **sent), one_job():
            session["user_id"] = user_id
            g.current_user = db_session.get(User, user_id) if user_id else None
            with _Watch(self.log):
                view = getattr(new_views, f"mobile_{what}_order").__wrapped__ if self.is_new \
                    else getattr(old, f"mobile_{what}_order_response")
                response = make_response(view(order_id))
        left = plain(list(db_session.new) + list(db_session.dirty))
        self.log.append(f"끝나고 남은 것 {left}")
        db_session.rollback()  # 커밋하지 않은 것은 남지 않아야 한다
        return response.get_json(), response.status_code

    def rows(self) -> dict[str, list[str]]:
        """모든 표의 모든 줄."""
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables if table is not User.__table__}
        return {name: rows for name, rows in found.items() if rows}


class _Watch:
    """안에서 나간 SQL 과 커밋 · 되감기를 차례대로 적는다."""

    def __init__(self, log: list[str]) -> None:
        self.hooks = [
            ("after_cursor_execute",
             lambda _c, _cur, statement, values, _ctx, _many: log.append(f"{statement} {plain(values)}")),
            ("commit", lambda _c: log.append("커밋")),
            ("rollback", lambda _c: log.append("되감기")),
        ]

    def __enter__(self) -> None:
        fresh_tick()
        for name, hook in self.hooks:
            event.listen(engine, name, hook)

    def __exit__(self, *_error: object) -> None:
        for name, hook in self.hooks:
            event.remove(engine, name, hook)


def _empty_tables(names: set[str]) -> None:
    """앞에서 심은 자료를 지워 다음 판이 같은 번호로 시작하게 한다(메모리 DB)."""
    assert str(engine.url).startswith("sqlite") and "memory" in str(engine.url)
    db_session.remove()
    with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            if table.name in names:
                conn.execute(table.delete())
        if conn.execute(text("SELECT 1 FROM sqlite_master WHERE name='sqlite_sequence'")).first():
            conn.execute(text("DELETE FROM sqlite_sequence"))


Seen = tuple[Any, dict[str, list[str]], list[Any], list[tuple[str, str, str]]]
Both = Callable[[Callable[[Desk], Any]], Seen]


#: 옛 코드가 말없이 삼키던 오류를 새 코드가 적는 글. 견줄 때는 새 코드에서 이 줄만 뺀다.
ADDED = ("주문을 휴지통으로 보내다가 실패했다", "휴지통의 주문을 되살리다가 실패했다")


def was_there_before(line: tuple[str, str, str, str]) -> bool:
    """옛 코드도 남기던 기록인지."""
    return line[0] != "foms.error" or not any(words in line[2] for words in ADDED)


@pytest.fixture
def both(app: Flask, caplog: pytest.LogCaptureFixture) -> Iterator[Both]:
    """이야기를 옛 코드 · 새 코드로 돌려 답 · 모든 표의 줄 · 비운 자료 · 운영 기록 · SQL 차례를 견준다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> Seen:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            caplog.clear()
            with pytest.MonkeyPatch.context() as patch, caplog.at_level(logging.WARNING):
                desk = Desk(app, is_new, patch)
                answers = story(desk)
            logged = [(r.name, r.levelname, r.getMessage(), repr(r.exc_info[1]) if r.exc_info else "")
                      for r in caplog.records]
            seen.append((answers, desk.rows(), desk.emptied, logged, desk.log))
        compared = [*seen[1][:3], [line for line in seen[1][3] if was_there_before(line)], seen[1][4]]
        for was, now in zip(seen[0], compared, strict=True):
            assert plain(now) == plain(was)
        return seen[1][:4]

    yield run


def broken(*_args: Any, **_kwargs: Any) -> Any:
    raise RuntimeError("일부러 낸 실패")


@pytest.mark.parametrize("what", ["delete", "restore"])
def test_not_allowed(both: Both, what: str) -> None:
    def story(desk: Desk) -> Any:
        order = desk.order(**(GONE if what == "restore" else {}))
        answers = [desk.press(what, order, desk.user("STAFF", "DRAWING"), WHY), desk.press(what, order, None, WHY)]
        assert "본문 읽음" not in desk.log
        return answers

    answers, *_ = both(story)
    assert [status for _, status in answers] == [403, 403]


def test_delete_refusals(both: Both) -> None:
    asks: list[tuple[str, Any, str]] = [
        ("RECEIVED", {"reason_code": "made_up"}, "REASON_INVALID"),
        ("RECEIVED", {"reason_code": "other", "reason_note": "  "}, "REASON_NOTE_REQUIRED"),
        ("CONFIRM", {}, "REASON_REQUIRED"),
        ("PRODUCTION", "이것은 JSON 이 아니다", "REASON_REQUIRED"),
        ("CONSTRUCTION", {"reason_code": "made_up"}, "REASON_INVALID"),
        ("CONSTRUCTION", {"reason_code": "other"}, "REASON_NOTE_REQUIRED"),
        ("CS", WHY, "MOBILE_DELETE_BLOCKED"),
        ("COMPLETED", {"reason_code": "made_up"}, "MOBILE_DELETE_BLOCKED"),
    ]

    def story(desk: Desk) -> Any:
        user = desk.user("STAFF", "CS")
        found = [desk.press("delete", desk.order(stage), user, body) for stage, body, _ in asks]
        return [*found, desk.press("delete", desk.order(**GONE), user, WHY), desk.press("delete", MISSING, user, WHY)]

    answers, _, emptied, _ = both(story)
    assert [body["code"] for body, _ in answers] == [code for *_, code in asks] + ["NOT_FOUND"] * 2
    assert not emptied


def test_reason_checker_says_no(both: Both) -> None:
    def refuse(_code: Any, _note: Any) -> Any:
        raise ValueError("이유가 이상해요")

    def story(desk: Desk) -> Any:
        desk.patch.setattr(desk.module, "normalize_reason", refuse)
        return desk.press("delete", desk.order(), desk.user(), WHY)

    (body, status), *_ = both(story)
    assert (body["code"], body["error"], status) == ("REASON_INVALID", "이유가 이상해요", 400)


@pytest.mark.parametrize("stage", ["RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION"])
def test_delete_and_bring_back(both: Both, stage: str) -> None:
    def story(desk: Desk) -> Any:
        user, order = desk.user(), desk.order(stage)
        desk.user("STAFF", "PRODUCTION", "이영희")
        body = {"reason_code": " other ", "reason_note": " 두 번 들어온 주문 ", "mutation_version": "1"}
        return [desk.press("delete", order, user, body), desk.press("delete", order, user, body),
                desk.press("restore", order, user), desk.press("restore", order, user)]

    answers, rows, emptied, logged = both(story)
    assert [status for _, status in answers] == [200, 404, 200, 404]
    assert emptied == ["order_delete", "order_restore"] and not logged
    assert len(rows["security_logs"]) == 2 and "두 번 들어온 주문" in rows["security_logs"][0]
    assert ("notifications" in rows) == (stage in ("CONFIRM", "PRODUCTION", "CONSTRUCTION"))


@pytest.mark.parametrize("body", [None, {}, {"mutation_version": "가나다"}, {"mutation_version": [1]}, WHY])
def test_delete_with_little_said(both: Both, body: Any) -> None:
    def story(desk: Desk) -> Any:
        return desk.press("delete", desk.order(mutation_version=4), desk.user(name=""), body)

    (answer, status), rows, *_ = both(story)
    assert status == 200 and answer["data"]["mutation_version"] == 5
    assert "담당자: Unknown user" in rows["security_logs"][0]


def test_delete_when_the_order_changed_meanwhile(both: Both) -> None:
    def story(desk: Desk) -> Any:
        return desk.press("delete", desk.order("PRODUCTION", mutation_version=4), desk.user(),
                          {**WHY, "mutation_version": 3})

    (_, status), rows, emptied, _ = both(story)
    assert status == 409 and not emptied
    assert "security_logs" not in rows and "notifications" not in rows


def test_someone_else_deleted_first(both: Both) -> None:
    def story(desk: Desk) -> Any:
        desk.patch.setattr(desk.module, "soft_delete_order", lambda *a, **k: None)
        user = desk.user()
        return [desk.press("delete", desk.order(mutation_version=number), user, WHY) for number in (7, 1)]

    answers, *_ = both(story)
    assert [body["data"]["mutation_version"] for body, _ in answers] == [7, 1]


@pytest.mark.parametrize("name", ["apply_production_change_alert", "finalize_production_change_alert",
                                  "invalidate_dashboard_caches_after_delete_transition"])
def test_side_work_fails_but_the_order_is_deleted(both: Both, name: str) -> None:
    def story(desk: Desk) -> Any:
        desk.patch.setattr(desk.module, name, broken)
        return desk.press("delete", desk.order("PRODUCTION"), desk.user(), WHY)

    (_, status), _, _, logged = both(story)
    assert status == 200 and len(logged) == 1 and logged[0][:2] == ("foms.api.orders.mobile_delete", "WARNING")


def test_finalize_is_told_what_was_made(both: Both) -> None:
    def story(desk: Desk) -> Any:
        told: list[Any] = []
        desk.patch.setattr(desk.module, "finalize_production_change_alert",
                           lambda _db, rows, *, created_new: told.append((rows if rows is None else len(rows), created_new)))
        user = desk.user()
        desk.press("delete", desk.order("PRODUCTION"), user, WHY)
        desk.press("delete", desk.order("RECEIVED"), user, WHY)
        desk.patch.setattr(desk.module, "apply_production_change_alert", broken)
        desk.press("delete", desk.order("PRODUCTION"), user, WHY)
        return told

    told, *_ = both(story)
    assert told[0][0] and told[0][1] is True and told[1:] == [(0, False), (None, False)]


@pytest.mark.parametrize("what, name", [("delete", "record_action_reason"), ("delete", "soft_delete_order"),
                                        ("restore", "normalize_security_detail"), ("restore", "restore_order")])
def test_crash_is_undone(both: Both, what: str, name: str) -> None:
    def story(desk: Desk) -> Any:
        desk.patch.setattr(desk.module, name, broken)
        return desk.press(what, desk.order("PRODUCTION", **(GONE if what == "restore" else {})), desk.user(), WHY)

    (body, status), rows, emptied, logged = both(story)
    assert (body["code"], status) == ("INTERNAL_ERROR", 500) and not emptied
    assert "security_logs" not in rows and logged[0][1] == "ERROR"


def test_restore_refusals(both: Both) -> None:
    def clash(*_args: Any, **_kwargs: Any) -> Any:
        raise RevisionError("판 번호가 다릅니다")

    def story(desk: Desk) -> Any:
        user = desk.user("STAFF", "SALES")
        answers = [desk.press("restore", order, user) for order in (
            MISSING, desk.order(), desk.order(status="DELETED", **GONE), desk.order(status="DRAFT", **GONE),
            desk.order(status="DELETED", original_status="DRAFT", **GONE))]
        desk.patch.setattr(desk.module, "restore_order", clash)
        return [*answers, desk.press("restore", desk.order(**GONE), user)]

    answers, _, emptied, _ = both(story)
    assert [status for _, status in answers] == [404, 404, 409, 409, 409, RevisionError.status_code]
    assert answers[2][0]["code"] == "LEGACY_DELETED" != answers[3][0]["code"]
    assert answers[5][0]["error"] == "판 번호가 다릅니다" and not emptied


@pytest.mark.parametrize("columns", [{}, {"status": ""}, {"status": "DELETED"}, GONE,
                                     {"status": "DELETED", "original_status": "MEASURE", **GONE}])
@pytest.mark.parametrize("extra", [{}, {"bulk": True, "reason": "중복 주문", "expected_version": 1}])
@pytest.mark.parametrize("written", [True, False])
def test_mirror(both: Both, columns: dict[str, Any], extra: dict[str, Any], written: bool) -> None:
    def story(desk: Desk) -> Any:
        order, user, notes = desk.order(**columns), desk.user(), []
        sink = (lambda *a, **k: notes.append((a, k))) if written else None
        with _Watch(desk.log):
            done = desk.mirror.soft_delete_with_trash_mirror(
                db_session, order_id=order, actor_user_id=user, audit_sink=sink, **extra)
            assert "커밋" not in desk.log
            db_session.commit()
        return done, notes

    (done, notes), rows, *_ = both(story)
    assert done is (columns in ({}, {"status": ""})) and len(notes) == written
    assert "'status': 'DELETED'" in rows["orders"][0]


def test_mirror_errors_go_up(both: Both) -> None:
    def story(desk: Desk) -> Any:
        found = []
        order = desk.order(mutation_version=3)
        for asked, version in ((order, 2), (MISSING, None)):
            notes: list[Any] = []
            try:
                done = desk.mirror.soft_delete_with_trash_mirror(
                    db_session, order_id=asked, actor_user_id=1, expected_version=version,
                    audit_sink=lambda *a, **k: notes.append((a, k)))
            except Exception as exc:
                done = repr((type(exc).__name__, str(exc)))
            found.append((done, notes))
            db_session.rollback()
        return found

    found, *_ = both(story)
    assert "Revision" in str(found[0][0]) and not found[0][1]


def test_emptying_kept_data(both: Both) -> None:
    def story(desk: Desk) -> Any:
        asked: list[str] = []
        place = new_cache if desk.is_new else old_cache
        with desk.app.app_context():
            for do in (asked.append, broken):
                desk.patch.setattr(place, "invalidate_dashboard_caches_after_delete_transition", do)
                desk.mirror.invalidate_trash_caches("여러 건 삭제")
        return asked

    asked, _, _, logged = both(story)
    assert asked == ["여러 건 삭제"]
    assert [line[:2] for line in logged] == [("app", "WARNING")]
