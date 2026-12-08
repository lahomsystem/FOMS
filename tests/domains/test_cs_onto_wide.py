"""'배운 지식 · 사장님 결정 · 더 자세한 규칙도 따라가기'(설계서 2026-12-05-draft-reads-links — 새 관리 칸 처음 끔)와 시험이 받는 칸.

완료 기준: 칸을 끄면(켜기 전 · 끈 뒤) 두뇌에 가는 묶음 글이 바이트까지 같다 · 켜면 배운 지식(사실)의 ``applies_to`` · 옵션 묶음
(``broader``)에 걸린 지식 · 사장님 결정(``decided_by``) · 더 자세한 지식(``refines``) 줄 · 키 · 금액 · 지식 글 없음 · 줄 상한과 넓힘
유형 몫 · 'AI 시험' 초안이 운영 초안과 같은 칸을 받고 그 수를 결과 줄에 남김. 합성 값만(꾸민 이름 · 수).
"""

from __future__ import annotations

import json

import pytest

from db import db_session
from foms.services.ai_staff import evals
from foms.services.cs_agent import settings as st
from foms.services.cs_agent.brain_cases import QUOTE
from foms.services.cs_agent.onto_block import DECIDED_RULE, ONTO_BLOCK_HEAD, WIDE_CHARS, onto_block
from foms.services.cs_agent.onto_find import MAX_RULES, OntoHit, OntoRule, find_items
from foms.services.cs_agent.onto_settings import ONTO_FOLLOW_FIELD, ONTO_GRAPH_FIELD, ONTO_WIDE_FIELD, onto_wide_on
from foms.services.cs_agent.onto_wide import KEEP_WIDE, ROLE_DECIDED, ROLE_DETAIL, WIDE_RULES, _pick, onto_lines, widen
from models import SystemSetting
from tests.domains import test_ai_staff_evals as ev
from tests.domains.test_ai_staff_evals import world as eval_world  # noqa: F401 — fixture
from tests.domains.test_cs_drafting import FakeBrain, channel, customer, result, run, turn  # noqa: F401
from tests.domains.test_cs_onto_graph import DAY, DOC, _products
from tests.support.brain_support import NOW, create, link, person
from tests.support.cs_agent_fakes import keys  # noqa: F401 — fixture

ASK = "합성장 합성 손잡이 문의요"


def _doc(doc_id):
    return {**DOC, "doc_id": doc_id}


def _base(admin):
    """지금 길 재료 — 제품 · 옵션 + 걸린 규격 하나(채널 준비물의 지식 문서와 맞추지 않게 규격으로)."""
    _products(admin)
    create(db_session, admin, "common/spec-door", item_type="spec", name="합성 문 규격", payload={"value": 18, "unit": "mm"})
    link(db_session, admin, "applies_to", "common/spec-door", "product_line/lahom-1")


def _plain_world(admin):
    """지식 문서에 안 실리는 유형만의 넓힘 재료(초안 길 시험 — 채널 준비물의 지식 문서와 맞추지 않게): 상황 · 옵션 묶음의 규격."""
    create(db_session, admin, "cs/situation/narrow", item_type="situation", layer="cs", name="합성 좁은 집",
           text="합성 상황 글.")
    link(db_session, admin, "applies_to", "cs/situation/narrow", "product_line/lahom-1")
    create(db_session, admin, "option/3-1", name="합성 손잡이 묶음", item_type="option")
    link(db_session, admin, "broader", "option/3-5", "option/3-1")
    create(db_session, admin, "common/spec-group", item_type="spec", name="합성 묶음 규격",
           payload={"value": 9, "unit": "mm"})
    link(db_session, admin, "applies_to", "common/spec-group", "option/3-1")


def _wide_world(admin):
    """넓힘 재료 — 배운 사실 · 옵션 묶음과 거기 걸린 정책 · 사장님 결정 · 더 자세한 사실(보기 범위가 좁은 끝 하나)."""
    create(db_session, admin, "common/fact-learned", item_type="fact", name="합성 배운 사실", text="합성 사실 글 77000원.",
           payload=_doc("fact-learned"))
    link(db_session, admin, "applies_to", "common/fact-learned", "product_line/lahom-1")
    create(db_session, admin, "common/fact-hidden", item_type="fact", name="합성 숨은 사실", visibility="admin",
           payload=_doc("fact-hidden"))
    link(db_session, admin, "applies_to", "common/fact-hidden", "product_line/lahom-1")
    create(db_session, admin, "option/3-1", name="합성 손잡이 묶음", item_type="option")
    link(db_session, admin, "broader", "option/3-5", "option/3-1")
    create(db_session, admin, "common/pol-group", item_type="policy", name="합성 묶음 정책", payload=_doc("pol-group"))
    link(db_session, admin, "applies_to", "common/pol-group", "option/3-1")
    create(db_session, admin, "common/od-door", item_type="owner_decision", name="합성 문 결정",
           payload={**_doc("od-door"), "decision_no": "D1"})
    link(db_session, admin, "decided_by", "common/spec-door", "common/od-door")
    create(db_session, admin, "common/fact-detail", item_type="fact", name="합성 자세한 사실", payload=_doc("fact-detail"))
    link(db_session, admin, "refines", "common/fact-detail", "common/spec-door")


