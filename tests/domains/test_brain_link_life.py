"""연결 수명 — 다시 볼 연결 줄 · 그대로 두기 · 닫기(설계 글 ``docs/specs/2026-11-29-brain-link-lifespan_SPEC.md`` 3절 · 단계 2 ·
3 · 6절 · 9절).

- 이을 때 판은 이력에서 센다(같은 순간 쓰기는 '뒤'가 아니다) · 이름 · 글이 바뀐 줄만 뜬다(확인 날 · 다른 이름 · 실음 칸만은 아님).
- 끝 쪽 글은 정한 종류만(Q2 — 제품 · 옵션을 가리키는 '적용' · 공정 단계는 뺌) · AI 가 바로 넣은 연결은 이름이 아직 글에 있으면 안 뜬다
  (사람 연결은 늘 뜬다 — 대조군) · 은퇴 줄은 닫기만.
- 그대로 두기 = 새 연결 판(확정 · 누른 사장님) · 다음 글 고침에 다시 뜸 · '최대 1' 종류도 지나고 지금 규칙을 못 지나면 막힘.
- 닫기 = 밤 이어 붙이기 · 되채우기가 다시 잇지 않음 · 하루 10줄(한국 날) · 차례 · 사장님만 · 열린 제안 · 볼 수 없는 끝 · 하우드 ·
  화면 판 충돌 · 마이그레이션 없음.
합성 계정 · 합성 지식만(키 ``common/test-*`` — 실제 지식 글 · 금액 · 손님 · 직원 이름 없음).
"""

from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain import apply as engine, learned, link_life
from foms.services.brain.apply import AutoLearn, apply_change
from foms.services.brain.errors import (
    BrainConflictError, BrainLinkKeepError, BrainLinkLimitError, BrainOpenProposalError, BrainPermissionError,
    BrainTargetError,
)
from foms.services.brain.external import catalog_source
from foms.services.brain.link_life import end_then, ordered, recheck_links_view, recheck_rows
from foms.services.brain.link_life_act import decide_link
from foms.services.brain.metrics import decision_metrics
from foms.services.brain.proposals import Proposer, propose_link, propose_retire, propose_update
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link, current_object
from tests.support.assistant_paths import handoff_learning_link as night
from models import SecurityLog
from tests.support.brain_screen_support import people
from tests.support.brain_support import NOW, REASON, agent_judge, create, link, person, setting, synth_catalog
from tests.support.client_helpers import client_for_user_id as _client

TODAY = datetime.date(2026, 11, 2)  # NOW = 한국 11-02 10시
LATER = NOW + datetime.timedelta(hours=1)
DOOR, SLIDE, RULE = "common/test-door", "common/test-slide", "common/test-rule-a"
DOC = {"approved_by": "합성", "approved_at": "2026-10-20"}


@pytest.fixture
def world(app):
    """사람(사장님 · 다른 사장님 계정 · 팀장 · 직원) + 제품 둘 + 제작 조건 하나 → 제품 '적용'(다른 사장님 계정이 이음)."""
    who = people(db_session)
    other = person(db_session, "ll_other_admin")
    create(db_session, who["admin"], DOOR, name="합성 여닫이문")
    create(db_session, who["admin"], SLIDE, name="합성 미닫이문")
    create(db_session, who["admin"], RULE, item_type="build_rule", name="합성 문 규칙", text="합성 여닫이문은 경첩으로 단다")
    link(db_session, other, "applies_to", RULE, DOOR)
    db_session.commit()
    return {**who, "other": other}


def edit(actor, key, when=LATER, **after):
    row = current_object(db_session, key)
    made = propose_update(db_session, key=key, base_version=row.version, after=after, reason=REASON,
                          proposer=Proposer.user(actor.id), now=when, known="")
    apply_change(db_session, made.id, actor=actor, now=when)
    db_session.commit()


