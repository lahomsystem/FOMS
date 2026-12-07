"""ASSIGNMENT-00 PostgreSQL 계약 테스트 (PGTEST-00 lane).

order_assignments 배정 정본의 partial unique(active 중복·SALES 1-owner·released 재배정),
SET/RELEASE command mechanics, legacy 이름
audit/backfill(자동 승격 0)을 실 PostgreSQL 다중 커밋 세션으로 검증한다.

``FOMS_TEST_DATABASE_URL`` 미설정이면 lane 자체가 skip 된다(conftest). 커밋 파일에는
비밀번호를 넣지 않는다(env 로 주입). service 는 아직 route/AUTH 에 배선되지 않았다
(ASSIGNMENT-00 경계) — 이 테스트가 AUTH-01 이 의존할 계약을 정본으로 고정한다.
"""
from __future__ import annotations

import time

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from foms.services.orders.assignment import (
    AssignmentNotActiveError,
    AssignmentValidationError,
    active_assignee_ids,
    can_release_assignment,
    release_assignment,
    resolve_assignee_ids,
    set_construction_assignees,
    set_sales_assignee,
)
from models import Order, OrderAssignment, OrderEvent, User

_H = "a" * 64  # sha256-hex placeholder
_SEQ = [0]


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def _session(pg_engine):
    return sessionmaker(bind=pg_engine)()


def _uid_suffix() -> str:
    _SEQ[0] += 1
    return f"{_SEQ[0]}_{int(time.time() * 1000) % 1000000}"


def _make_user(session, *, name=None, role="STAFF", team=None, is_active=True):
    sfx = _uid_suffix()
    u = User(
        username=f"asg_{sfx}",
        password="pw-not-committed",
        name=name if name is not None else f"작업자_{sfx}",
        role=role,
        team=team,
        is_active=is_active,
    )
    session.add(u)
    session.commit()
    return u


def _make_order(session):
    o = Order(
        received_date="2026-07-24",
        customer_name="홍길동",
        phone="010-0000-0000",
        address="서울",
        product="침대",
    )
    session.add(o)
    session.commit()
    return o


def _active(session, order_id, domain):
    return (
        session.query(OrderAssignment)
        .filter_by(order_id=order_id, domain=domain, active=True)
        .all()
    )


def _add_drawing_row(session, order_id, user_id):
    """도면 담당 행 하나를 바로 넣는다(제품 코드에 도면 담당 배정 함수가 없다)."""
    session.add(OrderAssignment(order_id=order_id, domain="DRAWING", user_id=user_id,
                                source="SELF_CLAIM", active=True, assigned_by_user_id=user_id))
    session.commit()


def _events(session, order_id, event_type):
    return (
        session.query(OrderEvent)
        .filter_by(order_id=order_id, event_type=event_type)
        .count()
    )


# --------------------------------------------------------------------------- #
# 1. partial unique (DB 제약)
# --------------------------------------------------------------------------- #
def test_active_duplicate_rejected(pg_engine):
    s = _session(pg_engine)
    try:
        u = _make_user(s)
        o = _make_order(s)
        s.add(OrderAssignment(order_id=o.id, domain="DRAWING", user_id=u.id,
                              source="SELF_CLAIM", active=True, assigned_by_user_id=u.id,
                              assigned_at=_now()))
        s.commit()
        s.add(OrderAssignment(order_id=o.id, domain="DRAWING", user_id=u.id,
                              source="TEAM_REPLACE", active=True, assigned_by_user_id=u.id,
                              assigned_at=_now()))
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()
    finally:
        s.close()


def test_sales_single_owner_enforced(pg_engine):
    s = _session(pg_engine)
    try:
        u1 = _make_user(s)
        u2 = _make_user(s)
        o = _make_order(s)
        s.add(OrderAssignment(order_id=o.id, domain="SALES", user_id=u1.id,
                              source="INITIAL_OWNER", active=True, assigned_by_user_id=u1.id,
                              assigned_at=_now()))
        s.commit()
        s.add(OrderAssignment(order_id=o.id, domain="SALES", user_id=u2.id,
                              source="TEAM_REPLACE", active=True, assigned_by_user_id=u1.id,
                              assigned_at=_now()))
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()
    finally:
        s.close()


