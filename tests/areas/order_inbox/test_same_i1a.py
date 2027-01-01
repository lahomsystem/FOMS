"""제안 정리 · 승인 대기 목록 · 실행기를 나눈 새 코드가 옛 코드와 같은 답 · 같은 줄 · 같은 SQL 차례를 내는지 나란히 돌려 본다."""

from __future__ import annotations

import datetime
import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask, jsonify, make_response
from sqlalchemy import event, text
from sqlalchemy.dialects import postgresql

from db import db_session, engine
from foms.api import erp_action_runners as old_handlers
from foms.api import quest as old_quest
from foms.areas.order_inbox.queries import preview as new_people
from foms.areas.order_inbox.service import freshness as new_freshness
from foms.areas.order_inbox.service import preview as new_fns
from foms.areas.order_inbox.service import run_handlers as new_handlers
from foms.areas.order_inbox.service import runners as new_runners
from foms.areas.order_inbox.service import views as new_views
from foms.areas.order_quest.service import approve as new_approve
from foms.areas.order_rules.service import policy as new_policy
from foms.core.area import one_job
from foms.persistence.graft.models import ErpActionProposal
from foms.services import kakao_alimtalk, kakao_alimtalk_construction
from foms.services.common import dashboard_cache
from foms.services.erp_actions import freshness as old_freshness
from foms.services.erp_actions import preview as fns
from foms.services.erp_actions import runners as old_runners
from foms.services.erp_actions import views as old_views
from foms.services.erp_actions.registry import dedupe_key
from foms.services.orders import order_mutation_policy
from models import Base, Order, OrderFreelancerLink, User
from tests.support.graft_char import fresh_tick
from tests.support.graft_switches import switches  # noqa: F401

FIRST_ORDER, FIRST_USER = 1_110_001, 1_010_001
NOW = datetime.datetime(2031, 1, 1, 3, 0)
AHEAD = "2031-02-03"
_NOISE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
                    r"|\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?|datetime\.datetime\([^)]*\)")


def plain(value: Any) -> str:
    """돌릴 때마다 달라지는 때와 임의 번호만 지운 글자."""
    return _NOISE.sub("<바뀌는 값>", repr(value))


def _ordered(values: Any) -> str:
    """넣는 값의 칸 차례는 돌릴 때마다 다를 수 있어 이름순으로 적는다."""
    return plain(sorted(values.items()) if isinstance(values, dict) else values)


class Seed:
    """빈 DB 에 지어낸 사람 · 주문 · 제안을 심는다. 옛 코드와 새 코드가 같은 번호를 쓴다."""

    def __init__(self) -> None:
        self.orders, self.users = FIRST_ORDER, FIRST_USER

    def user(self, role: str = "ADMIN", team: str | None = "CS", **columns: Any) -> User:
        number, self.users = self.users, self.users + 1
        row = User(id=number, username=f"i1a_{number}", password="x", name=f"홍길동{number}", role=role, team=team,
                   is_active=True, **columns)
        db_session.add(row)
        db_session.commit()
        return row

    def order(self, stage: str = "MEASURE", columns: dict[str, Any] | None = None, **doc: Any) -> Order:
        number, self.orders = self.orders, self.orders + 1
        body = {"workflow": {"stage": stage}, "parties": {"customer": {"name": "김철수", "phone": "010-0000-0000"}}, **doc}
        values = {"received_date": "2030-01-01", "customer_name": "김철수", "phone": "010-0000-0000", "address": "서울",
                  "product": "장", "status": stage, "is_erp_order": True, "erp_stage_code": stage,
                  "structured_data": body, **(columns or {})}
        row = Order(id=number, **values)
        db_session.add(row)
        db_session.commit()
        return row

    def proposal(self, action: str, order: Order | None, *, status: str = "open", expires: int | None = 3,
                 params: dict[str, Any] | None = None, key: str | None = None) -> ErpActionProposal:
        number = int(order.id) if order is not None else None
        if key is None:
            current = fns.scope(action, order)
            key = dedupe_key(action, number or 0, params or {}, current) if current is not None else f"{action}:{number}"
        row = ErpActionProposal(
            action=action, proposed_by="agent:ops", order_id=number, params=params or {}, level=1, status=status,
            preview=[], reason="합성 이유", evidence=[], dedupe_key=key, base_version=1, created_at=NOW,
            expires_at=None if expires is None else NOW + datetime.timedelta(days=expires))
        db_session.add(row)
        db_session.commit()
        return row


