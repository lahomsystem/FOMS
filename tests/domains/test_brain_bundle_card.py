"""묶음 · 결정 기록 카드 · 능력 질문 정리 연결 카드(설계 글 2026-11-29-brain-cq-ruler 3단계 · 사장님 11-29 답 6 · 8 · 9 · 10 · 11).

1. 카드 한 장 = 새 항목 하나 + 그 항목에 닿는 연결 여럿(한 저장점 — 하나라도 막히면 아무것도 안 써짐). 이을 것은 승인 때 다시 센다.
2. 사장님만 · ② 한 장씩 · 한꺼번에 · 폰 승인 없음 · 되돌리기(뒤에 바뀌면 통째 막음).
3. 묶음 옵션은 AI 길(물건 찾기 · 사진 배우기 목록 · 고를 곳 · 밤 이름 맞춤) 밖 · ⑤ 밖 · 값 정본 없음.
4. 결정 기록은 지식 문서 밖(옛 넷은 그대로) · 밤 배우기 목록 밖 · 금액 자리 비움 · 하루 몫은 되채우기와 함께 센다.
5. '필요' · 옛 결정 잇기 카드: 근거 지식 글에서 근거 한 줄 · 고를 곳(G · H · 둘 다) · ② 사장님만.
합성 지식 · 합성 계산기만(글 · 금액 · 이름 없음 — 금액 시험 글은 꾸민 수).
"""

from __future__ import annotations

import datetime
import importlib.util
import pathlib
import re

import pytest
from sqlalchemy import func, select

from db import db_session
from foms.persistence.brain.models import BrainChange, BrainLink
from foms.services.brain import apply as engine
from foms.services.brain import bundle_apply
from foms.services.brain.apply import apply_change
from foms.services.brain.bundle_plan import (
    AMOUNT_TAIL, bundle_plan, cards_today, has_amount, mask_amounts, propose_cq_link, propose_decision, propose_group,
)
from foms.services.brain.card_evidence import _pool, card_bits, link_choices
from foms.services.brain.decide import apply_decision, bulk_apply
from foms.services.brain.doc_bridge import regenerate_document
from foms.services.brain.errors import BrainError, BrainPermissionError, BrainShapeError, BrainTargetError
from foms.services.brain.external import catalog_source
from foms.services.brain.inbox import inbox, open_rows
from foms.services.brain.inbox_bins import BIN_CONTENT, card_bin, change_ends
from foms.services.brain.link_pick import pick
from foms.services.brain.proposals import Proposer, propose_link, propose_retire, propose_update
from foms.services.brain.review_rules import confirm_value, phone_ok
from foms.services.brain.scope import viewer_of
from foms.services.brain.store import current_link, current_object, kst_day
from foms.services.cs_agent.handoff_learning_link import label_owners
from foms.services.cs_agent.handoff_learning_prompt import knowledge_rows as night_rows
from foms.services.cs_agent.onto_find import find_items
from foms.services.cs_agent.photo_learning_prompt import knowledge_rows as photo_rows
from foms.services.wdcalculator.catalog import Catalog
from tests.support.brain_support import NOW, REASON, create, person

TODAY = kst_day(NOW)
GROUP = "option/group-4"
CATALOG = Catalog(products=(), option_categories=({"id": 4, "name": "합성 묶음", "options": [
    {"id": n, "name": f"합성 옵션 {n}", "price": 0} for n in (1, 2, 3)]},))
_SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "maintenance" / "brain_cq_cards.py"


@pytest.fixture
def world(app):
    admin, cs = person(db_session, "bc_admin"), person(db_session, "bc_cs", role="MANAGER", team="CS")
    for n in (1, 2):
        _calc_option(admin, n)
    db_session.commit()
    return {"admin": admin, "cs": cs}


def _calc_option(admin, n: int) -> None:
    """계산기 옵션에서 온 합성 옵션 하나 + 그 값 정본."""
    create(db_session, admin, f"option/4-{n}", item_type="option", name=f"합성 옵션 {n}",
           payload={"category": "합성 묶음", "option_kind": "part"})
    with catalog_source(lambda: CATALOG):
        made = propose_link(db_session, op="link_add", kind="value_from", from_key=f"option/4-{n}",
                            to_key=f"calc:option/4:{n}", reason=REASON, proposer=Proposer.user(admin.id), now=NOW)
        apply_change(db_session, made.id, actor=admin, now=NOW)