def rows(actor, today=TODAY):
    return [(r["kind"], r["from"], r["to"], r["reason"]) for r in recheck_rows(db_session, viewer_of(actor), today=today)]


def decide(actor, answer, kind="applies_to", start=RULE, end=DOOR, version=1, when=LATER, ms=None):
    out = decide_link(db_session, actor=actor, kind=kind, from_key=start, to_key=end, version=version, answer=answer,
                      view_ms=ms, now=when)
    db_session.commit()
    return out


def auto_link(admin, kind, start, end, when=NOW):
    with agent_judge():
        made = propose_link(db_session, op="link_add", kind=kind, from_key=start, to_key=end, reason="합성",
                            proposer=Proposer.agent_named("cs_handoff_learning"), evidence=["case:1", "case:2"], now=when)
    apply_change(db_session, made.id, actor=None, now=when, auto=AutoLearn(admin.id))
    db_session.commit()


def retire(actor, key, when=LATER):
    made = propose_retire(db_session, key=key, base_version=current_object(db_session, key).version, reason=REASON,
                          proposer=Proposer.user(actor.id), now=when)
    apply_change(db_session, made.id, actor=actor, now=when)
    db_session.commit()


# ── 이을 때 판 ───────────────────────────────────────────────────────────
def test_end_then_is_last_version_at_or_before_link():
    times = [NOW, NOW + datetime.timedelta(minutes=1), NOW + datetime.timedelta(minutes=2)]
    versions = [SimpleNamespace(recorded_at=t, version=n) for n, t in enumerate(times, 1)]
    assert end_then(versions, times[1]).version == 2  # 같은 시각은 '그때'
    assert end_then(versions, times[1] + datetime.timedelta(seconds=30)).version == 2
    assert end_then(versions, times[2]).version == 3 and end_then(versions, NOW - datetime.timedelta(seconds=1)) is None


def test_same_instant_write_is_not_after(world):
    admin = world["admin"]
    create(db_session, admin, "common/test-rule-b", item_type="build_rule", name="합성 둘째 규칙", text="합성 둘째 글")
    db_session.commit()
    link(db_session, admin, "applies_to", "common/test-rule-b", SLIDE, now=LATER)
    edit(admin, "common/test-rule-b", when=LATER, text="합성 둘째 글 같은 순간")  # 같은 반영 순간(합치기 · 대체와 같은 꼴)
    assert rows(admin) == []
    edit(admin, "common/test-rule-b", when=LATER + datetime.timedelta(seconds=1), text="합성 둘째 글 그 뒤")
    assert rows(admin) == [("applies_to", "common/test-rule-b", SLIDE, "from_text")]  # 대조군: 1초 뒤는 '뒤'


def test_name_or_text_change_raises_row(world):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    (row,) = recheck_rows(db_session, viewer_of(admin), today=TODAY)
    assert (row["reason"], row["line"], row["kind_label"], row["close_only"]) == (
        "from_text", "연결한 뒤 '합성 문 규칙'의 내용이 바뀌었습니다.", "적용", False)
    assert (row["then"], row["now"], row["from_name"], row["to_name"]) == (
        "합성 여닫이문은 경첩으로 단다", "합성 여닫이문은 경첩 셋으로 단다", "합성 문 규칙", "합성 여닫이문")
    create(db_session, admin, "common/test-rule-n", item_type="build_rule", name="합성 이름 규칙", text="합성 같은 글")
    link(db_session, admin, "applies_to", "common/test-rule-n", SLIDE)
    edit(admin, "common/test-rule-n", name="합성 이름 규칙 고침")  # 이름만 바뀌어도 뜬다
    named = next(r for r in recheck_rows(db_session, viewer_of(admin), today=TODAY) if r["from"] == "common/test-rule-n")
    assert (named["then"], named["now"]) == ("합성 이름 규칙", "합성 이름 규칙 고침")


