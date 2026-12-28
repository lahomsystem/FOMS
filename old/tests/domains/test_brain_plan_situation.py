"""자료 계획의 새 상황 항목 · 상황 연결(설계서 2026-11-13 빈 재료 채우기 3판 D · D201).

상담 층 · 보기 범위 모두 · 일반화한 한두 문장만(길이 · 문장 수) · 이름 · 다른 이름 · 글 가림 검사 · 외톨이 상황 0 · ``links[]`` 의
``applies_to`` · ``at_step`` · ``answers`` 는 허용 짝 틀 그대로(틀이 막는 짝은 not_allowed) · 상황이 승인 대기면 다음 차례 ·
``at_step`` 은 ⑥, ``answers`` 는 ② · 같은 계획 두 번 0. 합성 값만.
"""

from __future__ import annotations

from sqlalchemy import select

from db import db_session
from foms.persistence.brain.models import BrainChange
from foms.services.brain.apply import apply_change
from foms.services.brain.inbox_bins import BIN_RULES, card_bin, change_ends
from foms.services.brain.plan_proposals import SITUATION_CHARS, situation_text
from foms.services.brain.proposals import Proposer, propose_retire
from foms.services.brain.store import current_object
from tests.domains.test_brain_plan_labels import PHONE, opened, run, world  # noqa: F401 — fixture
from tests.support.brain_support import NOW, REASON, create

LIFT = "situation/synth-lift"


def _plan():
    return {"new_items": [
        {"type": "situation", "key": LIFT, "pref_label": "합성 승강기 없음", "aliases": ["합성 승강기 없"],
         "text": "합성 사정이면 계단으로 옮겨요. 실측 때 같이 봐요.", "why": "D201 합성"},
        {"type": "situation", "key": "situation/synth-long", "pref_label": "합성 긴 글", "text": "하나. 둘. 셋."},
        {"type": "situation", "key": "situation/synth-notext", "pref_label": "합성 글 없음"},
        {"type": "situation", "key": "situation/synth-phone", "pref_label": "합성 손님 사정", "text": f"합성 {PHONE} 사정."},
        {"type": "situation", "key": "situation/synth-alone", "pref_label": "합성 외톨이", "text": "합성 글."},
        {"type": "situation", "key": "situation/synth-held", "pref_label": "합성 보류", "text": "합성 글.",
         "waiting": "합성"},
    ], "links": [
        {"from": LIFT, "to": "product_line/lahom-1", "kind": "applies_to"},
        {"from": LIFT, "to": "process_step/measure", "kind": "at_step"},
        {"from": LIFT, "to": "product_line/lahom-1", "kind": "requires"},  # 상황은 '꼭 같이'의 시작이 아니다
        {"from": "cs/tpl-lift", "to": LIFT, "kind": "answers"},
        {"from": "situation/synth-long", "to": "product_line/lahom-1"},
        {"from": "situation/synth-notext", "to": "process_step/measure", "kind": "at_step"},
        {"from": "situation/synth-phone", "to": "product_line/lahom-1"},
        {"from": "situation/synth-held", "to": "product_line/lahom-1"},
    ]}


def test_situation_text_is_one_or_two_short_sentences():
    assert situation_text("합성 한 문장.") == "합성 한 문장."
    assert situation_text("합성 하나. 합성 둘!") == "합성 하나. 합성 둘!"
    assert situation_text("하나. 둘. 셋.") is None
    assert situation_text("합" * (SITUATION_CHARS + 1)) is None and situation_text("두 줄\n글") is None
    assert situation_text("") is None and situation_text(None) is None