def _rule(admin, key: str, **vals):
    return create(db_session, admin, key, item_type="build_rule", **vals)


def _decision(admin, links, key="lahom/owner-d901", said="합성 사장님 말씀 그대로"):
    return propose_decision(db_session, key=key, name="합성 결정", said=said, decision_no="D901",
                            decided_on="2026-11-01", links=links, reason=REASON, now=NOW)


def _kids(card_id: int) -> list:
    return [c for c in db_session.scalars(select(BrainChange).where(BrainChange.action == "bundle_link"))
            if f"bundle_of:{card_id}" in (c.evidence or [])]


# ── 1. 한 저장점 ─────────────────────────────────────────────────────────
def test_group_card_creates_item_and_links_in_one_savepoint(world, monkeypatch):
    admin = world["admin"]
    card = propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    assert (card.op, card.action, card.item_key, card.grade, card.proposed_by) == (
        "create", "propose_group", GROUP, "B", "agent:brain_cq")
    assert card.evidence == ["link:broader:option/4-1", "link:broader:option/4-2"]
    real, calls = bundle_apply.propose_link, []

    def broken(*args, **kwargs):  # 둘째 연결에서 막힘 — 아무것도 안 써져야 한다
        calls.append(1)
        if len(calls) == 2:
            raise BrainTargetError("합성 막힘")
        return real(*args, **kwargs)

    monkeypatch.setattr(bundle_apply, "propose_link", broken)
    with pytest.raises(BrainTargetError):
        apply_change(db_session, card.id, actor=admin, now=NOW)
    assert current_object(db_session, GROUP) is None and current_link(db_session, "broader", "option/4-1", GROUP) is None
    assert db_session.get(BrainChange, card.id).status == "open"
    monkeypatch.setattr(bundle_apply, "propose_link", real)
    apply_change(db_session, card.id, actor=admin, now=NOW)
    group = current_object(db_session, GROUP)
    assert group.item_type == "option" and group.payload["option_kind"] == "group" and group.brand == "COMMON"
    assert all(current_link(db_session, "broader", f"option/4-{n}", GROUP) for n in (1, 2))
    kids = _kids(card.id)
    assert len(kids) == 2 and {k.decided_action for k in kids} == {"bundle"} and {k.status for k in kids} == {"applied"}


def test_decision_card_creates_record_and_decided_by_links(world):
    admin = world["admin"]
    _rule(admin, "common/bc-rule-a")
    create(db_session, admin, "term/bc-term", item_type="term", name="합성 낱말")
    card = _decision(admin, ["common/bc-rule-a", "term/bc-term"])
    assert card.evidence == ["link:decided_by:common/bc-rule-a", "link:decided_by:term/bc-term"]
    apply_change(db_session, card.id, actor=admin, now=NOW)
    record = current_object(db_session, "lahom/owner-d901")
    assert record.item_type == "owner_decision" and record.visibility == "admin" and record.brand == "LAHOM"
    assert record.payload == {"decision_no": "D901", "decided_on": "2026-11-01"} and record.evidence_ref == "D901"
    assert record.valid_from.isoformat() == "2026-11-01"
    assert current_link(db_session, "decided_by", "common/bc-rule-a", "lahom/owner-d901")
    assert current_link(db_session, "decided_by", "term/bc-term", "lahom/owner-d901")