def test_meta_label_payload_only_change_not_raised(world):
    admin = world["admin"]
    link(db_session, admin, "requires", RULE, SLIDE)
    db_session.commit()
    edit(admin, RULE, checked_at="2026-11-02")  # 확인 날만
    edit(admin, RULE, when=LATER + datetime.timedelta(minutes=1), text="합성  여닫이문은   경첩으로 단다")  # 띄어쓰기만
    edit(admin, SLIDE, payload={"aliases": ["합성 옆문"]})  # 다른 이름만
    assert rows(admin) == []
    edit(admin, SLIDE, when=LATER + datetime.timedelta(minutes=2), text="합성 미닫이문 새 설명")  # 대조군: 글이 바뀜
    assert rows(admin) == [("requires", RULE, SLIDE, "to_text")]


def test_to_side_change_skipped_for_thing_ends(world):
    admin = world["admin"]
    create(db_session, admin, "process_step/test-measure", item_type="process_step", name="합성 실측 방문",
           payload={"erp_stage": "MEASURE"})
    link(db_session, admin, "at_step", RULE, "process_step/test-measure")
    link(db_session, admin, "requires", RULE, SLIDE)
    db_session.commit()
    for key in (DOOR, SLIDE, "process_step/test-measure"):
        edit(admin, key, text=f"합성 끝 글 고침 {key[-4:]}")
    assert rows(admin) == [("requires", RULE, SLIDE, "to_text")]  # 적용 → 제품 · 공정 단계 → 공정 단계는 끝 설명만(Q2)


def test_group_situation_text_edit_does_not_raise_every_child_link(world):
    admin = world["admin"]
    group, child = "situation/group-test-common", "cs/test-situation-hello"
    create(db_session, admin, group, item_type="situation", layer="cs", name="합성 상담 전체 공통", text="합성 묶음 글")
    create(db_session, admin, child, item_type="situation", layer="cs", name="합성 첫인사", text="합성 첫인사 글")
    link(db_session, admin, "broader", child, group)
    db_session.commit()
    edit(admin, group, text="합성 묶음 글 고침")
    assert rows(admin) == []  # 묶음 글만 고친 것은 아래 상황 연결을 다시 보기에 올리지 않는다
    edit(admin, child, text="합성 첫인사 글 고침")
    assert rows(admin) == [("broader", child, group, "from_text")]  # 대조군: 아래 상황 쪽 글은 그대로 오른다
    retire(admin, group)
    got = {(r["from"], r["to"]): r for r in recheck_rows(db_session, viewer_of(admin), today=TODAY)}
    assert got[(child, group)]["reason"] == "to_retired"  # 묶음이 은퇴하면 다시 보기에 오른다(닫기만)


def test_auto_link_still_named_not_raised(world):
    admin = world["admin"]
    create(db_session, admin, "common/test-rule-b", item_type="build_rule", name="합성 둘째 규칙", text="합성 미닫이문은 바퀴로 연다")
    db_session.commit()
    auto_link(admin, "applies_to", "common/test-rule-b", SLIDE)
    edit(admin, "common/test-rule-b", text="합성 미닫이문은 바퀴 둘로 연다")  # 끝 이름이 새 글에도 그대로 · 하나를 가리킴
    assert rows(admin) == []


def test_auto_link_name_gone_raised(world):
    admin = world["admin"]
    create(db_session, admin, "common/test-rule-b", item_type="build_rule", name="합성 둘째 규칙", text="합성 미닫이문은 바퀴로 연다")
    db_session.commit()
    auto_link(admin, "applies_to", "common/test-rule-b", SLIDE)
    edit(admin, "common/test-rule-b", text="합성 옆으로 여는 문은 바퀴로 연다")
    assert rows(admin) == [("applies_to", "common/test-rule-b", SLIDE, "from_text")]
    create(db_session, admin, "common/test-slide-twin", name="합성 미닫이문")  # 이름이 둘을 가리키면 근거가 무너진다
    edit(admin, "common/test-rule-b", when=LATER + datetime.timedelta(minutes=1), text="합성 미닫이문은 바퀴 셋으로 연다")
    assert rows(admin) == [("applies_to", "common/test-rule-b", SLIDE, "from_text")]