def test_situations_are_filed_in_the_cs_layer_and_their_links_follow(world):
    admin, _lead = world
    create(db_session, admin, "process_step/measure", item_type="process_step", name="합성 실측",
           payload={"erp_stage": "MEASURE"})
    create(db_session, admin, "cs/tpl-lift", item_type="template", layer="cs", name="합성 승강기 기준 답",
           payload={"doc_id": "tpl-lift", "approved_by": "합성", "approved_at": "2026-10-20", "intents": ["hours"]})
    db_session.commit()
    first = run(_plan())
    assert first["filed"] == {"create": 1}
    assert first["skipped"] == {"situation_text": 2, "masked": 1, "orphan_situation": 1, "waiting": 1,
                                "end_missing": 4}  # 넣지 않은 상황의 연결은 끝이 없다
    assert first["deferred"] == {"awaiting_create": 4}  # 상황이 승인 대기 — 연결은 다음 차례
    (change,) = opened("create")
    assert (change.item_key, change.item_type, change.layer) == (LIFT, "situation", "cs")
    after = change.fields
    assert after["visibility"]["after"] == "all" and after["text"]["after"] == "합성 사정이면 계단으로 옮겨요. 실측 때 같이 봐요."
    assert PHONE not in str(after)
    apply_change(db_session, change.id, actor=admin, now=NOW)
    db_session.commit()
    second = run(_plan())
    assert second["filed"] == {"link_add:answers": 1, "link_add:applies_to": 1, "link_add:at_step": 1}
    assert second["skipped"]["not_allowed"] == 1  # 틀이 막는 짝(상황 → requires)
    links = {c.link_kind: c for c in db_session.execute(select(BrainChange).where(
        BrainChange.status == "open", BrainChange.op == "link_add")).scalars()}
    assert card_bin("link_add", None, None, "at_step", **change_ends(links["at_step"])) == BIN_RULES  # D202 — ⑥
    assert card_bin("link_add", None, None, "answers", **change_ends(links["answers"])) != BIN_RULES  # ② 한 장씩
    assert current_object(db_session, LIFT).payload == {"aliases": ["합성 승강기 없"]}
    assert run(_plan())["filed_total"] == 0  # 같은 계획 두 번 0


# ── 묶음 상황(「상담 전체 공통」 — 설계서 2026-12-09) ─────────────────────────────
GROUP = "situation/group-synth-common"
HELLO, BYE = "situation/synth-hello", "situation/synth-bye"
TPL = "cs/tpl-hello"


def _group_item():
    return {"type": "situation", "key": GROUP, "pref_label": "합성 전체 공통", "text": "합성 모든 상담에 걸리는 묶음이에요."}


def _group_plan():
    return {"new_items": [
        _group_item(),
        {"type": "situation", "key": HELLO, "pref_label": "합성 첫인사", "text": "합성 처음 인사를 해요."},
        {"type": "situation", "key": BYE, "pref_label": "합성 끝인사", "text": "합성 마지막 인사를 해요."},
    ], "links": [
        {"from": HELLO, "to": GROUP, "kind": "broader"},
        {"from": BYE, "to": GROUP, "kind": "broader"},
        {"from": TPL, "to": HELLO, "kind": "answers"},
    ]}


def _template(admin):
    create(db_session, admin, TPL, item_type="template", layer="cs", name="합성 첫인사 기준 답",
           payload={"doc_id": "tpl-hello", "approved_by": "합성", "approved_at": "2026-10-20", "intents": ["hours"]})
    db_session.commit()


def _apply_all(admin, op="create"):
    for change in opened(op):
        apply_change(db_session, change.id, actor=admin, now=NOW)
    db_session.commit()


def test_group_alone_is_filed_without_a_place_to_hang(world):
    out = run({"new_items": [_group_item()]})
    assert out["filed"] == {"create": 1} and "orphan_situation" not in out["skipped"]
    (change,) = opened("create")
    assert (change.item_key, change.item_type, change.layer) == (GROUP, "situation", "cs")


def test_group_children_and_links_follow_in_turns(world):
    admin, _lead = world
    _template(admin)
    first = run(_group_plan())
    assert first["filed"] == {"create": 3} and first["skipped"] == {}
    assert first["deferred"] == {"awaiting_create": 3}  # 연결은 전부 다음 차례
    _apply_all(admin)
    second = run(_group_plan())
    assert second["filed"] == {"link_add:broader": 2, "link_add:answers": 1} and second["skipped"] == {"same": 3}  # 이미 있는 항목 셋
    assert run(_group_plan())["filed_total"] == 0  # 한 번 더 돌려도 새 제안 0