def test_children_recounted_at_approval(world):
    admin = world["admin"]
    card = propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    _calc_option(admin, 3)  # 카드를 만든 뒤 계산기에 옵션이 늘었다 — 저절로 든다
    assert [k for _k, k in bundle_plan(db_session, card, TODAY).links] == ["option/4-1", "option/4-2", "option/4-3"]
    for key in ("common/bc-live", "common/bc-gone", "common/bc-busy"):
        _rule(admin, key)
    decision = _decision(admin, ["common/bc-live", "common/bc-gone", "common/bc-busy"])
    retire = propose_retire(db_session, key="common/bc-gone", base_version=1, reason=REASON,
                            proposer=Proposer.user(admin.id), now=NOW)
    apply_change(db_session, retire.id, actor=admin, now=NOW)
    propose_update(db_session, key="common/bc-busy", base_version=1, after={"text": "합성 고친 글"}, reason=REASON,
                   proposer=Proposer.user(admin.id), now=NOW, known="")
    plan = bundle_plan(db_session, decision, TODAY)
    assert plan.links == [("decided_by", "common/bc-live")]
    assert {(k, r) for _kind, k, r in plan.held} == {("common/bc-gone", "retired"), ("common/bc-busy", "open")}
    view = inbox(db_session, viewer_of(admin), now=NOW)
    prop = next(c["main"] for c in view["cards"] if c["id"] == decision.id)
    assert prop["bundle"]["said"] == "합성 사장님 말씀 그대로" and len(prop["bundle"]["links"]) == 1
    assert len(prop["bundle"]["held"]) == 2 and not any(e.startswith("link:") for e in prop["evidence"])
    assert prop["meaning"].startswith("사장님이 결정하신 내용입니다.")
    apply_change(db_session, decision.id, actor=admin, now=NOW)
    assert current_link(db_session, "decided_by", "common/bc-busy", "lahom/owner-d901") is None  # 못 잇는 것은 손대지 않음
    apply_change(db_session, card.id, actor=admin, now=NOW)
    assert current_link(db_session, "broader", "option/4-3", GROUP) is not None


# ── 2. 사장님만 · 한 장씩 · 되돌리기 ──────────────────────────────────────
def test_bundle_cards_in_content_bin_owner_only_no_bulk_no_phone(world):
    admin, cs = world["admin"], world["cs"]
    card = propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    db_session.commit()
    assert card_bin(card.op, card.item_type, card.fields, card.link_kind, **change_ends(card)) == BIN_CONTENT
    assert not phone_ok(card.op, card.fields, card.action)
    assert card.id not in {c.id for c, _r, _e in open_rows(db_session, viewer_of(cs), NOW)}  # 상담팀장 목록에 없음
    with pytest.raises(BrainPermissionError):
        apply_decision(db_session, card.id, actor=cs, base_version=None, now=NOW)
    with pytest.raises(BrainShapeError):
        bulk_apply(db_session, [card.id], actor=admin, now=NOW)
    view = next(c["main"] for c in inbox(db_session, viewer_of(admin), now=NOW)["cards"] if c["id"] == card.id)
    assert view["bulk_ok"] is False and view["phone_ok"] is False and view["bundle"]["links"]
    assert view["meaning"] == "승인하면 견적 계산기에서 같은 종류인 아래 옵션들을 '합성 묶음' 옵션 분류로 모읍니다. 옵션 금액과 계산기는 바뀌지 않습니다."
    field, value = confirm_value(card.op, card.fields, card.item_type)
    apply_decision(db_session, card.id, actor=admin, base_version=None, confirm={"field": field, "value": value}, now=NOW)
    assert current_object(db_session, GROUP) is not None


def test_bundle_undo_deletes_item_and_links(world):
    admin = world["admin"]
    card = propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    apply_change(db_session, card.id, actor=admin, now=NOW)
    with pytest.raises(BrainPermissionError):
        bundle_apply.undo_bundle(db_session, card.id, actor=world["cs"], now=NOW, host=engine)
    out = bundle_apply.undo_bundle(db_session, card.id, actor=admin, now=NOW, host=engine)
    assert out == {"change_id": card.id, "links": 2}
    assert current_object(db_session, GROUP) is None
    assert db_session.scalar(select(func.count()).select_from(BrainLink).where(
        BrainLink.to_key == GROUP, BrainLink.superseded_at.is_(None))) == 0
    assert db_session.get(BrainChange, card.id).decided_action == "bundle_undone"
    with pytest.raises(BrainTargetError):
        bundle_apply.undo_bundle(db_session, card.id, actor=admin, now=NOW, host=engine)


def test_undo_blocked_after_later_change(world):
    admin = world["admin"]
    card = propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    apply_change(db_session, card.id, actor=admin, now=NOW)
    create(db_session, admin, "option/bc-other", item_type="option", name="합성 다른 옵션")
    made = propose_link(db_session, op="link_add", kind="broader", from_key="option/bc-other", to_key=GROUP,
                        reason=REASON, proposer=Proposer.user(admin.id), now=NOW)
    apply_change(db_session, made.id, actor=admin, now=NOW)  # 사람이 그 뒤 묶음에 이은 연결
    with pytest.raises(BrainTargetError):
        bundle_apply.undo_bundle(db_session, card.id, actor=admin, now=NOW, host=engine)
    assert current_object(db_session, GROUP) is not None