class _Watch:
    """안에서 나간 SQL(PostgreSQL 꼴 — 잠금 절까지) · 커밋 · 되돌리기를 차례대로 적는다."""

    def __init__(self, log: list[str]) -> None:
        self.hooks = [
            ("before_execute", lambda _c, clause, many, one, _o: log.append(
                f"{clause.compile(dialect=postgresql.dialect())} {_ordered(clause.compile().params)} {_ordered(one or many)}")),
            ("commit", lambda _c: log.append("커밋")),
            ("rollback", lambda _c: log.append("되돌리기")),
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


def _rows() -> dict[str, list[str]]:
    db_session.remove()
    with engine.connect() as conn:
        found = {t.name: [plain(dict(r._mapping)) for r in conn.execute(t.select())] for t in Base.metadata.sorted_tables}
    return {name: rows for name, rows in found.items() if rows}


Story = Callable[[Seed, bool, Callable[..., Any]], Any]


@pytest.fixture
def both(app: Flask, monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[Story], tuple[Any, list[str]]]]:
    """이야기를 옛 코드 · 새 코드로 돌려 답 · 모든 표의 줄 · SQL 차례 · 캐시 비우기가 같은지 본다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}
    emptied: list[Any] = []
    monkeypatch.setattr(dashboard_cache, "invalidate_all_dashboard_slice_caches", lambda *a, **k: emptied.append("모두"))
    monkeypatch.setattr(dashboard_cache, "invalidate_dashboard_families", lambda *a, **k: emptied.append((a, k)))
    monkeypatch.setattr(old_runners, "invalidate_all_dashboard_slice_caches", lambda: emptied.append("모두"))
    monkeypatch.setattr(old_quest, "_finalize_handed_alert", lambda _db, rows: None)
    monkeypatch.setattr(new_approve, "finalize_handed_alert", lambda _db, rows: None)

    def run(story: Story) -> tuple[Any, list[str]]:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            emptied.clear()
            log: list[str] = []

            def call(code: Callable[..., Any], *args: Any, _log: list[str] = log, **kwargs: Any) -> Any:
                db_session.expire_all()
                with app.test_request_context("/api/erp-actions", method="POST"), one_job(), _Watch(_log):
                    return code(*args, **kwargs)

            answers = story(Seed(), is_new, call)
            seen.append((plain(answers), _rows(), list(emptied), log))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert now == was
        return answers, seen[1][3]

    yield run


def test_close_expired_and_stale(both: Any) -> None:
    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        dated = seed.order(schedule={"measurement": {"date": AHEAD, "time": "10시"}})
        other = seed.order()
        seed.proposal("send_measure_alimtalk", dated, expires=-1)
        seed.proposal("advance_stage", other, status="failed", expires=-1)
        seed.proposal("advance_stage", other, status="rejected", expires=-1)
        seed.proposal("send_measure_alimtalk", dated, key="옛 열쇠")
        seed.proposal("send_measure_alimtalk", dated, status="failed", expires=None)
        seed.proposal("advance_stage", other, key="상황 없는 할 일")
        code = new_freshness.close if is_new else old_freshness.close
        counted = call(code, db_session, NOW)
        db_session.commit()
        return counted, [r.status for r in db_session.query(ErpActionProposal).order_by(ErpActionProposal.id)]

    (counted, statuses), log = both(story)
    assert counted == 3 and statuses == ["expired", "expired", "rejected", "superseded", "failed", "open"]
    locks = [line for line in log if "SKIP LOCKED" in line]
    assert len(locks) == 2 and "FOR UPDATE OF erp_action_proposals SKIP LOCKED" in locks[1]


def test_close_with_nothing(both: Any) -> None:
    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        return call(new_freshness.close if is_new else old_freshness.close, db_session, NOW)

    assert both(story)[0] == 0


def test_is_stale(both: Any) -> None:
    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        order = seed.order(schedule={"measurement": {"date": AHEAD}})
        rows = [seed.proposal("send_measure_alimtalk", order), seed.proposal("send_measure_alimtalk", order, key="옛1"),
                seed.proposal("advance_stage", order, key="옛2"), seed.proposal("send_measure_alimtalk", None, key="옛3")]
        code = new_freshness.is_stale if is_new else old_freshness.is_stale
        return [call(code, row, order) for row in rows] + [call(code, rows[1], None)]

    assert both(story)[0] == [False, True, False, False, False]


@pytest.mark.parametrize("role, team, linked_only", [
    ("ADMIN", "CS", False), ("STAFF", "PRODUCTION", False), ("STAFF", "CS", False), ("VIEWER", None, False),
    ("STAFF", "SALES", True)])
def test_inbox_views(both: Any, switches: pytest.MonkeyPatch, role: str, team: str | None, linked_only: bool) -> None:
    """``linked_only`` 는 연결 표에 있는 주문만 읽는 계정(켜진 프리랜서)."""
    for policy in (order_mutation_policy, new_policy):
        switches.setattr(policy, "_is_active_freelancer", lambda _user, _role: linked_only)

    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        user = seed.user(role=role, team=team)
        first, second = seed.order(schedule={"measurement": {"date": AHEAD}}), seed.order("RECEIVED")
        seed.proposal("send_measure_alimtalk", first)
        seed.proposal("advance_stage", second)
        seed.proposal("assign_draftsman", second, status="failed")
        seed.proposal("advance_stage", first, status="executed")
        if linked_only:
            db_session.add(OrderFreelancerLink(order_id=int(first.id), user_id=int(user.id), relation="CREATOR"))
            db_session.commit()
        views = new_views if is_new else old_views
        db_session.refresh(user)
        ids = [int(first.id), int(second.id)]
        return [call(views.badge, db_session, user, now=NOW), call(views.open_for_orders, db_session, user, ids, now=NOW),
                call(views.decidable_count, db_session, user, NOW), call(views.inbox, db_session, user, NOW)]

    answers, _ = both(story)
    if role == "ADMIN":
        assert answers[2] == 3
    if linked_only:
        assert answers[2] == 1


def test_drawing_people(both: Any) -> None:
    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        seed.user(team="DRAWING")
        seed.user(team=" DRAWING ")
        seed.user(team="CS")
        order = seed.order()
        code = new_people.drawing_people if is_new else fns._drawing_people
        db_session.refresh(order)
        return call(code, order), call(code, None)

    (with_order, without), _ = both(story)
    assert with_order == without and len(with_order) == 2


def _use_check(monkeypatch: pytest.MonkeyPatch, check: Callable[..., str | None]) -> None:
    """옛 실행기와 새 실행기가 저마다 부르는 '막는 까닭 보기'를 같은 것으로 바꾼다."""
    for module in (fns, new_fns):
        monkeypatch.setattr(module, "check", check)


def _run_request(module: Any, action: str, order_id: int, actor: User, **params: Any) -> Any:
    return module.RunRequest(proposal_id=41, action=action, order_id=order_id, params=params, actor=actor, now=NOW)


def _outcome(outcome: Any) -> tuple[Any, ...]:
    return outcome.status, outcome.message, dict(outcome.result)


@pytest.mark.parametrize("sent", [True, False])
def test_measure_alimtalk(both: Any, monkeypatch: pytest.MonkeyPatch, sent: bool) -> None:
    calls: list[Any] = []
    configured = [True]
    monkeypatch.setattr(kakao_alimtalk, "is_configured", lambda brand=None: configured[0])
    monkeypatch.setattr(kakao_alimtalk, "send_alimtalk", lambda *a, **k: calls.append((a, k)) or {
        "sent": sent, "error": None if sent else "거절"})
    _use_check(monkeypatch, lambda action, order, params: None if order is not None
               and order.structured_data.get("schedule") else "막는 까닭")

    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        calls.clear()
        configured[0] = True
        actor = seed.user()
        ready = seed.order(schedule={"measurement": {"date": AHEAD, "time": "10시"}},
                           columns={"measurement_date": AHEAD, "erp_measurement_date": AHEAD})
        bare = seed.order()
        module = new_runners if is_new else old_runners
        ids = [int(ready.id), int(bare.id), 1]
        db_session.refresh(actor)
        db_session.expunge(actor)
        answers = [_outcome(call(module.run_send_measure_alimtalk, db_session,
                                 _run_request(module, "send_measure_alimtalk", number, actor))) for number in ids]
        configured[0] = False
        answers.append(_outcome(call(module.run_send_measure_alimtalk, db_session,
                                     _run_request(module, "send_measure_alimtalk", ids[0], actor))))
        return answers, list(calls)

    (answers, called), _ = both(story)
    assert [status for status, _m, _r in answers] == ["executed" if sent else "failed", "blocked", "blocked", "blocked"]
    assert len(called) == 1


@pytest.mark.parametrize("error", [None, "no_date", "vendor"])
def test_construction_alimtalk(both: Any, monkeypatch: pytest.MonkeyPatch, error: str | None) -> None:
    code = sorted(kakao_alimtalk_construction.GATE_CODES)[0] if error == "no_date" else error
    calls: list[Any] = []
    monkeypatch.setattr(kakao_alimtalk, "is_configured", lambda brand=None: True)
    monkeypatch.setattr(kakao_alimtalk_construction, "send_construction_alimtalk",
                        lambda *a, **k: calls.append((a, k)) or {"sent": code is None, "error": code})
    _use_check(monkeypatch, lambda action, order, params: None if order is not None else "주문이 없습니다.")

    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        calls.clear()
        actor = seed.user()
        order = seed.order("CONSTRUCTION", schedule={"construction": {"date": AHEAD}})
        module = new_runners if is_new else old_runners
        db_session.refresh(actor)
        db_session.expunge(actor)
        answers = [_outcome(call(module.run_send_construction_alimtalk, db_session,
                                 _run_request(module, "send_construction_alimtalk", number, actor)))
                   for number in (int(order.id), 1)]
        return answers, list(calls)

    (answers, called), _ = both(story)
    want = {None: "executed", "no_date": "blocked", "vendor": "failed"}[error]
    assert [status for status, _m, _r in answers] == [want, "blocked"] and len(called) == 1


def _stuck(seed: Seed, **quest: Any) -> Order:
    """승인을 다 받았는데 단계가 그대로인 주문."""
    done = {"stage": "RECEIVED", "title": "RECEIVED", "status": "COMPLETED", "approval_mode": "team",
            "required_approvals": ["CS"], "completed_at": "2030-01-02T10:00:00",
            "team_approvals": {"CS": {"approved": True, "approved_by": 1, "approved_by_name": "이영희",
                                      "approved_at": "2030-01-02T10:00:00"}}, **quest}
    return seed.order("RECEIVED", quests=[done])


@pytest.mark.parametrize("role", ["ADMIN", "VIEWER"])
def test_advance_stage(both: Any, monkeypatch: pytest.MonkeyPatch, role: str) -> None:
    """옛 실행기는 옛 승인 본체(Flask 답), 새 실행기는 새 승인 본체(``(본문, 상태)``)를 부른다."""
    _use_check(monkeypatch, lambda action, order, params: None if order is not None else "주문이 없습니다.")

    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        actor = seed.user(role=role)
        stuck, plain_order = _stuck(seed), seed.order("RECEIVED")
        handlers, module = (new_handlers, new_runners) if is_new else (old_handlers, old_runners)
        db_session.refresh(actor)
        db_session.expunge(actor)
        ids = [int(stuck.id), int(plain_order.id), 1]
        return [_outcome(call(handlers.run_advance_stage, db_session,
                              _run_request(module, "advance_stage", number, actor))) for number in ids]

    answers, _ = both(story)
    assert answers[0][0] == ("executed" if role == "ADMIN" else "blocked")


@pytest.mark.parametrize("role, day, status", [
    ("ADMIN", AHEAD, "executed"), ("ADMIN", "날짜 아님", None), ("VIEWER", AHEAD, "blocked")])
def test_move_measurement(both: Any, monkeypatch: pytest.MonkeyPatch, role: str, day: str, status: str | None) -> None:
    """옛 실행기는 옛 칸 고치기를, 새 실행기는 새 칸 고치기를 부른다."""
    _use_check(monkeypatch, lambda action, order, params: None if order is not None else "주문이 없습니다.")

    def story(seed: Seed, is_new: bool, call: Any) -> Any:
        actor = seed.user(role=role)
        order = seed.order(schedule={"measurement": {"date": "2030-05-06"}})
        handlers, module = (new_handlers, new_runners) if is_new else (old_handlers, old_runners)
        db_session.refresh(actor)
        db_session.expunge(actor)
        return [_outcome(call(handlers.run_move_measurement, db_session,
                              _run_request(module, "move_measurement", number, actor, date=day)))
                for number in (int(order.id), 1)]

    answers, _ = both(story)
    assert answers[1][0] == "blocked"
    if status is not None:
        assert answers[0][0] == status


@pytest.mark.parametrize("body, status", [
    ({"success": True}, 200), ({"success": True, "message": "했습니다"}, 201), ({"success": False, "error": "안 됨"}, 200),
    ({"success": False, "message": "막힘", "code": "NO"}, 409), ({"success": False, "message": "터짐"}, 500),
    (None, 204), (["줄"], 400)])
def test_outcome_from_response(app: Flask, body: Any, status: int) -> None:
    """옛 코드가 Flask 답에서, 새 코드가 ``(본문, 상태)`` 와 Flask 답에서 같은 결과를 낸다."""
    with app.test_request_context("/"), one_job():
        was = _outcome(old_handlers.outcome_from_response((jsonify(body), status), done_message="끝"))
        assert _outcome(new_handlers.outcome_from_response((body, status), done_message="끝")) == was
        assert _outcome(new_handlers.outcome_from_response((jsonify(body), status), done_message="끝")) == was
        response = make_response(jsonify(body), status)
        assert _outcome(new_handlers.outcome_from_response(response, done_message="끝")) == was
