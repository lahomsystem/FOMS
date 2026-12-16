"""AI 시험 앞 대화를 실제 초안처럼 최근 30개로(설계서 2026-12-16-eval-context-30-turns 5절 — 관리 칸
``eval_live_context_enabled``, 처음 끔).

여기서 보는 것: ① 그 차례의 마지막 손님 글과 그 뒤(직원 실제 답 포함)는 어디에도 들어가지 않는다 · 바로 앞 손님 글(질문 묶음)은
빠진다, ② 30개 · 상품 문의 줄 규칙이 실제 초안(:func:`.drafting_read.conversation`)과 같다, ③ 못 읽는 모든 길은 ``None`` →
``stored6``, ④ 끄면 읽기 도구도 만들지 않고 AI 에 보내는 글이 예전과 같다, ⑤ 풀이와 판정자가 같은 앞 대화를 본다. 글은 모두
지어낸 것이다 — 바깥 호출 없음(채널톡 · 모델 모두 가짜).
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.ai_staff import evals, evals_context
from foms.services.ai_staff.evals_repeat import Tally
from foms.services.cs_agent import brain_prompt as prompt
from foms.services.cs_agent import drafting_read
from foms.services.cs_agent import settings as st
from foms.services.cs_agent.channel_read import ChannelRateLimited, ChannelReadError
from foms.services.cs_agent.full_conversation import Talk, TALK_MESSAGES_FIELD
from foms.services.cs_agent.handoff_learn_settings import EVAL_LIVE_CONTEXT_FIELD
from models import SystemSetting
from tests.domains.test_ai_staff_evals import (  # noqa: F401 — world 는 시험 틀(fixture)
    FakeClient, _results, _run, _settings, _turn, world,
)

USER, MANAGER, STORE = prompt.ROLE_USER, prompt.ROLE_MANAGER, prompt.ROLE_STORE
AFTER = "사후답변표지"  # 그 차례 뒤의 직원 실제 답 — 어디에도 나오면 안 된다


def _case(anchor="m-9"):
    return evals.EvalCase(turn_id=7, kind=evals.SET_PAST, brand="LAHOM", chat_id="chat-7", question="합성 질문",
                          context="[손님] 저장된앞말", last_user_message_id=anchor)


def _talk(turns, ids=None, *, more=False):
    return Talk(tuple(turns), tuple(ids or [f"m-{n}" for n in range(1, len(turns) + 1)]), more)


def _patch_talk(monkeypatch, talk=None, error=None):
    calls = []

    def fake(reader, brand, chat_id, cfg, **_kw):
        calls.append((brand, chat_id))
        if error is not None:
            raise error
        return talk

    monkeypatch.setattr(evals_context, "read_talk", fake)
    return calls


def test_nothing_at_or_after_the_anchor_goes_in_and_the_question_run_is_dropped(monkeypatch):
    turns = [(USER, "앞손님하나"), (MANAGER, "앞직원하나"), (USER, "질문묶음하나"), (USER, "질문묶음둘"),
             (USER, "마지막손님글"), (MANAGER, AFTER), (USER, "그뒤손님")]
    ids = ["m-1", "m-2", "m-3", "m-4", "m-9", "m-10", "m-11"]
    _patch_talk(monkeypatch, _talk(turns, ids))
    got = evals_context.live_turns(object(), _case("m-9"), {})
    assert got == [(USER, "앞손님하나"), (MANAGER, "앞직원하나")]
    assert AFTER not in json.dumps(got, ensure_ascii=False) and "마지막손님글" not in json.dumps(got, ensure_ascii=False)


def test_a_staff_turn_right_before_the_anchor_stays_and_no_prior_talk_is_empty_not_a_fallback(monkeypatch):
    _patch_talk(monkeypatch, _talk([(USER, "손님하나"), (MANAGER, "직원하나"), (USER, "질문")], ["m-1", "m-2", "m-3"]))
    assert evals_context.live_turns(object(), _case("m-3"), {}) == [(USER, "손님하나"), (MANAGER, "직원하나")]
    _patch_talk(monkeypatch, _talk([(USER, "질문")], ["m-3"]))
    assert evals_context.live_turns(object(), _case("m-3"), {}) == []  # 앞 대화가 없다 — 실제 초안도 질문만 본다


def test_the_thirty_limit_and_store_line_rule_equal_the_live_draft(monkeypatch):
    prior = [(STORE, "상품문의줄")] + [((USER, MANAGER)[n % 2], f"글{n}") for n in range(46)]
    turns = [*prior, (USER, "질문"), (MANAGER, AFTER)]
    ids = [f"m-{n}" for n in range(len(prior))] + ["m-q", "m-after"]
    _patch_talk(monkeypatch, _talk(turns, ids))
    # 앞 대화가 직원 글로 끝나서(끝 손님 글 없음) 잘라 낼 질문 묶음이 없다
    got = evals_context.live_turns(object(), _case("m-q"), {})
    monkeypatch.setattr(drafting_read, "public_turn", lambda line: line)  # 줄 대신 짝을 그대로 넣어 같은 입력으로 견준다
    assert got == drafting_read.conversation(prior)
    assert len(got) == drafting_read.CONVERSATION_LIMIT and got[0] == (STORE, "상품문의줄")  # 상품 문의 줄은 맨 앞에 남는다
    plain = [((USER, MANAGER)[n % 2], f"글{n}") for n in range(40)]
    assert drafting_read.recent_turns(plain) == plain[-drafting_read.CONVERSATION_LIMIT:]


@pytest.mark.parametrize("name", ["no_anchor", "anchor_missing", "none_talk", "read_error", "rate_limited", "leak", "bad_value"])
def test_every_failure_path_falls_back(monkeypatch, name):
    ok = _talk([(USER, "앞손님"), (USER, "질문")], ["m-1", "m-9"])
    case = _case("m-9")
    if name == "no_anchor":
        _patch_talk(monkeypatch, ok)
        case = _case("")
    elif name == "anchor_missing":
        _patch_talk(monkeypatch, _talk([(USER, "앞손님")], ["m-1"]))
    elif name == "none_talk":
        _patch_talk(monkeypatch, None)
    elif name == "read_error":
        _patch_talk(monkeypatch, error=ChannelReadError("x", status=500))
    elif name == "rate_limited":
        _patch_talk(monkeypatch, error=ChannelRateLimited("LAHOM", 3.0))
    elif name == "bad_value":
        _patch_talk(monkeypatch, error=ValueError("x"))
    else:  # 가림 검사가 0 이 아님 — 전화번호 꼴
        _patch_talk(monkeypatch, _talk([(USER, "전화는 010-1234-5678 입니다"), (MANAGER, "네"), (USER, "질문")], ["m-1", "m-2", "m-9"]))
    assert evals_context.live_turns(object(), case, {}) is None


def test_the_real_reader_path_is_off_when_the_message_cap_is_zero():
    class Boom:
        def _get(self, *_a, **_k):
            raise AssertionError("글 수 상한 0 이면 채널톡을 읽지 않는다")

    assert evals_context.live_turns(Boom(), _case(), {TALK_MESSAGES_FIELD: 0}) is None


def _run_stub(on, tally=None):
    return SimpleNamespace(cfg={EVAL_LIVE_CONTEXT_FIELD: on}, tally=tally or Tally(), reader=None)


def test_switch_off_builds_no_reader_and_returns_the_same_case(monkeypatch):
    def boom(*_a, **_k):
        raise AssertionError("끄면 읽기 도구를 만들지 않는다")

    monkeypatch.setattr(evals_context, "OpenApiReader", boom)
    calls = _patch_talk(monkeypatch, _talk([(USER, "x")]))
    run, case = _run_stub(False), _case()
    assert evals_context.expand(run, case) is case
    assert calls == [] and run.reader is None and run.tally.ctx_cases == {} and "ctx_cases" not in run.tally.fields()


def test_switch_on_swaps_context_and_records_only_codes(monkeypatch):
    built = []
    monkeypatch.setattr(evals_context, "OpenApiReader", lambda: built.append(1) or object())
    _patch_talk(monkeypatch, _talk([(USER, "앞손님"), (MANAGER, "앞직원"), (USER, "질문")], ["m-1", "m-2", "m-9"]))
    run, case = _run_stub(True), _case("m-9")
    got = evals_context.expand(run, case)
    assert got.turns == ((USER, "앞손님"), (MANAGER, "앞직원")) and got.context == prompt.render_conversation(list(got.turns))
    assert evals_context.expand(run, _case("m-9")).turns == got.turns and built == [1]  # 읽기 도구는 한 번만 만든다
    _patch_talk(monkeypatch, None)
    fallback = evals_context.expand(run, case)
    assert fallback is case and fallback.turns == () and fallback.context == "[손님] 저장된앞말"
    assert run.tally.ctx_cases == {"7": evals_context.STORED} and run.tally.fields()["ctx_cases"] == {"7": "stored6"}


def _panel(on):
    db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, setting_value={**st.DEFAULTS, EVAL_LIVE_CONTEXT_FIELD: on}))
    db_session.commit()


def _draft_text(client):
    return [json.dumps(call["messages"], ensure_ascii=False) for call in client.calls
            if call["system"][0]["text"] not in (evals_context_judges())]


def evals_context_judges():
    from foms.services.ai_staff import evals_handoff, evals_meaning
    return (evals_meaning.SYSTEM, evals_handoff.SYSTEM)


def test_the_run_gives_draft_and_judge_the_same_live_context(world, monkeypatch):  # noqa: F811
    _turn(2, "합성 질문 다름", held_out=True, reply="합성 직원 답 둘입니다", context="[손님] 저장된앞말표지")
    _settings(past=1, risk=0)
    _panel(True)
    monkeypatch.setattr(evals_context, "OpenApiReader", lambda: object())
    calls = _patch_talk(monkeypatch, _talk([(USER, "읽은앞손님표지"), (MANAGER, "읽은앞직원표지"), (USER, "질문묶음표지"),
                                          (USER, "마지막손님"), (MANAGER, AFTER)], ["a", "b", "c", "ev-m-2", "d"]))
    client = FakeClient()
    assert _run(client)["status"] == evals.DONE
    drafts = _draft_text(client)
    assert drafts and all("읽은앞손님표지" in text and "읽은앞직원표지" in text and "저장된앞말표지" not in text for text in drafts)
    assert all("질문묶음표지" not in text and AFTER not in text for text in drafts)
    assert client.judge_calls and all("읽은앞직원표지" in json.dumps(call["messages"], ensure_ascii=False)
                                      and "저장된앞말표지" not in json.dumps(call["messages"], ensure_ascii=False)
                                      and AFTER not in json.dumps(call["messages"], ensure_ascii=False)
                                      for call in client.judge_calls)
    assert len(calls) == 1  # 차례당 한 번만 읽는다
    (row,) = _results()[:1]
    assert list(row["ctx_cases"].values()) == ["live30"] and AFTER not in json.dumps(row, ensure_ascii=False)


def test_the_run_with_the_switch_off_is_the_old_stored_context_and_reads_nothing(world, monkeypatch):  # noqa: F811
    _turn(2, "합성 질문 다름", held_out=True, reply="합성 직원 답 둘입니다", context="[손님] 저장된앞말표지")
    _settings(past=1, risk=0)
    _panel(False)

    def boom(*_a, **_k):
        raise AssertionError("끄면 아무것도 읽지 않는다")

    monkeypatch.setattr(evals_context, "OpenApiReader", boom)
    monkeypatch.setattr(evals_context, "read_talk", boom)
    client = FakeClient()
    assert _run(client)["status"] == evals.DONE
    assert all("저장된앞말표지" in text for text in _draft_text(client))
    assert "ctx_cases" not in _results()[0]


def test_a_failed_read_solves_the_case_from_the_stored_context(world, monkeypatch):  # noqa: F811
    _turn(2, "합성 질문 다름", held_out=True, reply="합성 직원 답 둘입니다", context="[손님] 저장된앞말표지")
    _settings(past=1, risk=0)
    _panel(True)
    monkeypatch.setattr(evals_context, "OpenApiReader", lambda: object())
    _patch_talk(monkeypatch, error=ChannelRateLimited("LAHOM", 9.0))
    client = FakeClient()
    assert _run(client)["status"] == evals.DONE
    assert all("저장된앞말표지" in text for text in _draft_text(client))
    assert list(_results()[0]["ctx_cases"].values()) == ["stored6"]
