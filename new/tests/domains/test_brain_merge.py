"""합치기 카드(설계 글 ``docs/specs/2026-11-29-brain-merge-card_SPEC.md`` 8절 · 사장님 11-29 "합치기 카드 새로 만들기" · "라홈만").

1. 승인 한 번에 남길 지식 새 판(글 · 다른 이름 · 확인 날) · 은퇴 판 · 옮긴 · 뺀 · 그대로 둔 연결 · 감사 줄 · 하루 판 · 다른 열린
   제안의 '기준 판 바뀜'이 모두 생긴다.
2. 구멍 막기 — 다른 이름만 바뀌는 합치기 카드도 ② 묶음 · 상담팀장 목록 · 권한 · 한꺼번에 승인 · 휴대폰 · 바로 반영이 모두 막는다.
3. 판 하나가 다르거나 연결 더하기에서 막히면 아무것도 안 써진다(판 줄 · 링크 · 자식 제안 줄 0).
4. 연결 가름이 카드 미리 보기와 반영 결과에서 같다(같은 함수).
5. 막기 · 6. 숫자 · 7. 지식 문서 유형 · 8. 거절된 은퇴 · 마이그레이션 없음.
합성 계정 · 합성 지식만(손님 글 · 직원 이름 · 금액 · 회사 지식 글 없음 · 네트워크 0).
"""

from __future__ import annotations

import types

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink, BrainObject
from foms.services.brain import apply as engine
from foms.services.brain.access import approval_problem
from foms.services.brain.apply import AutoLearn, apply_change
from foms.services.brain.constants import MERGE_ACTION
from foms.services.brain.decide import apply_decision, bulk_apply, reject_decision
from foms.services.brain.errors import (
    BrainConflictError, BrainGateError, BrainLinkLimitError, BrainMergeBlockedError, BrainOpenProposalError,
    BrainPermissionError, BrainShapeError,
)
from foms.services.brain.inbox import inbox, inbox_counts
from foms.services.brain.inbox_bins import card_bin, change_ends
from foms.services.brain.merge_plan import merge_problems, plan_moves, propose_merge
from foms.services.brain.merge_view import MEANING
from foms.services.brain.proposals import Proposer, propose_retire, propose_update
from foms.services.brain.review_rules import phone_ok
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link, current_object, kst_day
from foms.services.cs_agent.knowledge import read_stored
from models import SecurityLog
from tests.support.brain_merge_support import (
    DOOR, DROPPED, KEEP, KEEP_TEXT, LATER, MERGED_TEXT, MOVED, OLD, RETIRE, SLIDE, STAYED, WHY, WORD, lahom, make_card,
    merge_world,
)
from tests.support.brain_support import NOW, REASON
from tests.support.brain_support import create as make


@pytest.fixture
def world(app):
    return merge_world(db_session)


def _approve(card, actor, **kwargs):
    db_session.expire_all()
    change = db_session.get(BrainChange, card.id)
    out = apply_decision(db_session, card.id, actor=actor, base_version=change.base_version, now=LATER,
                         confirm={"field": "text", "value": change.fields["text"]["after"]}, **kwargs)
    db_session.commit()
    return out


def _counts():
    return tuple(db_session.scalar(select(func.count()).select_from(m)) for m in (BrainObject, BrainLink, BrainChange))


def _ident(link):
    return (link.kind, link.from_key, link.to_key)


def _live(kind, start, end):
    return current_link(db_session, kind, start, end) is not None