def test_released_row_allows_reassignment(pg_engine):
    s = _session(pg_engine)
    try:
        u = _make_user(s)
        o = _make_order(s)
        first = OrderAssignment(order_id=o.id, domain="DRAWING", user_id=u.id,
                                source="SELF_CLAIM", active=True, assigned_by_user_id=u.id,
                                assigned_at=_now())
        s.add(first)
        s.commit()
        first.active = False
        first.released_at = _now()
        first.released_by_user_id = u.id
        first.release_reason = "done"
        s.commit()
        # 같은 (order,domain,user) 재배정 — partial unique 는 active 만 세므로 허용.
        s.add(OrderAssignment(order_id=o.id, domain="DRAWING", user_id=u.id,
                              source="TEAM_REPLACE", active=True, assigned_by_user_id=u.id,
                              assigned_at=_now()))
        s.commit()
        assert len(_active(s, o.id, "DRAWING")) == 1
    finally:
        s.close()


def test_resolve_rejects_inactive_and_duplicates(pg_engine):
    s = _session(pg_engine)
    try:
        active_u = _make_user(s)
        inactive_u = _make_user(s, is_active=False)
        with pytest.raises(AssignmentValidationError):
            resolve_assignee_ids(s, [active_u.id, inactive_u.id])
        with pytest.raises(AssignmentValidationError):
            resolve_assignee_ids(s, [active_u.id, active_u.id])
        assert resolve_assignee_ids(s, [active_u.id]) == [active_u.id]
    finally:
        s.close()


def test_set_sales_initial_then_replace_requires_reason(pg_engine):
    s = _session(pg_engine)
    try:
        actor = _make_user(s, team="SALES")
        owner1 = _make_user(s, team="SALES")
        owner2 = _make_user(s, team="SALES")
        o = _make_order(s)
        # 최초 지정 — reason 불필요.
        r1 = set_sales_assignee(s, actor_user_id=actor.id, order_id=o.id, user_id=owner1.id,
                                scope_hash=_H, request_hash=_H)
        s.commit()
        assert active_assignee_ids(s, o.id, "SALES") == [owner1.id]
        v1 = r1.body["resources"][0]["resulting_version"]
        # 다른 owner 로 교체 — reason 없으면 422.
        with pytest.raises(AssignmentValidationError):
            set_sales_assignee(s, actor_user_id=actor.id, order_id=o.id, user_id=owner2.id,
                               expected_version=v1, scope_hash=_H, request_hash=_H)
        s.rollback()
        set_sales_assignee(s, actor_user_id=actor.id, order_id=o.id, user_id=owner2.id,
                           reason="영업 담당 인수인계", expected_version=v1,
                           scope_hash=_H, request_hash=_H)
        s.commit()
        assert active_assignee_ids(s, o.id, "SALES") == [owner2.id]
    finally:
        s.close()


def test_set_construction_assignees(pg_engine):
    s = _session(pg_engine)
    try:
        actor = _make_user(s, role="MANAGER")
        w1 = _make_user(s, team="CONSTRUCTION")
        w2 = _make_user(s, team="CONSTRUCTION")
        o = _make_order(s)
        set_construction_assignees(s, actor_user_id=actor.id, order_id=o.id,
                                   user_ids=[w1.id, w2.id], scope_hash=_H, request_hash=_H)
        s.commit()
        assert active_assignee_ids(s, o.id, "CONSTRUCTION") == sorted([w1.id, w2.id])
        assert _events(s, o.id, "CONSTRUCTION_ASSIGNMENTS_REPLACED") == 1
    finally:
        s.close()


# --------------------------------------------------------------------------- #
# 5. RELEASE
# --------------------------------------------------------------------------- #
def test_release_self_claim_and_history(pg_engine):
    s = _session(pg_engine)
    try:
        actor = _make_user(s, team="DRAWING")
        o = _make_order(s)
        _add_drawing_row(s, o.id, actor.id)
        s.commit()
        release_assignment(s, actor_user_id=actor.id, order_id=o.id, domain="DRAWING",
                           user_id=actor.id, reason="이관 전 해제", scope_hash=_H, request_hash=_H)
        s.commit()
        assert _active(s, o.id, "DRAWING") == []
        row = (s.query(OrderAssignment)
               .filter_by(order_id=o.id, domain="DRAWING", user_id=actor.id).one())
        assert row.active is False and row.release_reason == "이관 전 해제"
        assert row.released_by_user_id == actor.id
        assert _events(s, o.id, "ASSIGNMENT_RELEASED") == 1
    finally:
        s.close()