def test_human_link_always_raised_on_text_change(world):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩을 위아래로 단다")  # 끝 이름이 그대로 있어도 사람 연결은 사람이 다시 본다
    assert rows(admin) == [("applies_to", RULE, DOOR, "from_text")]


def test_retired_source_and_target_rows_close_only(world):
    admin = world["admin"]
    create(db_session, admin, "common/test-rule-c", item_type="build_rule", name="합성 셋째 규칙", text="합성 셋째 글")
    link(db_session, admin, "applies_to", "common/test-rule-c", SLIDE)
    db_session.commit()
    retire(admin, RULE)
    retire(admin, SLIDE)
    got = {r["from"]: r for r in recheck_rows(db_session, viewer_of(admin), today=TODAY)}
    assert (got[RULE]["reason"], got[RULE]["line"], got[RULE]["close_only"]) == (
        "from_retired", "'합성 문 규칙' 지식은 사용이 끝났습니다. 이 연결도 해제할까요?", True)
    assert (got["common/test-rule-c"]["reason"], got["common/test-rule-c"]["line"]) == (
        "to_retired", "연결된 '합성 미닫이문' 지식은 사용이 끝났습니다.")
    with pytest.raises(BrainTargetError):  # 은퇴 줄은 그대로 둘 수 없다
        decide(admin, "keep")
    db_session.rollback()
    assert decide(admin, "close")["message"] == link_life.DONE_CLOSE and current_link(db_session, "applies_to", RULE, DOOR) is None