# ── 3. 묶음 옵션은 AI 길 밖 ─────────────────────────────────────────────
def test_group_options_out_of_ai_paths(world):
    admin = world["admin"]
    card = propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    apply_change(db_session, card.id, actor=admin, now=NOW)
    hits = {h.key for h in find_items(db_session, ["합성 묶음 합성 옵션 1"], brand="LAHOM", day=TODAY)}
    assert GROUP not in hits and "option/4-1" in hits  # 대조군: 계산기 옵션은 그대로 찾는다
    assert GROUP not in {r.item_key for r in photo_rows(db_session)} and "option/4-1" in {r.item_key for r in photo_rows(db_session)}
    assert GROUP not in {r.item_key for r in _pool(db_session, TODAY)}
    assert not any(GROUP in keys for keys in label_owners(db_session, TODAY).values())
    from foms.services.brain.constants import GROUP_KEY_HEAD, is_group_option
    from foms.services.brain.store import GROUP_KEY_LIKE

    assert GROUP_KEY_LIKE == GROUP_KEY_HEAD + "%" and GROUP.startswith(GROUP_KEY_HEAD)
    assert is_group_option("option", GROUP) and is_group_option("option", "option/x", {"option_kind": "group"})
    assert not is_group_option("option", "option/4-1", {"option_kind": "part"})  # 대조군: 계산기 옵션


def test_group_not_in_calc_bin_and_no_value_from(world):
    admin = world["admin"]
    card = propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    ends = {**change_ends(card), "proposed_by": "import"}  # 옮기기 묶음이 낸 것처럼 보여도 액션으로 ② 에 묶인다
    assert card_bin(card.op, card.item_type, card.fields, card.link_kind, **ends) == BIN_CONTENT
    apply_change(db_session, card.id, actor=admin, now=NOW)
    assert db_session.scalar(select(func.count()).select_from(BrainLink).where(
        BrainLink.from_key == GROUP, BrainLink.kind == "value_from")) == 0
    with pytest.raises(BrainError):  # 같은 묶음 카드를 또 만들지 않는다
        propose_group(db_session, calc_id=4, label="합성 묶음", reason=REASON, now=NOW)
    with pytest.raises(BrainTargetError):  # 아래 옵션이 아직 없는 묶음은 카드를 내지 않는다(9절 질문 7)
        propose_group(db_session, calc_id=99, label="합성 빈 묶음", reason=REASON, now=NOW)


# ── 4. 결정 기록 ────────────────────────────────────────────────────────
def _old_decision(admin, visibility="all"):
    return create(db_session, admin, "lahom/owner-old", item_type="owner_decision", brand="LAHOM", name="owner-old",
                  checked_at="2026-10-20", visibility=visibility,
                  payload={"doc_id": "owner-old", "approved_by": "합성", "approved_at": "2026-10-20",
                           "decision_no": "D900"})


def test_decision_record_not_in_knowledge_document(world):
    admin = world["admin"]
    _rule(admin, "common/bc-rule-a")
    before = regenerate_document(db_session, "LAHOM")
    card = _decision(admin, ["common/bc-rule-a"])
    apply_change(db_session, card.id, actor=admin, now=NOW)
    assert regenerate_document(db_session, "LAHOM") == before  # 문서 다시 만들기 전 · 후 같음


def test_old_four_decisions_stay_in_document(world):
    _old_decision(world["admin"])
    assert "owner-old" in {item["id"] for item in regenerate_document(db_session, "LAHOM")["items"]}


def test_decision_record_not_in_night_list(world):
    admin = world["admin"]
    _old_decision(admin)  # 대조군: 모두가 보는 옛 결정은 밤 목록에 있다
    _rule(admin, "common/bc-rule-a")
    apply_change(db_session, _decision(admin, ["common/bc-rule-a"]).id, actor=admin, now=NOW)
    keys = {row.item_key for row in night_rows(db_session)}
    assert "lahom/owner-old" in keys and "lahom/owner-d901" not in keys
    assert "lahom/owner-d901" not in {h.key for h in find_items(db_session, ["합성 결정"], brand="LAHOM", day=TODAY)}


