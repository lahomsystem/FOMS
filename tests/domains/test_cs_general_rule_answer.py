"""지식 규칙으로 먼저 답하기(설계서 2026-12-14-cs-needless-handoff-rules 2.3 의 1 ~ 6) — 지시문 8 · 14번에 한 문장씩.

완료 기준: 끔이면 지시문이 지금과 바이트까지 같다 · 켜면 두 문장이 한 번씩만 들어가고 번호 순서와 '상담 글 읽는 법' 자리가 그대로다 ·
'같은 뜻이면 답하기'(ONTO_RULE)와 함께 켜도 새 8번 문장이 그 뒤에 붙는다 · 사진 규칙이 그대로 붙는다 · 'AI 시험에만'은 시험 길만
바꾸고 초안 길은 그대로다 · 칸 값이 엉뚱하면 끔으로 읽는다. 합성 값만.
"""

from __future__ import annotations

import json
import logging
import re
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified  # noqa: F401 — 시험 뼈대와 같은 import 길

from db import db_session
from foms.services.ai_staff import instructions as staff_instructions
from foms.services.cs_agent import brain_prompt as bp
from foms.services.cs_agent import handoff_rule_text as hrt
from foms.services.cs_agent import loop, memo, rewrite, send_flow
from foms.services.cs_agent import settings as st
from foms.services.cs_agent.brain_instructions import INSTRUCTIONS
from foms.services.cs_agent.brain_photos import PHOTO_RULE
from foms.services.cs_agent.knowledge_doc import ApprovedKnowledge
from foms.services.cs_agent.onto_settings import (
    GENERAL_RULE_FIELD, OntoFlags, general_rule_mode, with_general_rule,
)
from foms.services.cs_agent.ontology import Ontology
from foms.services.cs_agent.ontology_text import OLD_RULE, ONTO_RULE
from models import SystemSetting
from tests.domains import test_ai_staff_evals as ev
from tests.domains.test_ai_staff_evals import FakeClient, world  # noqa: F401 — fixture
from tests.domains.test_cs_drafting import FakeBrain as DraftBrain
from tests.domains.test_cs_drafting import FakePoster, channel, customer, result, run  # noqa: F401 — fixture
from tests.domains.test_cs_quote_review import amount_draft, ok_record, recorded_turn
from tests.domains.test_cs_send import NOW, token, user
from tests.domains.test_cs_send_parts import ready  # noqa: F401 — fixture
from tests.support.cs_agent_fakes import FakeClock, keys, make_reader  # noqa: F401 — keys 는 fixture

BASE = ApprovedKnowledge("LAHOM", 3)
ON = ApprovedKnowledge("LAHOM", 3, general_rule=True)


def _cfg(value):
    return st.PanelSettings({**st.DEFAULTS, GENERAL_RULE_FIELD: value})


def _numbers(text):
    return re.findall(r"^(\d+)\. ", text, flags=re.MULTILINE)


def _bytes(text):
    return text.encode("utf-8")


# ── 1. 끔이면 바이트까지 같다 ─────────────────────────────────────────────
def test_off_is_byte_for_byte_the_old_instructions():
    old = INSTRUCTIONS.format(label=bp.ENABLED_BRANDS["LAHOM"], length=bp.length_rule(bp.LENGTH_DEFAULT))
    assert _bytes(bp.instructions("LAHOM")) == _bytes(old)
    assert _bytes(bp.instructions("LAHOM", knowledge=BASE)) == _bytes(old)
    assert _bytes(bp.instructions("LAHOM", knowledge=ApprovedKnowledge("LAHOM", 3, general_rule=False))) == _bytes(old)
    assert hrt.apply(old, False) is old and BASE.general_rule is False


