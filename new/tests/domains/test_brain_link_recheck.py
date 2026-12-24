"""카드 다듬기 3단계 — 11-13 연결 다시 보기 표본(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 3단계 · 9절 질문 5 · 6).

- 표본: 측정 계정이 11-13 에 승인한 살아 있는 ⑥ 연결 · 라홈 · 공통만 · 이름 없는 것 20 + 있는 것 10 · 짝마다 고르게 · 씨앗 고정.
- 스크립트는 기본 미리 돌려 보기(쓰기 0 · 수만) · 운영은 승인 표시 없이 넣지 않는다 · 하루 상한.
- 맞아요 = 기간 끝남(거절 아님 — 나중 사람 빼기가 막히지 않게) · 빼기 = 까닭 한 줄 꼭 · 밤 배우기는 뺀 짝을 다시 안 낸다.
- 다시 보기 카드는 사장님만 · 한꺼번에 안 됨 · 폰 승인 안 됨 · 그냥 승인 · 거절로 정하지 않는다.
합성 계정 · 합성 지식만(네트워크 0).
"""

from __future__ import annotations

import datetime
import importlib.util
import json
import pathlib

import pytest
from sqlalchemy import func, select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain import link_recheck as lr
from foms.services.brain.decide import apply_decision, bulk_apply, reject_decision
from foms.services.brain.errors import BrainPermissionError, BrainShapeError
from foms.services.brain.inbox import inbox
from foms.services.brain.link_pick import pick
from foms.services.brain.apply import apply_change
from foms.services.brain.proposals import Proposer, propose_link, propose_update
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link
from foms.services.cs_agent.handoff_learning_link import asked_before
from models import SecurityLog
from tests.support.brain_card_polish_support import (
    HAUD_LINE, LATER, MEASURE, POLICY, RULE, SLIDE, STEP, SWING, approved_link, polish_world, recheck_card,
)
from tests.support.brain_support import REASON, create

_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "brain_link_recheck.py"
SHIP, DONE = "process_step/cp-ship", "process_step/cp-done"


def lr_day(day: int) -> datetime.datetime:
    """11월 그날 한국 10시(UTC 01시)."""
    return datetime.datetime(2026, 11, day, 1, 0)


@pytest.fixture
def world(app):
    out = polish_world(db_session)
    db_session.commit()
    return out


def _approved(world):
    """측정 계정이 11-13 에 승인한 연결 다섯(이름 있음 셋 · 없음 하나 · 하우드 하나) + 대조군 둘."""
    measure, admin = world["measure"], world["admin"]
    for kind, start, end in (("applies_to", RULE, SLIDE), ("applies_to", RULE, SWING), ("at_step", POLICY, MEASURE),
                             ("at_step", POLICY, STEP), ("applies_to", RULE, HAUD_LINE)):
        approved_link(db_session, measure, kind, start, end)
    for key, name in ((SHIP, "합성 출고"), (DONE, "합성 완료")):
        create(db_session, admin, key, item_type="process_step", name=name, payload={"erp_stage": "COMPLETED", "step_order": 9})
    approved_link(db_session, admin, "at_step", POLICY, SHIP)  # 대조군 — 사람이 승인한 연결
    approved_link(db_session, measure, "at_step", POLICY, DONE, at=lr_day(14))  # 대조군 — 다른 날 측정 계정 승인
    db_session.commit()


def _cards():
    db_session.expire_all()
    return db_session.scalars(select(BrainChange).where(BrainChange.action == "link_recheck").order_by(BrainChange.id)).all()


def test_recheck_sample_seeded_and_stratified():
    cands = [lr.Candidate(i, "applies_to", f"f/{i}", f"t/{i}", group, named, 1)
             for i, (group, named) in enumerate([(g, n) for g in ("price_option", "price_product_line", "policy", "spec", "step")
                                                 for n in (False, True) for _ in range(8)], start=1)]
    first, again = lr.sample(cands), lr.sample(cands)
    assert first == again and len(first) == 30 and lr.sample(cands, seed=7) != first  # 씨앗이 같으면 같은 표본
    assert sum(1 for c in first if not c.named) == 20 and sum(1 for c in first if c.named) == 10
    for flag, each in ((False, 4), (True, 2)):  # 짝마다 고르게
        groups = [c.group for c in first if c.named == flag]
        assert {g: groups.count(g) for g in set(groups)} == dict.fromkeys(
            ("price_option", "price_product_line", "policy", "spec", "step"), each)
    assert lr.wilson_low(30, 30) == 0.886 and lr.wilson_low(0, 0) is None  # 30 가운데 0 틀림이면 약 89%