def test_decision_text_has_no_amount(world):
    line = "합성 할인은 3% 이고 운임은 1만 원, 큰 것은 12,000원 — 폭 2400mm 는 그대로"
    masked = mask_amounts(line)
    assert not has_amount(masked) and masked.endswith(AMOUNT_TAIL) and "2400mm" in masked and masked.count("〔금액〕") == 3
    assert mask_amounts("합성 금액 없는 말씀") == "합성 금액 없는 말씀"  # 바꾼 것이 없으면 꼬리 한 줄도 없다
    _rule(world["admin"], "common/bc-rule-a")
    with pytest.raises(BrainShapeError):
        _decision(world["admin"], ["common/bc-rule-a"], said=line)
    card = _decision(world["admin"], ["common/bc-rule-a"], said=masked)
    assert not has_amount(card.fields["text"]["after"])


def test_daily_cap_shared_with_backfill_script(world, monkeypatch):
    from foms.services.cs_agent.handoff_learning_backfill import REASON_HEAD, run_backfill

    spec = importlib.util.spec_from_file_location("brain_cq_cards_ut", _SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    plan = {"groups": [{"calc_category_id": 4, "label": "합성 묶음", "card_order": 1},
                       {"calc_category_id": 99, "label": "합성 빈 묶음", "card_order": 2}]}
    dry = script.run_cards(db_session, "group", plan, now=NOW, apply=False, max_per_day=10)
    assert dry["made"] == 1 and dry["blocked"] == {"target": 1} and cards_today(db_session, NOW) == 0  # 미리 돌려 보기 쓰기 0
    assert script.run_cards(db_session, "group", plan, now=NOW, apply=True, max_per_day=10)["made"] == 1
    assert cards_today(db_session, NOW) == 1
    _rule(world["admin"], "common/bc-ask")
    propose_update(db_session, key="common/bc-ask", base_version=1, after={"text": "합성 되채우기 글"},
                   reason=f"{REASON_HEAD} 합성", proposer=Proposer.user(world["admin"].id), now=NOW, known="")
    again = script.run_cards(db_session, "group", plan, now=NOW, apply=False, max_per_day=2)
    assert again["room"] == 0 and again["left"] == 2  # 되채우기 1 + 능력 질문 1 = 하루 몫 2 다 씀
    out = run_backfill(db_session, [{"links": []}], now=NOW.replace(tzinfo=datetime.timezone.utc), apply=False,
                       max_per_day=10)
    assert out["max_ask"] == 8  # 되채우기도 능력 질문 카드를 같이 센다


def test_withdraw_closes_open_cq_cards_and_frees_the_day(world):
    """운영 11-29 — 올린 카드의 이유 글을 고치려면 열린 카드를 거두고 다시 올린다(반영된 것은 그대로)."""
    from foms.services.brain.bundle_plan import withdraw
    from foms.services.brain.constants import CHANGE_EXPIRED, CHANGE_OPEN

    spec = importlib.util.spec_from_file_location("brain_cq_cards_wd", _SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    plan = {"groups": [{"calc_category_id": 4, "label": "합성 묶음", "card_order": 1}]}
    assert script.run_cards(db_session, "group", plan, now=NOW, apply=True, max_per_day=10)["made"] == 1
    card = db_session.query(BrainChange).filter_by(proposed_by="agent:brain_cq", status=CHANGE_OPEN).one()
    assert withdraw(db_session, now=NOW, apply=False) == {"applied": False, "withdrawn": 1} and card.status == CHANGE_OPEN
    assert withdraw(db_session, now=NOW, apply=True) == {"applied": True, "withdrawn": 1}
    db_session.refresh(card)
    assert (card.status, card.decided_action) == (CHANGE_EXPIRED, "withdraw") and cards_today(db_session, NOW) == 0
    again = script.run_cards(db_session, "group", plan, now=NOW, apply=True, max_per_day=1)
    assert again["made"] == 1 and again["room"] == 1  # 거둔 카드는 하루 수에서 빠지고, 같은 묶음을 다시 올릴 수 있다


def test_card_reasons_are_owner_words():
    spec = importlib.util.spec_from_file_location("brain_cq_cards_rs", _SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    for kind, text in script.REASONS.items():  # 카드에 그대로 보이는 글 — 질문 번호 · 설계 글 이름 · 영어 낱말 없음
        assert not re.search(r"설계 글|능력 질문|[A-Za-z]|\d{4}-\d{2}", text), kind


# ── 5. '필요' · 옛 결정 잇기 카드 ─────────────────────────────────────────
@pytest.fixture
def tong(world):
    admin = world["admin"]
    create(db_session, admin, "option/bc-tong", item_type="option", name="합성 반통")
    create(db_session, admin, "option/bc-gee", item_type="option", name="합성 지형 구성")
    create(db_session, admin, "option/bc-aitch", item_type="option", name="합성 에이치 구성")
    create(db_session, admin, "term/bc-unit", item_type="term", name="합성 통 단위",
           text="합성 반통은 합성 지형 구성 또는 합성 에이치 구성 가운데 하나를 고른다.")
    db_session.commit()
    return world


def _requires(evidence=("item:term/bc-unit",)):
    return propose_cq_link(db_session, kind="requires", start="option/bc-tong", end="option/bc-gee",
                           evidence=list(evidence), reason=REASON, now=NOW)


def test_proof_reads_evidence_item_sentence(tong):
    card = _requires()
    bits = card_bits(db_session, viewer_of(tong["admin"]), [(card, current_object(db_session, "option/bc-tong"))], NOW)
    assert bits.view[card.id]["proof"] == {"from": "item",
                                           "text": "합성 반통은 합성 지형 구성 또는 합성 에이치 구성 가운데 하나를 고른다."}
    plain = propose_cq_link(db_session, kind="requires", start="option/bc-aitch", end="option/bc-gee", evidence=[],
                            reason=REASON, now=NOW)  # 대조군: 근거 지식 줄이 없으면 지금처럼 '이름은 없어요'
    bits = card_bits(db_session, viewer_of(tong["admin"]), [(plain, current_object(db_session, "option/bc-aitch"))], NOW)
    view = bits.view[plain.id]  # 두 글이 다 있어 나란히 보기(glance)가 '이름은 없어요' 줄을 대신한다
    assert "proof" not in view and view["glance"]["from"] and view["glance"]["to"]


def test_choices_for_cq_link_cards_from_evidence_text(tong):
    admin = tong["admin"]
    card = _requires()
    start = current_object(db_session, "option/bc-tong")
    assert [c["key"] for c in link_choices(db_session, card, start, TODAY)] == ["option/bc-aitch"]  # [H] 고를 곳
    human = propose_link(db_session, op="link_add", kind="requires", from_key="option/bc-aitch", to_key="option/bc-tong",
                         reason=REASON, proposer=Proposer.user(admin.id), evidence=["item:term/bc-unit"], now=NOW)
    assert link_choices(db_session, human, current_object(db_session, "option/bc-aitch"), TODAY) == []  # 대조군: 사람 ② 카드
    out = pick(db_session, card.id, actor=admin, pick="both", to="option/bc-aitch", when="둘 가운데 하나", now=NOW)
    assert out["pick"] == "both" and out["added"]
    for end in ("option/bc-gee", "option/bc-aitch"):  # [둘 다 + 한 줄]
        assert current_link(db_session, "requires", "option/bc-tong", end).payload == {"when": "둘 가운데 하나"}


def test_cq_link_cards_stay_in_content_bin_owner_only(tong):
    card = _requires()
    db_session.commit()
    assert card_bin(card.op, card.item_type, card.fields, card.link_kind, **change_ends(card)) == BIN_CONTENT
    assert card.grade != "A" and not phone_ok(card.op, card.fields, card.action)
    assert card.id not in {c.id for c, _r, _e in open_rows(db_session, viewer_of(tong["cs"]), NOW)}
    with pytest.raises(BrainPermissionError):
        apply_decision(db_session, card.id, actor=tong["cs"], base_version=None, now=NOW)
    with pytest.raises(BrainPermissionError):
        pick(db_session, card.id, actor=tong["cs"], pick="this", now=NOW)
    view = next(c["main"] for c in inbox(db_session, viewer_of(tong["admin"]), now=NOW)["cards"] if c["id"] == card.id)
    assert view["bulk_ok"] is False and [c["key"] for c in view["choices"]] == ["option/bc-aitch"]