@pytest.fixture
def world(app):
    admin = person(db_session, "onto_wide_admin")
    _base(admin)
    _wide_world(admin)
    db_session.commit()
    return admin


def test_wide_reads_learned_facts_groups_decisions_and_details_without_keys_or_amounts(world):
    base = find_items(db_session, [ASK], brand="LAHOM", day=DAY)
    assert [[r.name for r in hit.rules] for hit in base] == [["합성 문 규격"], []]  # 지금 길 — 규격만
    product, option = widen(db_session, base, brand="LAHOM", day=DAY)
    assert [(r.role, r.item_type, r.doc_id, r.name) for r in product.rules] == [
        ("", "spec", "", "합성 문 규격"), (ROLE_DECIDED, "owner_decision", "od-door", "합성 문 결정"),
        (ROLE_DETAIL, "fact", "fact-detail", "합성 자세한 사실"), ("", "fact", "fact-learned", "합성 배운 사실")]
    assert [(r.role, r.doc_id) for r in option.rules] == [("", "pol-group")]  # 옵션 묶음에 걸린 정책
    text = "\n".join(onto_block([product, option], wide=True))
    assert text.startswith(ONTO_BLOCK_HEAD) and DECIDED_RULE in text
    assert f"사장님 결정 [od-door]:\n{QUOTE}합성 문 결정" in text
    assert f"더 자세한 지식 [fact-detail]:\n{QUOTE}합성 자세한 사실" in text
    assert f"걸린 사실 [fact-learned]:\n{QUOTE}합성 배운 사실" in text and "걸린 정책 [pol-group]:" in text
    assert "합성 숨은 사실" not in text and "합성 손잡이 묶음" not in text  # 좁은 범위 끝 · 묶음 이름은 싣지 않는다
    assert not any(head in text for head in ("product_line/", "option/", "common/"))
    assert "합성 사실 글" not in text and "77000" not in text  # 지식 글 · 금액 없음
    assert widen(db_session, [], brand="LAHOM", day=DAY) == []
    step = OntoHit("process_step/x", "process_step", "합성 실측", {},
                   (OntoRule("common/spec-door", "", "spec", "합성 문 규격"),))
    (wide_step,) = widen(db_session, [step], brand="LAHOM", day=DAY)  # 공정 단계에 걸린 지식에도 한 걸음 더
    assert [(r.role, r.doc_id) for r in wide_step.rules] == [
        ("", ""), (ROLE_DECIDED, "od-door"), (ROLE_DETAIL, "fact-detail")]


def test_lines_keep_room_for_learned_knowledge_and_stay_under_the_caps():
    busy = [OntoRule(f"k{i}", f"d{i}", "policy", f"합성 정책 {i}", usage=100 - i) for i in range(MAX_RULES + 2)]
    fresh = [OntoRule(f"f{i}", f"e{i}", "fact", f"합성 사실 {i}", usage=0) for i in range(KEEP_WIDE + 1)]
    tie = OntoRule("t0", "", "option", "합성 유리문", usage=0, role="excludes")
    picked = _pick([*busy, *fresh, busy[0], tie])
    assert len(picked) == MAX_RULES and [r.key for r in picked if r.item_type == "fact"] == ["f0", "f1"]
    assert tie in picked  # 같이 못 함 줄은 쓰인 횟수가 적어도 빼지 않는다
    assert [r.key for r in picked[:MAX_RULES - KEEP_WIDE - 1]] == [f"k{i}" for i in range(MAX_RULES - KEEP_WIDE - 1)]
    assert WIDE_RULES > MAX_RULES
    long = OntoHit("p", "product_line", "합성장", {}, tuple(
        OntoRule(f"k{i}", f"d{i}", "policy", "합" * 400, usage=9 - i) for i in range(WIDE_RULES)))
    text = "\n".join(onto_block([long], wide=True))
    assert 2000 < len(text) <= WIDE_CHARS and f"{QUOTE}합성장" in text


def _settings(**values):
    db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, version=1, setting_value={**st.DEFAULTS, **values}))
    db_session.commit()


def _draft(channel, chat, text):
    customer(channel, chat, text=text)
    brain_fn = FakeBrain(result())
    run(channel, brain_fn=brain_fn)
    (request,) = brain_fn.requests
    return request