# ── 1. 반영 한 번에 ──────────────────────────────────────────────────────
def test_one_approval_retires_moves_links_and_rewrites_the_keeper(world):
    admin = world["admin"]
    card = make_card(db_session)
    sibling = propose_update(db_session, key=WORD, base_version=1, after={"text": "합성 높이 낱말 고친 뜻"}, reason=REASON,
                             proposer=Proposer.user(admin.id), now=NOW, known="")
    db_session.commit()
    result = _approve(card, admin)
    keep = current_object(db_session, KEEP)
    assert (keep.version, keep.text, keep.checked_at.isoformat(), result.version) == (2, MERGED_TEXT, "2026-11-02", 2)
    assert keep.payload["aliases"] == ["합성 옛 높이", "합성 문 높이 옛 글", "합성 문키", "합성 높이 낱말", "합성 놉이",
                                       "합성 문 높이 셋째"]
    assert keep.payload["pref_label"] == "합성 남길 높이" and keep.human_approver_id == admin.id
    assert {key: current_object(db_session, key).status for key in RETIRE} == dict.fromkeys(RETIRE, "retired")
    for old, new in MOVED.items():
        assert not _live(*old) and _live(*new), old
    assert not any(_live(*old) for old in DROPPED) and _live("applies_to", KEEP, SLIDE)
    assert all(_live(*old) for old in STAYED)
    kids = db_session.scalars(select(BrainChange).where(BrainChange.decided_action == "merge")).all()
    assert len(kids) == 3 + 2 + 2 * 2 and {k.proposed_by for k in kids} == {f"user:{admin.id}"}
    assert all(f"merge_of:{card.id}" in k.evidence for k in kids)
    db_session.expire_all()
    closed = db_session.get(BrainChange, card.id)
    assert (closed.status, closed.decided_action, closed.op, closed.action) == ("applied", "apply", "update", MERGE_ACTION)
    assert {k.release_no for k in kids} == {closed.release_no}  # 하루 판 하나
    audited = db_session.scalars(select(SecurityLog.target_id).where(SecurityLog.action == "BRAIN_APPLY")).all()
    assert {card.id, *(k.id for k in kids)} <= set(audited)
    assert db_session.get(BrainChange, sibling.id).base_changed_at is not None  # 다른 열린 제안 — 기준 판 바뀜


# ── 2. 구멍 막기 ─────────────────────────────────────────────────────────
def _names_only(card):
    """다른 이름만 바뀌는 합치기 카드(글 · 확인 날 칸을 뺀 꼴) — 보통 고침이면 ① 이름표 카드다."""
    change = db_session.get(BrainChange, card.id)
    change.fields = {"payload": change.fields["payload"]}
    flag_modified(change, "fields")
    db_session.commit()
    return change


def test_a_names_only_merge_card_never_leaks_to_the_names_bin_or_the_cs_manager(world):
    who = {name: viewer_of(user) for name, user in world["people"].items()}
    card = _names_only(make_card(db_session))
    assert card_bin(card.op, card.item_type, card.fields, None, **change_ends(card)) == "content"
    plain = types.SimpleNamespace(**{**{k: getattr(card, k) for k in ("proposed_by", "link_from", "link_to")}, "action": None})
    assert card_bin(card.op, card.item_type, card.fields, None, **change_ends(plain)) == "names"  # 대조군 — 보통 고침이면 ①
    assert approval_problem(who["cs_mgr"], op="update", layer="common", types=["spec"], label_only=True, merge=True)
    assert approval_problem(who["cs_mgr"], op="update", layer="common", types=["spec"], label_only=True) is None  # 대조군
    assert card.id not in {c["main"]["id"] for c in inbox(db_session, who["cs_mgr"], now=LATER)["cards"]}
    assert inbox_counts(db_session, who["cs_mgr"], LATER)["cards"] == 0
    owner = {c["main"]["id"]: c for c in inbox(db_session, who["admin"], now=LATER)["cards"]}
    assert owner[card.id]["bin"] == "content" and not owner[card.id]["main"]["bulk_ok"]
    cs_mgr = world["people"]["cs_mgr"]
    with pytest.raises(BrainPermissionError):
        apply_decision(db_session, card.id, actor=cs_mgr, base_version=card.base_version, now=LATER)
    db_session.rollback()
    with pytest.raises(BrainPermissionError):
        reject_decision(db_session, card.id, actor=cs_mgr, code="other", now=LATER)
    db_session.rollback()
    assert db_session.get(BrainChange, card.id).status == "open"