# ── 그대로 두기 ───────────────────────────────────────────────────────────
def test_keep_writes_new_link_version_confirmed_owner_approver(world):
    admin, other = world["admin"], world["other"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    out = decide(admin, "keep", when=LATER + datetime.timedelta(minutes=5), ms=900)
    tied = current_link(db_session, "applies_to", RULE, DOOR)
    assert (out["version"], out["message"]) == (2, link_life.DONE_KEEP)
    assert (tied.version, tied.confidence, tied.human_approver_id, tied.payload) == (2, "confirmed", admin.id,
                                                                                    {"checked_at": "2026-11-02"})
    first = db_session.execute(select(BrainLink).where(BrainLink.version == 1, BrainLink.from_key == RULE)).scalar_one()
    assert first.superseded_at is not None and first.human_approver_id == other.id  # 앞 판은 이력에 남는다
    change = db_session.get(BrainChange, tied.change_id)
    assert (change.op, change.action, change.decided_action, change.base_version, change.evidence, change.proposed_by) == (
        "link_add", "link_keep", "link_keep", 1, ["link_recheck:from_text"], f"user:{admin.id}")
    audit = db_session.execute(select(SecurityLog.detail).where(SecurityLog.target_id == change.id,
                                                                SecurityLog.action == "BRAIN_APPLY")).scalar_one()
    assert (audit["recheck"], audit["link"], audit["ms"], audit["action"]) == (1, 1, 900, "link_keep")
    numbers = decision_metrics(db_session, now=LATER + datetime.timedelta(hours=1))
    assert numbers["rechecks"] == 1 and numbers["decisions"]["timed"] == 0  # 다시 확인 수에 들고 결정 시간에서 빠진다
    assert rows(admin) == []


def test_keep_row_comes_back_after_next_text_change(world):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    decide(admin, "keep", when=LATER + datetime.timedelta(minutes=5))
    edit(admin, RULE, when=LATER + datetime.timedelta(minutes=10), text="합성 여닫이문은 경첩 넷으로 단다")
    (row,) = recheck_rows(db_session, viewer_of(admin), today=TODAY)
    assert (row["version"], row["then"], row["now"]) == (2, "합성 여닫이문은 경첩 셋으로 단다", "합성 여닫이문은 경첩 넷으로 단다")


def test_keep_at_max_one_kind_passes(world):
    admin = world["admin"]
    create(db_session, admin, "common/test-spec", item_type="spec", name="합성 판 두께", payload={"value": 18, "unit": "mm"})
    with catalog_source(synth_catalog):
        link(db_session, admin, "value_from", "common/test-spec", "calc:product/1")
        db_session.commit()
        edit(admin, "common/test-spec", text="합성 판 두께 설명 고침")
        assert decide(admin, "keep", kind="value_from", start="common/test-spec", end="calc:product/1")["version"] == 2
        second = propose_link(db_session, op="link_add", kind="value_from", from_key="common/test-spec",
                              to_key="calc:product/7", reason=REASON, proposer=Proposer.user(admin.id), now=LATER)
        with pytest.raises(BrainLinkLimitError):  # 대조군: 다른 연결은 여전히 상한에 막힌다
            apply_change(db_session, second.id, actor=admin, now=LATER)


def test_keep_blocked_when_rules_now_fail(world):
    admin = world["admin"]
    create(db_session, admin, "drawing/test-part", item_type="part_kind", layer="drawing", name="합성 조각 종류")
    db_session.add(BrainLink(kind="applies_to", from_key="drawing/test-part", to_key=DOOR, version=1, confidence="confirmed",
                             recorded_at=NOW, created_by=f"user:{admin.id}", human_approver_id=admin.id))  # 짝 표가 바뀐 옛 연결
    setting(db_session, "test_price_set")
    create(db_session, admin, "common/test-price", item_type="price_rule", name="합성 값 규칙", text="합성 값 규칙 글",
           checked_at="2026-10-20", payload={"doc_id": "test_price", **DOC, "basis": "setting"})
    link(db_session, admin, "value_from", "common/test-price", "setting:test_price_set")
    db_session.commit()
    edit(admin, "drawing/test-part", text="합성 조각 글 고침")
    edit(admin, "common/test-price", text="합성 값 규칙 글 고침", payload={"doc_id": "test_price", **DOC, "basis": "calc"})
    for kind, start, end in (("applies_to", "drawing/test-part", DOOR),
                             ("value_from", "common/test-price", "setting:test_price_set")):
        with pytest.raises(BrainLinkKeepError):
            decide(admin, "keep", kind=kind, start=start, end=end)
        db_session.rollback()
        assert current_link(db_session, kind, start, end).version == 1  # 아무것도 안 써짐 · 열린 제안도 안 남음
        assert db_session.scalar(select(BrainChange.id).where(BrainChange.status == "open")) is None
        decide(admin, "close", kind=kind, start=start, end=end)  # 닫기는 된다
        assert current_link(db_session, kind, start, end) is None


# ── 닫기 · 하루 상한 · 차례 ──────────────────────────────────────────────
def test_close_removes_link_and_night_step_refuses_again(world):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    decide(admin, "close")
    assert current_link(db_session, "applies_to", RULE, DOOR) is None
    assert night.asked_before(db_session, "applies_to", RULE, DOOR) == "refused_before"
    source = current_object(db_session, RULE)
    assert night.check_target(db_session, source, "applies_to", DOOR, TODAY) == ("refused_before", None)  # 밤 · 되채우기
    assert night.asked_before(db_session, "applies_to", RULE, SLIDE) is None  # 대조군: 닫은 적 없는 짝
    link(db_session, admin, "applies_to", RULE, DOOR, now=LATER + datetime.timedelta(minutes=1))  # 사람은 다시 이을 수 있다
    assert current_link(db_session, "applies_to", RULE, DOOR) is not None


def test_daily_cap_counts_today_decisions_kst(world):
    admin = world["admin"]
    ends = [DOOR] + [f"common/test-p-{chr(97 + n)}" for n in range(11)]
    for key in ends[1:]:
        create(db_session, admin, key, name=f"합성 제품 {key[-1]}")
        link(db_session, admin, "applies_to", RULE, key)
    db_session.commit()
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    viewer = viewer_of(admin)
    first = recheck_links_view(db_session, viewer, today=TODAY)
    assert (first["total"], first["today"], first["decided"], first["cap"]) == (12, 10, 0, 10)
    for end in ends[:3]:
        decide(admin, "close", end=end, when=datetime.datetime(2026, 11, 2, 14, 59))  # 한국 11-02 23:59
    after = recheck_links_view(db_session, viewer, today=TODAY)
    assert (after["total"], after["today"], after["decided"]) == (9, 7, 3)
    decide(admin, "close", end=ends[3], when=datetime.datetime(2026, 11, 2, 15, 0))  # 한국 11-03 0시 — 다음 날 몫
    assert link_life.decided_today(db_session, TODAY) == 3
    tomorrow = recheck_links_view(db_session, viewer, today=TODAY + datetime.timedelta(days=1))
    assert (tomorrow["total"], tomorrow["today"], tomorrow["decided"]) == (8, 8, 1)


def test_order_retired_then_money_then_changed_grouped_by_source(world):
    admin = world["admin"]
    for key, text in (("common/test-rule-r", "합성 은퇴 규칙 글"), ("common/test-rule-c", "합성 셋째 규칙 아주 긴 옛 글")):
        create(db_session, admin, key, item_type="build_rule", name=f"합성 규칙 {key[-1]}", text=text)
    link(db_session, admin, "requires", RULE, SLIDE)
    link(db_session, admin, "applies_to", "common/test-rule-r", DOOR)
    link(db_session, admin, "applies_to", "common/test-rule-c", SLIDE)
    db_session.commit()
    edit(admin, RULE, text="합성 여닫이문은 경첩으로 잘 단다")  # 조금 바뀜
    edit(admin, "common/test-rule-c", text="합성 전혀 다른 내용")  # 많이 바뀜
    retire(admin, "common/test-rule-r")
    got = [(r["kind"], r["from"]) for r in ordered(recheck_rows(db_session, viewer_of(admin), today=TODAY))]
    assert got == [("applies_to", "common/test-rule-r"), ("requires", RULE), ("applies_to", RULE),
                   ("applies_to", "common/test-rule-c")]  # 은퇴 → 돈 · 조합(같은 시작 지식 줄은 붙여서) → 그 밖


# ── 권한 · 막기 ───────────────────────────────────────────────────────────


def test_admin_only_rows_counts_and_action(world, app):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    ids = {name: world[name].id for name in ("admin", "cs_mgr", "cs_staff")}
    with pytest.raises(BrainPermissionError):
        decide(world["cs_mgr"], "keep")
    db_session.rollback()
    body = {"kind": "applies_to", "from": RULE, "to": DOOR, "version": 1, "answer": "keep", "view_ms": 700}
    mgr = _client(app, ids["cs_mgr"]).get("/api/brain/recheck").get_json()["data"]
    assert "links" not in mgr and "links" not in mgr["counts"]  # 상담팀장 — 줄 · 수 없음
    for name in ("cs_mgr", "cs_staff"):
        resp = _client(app, ids[name]).post("/api/brain/recheck/link", json=body)
        assert resp.status_code == 404 and resp.get_json()["error"] == "찾을 수 없습니다."
    assert _client(app, ids["cs_staff"]).get("/api/brain/recheck").status_code == 404
    assert current_link(db_session, "applies_to", RULE, DOOR).version == 1
    data = _client(app, ids["admin"]).get("/api/brain/recheck").get_json()["data"]
    assert [r["from"] for r in data["links"]] == [RULE] and data["counts"]["links"]["total"] == 1
    assert data["counts"]["line"].endswith("다시 확인할 연결 1건(오늘 확인할 연결 1건)")
    done = _client(app, ids["admin"]).post("/api/brain/recheck/link", json=body).get_json()
    assert done["success"] and done["data"]["message"] == link_life.DONE_KEEP and done["data"]["version"] == 2


def test_open_proposal_on_link_blocks(world):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    propose_link(db_session, op="link_remove", kind="applies_to", from_key=RULE, to_key=DOOR, base_version=1, reason=REASON,
                 proposer=Proposer.user(world["cs_mgr"].id), now=LATER)
    db_session.commit()
    (row,) = recheck_links_view(db_session, viewer_of(admin), today=TODAY)["rows"]
    assert row["open"] is True
    for answer in ("keep", "close"):
        with pytest.raises(BrainOpenProposalError):
            decide(admin, answer)
        db_session.rollback()


def test_hidden_end_not_listed(world):
    admin = world["admin"]
    create(db_session, admin, "common/test-hidden", name="합성 숨은 문", visibility="team:DRAWING")
    link(db_session, admin, "applies_to", RULE, "common/test-hidden")
    db_session.commit()
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    assert {r[2] for r in rows(admin)} == {DOOR, "common/test-hidden"}  # 대조군: 사장님은 둘 다
    assert {r[2] for r in rows(world["cs_mgr"])} == {DOOR}  # 볼 수 없는 끝은 줄에도 수에도 없다


def test_haud_end_not_listed(world):
    admin = world["admin"]
    create(db_session, admin, "haud/test-door", brand="HAUD", name="합성 하우드 문")
    link(db_session, admin, "applies_to", RULE, "haud/test-door")
    db_session.commit()
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    assert {r[2] for r in rows(admin)} == {DOOR}  # 하우드 끝은 읽기만(D317) — 라홈 · 공통 끝은 뜬다(대조군)


def test_stale_screen_version_conflict(world, app):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    with pytest.raises(BrainConflictError):
        decide(admin, "keep", version=2)
    db_session.rollback()
    decide(admin, "keep")
    edit(admin, RULE, when=LATER + datetime.timedelta(minutes=5), text="합성 여닫이문은 경첩 넷으로 단다")
    resp = _client(app, admin.id).post("/api/brain/recheck/link", json={"kind": "applies_to", "from": RULE, "to": DOOR,
                                                                    "version": 1, "answer": "close"})
    assert resp.status_code == 409 and resp.get_json()["data"] == {"code": "BRAIN_BASE_CHANGED", "current_version": 2}


def test_no_migration_op_constraint_unchanged(world):
    admin = world["admin"]
    edit(admin, RULE, text="합성 여닫이문은 경첩 셋으로 단다")
    decide(admin, "keep")
    edit(admin, RULE, when=LATER + datetime.timedelta(minutes=5), text="합성 여닫이문은 경첩 넷으로 단다")
    decide(admin, "close", version=2, when=LATER + datetime.timedelta(minutes=6))
    ops = db_session.execute(select(BrainChange.op, BrainChange.decided_action).where(
        BrainChange.decided_action.in_(("link_keep", "link_close")))).all()
    assert sorted(ops) == [("link_add", "link_keep"), ("link_remove", "link_close")]
    checks = {c.name: str(c.sqltext) for c in BrainChange.__table__.constraints if c.name}
    assert checks["ck_brain_changes_op"] == "op IN ('create','update','retire','delete','link_add','link_remove')"
    assert {c.name for c in BrainLink.__table__.columns} >= {"kind", "from_key", "to_key", "version", "payload"}
    assert not {"from_version", "to_version"} & {c.name for c in BrainLink.__table__.columns}  # 판 칸 없음(3.2)


def test_shared_rules_match_their_owners(world):
    """연결 수명이 따로 적은 이름 · 기준이 정본과 같다(돌려 부르기를 피해 따로 적었다)."""
    assert link_life.AUTO_DECIDED == {engine.AUTO_ACTION, learned.SEEN}
    assert link_life.label_owners(db_session, TODAY) == night.label_owners(db_session, TODAY)