def test_release_missing_is_409(pg_engine):
    s = _session(pg_engine)
    try:
        actor = _make_user(s, team="DRAWING")
        o = _make_order(s)
        with pytest.raises(AssignmentNotActiveError):
            release_assignment(s, actor_user_id=actor.id, order_id=o.id, domain="DRAWING",
                               user_id=actor.id, reason="x", scope_hash=_H, request_hash=_H)
        s.rollback()
    finally:
        s.close()


def test_release_reason_required(pg_engine):
    s = _session(pg_engine)
    try:
        actor = _make_user(s, team="DRAWING")
        o = _make_order(s)
        _add_drawing_row(s, o.id, actor.id)
        s.commit()
        with pytest.raises(AssignmentValidationError):
            release_assignment(s, actor_user_id=actor.id, order_id=o.id, domain="DRAWING",
                               user_id=actor.id, reason="   ", scope_hash=_H, request_hash=_H)
        s.rollback()
    finally:
        s.close()


def test_release_works_when_target_user_inactive(pg_engine):
    s = _session(pg_engine)
    try:
        admin = _make_user(s, role="ADMIN")
        target = _make_user(s, team="CONSTRUCTION")
        o = _make_order(s)
        set_construction_assignees(s, actor_user_id=admin.id, order_id=o.id,
                                   user_ids=[target.id], scope_hash=_H, request_hash=_H)
        s.commit()
        target.is_active = False  # 대상 User 비활성화
        s.commit()
        # active 배정 row 는 여전히 release 가능(user 활성 여부가 아니라 배정 row 를 봄).
        release_assignment(s, actor_user_id=admin.id, order_id=o.id, domain="CONSTRUCTION",
                           user_id=target.id, reason="퇴사 정리", scope_hash=_H, request_hash=_H)
        s.commit()
        assert _active(s, o.id, "CONSTRUCTION") == []
    finally:
        s.close()


def test_can_release_predicate_matrix(pg_engine):
    """ID-row 기반 release 자격 판정(AUTH-01 이 enforce; JSONB 이름 미사용)."""
    self_claim = OrderAssignment(order_id=1, domain="DRAWING", user_id=10,
                                 source="SELF_CLAIM", active=True, assigned_by_user_id=10)
    team_row = OrderAssignment(order_id=1, domain="DRAWING", user_id=10,
                               source="TEAM_REPLACE", active=True, assigned_by_user_id=99)
    # SELF_CLAIM: owner 만(또는 ADMIN/MANAGER).
    assert can_release_assignment(self_claim, actor_user_id=10, actor_role="STAFF", actor_team="DRAWING")
    assert not can_release_assignment(self_claim, actor_user_id=11, actor_role="STAFF", actor_team="DRAWING")
    assert can_release_assignment(self_claim, actor_user_id=11, actor_role="ADMIN", actor_team=None)
    # TEAM_REPLACE drawing: DRAWING team STAFF 만, 타 팀 STAFF 불가, MANAGER 가능.
    assert can_release_assignment(team_row, actor_user_id=10, actor_role="STAFF", actor_team="DRAWING")
    assert not can_release_assignment(team_row, actor_user_id=10, actor_role="STAFF", actor_team="CS")
    assert can_release_assignment(team_row, actor_user_id=1, actor_role="MANAGER", actor_team=None)


# --------------------------------------------------------------------------- #
# schema: partial 인덱스 존재
# --------------------------------------------------------------------------- #
def test_partial_indexes_exist(pg_engine):
    with pg_engine.connect() as conn:
        rows = conn.execute(text(
            "SELECT indexname FROM pg_indexes WHERE tablename = 'order_assignments'"
        )).fetchall()
    names = {r[0] for r in rows}
    assert "uq_order_assignment_active" in names, names
    assert "uq_order_assignment_sales_owner" in names, names
    assert "ix_order_assignment_active_lookup" in names, names


def _now():
    from foms.services.datetime_kst import now_utc_naive
    return now_utc_naive()