def test_off_keeps_the_block_byte_for_byte_before_and_after(channel):
    assert st.DEFAULTS[ONTO_WIDE_FIELD] is False and not onto_wide_on({ONTO_WIDE_FIELD: "true"})
    admin = person(db_session, "onto_wide_off_admin")
    _base(admin)
    db_session.commit()
    _settings(**{ONTO_GRAPH_FIELD: True, ONTO_FOLLOW_FIELD: True})
    before = _draft(channel, "uc-1", ASK).onto_lines
    assert before[0] == ONTO_BLOCK_HEAD and f"{QUOTE}합성장" in before
    _plain_world(admin)
    db_session.commit()
    assert _draft(channel, "uc-2", ASK).onto_lines == before  # 재료가 생겨도 칸이 없으면(처음 값) 그대로
    _settings(**{ONTO_GRAPH_FIELD: True, ONTO_FOLLOW_FIELD: True, ONTO_WIDE_FIELD: True})
    on = _draft(channel, "uc-3", ASK).onto_lines
    assert on != before and "걸린 상황 (지식 문서 밖):" in on and f"{QUOTE}합성 묶음 규격" in on
    _settings(**{ONTO_GRAPH_FIELD: True, ONTO_FOLLOW_FIELD: True, ONTO_WIDE_FIELD: False})
    after = _draft(channel, "uc-4", ASK).onto_lines
    assert "\n".join(after).encode("utf-8") == "\n".join(before).encode("utf-8")  # 끈 뒤 — 바이트까지 같다
    _settings(**{ONTO_GRAPH_FIELD: True, ONTO_WIDE_FIELD: True})  # 공정 단계 칸이 꺼져 있어도 넓힘은 듣는다
    assert f"{QUOTE}합성 좁은 집" in _draft(channel, "uc-5", ASK).onto_lines
    _settings(**{ONTO_WIDE_FIELD: True})  # '물건 찾아 따라가기'가 꺼져 있으면 이 칸도 보지 않는다
    assert _draft(channel, "uc-6", ASK).onto_lines == ()
    assert onto_lines(db_session, {}, [ASK], brand="LAHOM", day=DAY, now=NOW) == ((), False)


def test_the_exam_draft_gets_the_same_block_as_the_real_draft(eval_world):  # noqa: F811
    admin = person(db_session, "onto_wide_exam_admin")
    _base(admin)
    _wide_world(admin)
    db_session.commit()
    ev._turn(1, "합성 질문 같음 합성장 문의", held_out=True, reply=ev.STAFF)
    ev._turn(2, "합성 질문 다름", held_out=True, reply="합성 직원 답 둘입니다")
    ev._settings(past=2, risk=0)
    client = ev.FakeClient()
    assert ev._run(client)["status"] == evals.DONE  # 칸 끔(처음 값) — 시험 초안도 칸을 받지 않는다
    assert ONTO_BLOCK_HEAD not in json.dumps(client.calls, ensure_ascii=False)
    assert ev._results()[0]["onto_cases"] == 0
    _settings(**{ONTO_GRAPH_FIELD: True, ONTO_WIDE_FIELD: True})
    client = ev.FakeClient()
    assert ev._run(client)["status"] == evals.DONE
    drafts = [json.dumps(call["messages"], ensure_ascii=False) for call in client.calls
              if call not in client.judge_calls and call not in client.cause_calls]
    got = [text for text in drafts if ONTO_BLOCK_HEAD in text]
    assert len(got) == 1 and "합성 질문 같음" in got[0] and "사장님 결정 [od-door]:" in got[0]
    assert ev._results()[0]["onto_cases"] == 1


def test_exam_counts_only_turns_that_got_an_item_block_not_the_common_one(eval_world):  # noqa: F811
    from tests.domains.test_cs_onto_common import GROUP, _group, _situation  # noqa: PLC0415
    admin = person(db_session, "onto_wide_exam_common_admin")
    _base(admin)
    _wide_world(admin)
    _group(admin)
    _situation(admin, "first", "합성 첫인사", answers=[("tpl-greet", "합성 첫인사 기준 답")])
    db_session.commit()
    assert GROUP
    ev._turn(1, "합성 질문 같음 합성장 문의", held_out=True, reply=ev.STAFF)
    ev._turn(2, "합성 질문 다름", held_out=True, reply="합성 직원 답 둘입니다")
    ev._settings(past=2, risk=0)
    _settings(**{ONTO_GRAPH_FIELD: True, ONTO_WIDE_FIELD: True})
    client = ev.FakeClient()
    assert ev._run(client)["status"] == evals.DONE
    drafts = [json.dumps(call["messages"], ensure_ascii=False) for call in client.calls
              if call not in client.judge_calls and call not in client.cause_calls]
    assert len([text for text in drafts if "합성 첫인사 기준 답" in text]) == 2  # 공통 칸은 두 차례 모두 받는다
    assert ev._results()[0]["onto_cases"] == 1  # 걸린 물건 칸은 이름이 맞은 한 차례만 센다