def test_the_two_sentences_are_exactly_the_approved_text():
    assert hrt.SENTENCE_8 == (
        "그러나 승인 지식에 손님이 물은 경우를 아우르는 일반 규칙이나 손님이 쓴 낱말의 풀이가 있으면 근거가 있는 것이니 넘기지 말고 "
        "그 규칙대로 답한 뒤, 어느 기준으로 답했는지 짧은 한 문장으로 밝힌다(그 문장에 손님이 말하지 않은 숫자를 새로 넣지 않는다). "
        "이때도 금액 · 날짜 · 할인 · 환불 · 하자 · 보상과 [사람] · [내부] 항목은 1 · 2 · 3 · 12번과 handoff_reason 의 넘기는 까닭을 "
        "먼저 따른다.")
    assert hrt.SENTENCE_14 == (
        "다만 손님이 자리 사정을 글로 말했고 승인 지식에 그런 자리에 맞는 일반 규칙이 있으면, 손님 말을 그대로 받아 그 규칙으로 "
        "된다 · 안 된다 · 필요하다를 먼저 답하고 '말씀하신 자리 기준'이라고 밝힌다. 이 말이 8번의 기준 문장을 대신한다.")


# ── 2. 켜면 두 문장이 한 번씩, 번호 순서 · 읽는 법 자리 그대로 ──────────────
def test_on_adds_each_sentence_once_in_place_and_keeps_numbering():
    old, new = bp.instructions("LAHOM", knowledge=BASE), bp.instructions("LAHOM", knowledge=ON)
    assert new != old and new.count(hrt.SENTENCE_8) == 1 and new.count(hrt.SENTENCE_14) == 1
    assert old.count(hrt.SENTENCE_8) == 0 and old.count(hrt.SENTENCE_14) == 0
    assert _numbers(new) == _numbers(old) == [str(n) for n in range(1, 17)]
    assert new.index("상담 글 읽는 법:") > new.index("\n16. ") and new.count("상담 글 읽는 법:") == 1
    # 8번 안에서: 앞 두 문장 → 새 문장 → '다만 견적에 꼭 필요한' / 14번 안에서: 앞 문장 → 새 문장 → 여러 가지를 함께 물었는데
    assert f"{OLD_RULE} {hrt.SENTENCE_8} {hrt.ANCHOR_8}" in new
    assert f"{hrt.ANCHOR_14} {hrt.SENTENCE_14} 여러 가지를 함께 물었는데" in new
    # 끼운 두 문장을 걷어 내면 예전 글 그대로(다른 곳은 한 글자도 안 바뀐다)
    assert new.replace(f"{hrt.SENTENCE_8} ", "").replace(f" {hrt.SENTENCE_14}", "") == old


def test_a_missing_anchor_leaves_the_text_alone_and_warns(caplog):
    caplog.set_level(logging.WARNING)
    assert hrt.apply("8. 다른 글", True) == "8. 다른 글"
    assert caplog.text.count("끼울 자리를 못 찾아") == 2


# ── 3. '같은 뜻이면 답하기' 와 함께 ───────────────────────────────────────
def test_with_the_same_meaning_rule_the_new_sentence_follows_onto_rule():
    onto = Ontology(OntoFlags(prompt=True))
    both = bp.instructions("LAHOM", knowledge=ApprovedKnowledge("LAHOM", 3, onto=onto, general_rule=True))
    assert f"{ONTO_RULE} {hrt.SENTENCE_8} {hrt.ANCHOR_8}" in both and OLD_RULE not in both
    assert both.count(hrt.SENTENCE_8) == 1 and both.count(hrt.SENTENCE_14) == 1
    only_onto = bp.instructions("LAHOM", knowledge=ApprovedKnowledge("LAHOM", 3, onto=onto))
    assert both.replace(f"{hrt.SENTENCE_8} ", "").replace(f" {hrt.SENTENCE_14}", "") == only_onto