def test_the_owner_card_shows_lines_meaning_and_hides_merge_keys(world):
    make_card(db_session)
    later = propose_update(db_session, key=KEEP, base_version=1, after={"name": "합성 문 높이 고침"}, reason=REASON,
                           proposer=Proposer.user(world["admin"].id), now=LATER, known="")
    db_session.commit()
    view = next(c for c in inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"] if c["key"] == KEEP)
    assert [a["id"] for a in view["attached"]] == [later.id]  # 뒤에 온 사람 제안이 있어도 합치기 카드가 카드 머리
    main = view["main"]
    assert (view["title"], main["meaning"], main["phone_ok"], main["bulk_ok"]) == ("합성 남길 높이", MEANING, False, False)
    assert main["confirm"] == {"field": "text", "value": MERGED_TEXT}  # 등급 B 확인 칸 = 남길 글
    assert main["evidence"] == [] and not any("merge:" in str(v) for v in main.values())
    merge = main["merge"]
    assert merge["keep_text"] == MERGED_TEXT and [r["title"] for r in merge["retire"]] == [
        "합성 옛 높이", "합성 높이 낱말", "합성 문 높이 셋째"]
    assert merge["retire"][0]["text"] == "합성 옛 높이는 600 이고 시공은 2일"
    assert merge["moves"] == ["합성 남길 높이 (적용: 합성 여닫이 문짝)", "합성 남길 높이 (값 출처: setting:mg_merge_a)"]
    assert len(merge["drops"]) == 2 and len(merge["stays"]) == 5 and merge["overflow"] == 0
    assert phone_ok("update", {"payload": {}}, MERGE_ACTION) is False and phone_ok("update", {"payload": {}})  # 대조군


def test_bulk_phone_and_auto_paths_refuse_the_card_and_plain_apply_never_half_applies(world):
    admin = world["admin"]
    card = make_card(db_session)
    other = propose_update(db_session, key=DOOR, base_version=1, after={"name": "합성 여닫이 문짝 고침"}, reason=REASON,
                           proposer=Proposer.user(admin.id), now=NOW, known="")
    db_session.commit()
    with pytest.raises(BrainShapeError):
        bulk_apply(db_session, [other.id, card.id], actor=admin, now=LATER)
    db_session.rollback()
    with pytest.raises(BrainPermissionError):
        apply_change(db_session, card.id, actor=None, now=LATER, auto=AutoLearn(admin.id))
    db_session.rollback()
    assert db_session.get(BrainChange, other.id).status == "open" and current_object(db_session, OLD).status == "active"
    apply_change(db_session, card.id, actor=admin, now=LATER)  # 보통 반영 동작도 합치기 길로 — 반쪽이 없다
    db_session.commit()
    assert {current_object(db_session, k).status for k in RETIRE} == {"retired"}
    assert current_object(db_session, KEEP).text == MERGED_TEXT


# ── 3. 막히면 아무것도 안 써짐 ───────────────────────────────────────────
def test_a_retiree_changed_after_the_card_writes_nothing(world):
    admin = world["admin"]
    card = make_card(db_session)
    bump = propose_update(db_session, key=WORD, base_version=1, after={"text": "합성 높이 낱말 새 뜻"}, reason=REASON,
                          proposer=Proposer.user(admin.id), now=NOW, known="")
    apply_change(db_session, bump.id, actor=admin, now=NOW)
    db_session.commit()
    before = _counts()
    with pytest.raises(BrainConflictError):
        _approve(card, admin)
    db_session.rollback()
    assert _counts() == before and db_session.get(BrainChange, card.id).status == "open"
    assert current_object(db_session, OLD).status == "active" and _live("applies_to", OLD, DOOR)


def test_a_link_add_blocked_midway_writes_nothing(world, monkeypatch):
    card = make_card(db_session)
    before = _counts()

    def refuse(*_args, **_kwargs):
        raise BrainLinkLimitError("applies_to", 0)

    monkeypatch.setattr(engine, "check_link_limit", refuse)  # 은퇴 · 뺌을 넣은 뒤 첫 연결 더하기에서 막힘
    with pytest.raises(BrainLinkLimitError):
        _approve(card, world["admin"])
    db_session.rollback()
    assert _counts() == before and {current_object(db_session, k).status for k in RETIRE} == {"active"}
    assert current_object(db_session, KEEP).version == 1 and all(_live(*old) for old in DROPPED)


# ── 4. 연결 가름 — 미리 보기와 반영이 같은 함수 ───────────────────────────
def test_preview_lines_match_what_the_approval_did(world):
    card = make_card(db_session)
    view = next(c for c in inbox(db_session, viewer_of(world["admin"]), now=LATER)["cards"] if c["main"]["id"] == card.id)
    merge = view["main"]["merge"]
    plan = plan_moves(db_session, current_object(db_session, KEEP), [current_object(db_session, k) for k in RETIRE],
                      kst_day(LATER))
    _approve(card, world["admin"])
    kids = db_session.scalars(select(BrainChange).where(BrainChange.decided_action == "merge",
                                                        BrainChange.op.in_(("link_add", "link_remove")))).all()
    removed = {(k.link_kind, k.link_from, k.link_to) for k in kids if k.op == "link_remove"}
    added = {(k.link_kind, k.link_from, k.link_to) for k in kids if k.op == "link_add"}
    assert removed == {_ident(m.link) for m in plan if m.verdict != "stay"} == set(MOVED) | DROPPED
    assert added == {m.new for m in plan if m.verdict == "move"} == set(MOVED.values())
    assert {_ident(m.link) for m in plan if m.verdict == "stay"} == STAYED
    assert len(merge["moves"]) == len(MOVED) and len(merge["drops"]) == len(DROPPED) and len(merge["stays"]) == len(STAYED)
    assert any("(필요: " in line for line in merge["stays"]) and any("(사용: " in line for line in merge["stays"])


# ── 5. 막기 ──────────────────────────────────────────────────────────────
def _row(key="lahom/x", item_type="spec", brand="LAHOM", layer="common", visibility="all", status="active"):
    return types.SimpleNamespace(item_key=key, item_type=item_type, brand=brand, layer=layer, visibility=visibility,
                                 status=status)


@pytest.mark.parametrize(("change", "code"), [
    ({"item_type": "option"}, "type"), ({"item_type": "product_line"}, "type"), ({"item_type": "template"}, "type"),
    ({"item_type": "owner_decision"}, "type"), ({"item_type": "case"}, "type"), ({"brand": "HAUD"}, "brand"),
    ({"brand": "COMMON"}, "mixed_brand"), ({"visibility": "admin"}, "visibility"), ({"layer": "cs"}, "layer"),
    ({"status": "retired"}, "status"), ({"status": "draft"}, "status"),
])
def test_merge_problems_name_each_blocked_reason(change, code):
    keep = _row("lahom/k")
    assert merge_problems(keep, [_row("lahom/a")]) == []  # 대조군 — 라홈 규격 둘은 된다
    assert merge_problems(keep, [_row("lahom/a", **change)]) == [code]
    common = _row("common/k", brand="COMMON")
    assert merge_problems(common, [_row("common/a", brand="COMMON", item_type="fact")]) == []  # 공통끼리 · 유형 달라도 됨
    assert merge_problems(keep, [_row(f"lahom/{n}") for n in range(6)]) == ["count"]
    assert merge_problems(keep, []) == ["count"] and merge_problems(keep, [keep]) == ["keep_listed"]


def test_propose_merge_refuses_haud_mixing_open_proposals_and_missing_items(world):
    admin = world["admin"]
    lahom(db_session, admin, "lahom/mg-other", name="합성 다른 높이")
    make(db_session, admin, "haud/mg-twin", item_type="spec", brand="HAUD", name="합성 하우드 높이")
    make(db_session, admin, "common/mg-twin", item_type="spec", name="합성 공통 높이")
    db_session.commit()
    for retire, reasons in ((["haud/mg-twin"], ["brand"]), (["common/mg-twin"], ["mixed_brand"]),
                            (["lahom/none"], ["missing"])):
        with pytest.raises(BrainMergeBlockedError) as caught:
            propose_merge(db_session, keep="lahom/mg-other", retire=retire, reason=WHY, now=NOW)
        assert list(caught.value.reasons) == reasons
    make_card(db_session)
    with pytest.raises(BrainOpenProposalError):  # 열린 합치기 카드가 은퇴시킬 지식
        propose_merge(db_session, keep="lahom/mg-other", retire=[WORD], reason=WHY, now=NOW)
    with pytest.raises(BrainOpenProposalError):  # 남길 지식에 열린 카드(다시 만들어도 겹치지 않음)
        propose_merge(db_session, keep=KEEP, retire=["lahom/mg-other"], reason=WHY, now=NOW)
    propose_update(db_session, key="lahom/mg-other", base_version=1, after={"text": "합성 다른 높이 고친 글"},
                   reason=REASON, proposer=Proposer.user(admin.id), now=NOW, known="")
    with pytest.raises(BrainOpenProposalError):  # 보통 열린 제안
        propose_merge(db_session, keep="lahom/mg-other", retire=["lahom/mg-q"], reason=WHY, now=NOW)
    db_session.rollback()


# ── 6. 숫자 ──────────────────────────────────────────────────────────────
def test_new_numbers_are_refused_on_create_and_on_edit_apply(world):
    with pytest.raises(BrainGateError) as caught:
        propose_merge(db_session, keep=KEEP, retire=RETIRE, text="합성 문 높이는 700 이다", reason=WHY, now=NOW)
    assert caught.value.failed == ("numbers",)
    card = make_card(db_session, text=KEEP_TEXT)  # 있던 숫자는 지난다
    with pytest.raises(BrainGateError):
        _approve(card, world["admin"], edits={"text": "합성 문 높이는 700 이고 시공은 2일"})
    db_session.rollback()
    assert db_session.get(BrainChange, card.id).status == "open" and current_object(db_session, OLD).status == "active"


# ── 7. 지식 문서 유형 ────────────────────────────────────────────────────
def test_doc_type_merge_rewrites_the_knowledge_document_without_stopping(world):
    admin = world["admin"]
    lahom(db_session, admin, "lahom/mg-price", item_type="price_rule", name="합성 운임 규칙", text="합성 운임 규칙 글",
          checked_at="2026-10-20", payload={"basis": "brain"})
    lahom(db_session, admin, "lahom/mg-dup", item_type="fact", name="합성 운임 사실", text="합성 운임 사실 글")
    db_session.commit()
    card = propose_merge(db_session, keep="lahom/mg-price", retire=["lahom/mg-dup"], text="합성 운임 규칙 새 글",
                         reason=WHY, now=NOW)
    db_session.commit()
    _approve(card, admin)
    items = {row["id"]: row for row in read_stored(db_session, "LAHOM").document["items"]}
    # 사용 중지 줄은 문서에서 빠지고(doc_rows) 표에는 사용 중지로 남는다
    assert ("mg_dup" in items, items["mg_price"]["text"]) == (False, "합성 운임 규칙 새 글")
    assert current_object(db_session, "lahom/mg-dup").status == "retired"


# ── 8. 거절된 은퇴 · 마이그레이션 없음 ────────────────────────────────────
def test_a_previously_rejected_retire_does_not_block_the_merge_and_no_schema_changes(world):
    admin = world["admin"]
    asked = propose_retire(db_session, key=WORD, base_version=1, reason=REASON, proposer=Proposer.user(admin.id), now=NOW)
    reject_decision(db_session, asked.id, actor=admin, code="other", now=NOW)
    db_session.commit()
    card = make_card(db_session)
    _approve(card, admin)
    assert current_object(db_session, WORD).status == "retired"
    check = next(c for c in BrainChange.__table__.constraints if getattr(c, "name", "") == "ck_brain_changes_op")
    assert str(check.sqltext) == "op IN ('create','update','retire','delete','link_add','link_remove')"
    assert db_session.get(BrainChange, card.id).op == "update"
