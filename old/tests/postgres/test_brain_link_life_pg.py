"""연결 수명 PostgreSQL 레인(설계 글 ``docs/specs/2026-11-29-brain-link-lifespan_SPEC.md`` 9절 · 11절 위험 2) — 그대로 두기
잠금 · 연결 개수 상한(같은 때 두 반영) · 판 되돌리기(JSONB 실음 칸).

SQLite 메인 레인은 DB 전체 잠금이라 줄 잠금을 못 본다. 여기서는 진짜 PostgreSQL 에서 ① 같은 연결을 두 세션이 겹쳐 그대로 두면
뒤 세션이 연결 줄 잠금에서 기다렸다가 화면 판 충돌로 멈추는지(새 판은 하나) ② '최대 1' 종류에 다른 연결 둘을 겹쳐 더하면 시작
항목 잠금 뒤 하나만 들어가는지(그대로 두기가 자기 자신을 세지 않게 고친 뒤에도) ③ 그대로 두기를 판째 되돌리면 앞 판 값(JSONB 실음
칸 없음)이 다시 서는지를 본다. ``FOMS_TEST_DATABASE_URL`` 이 없으면 건너뛴다(레인 규칙은 ``tests/postgres/conftest.py``).
합성 항목만 — 금액 · 손님 글 · 직원 이름 없음.
"""

from __future__ import annotations

import datetime
import threading
import time

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from foms.persistence.brain.models import BrainLink
from foms.services.brain.apply import apply_change
from foms.services.brain.errors import BrainConflictError, BrainLinkLimitError
from foms.services.brain.external import catalog_source
from foms.services.brain.link_life_act import decide_link
from foms.services.brain.proposals import Proposer, propose_link, propose_update
from foms.services.brain.rollback import rollback_release
from foms.services.brain.store import current_link
from models import User
from tests.support.brain_support import NOW, create, link, person, synth_catalog

LATER = NOW + datetime.timedelta(hours=1)


def _changed_rule(session, prefix, admin):
    """제품 · 제작 조건 → 제품 '적용' 연결 · 그 뒤 바뀐 제작 조건 글(다시 볼 줄 하나)."""
    door, rule = f"common/{prefix}-door", f"common/{prefix}-rule"
    create(session, admin, door, name="합성 여닫이문")
    create(session, admin, rule, item_type="build_rule", name="합성 문 규칙", text="합성 옛 글")
    link(session, admin, "applies_to", rule, door)
    fix = propose_update(session, key=rule, base_version=1, after={"text": "합성 새 글"}, reason="pg",
                         proposer=Proposer.user(admin.id), now=LATER, known="")
    apply_change(session, fix.id, actor=admin, now=LATER)
    return rule, door


def _race(make_session, first, second):
    """앞 세션이 ``first`` 를 커밋 전으로 들고 있는 동안 뒤 세션이 ``second`` — (뒤 세션이 기다렸나, 뒤 결과)."""
    holder = make_session()
    outcome: dict = {}

    def run() -> None:
        with make_session() as session:
            try:
                second(session)
                session.commit()
                outcome["result"] = "done"
            except (BrainConflictError, BrainLinkLimitError) as exc:
                session.rollback()
                outcome["result"] = (type(exc).__name__, getattr(exc, "current_version", None))

    first(holder)
    worker = threading.Thread(target=run)
    try:
        worker.start()
        time.sleep(0.5)
        waited = worker.is_alive()
        holder.commit()
    finally:
        holder.close()  # 단언이 먼저 떨어져도 잠금을 풀어 뒤 세션이 멈춰 있지 않게
        worker.join(timeout=10)
    return waited, outcome.get("result")


def test_two_keeps_on_the_same_link_wait_and_then_conflict(pg_engine):
    make_session = sessionmaker(bind=pg_engine)
    with make_session() as setup:
        admin = person(setup, "pg_ll_keep_admin")
        rule, door = _changed_rule(setup, "pgll-keep", admin)
        setup.commit()
        admin_id = admin.id

    def keep(session):
        decide_link(session, actor=session.get(User, admin_id), kind="applies_to", from_key=rule, to_key=door, version=1,
                    answer="keep", now=LATER + datetime.timedelta(minutes=1))

    waited, result = _race(make_session, keep, keep)
    assert waited and result == ("BrainConflictError", 2)
    with make_session() as check:
        versions = check.execute(select(BrainLink.version, BrainLink.superseded_at.is_(None)).where(
            BrainLink.from_key == rule).order_by(BrainLink.version)).all()
        assert versions == [(1, False), (2, True)]  # 새 판은 하나


def test_link_limit_holds_when_two_adds_race(pg_engine):
    make_session = sessionmaker(bind=pg_engine)
    with catalog_source(synth_catalog):
        with make_session() as setup:
            admin = person(setup, "pg_ll_limit_admin")
            create(setup, admin, "common/pgll-spec", item_type="spec", name="합성 판 두께",
                   payload={"value": 18, "unit": "mm"})
            ids = [propose_link(setup, op="link_add", kind="value_from", from_key="common/pgll-spec", to_key=end,
                                reason="pg", proposer=Proposer.user(admin.id), now=NOW).id
                   for end in ("calc:product/1", "calc:product/7")]
            setup.commit()
            admin_id = admin.id

        def add(change_id):
            return lambda session: apply_change(session, change_id, actor=session.get(User, admin_id), now=LATER)

        waited, result = _race(make_session, add(ids[0]), add(ids[1]))
    assert waited and result == ("BrainLinkLimitError", None)
    with make_session() as check:
        assert check.scalar(select(BrainLink.to_key).where(BrainLink.from_key == "common/pgll-spec",
                                                           BrainLink.superseded_at.is_(None))) == "calc:product/1"


def test_release_rollback_of_keep_on_postgres(pg_session):
    admin = person(pg_session, "pg_ll_rollback_admin")
    rule, door = _changed_rule(pg_session, "pgll-back", admin)
    day2 = NOW + datetime.timedelta(days=1)
    out = decide_link(pg_session, actor=admin, kind="applies_to", from_key=rule, to_key=door, version=1, answer="keep",
                      now=day2)
    assert current_link(pg_session, "applies_to", rule, door).payload == {"checked_at": "2026-11-03"}
    rollback_release(pg_session, out["release"], "common", actor=admin, confirm_number=out["release"],
                     now=day2 + datetime.timedelta(minutes=5))
    back = current_link(pg_session, "applies_to", rule, door)
    assert back is not None and (back.version, back.payload) == (3, None)