def test_group_order_in_plan_does_not_matter(world):
    plan = _group_plan()
    plan["new_items"].reverse()
    assert run(plan)["filed"] == {"create": 3}


def test_child_without_any_group_is_an_orphan(world):
    plan = _group_plan()
    plan["new_items"] = plan["new_items"][1:]  # 묶음이 DB 에도 계획에도 없다
    out = run(plan)
    assert out["filed"] == {} and out["skipped"]["orphan_situation"] == 2


def test_existing_group_in_db_lets_a_new_child_in(world):
    admin, _lead = world
    run({"new_items": [_group_item()]})
    _apply_all(admin)
    plan = _group_plan()
    plan["new_items"] = plan["new_items"][1:]
    assert run(plan)["filed"] == {"create": 2}


def test_retired_group_in_db_does_not_let_a_new_child_in(world):
    admin, _lead = world
    run({"new_items": [_group_item()]})
    _apply_all(admin)
    plan = _group_plan()
    plan["new_items"] = plan["new_items"][1:]
    made = propose_retire(db_session, key=GROUP, base_version=current_object(db_session, GROUP).version, reason=REASON,
                          proposer=Proposer.user(admin.id), now=NOW)
    apply_change(db_session, made.id, actor=admin, now=NOW)
    db_session.commit()
    out = run(plan)  # 대조군은 바로 위 시험(살아 있는 묶음이면 들어간다)
    assert out["filed"] == {} and out["skipped"]["orphan_situation"] == 2  # 은퇴한 묶음은 없는 것으로 친다


def test_broader_to_a_non_group_is_not_allowed_and_leaves_the_situation_orphan(world):
    out = run({"new_items": [{"type": "situation", "key": HELLO, "pref_label": "합성 첫인사", "text": "합성 글."}],
               "links": [{"from": HELLO, "to": LIFT, "kind": "broader"}]})
    assert out["filed"] == {} and out["skipped"] == {"not_allowed": 1, "orphan_situation": 1}


def test_broader_from_a_non_situation_to_the_group_is_not_filed(world):
    out = run({"new_items": [_group_item()],
               "links": [{"from": "common/spec-depth", "to": GROUP, "kind": "broader"}]})
    assert out["filed"] == {"create": 1} and out["skipped"] == {"not_allowed": 1}


def test_group_is_only_an_end_of_broader(world):
    admin, _lead = world
    _template(admin)
    run(_group_plan())
    _apply_all(admin)
    out = run({"links": [
        {"from": TPL, "to": GROUP, "kind": "answers"},                       # 묶음으로 오는 기준 답
        {"from": GROUP, "to": "product_line/lahom-1", "kind": "applies_to"},  # 묶음에서 나가는 줄
        {"from": GROUP, "to": "process_step/measure", "kind": "at_step"},
        {"from": GROUP, "to": HELLO, "kind": "broader"},
        {"from": GROUP, "to": "situation/group-other", "kind": "broader"},
    ]})
    assert out["filed"] == {} and out["skipped"] == {"not_allowed": 5}


def test_group_text_missing_or_masked_is_skipped_like_other_situations(world):
    out = run({"new_items": [
        {"type": "situation", "key": GROUP, "pref_label": "합성 전체 공통"},
        {"type": "situation", "key": "situation/group-synth-phone", "pref_label": "합성 공통 둘", "text": f"합성 {PHONE}."},
    ]})
    assert out["filed"] == {} and out["skipped"] == {"situation_text": 1, "masked": 1}


def test_broader_proposals_go_one_by_one_to_the_content_bin(world):
    admin, _lead = world
    _template(admin)
    run(_group_plan())
    _apply_all(admin)
    run(_group_plan())
    broader = [c for c in opened("link_add") if c.link_kind == "broader"]
    assert len(broader) == 2
    for change in broader:
        assert card_bin("link_add", None, None, "broader", **change_ends(change)) != BIN_RULES