# ── 4. 사진 모드 ──────────────────────────────────────────────────────────
def test_the_photo_rule_still_follows_when_on():
    plain = bp.instructions("LAHOM", photos=True, knowledge=BASE)
    both = bp.instructions("LAHOM", photos=True, knowledge=ON)
    assert PHOTO_RULE in plain and both.count(PHOTO_RULE) == 1
    assert both.index(PHOTO_RULE) > both.index("\n12. ") and both.index(PHOTO_RULE) < both.index("상담 글 읽는 법:")
    assert both.replace(f"{hrt.SENTENCE_8} ", "").replace(f" {hrt.SENTENCE_14}", "") == plain
    custom = ApprovedKnowledge("LAHOM", 3, photo_rule="승인된 합성 사진 규칙", general_rule=True)
    assert "13. 승인된 합성 사진 규칙" in bp.instructions("LAHOM", photos=True, knowledge=custom)


# ── 5. 'AI 시험에만' 은 시험 길만 바꾼다 ──────────────────────────────────
@pytest.mark.parametrize(("mode", "draft_on", "eval_on"), [("off", False, False), ("eval", False, True), ("on", True, True)])
def test_eval_mode_changes_only_the_eval_path(mode, draft_on, eval_on):
    cfg = _cfg(mode)
    assert with_general_rule(BASE, cfg).general_rule is draft_on  # 실제 초안 길(drafting)
    assert with_general_rule(BASE, cfg, evaluating=True).general_rule is eval_on  # 시험 길(evals_run)
    assert bp.instructions("LAHOM", knowledge=with_general_rule(BASE, cfg)).count(hrt.SENTENCE_8) == int(draft_on)


def test_the_instruction_view_follows_the_draft_path(monkeypatch):
    monkeypatch.setattr(staff_instructions, "read_settings", lambda _session, log=True: _cfg(mode_now[0]))
    mode_now = ["off"]
    texts = {}
    for mode in ("off", "eval", "on"):
        mode_now[0] = mode
        texts[mode] = staff_instructions._cs_sections(None)[0]["text"]  # noqa: SLF001
    assert texts["off"] == texts["eval"] and hrt.SENTENCE_8 not in texts["eval"]
    assert texts["on"].count(hrt.SENTENCE_8) == 1 and texts["on"].count(hrt.SENTENCE_14) == 1


def _system_texts(client):
    """초안 두뇌가 받은 지시문 글(시험 호출 가운데 지시문이 첫 칸인 것)."""
    return [call["system"][0]["text"] for call in client.calls if "상담 글 읽는 법:" in call["system"][0]["text"]]


def _save(mode):
    db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, setting_value={**st.DEFAULTS, GENERAL_RULE_FIELD: mode}))
    db_session.commit()


def test_the_eval_run_uses_the_sentences_and_records_the_mode(world):  # noqa: F811
    ev._turn(1, "합성 질문 같음", held_out=True, reply=ev.STAFF)
    ev._settings(past=1, risk=0)
    seen = {}
    for mode in ("off", "eval", "on"):
        _save(mode)
        client = FakeClient()
        assert ev._run(client)["status"] == "done"
        texts = _system_texts(client)
        assert texts and all(text.count(hrt.SENTENCE_8) == int(mode != "off") for text in texts)
        seen[mode] = (texts[0], ev._results()[0])
    assert seen["off"][1]["general_rule_answer_mode"] == "off" and seen["eval"][1]["general_rule_answer_mode"] == "eval"
    assert seen["on"][1]["general_rule_answer_mode"] == "on"
    assert seen["eval"][0] == seen["on"][0] != seen["off"][0]  # 시험에서 'AI 시험에만' 과 '실제 초안에도' 는 같은 글
    assert _bytes(seen["off"][0]) == _bytes(bp.instructions("LAHOM", knowledge=ev.KNOWLEDGE))  # 끔 = 예전 글 그대로


def _brain_text(request):
    """두뇌에 실제로 나가는 지시문 글 — 요청이 든 지식으로 만든 system 첫 칸."""
    return bp.system_blocks(request.brand, request.knowledge, cache_ttl=None)[0]["text"]