def test_recheck_dry_run_writes_nothing_counts_only(world):
    _approved(world)
    out = lr.run_recheck(db_session, now=LATER, measure=[world["measure"].id])
    assert out["applied"] is False and out["made"] == 4 and out["candidates"] == 4 and _cards() == []
    assert out["skipped"] == {"gone": 0, "haud": 1, "life": 0, "carded": 0} and out["named"] == 3
    assert "합성" not in json.dumps(out, ensure_ascii=False)  # 글 · 이름 없이 수 · 코드만


def _load():
    spec = importlib.util.spec_from_file_location("brain_link_recheck_ut", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("environment", ["production", "unknown-remote"])
def test_recheck_blocks_production_without_flag(world, capsys, monkeypatch, environment):
    _approved(world)
    module = _load()
    monkeypatch.setattr(module, "resolve_environment", lambda: environment)
    monkeypatch.setattr(module, "measure_ids", lambda _s: {world["measure"].id})
    code = module.run(["--apply"])
    out = json.loads(capsys.readouterr().out)
    assert (code, out["error"]) == (1, "OWNER_APPROVAL_REQUIRED") and _cards() == []
    assert module.run([]) == 0 and json.loads(capsys.readouterr().out)["made"] == 4 and _cards() == []  # 미리 보기는 된다


def test_recheck_keep_closes_as_expired_not_rejected(world):
    card = recheck_card(db_session, world["measure"])
    assert card is not None and card.proposed_by == "agent:brain_recheck" and card.evidence[0].startswith("recheck_of:")
    pick(db_session, card.id, actor=world["admin"], pick="keep", base_version=card.base_version, view_ms=4000, now=LATER)
    db_session.commit()
    db_session.expire_all()
    closed = db_session.get(BrainChange, card.id)
    assert (closed.status, closed.decided_action, closed.decided_by) == ("expired", "recheck_keep", world["admin"].id)
    assert closed.gates["decision"] == {"pick": "keep"} and current_link(db_session, "applies_to", RULE, SLIDE) is not None
    audit = db_session.scalars(select(SecurityLog.detail).where(SecurityLog.action == "BRAIN_KEEP")).one()
    assert (audit["pick"], audit["bin"], audit["ms"]) == ("keep", "rules", 4000)
    link = current_link(db_session, "applies_to", RULE, SLIDE)
    later = propose_link(db_session, op="link_remove", kind="applies_to", from_key=RULE, to_key=SLIDE, reason=REASON,
                         proposer=Proposer.user(world["admin"].id), base_version=link.version, now=LATER)
    assert later.status == "open"  # 거절로 닫지 않아 나중 사람 빼기가 막히지 않는다


def test_recheck_drop_needs_note_and_removes_link(world):
    card = recheck_card(db_session, world["measure"])
    with pytest.raises(BrainShapeError):
        pick(db_session, card.id, actor=world["admin"], pick="drop", base_version=card.base_version, now=LATER)
    db_session.rollback()
    pick(db_session, card.id, actor=world["admin"], pick="drop", base_version=card.base_version, note="합성 여닫이장 규칙이에요",
         now=LATER)
    db_session.commit()
    db_session.expire_all()
    closed = db_session.get(BrainChange, card.id)
    assert closed.status == "applied" and closed.gates["decision"] == {"pick": "drop", "note": "합성 여닫이장 규칙이에요"}
    assert current_link(db_session, "applies_to", RULE, SLIDE) is None
    assert lr.report(db_session) == {"keep": 0, "drop": 1, "other": 0, "open": 0, "withdrawn": 0, "decided": 1,
                                     "wilson_low": 0.0}


def test_recheck_drop_blocks_night_reproposal(world):
    card = recheck_card(db_session, world["measure"])
    assert asked_before(db_session, "applies_to", RULE, SLIDE) is None  # 대조군 — 승인된 연결은 거절이 아니다
    pick(db_session, card.id, actor=world["admin"], pick="other", to=SWING, base_version=card.base_version, now=LATER)
    db_session.commit()
    assert asked_before(db_session, "applies_to", RULE, SLIDE) == "refused_before"
    assert current_link(db_session, "applies_to", RULE, SWING) is not None  # 옮기기 = 빼기 + 고른 끝 새 연결


def test_recheck_cards_admin_only_not_bulk_not_phone(world):
    card = recheck_card(db_session, world["measure"])
    admin_cards = {c["main"]["id"]: c for c in inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"]}
    view = admin_cards[card.id]
    assert view["bin"] == "rules" and view["main"]["phone_ok"] is False and view["main"]["bulk_ok"] is False
    assert view["main"]["meaning"] == "11월 13일에 Claude가 대리 승인한 연결입니다. 맞는 연결인지 확인해 주세요."
    assert view["main"]["recheck"] == {"approved_on": "2026-11-13"} and view["main"]["proposer"] == "다시 확인(표본)"
    assert card.id not in {c["main"]["id"] for c in inbox(db_session, viewer_of(world["cs"]), now=LATER)["cards"]}
    for call in (lambda: pick(db_session, card.id, actor=world["cs"], pick="keep", now=LATER),):
        with pytest.raises(BrainPermissionError):
            call()
    for call in (lambda: bulk_apply(db_session, [card.id], actor=world["admin"], now=LATER),
                 lambda: apply_decision(db_session, card.id, actor=world["admin"], base_version=card.base_version, now=LATER),
                 lambda: reject_decision(db_session, card.id, actor=world["admin"], code="other", now=LATER)):
        with pytest.raises(BrainShapeError):
            call()
        db_session.rollback()
    assert db_session.get(BrainChange, card.id).status == "open"


def test_recheck_daily_cap(world):
    _approved(world)
    measure = [world["measure"].id]
    out = lr.run_recheck(db_session, now=LATER, measure=measure, apply=True, max_per_day=2)
    assert (out["made"], out["room"], out["left"]) == (2, 2, 2) and len(_cards()) == 2
    again = lr.run_recheck(db_session, now=LATER, measure=measure, apply=True, max_per_day=2)
    assert again["room"] == 0 and again["made"] == 0 and len(_cards()) == 2  # 같은 날은 더 안 올린다
    tomorrow = lr.run_recheck(db_session, now=LATER + datetime.timedelta(days=1), measure=measure, apply=True, max_per_day=2)
    assert tomorrow["made"] == 2 and tomorrow["candidates"] == 2 and len(_cards()) == 4  # 이미 만든 연결은 또 안 만든다
    assert lr.withdraw(db_session, now=LATER, apply=True) == {"applied": True, "withdrawn": 4}
    assert {c.status for c in _cards()} == {"expired"}


def test_recheck_skips_links_already_in_link_life_rows(world):
    """승인 때 덧붙인 말 — 연결 수명 다시 보기 줄(이은 뒤 끝 · 시작 글이 바뀜)에 든 연결은 표본에서 뺀다(두 번 묻지 않는다)."""
    _approved(world)
    after = lr_day(20)
    edit = propose_update(db_session, key=SWING, base_version=1, after={"text": "합성 여닫이장 새 설명"}, reason=REASON,
                          proposer=Proposer.user(world["admin"].id), now=after, known="")
    apply_change(db_session, edit.id, actor=world["admin"], now=after)
    db_session.commit()
    out = lr.run_recheck(db_session, now=after, measure=[world["measure"].id])
    assert out["skipped"]["life"] == 1 and out["candidates"] == 3


def test_recheck_skips_haud(world):
    _approved(world)
    lr.run_recheck(db_session, now=LATER, measure=[world["measure"].id], apply=True)
    ends = {c.link_to for c in _cards()}
    assert HAUD_LINE not in ends and ends == {SLIDE, SWING, MEASURE, STEP}
    assert db_session.scalar(select(func.count()).select_from(BrainChange).where(
        BrainChange.action == "link_recheck", BrainChange.link_to == HAUD_LINE)) == 0