@pytest.mark.parametrize("mode", ["off", "eval", "on"])
def test_the_real_draft_loop_gives_the_brain_the_sentence_only_when_on(channel, mode):  # noqa: F811
    _save(mode)
    customer(channel)
    brain_fn = DraftBrain()
    run(channel, "store", brain_fn=brain_fn)
    (request,) = brain_fn.requests
    text = _brain_text(request)
    assert text.count(hrt.SENTENCE_14) == int(mode == "on") and text.count(hrt.SENTENCE_8) == int(mode == "on")


@pytest.mark.parametrize("mode", ["off", "eval", "on"])
def test_a_staff_rewrite_gives_the_brain_the_sentence_only_when_on(app, ready, mode):  # noqa: F811
    row = db_session.get(SystemSetting, st.SETTINGS_KEY)  # ready 가 켠 [보내기] 단추 · 빠른 길 값은 그대로 두고 이 칸만 바꾼다
    db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, setting_value={**row.setting_value, GENERAL_RULE_FIELD: mode}))
    db_session.commit()
    staff = user()
    turn_id = recorded_turn(ready, ok_record())
    send_flow.request_rewrite(db_session, turn_id=turn_id, user_id=staff.id, token=token(app, turn_id, staff.id),
                              note="조금 더 짧게", secret_key=app.secret_key, now=NOW)
    brain_fn = DraftBrain(result(draft=amount_draft() + " 확인 부탁드립니다."))

    def post(chat_id, text, *, brand, **kwargs):
        return memo.MemoResult(True, verified=True, message_id="memo-2")

    counts = rewrite.run_rewrites(db_session, now=NOW, stop=loop.StopFlag(), reader=make_reader(ready, FakeClock()),
                                  brain=brain_fn, poster=post)
    (request,) = brain_fn.requests
    text = _brain_text(request)
    assert counts == {"done": 1}
    assert text.count(hrt.SENTENCE_14) == int(mode == "on") and text.count(hrt.SENTENCE_8) == int(mode == "on")


# ── 6. 엉뚱한 값은 끔으로 ─────────────────────────────────────────────────
@pytest.mark.parametrize("value", ["켬", "ON", "", None, 1, True, ["on"], "eval "])
def test_a_strange_value_reads_as_off(value):
    assert general_rule_mode(_cfg(value)) == "off"
    assert with_general_rule(BASE, _cfg(value)) is BASE and with_general_rule(BASE, _cfg(value), evaluating=True) is BASE


def test_the_panel_field_is_a_three_way_choice_that_starts_off(app):
    field = next(f for f in st.FIELDS if f.name == GENERAL_RULE_FIELD)
    assert (field.label, field.kind, field.default, field.locked) == ("지식 규칙으로 먼저 답하기", "choice", "off", False)
    assert [value for value, _label in field.choices] == ["off", "eval", "on"]
    assert [label for _value, label in field.choices] == ["끔", "AI 시험에만", "실제 초안에도"]
    assert st.DEFAULTS[GENERAL_RULE_FIELD] == "off" and st.check_value(field, "eval") == (True, "eval")
    assert st.check_value(field, "아무거나") == (False, None) and st.check_value(field, True) == (False, None)
    db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, setting_value={**st.DEFAULTS, GENERAL_RULE_FIELD: "엉뚱"}))
    db_session.commit()
    cfg = st.read_settings(db_session, log=False)
    assert cfg.get(GENERAL_RULE_FIELD) == "off" and GENERAL_RULE_FIELD in cfg.fallback_fields
    assert json.dumps(field.help, ensure_ascii=False).count("'AI 시험에만'이면 실제 상담 초안은 그대로예요") == 1
    assert SimpleNamespace(general_rule=True).general_rule  # 지시문 보기의 대용 재료도 같은 칸 이름을 쓴다
