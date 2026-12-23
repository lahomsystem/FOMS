"""AI 시험 문제 후보 찾기(설계서 2026-12-15-ai-eval-grow-from-corrections 3.3 · 3.5 · 4 — 단계 U2).

완료 기준:
- 규칙 거르기: 가린 초안 없음 · 끝난 꼴이 '그대로' · 직원 답 없음 · 다른 브랜드 · 말투 까닭 · 가림 표시 뺀 답이 20자 미만은 판정자에게
  가지 않고, 까닭이 빈 차례 · 배우기에 쓴 차례는 간다.
- 겹침 빼기: 고정 · 뺀 · 덧붙인 · 표에 있는 번호 · 같은 상담 · 지식 이음 3개 넘음은 건너뛰고, 덧붙인 문제와 질문이 비슷하면
  판정자를 부르지 않고 ``similar`` 로 적는다.
- 후보 차례를 오늘의 AI 로 두 번 푼다(시험과 같은 길 ``evals_run._attempt``) — 둘 다 통과면 지나감 · 같은 까닭의 '안 됨'이면 덧붙임
  (직원 답이 사진 · 파일 첨부면 확인 대기, 코드에 ``photo``) · 갈리거나 규칙에 걸리면 확인 대기 · 못 받으면 적지 않고 연달아 둘이면 멈춤 ·
  가림에 걸리면 지나감. 한 시험은 가짜 두뇌 손님으로 진짜 풀이 길을 끝까지 돌려 근거 지식이 판정자에게 가는 것을 본다.
- 덧붙인 문제 40개이면 더 찾지 않고 · 하루 확인은 10건 · 시험이 도는 중이면 쉬고 · 스위치가 꺼졌으면(비상 정지 · 초안 끔 포함)
  아무것도 안 읽고 · 어떤 실패도 부른 쪽으로 올리지 않는다.
- 사람이 정하는 함수(승인 · 물리침 · 덧붙인 것 빼기)는 ADMIN 만, 후보 표에는 번호 · 상태 · 코드 · 때 · 수만(글 없음), 기다리는 후보 50개 ·
  지난 기록 500개 상한. 감사 줄에도 글이 없다.
합성 글만 — 두뇌는 ``evals_run._attempt`` 를 바꿔 끼운 가짜 풀이 또는 가짜 두뇌 손님, 바깥 호출 없음.
"""

from __future__ import annotations

import datetime
import json
from decimal import Decimal
from types import SimpleNamespace
from unittest import mock

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.ai_staff import evals, evals_grow, evals_meaning, evals_run
from foms.services.ai_staff.evals_settings import ADDED_CAP, EvalError
from foms.services.cs_agent import brain_prompt, brain_spend, settings as st, turns
from foms.services.cs_agent.drafting_read import FILE_NOTE
from foms.services.cs_agent.handoff_learn_settings import EVAL_GROW_FIELD
from foms.services.datetime_kst import now_kst, now_utc_naive
from models import CsAgentTurn, SecurityLog, SystemSetting, User
from tests.domains import test_ai_staff_evals as ev

REPLY = "합성 직원이 고쳐 쓴 안내 답변입니다 확인해 드렸어요"  # 20자 이상
SECRET = "보라원문표지"  # 원문 칸에만 둔다 — 후보 표 · 감사 줄에 나오면 안 된다
FAIL, PASS = evals_meaning.FAILS[0], evals_meaning.PASS
_CLOCK: dict[str, datetime.datetime] = {}  # 이 시험의 '지금'(KST) — ``_fixed_now`` 가 채운다
CLIENT = object()  # 가짜 풀이는 두뇌 손님을 쓰지 않는다(진짜 길 시험만 ``ev.FakeClient``)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch):
    """'지금'을 시험마다 한 번 읽는다. 15분 뒤도 같은 날이어야 하는 시험이 있어 자정 직전이면 20분 앞당긴다."""
    now = now_kst().replace(microsecond=0)
    monkeypatch.setitem(_CLOCK, "now", now - datetime.timedelta(minutes=20 if (now.hour, now.minute) >= (23, 45) else 0))


def _q(n: int) -> str:
    """서로 글자 비슷함이 낮은 합성 질문(번호마다 다른 글자열)."""
    return " ".join("".join(chr(0xAC00 + (n * 131 + k * 17 + j * 53) % 2000) for j in range(4)) for k in range(5))


def _turn(n: int, *, chat=None, brand="LAHOM", draft="합성 옛 초안", outcome="edited", reply=REPLY, reason=None, held_out=False,
          link=None, question=...) -> int:
    row = CsAgentTurn(brand=brand, chat_id=chat or f"gr-chat-{n}", last_user_message_id=f"gr-m-{n}", state="posted",
                      masked_question=_q(n) if question is ... else question, masked_context="합성 앞 대화", staff_reply_masked=reply,
                      masked_draft=draft, outcome=outcome, edit_reason=reason, held_out=held_out,
                      rewrite_note_masked=f"{SECRET} 고칠 말", edit_detail_masked=f"{SECRET} 자세한 이유",
                      knowledge_link={"v": 1, "key": link, "conf": 0.9} if link else None,
                      created_at=now_utc_naive() - datetime.timedelta(hours=2, minutes=-n))
    db_session.add(row)
    db_session.commit()
    return row.id


def _eval_settings(cap="100", **extra) -> None:
    db_session.merge(SystemSetting(setting_key=evals.SETTINGS_KEY, setting_value={
        "cap_usd": cap, "past_size": 3, "risk_size": 3, "past_target_pct": 50, **extra}))
    db_session.commit()


def _switch(on=True, *, loop="on", draft="memo") -> None:
    db_session.merge(SystemSetting(setting_key=st.SETTINGS_KEY, setting_value={**st.DEFAULTS, EVAL_GROW_FIELD: on}))
    db_session.merge(SystemSetting(setting_key=turns.SWITCH_KEY, setting_value={"loop": loop, "draft": draft}))
    db_session.commit()


def _judge(table=None, *, default=(FAIL, FAIL), spend=Decimal(0)):
    """질문 글 → 풀이 결과 차례(없으면 ``default``)를 내는 가짜 ``evals_run._attempt``. 푼 질문 글을 ``calls`` 에 쌓는다.

    풀이 하나는 코드 하나 — 통과면 ``(None, True, "pass")``, 아니면 ``(None, False, 코드)``. ``spend`` 는 풀이마다 시험 돈 셈에 더한다."""
    calls: list[str] = []
    queues = {question: list(codes) for question, codes in (table or {}).items()}

    def fake(run, case):
        if case.question not in calls:  # 한 후보에 풀이가 둘 — 후보 하나로 센다
            calls.append(case.question)
        queue = queues.setdefault(case.question, list(default))
        code = queue.pop(0) if queue else default[-1]
        if isinstance(code, BaseException):
            raise code
        run.tally.spent += spend
        return None, code == PASS, code

    fake.calls = calls  # type: ignore[attr-defined]
    return fake


def _run(fake, *, now=None, client=CLIENT):
    with mock.patch.object(evals_run, "_attempt", fake):
        return evals_grow.run_eval_grow(db_session, now=now or _CLOCK["now"], client=client)


def _pool() -> dict[int, tuple[str, str]]:
    return {item["id"]: (item["state"], item["code"]) for item in evals_grow.read_pool(db_session)["items"]}


def _added() -> list[int]:
    return list(evals.read_eval_settings(db_session).added_ids)


@pytest.fixture
def grow(app, monkeypatch):
    monkeypatch.setattr(evals_run, "load_approved", lambda _session, _brand: ev.KNOWLEDGE)
    monkeypatch.setattr(brain_prompt, "worst_case_cost", lambda _params: Decimal("3"))
    real_usage = brain_prompt.usage_cost
    monkeypatch.setattr(brain_prompt, "usage_cost", lambda response, model: (real_usage(response, model=model)[0], Decimal("1")))
    admin = User(username="gr_admin", password=generate_password_hash("pw"), role="ADMIN", name="합성 관리자", is_active=True)
    other = User(username="gr_staff", password=generate_password_hash("pw"), role="SALES", name="합성 직원", is_active=True)
    db_session.add_all([admin, other])
    db_session.commit()
    _eval_settings()
    _switch()
    return SimpleNamespace(admin=admin, other=other)


# ── 규칙 거르기 ─────────────────────────────────────────────────────────
def test_only_turns_that_pass_the_rules_reach_the_judge(grow):
    ok = _turn(1)
    plain = _turn(2, reason=None)  # 까닭 비어 있음 — 통과
    learned = _turn(3, held_out=True, outcome="direct")  # 배우기에 쓴 차례도 쓴다
    _turn(4, draft=None)
    _turn(5, draft="")
    _turn(6, outcome="as_is")
    _turn(7, reply=None)
    _turn(8, brand="OTHER")
    _turn(9, reason="tone")
    _turn(10, reply="[이름] [전화] [링크:abc.example] 감사해요")  # 가림 표시를 빼면 짧다
    _turn(11, question=None)
    fake = _judge()
    result = _run(fake)
    assert sorted(fake.calls) == sorted(_q(n) for n in (1, 2, 3)) and result["checked"] == 3
    assert sorted(_added()) == sorted([ok, plain, learned])


def test_a_reason_other_than_tone_still_passes(grow):
    other = _turn(1, reason="missing")
    _run(_judge())
    assert _added() == [other]


# ── 겹침 빼기 ───────────────────────────────────────────────────────────
def test_known_ids_and_pool_ids_are_skipped(grow):
    fixed, excluded, added, pooled, fresh = (_turn(n) for n in (1, 2, 3, 4, 5))
    _eval_settings(fixed_ids=[fixed], excluded_ids=[excluded], added_ids=[added])
    db_session.merge(SystemSetting(setting_key=evals_grow.POOL_KEY, setting_value={
        "items": [{"id": pooled, "state": "skipped", "code": "pass", "at": "2026-12-01T00:00:00"}]}))
    db_session.commit()
    fake = _judge()
    _run(fake)
    assert fake.calls == [_q(5)] and fresh in _added()


def test_one_turn_per_chat_and_three_per_link(grow):
    _turn(1, chat="same-chat")
    newer = _turn(2, chat="same-chat")  # 같은 상담 — 하나만
    for n in range(3, 8):
        _turn(n, link="link-a")  # 지식 이음 하나에 셋까지
    _turn(8, link="link-b")
    fake = _judge()
    result = _run(fake)
    assert result["checked"] == 5 and len(fake.calls) == 5
    assert sum(1 for n in range(3, 8) if _q(n) in fake.calls) == 3
    assert _q(2) in fake.calls and _q(1) not in fake.calls and _q(8) in fake.calls and newer in _added()  # 새 차례가 이긴다


def test_added_cases_count_against_the_link_cap_and_the_chat_rule(grow):
    held = [_turn(n, link="link-a") for n in (1, 2)]
    _eval_settings(added_ids=held)
    _turn(3, link="link-a")
    _turn(4, link="link-a")  # 이미 둘 — 하나만 더
    fake = _judge()
    _run(fake)
    assert len(fake.calls) == 1


def test_a_question_like_an_added_case_is_not_judged(grow):
    base = _turn(1, question="합성 배송 일정 문의드립니다 언제쯤 도착하나요")
    twin = _turn(2, question="합성 배송 일정 문의드립니다 언제쯤 도착하나요?")
    _eval_settings(added_ids=[base])
    fake = _judge()
    result = _run(fake)
    assert fake.calls == [] and result["skipped"] == 1 and _pool()[twin] == ("skipped", "similar")


# ── AI 확인 → 덧붙임 · 대기 · 지나감 ────────────────────────────────────────
def test_votes_decide_auto_pending_or_skipped(grow):
    a, b, c, d, e = (_turn(n) for n in (1, 2, 3, 4, 5))
    fake = _judge({_q(1): [FAIL, FAIL], _q(2): [FAIL, PASS], _q(3): [PASS, PASS], _q(4): [FAIL, evals_meaning.FAILS[1]],
                   _q(5): [FAIL, FAIL]})
    result = _run(fake)
    pool = _pool()
    assert pool[a] == ("auto", FAIL) and pool[e] == ("auto", FAIL)
    assert pool[b] == ("pending", f"{FAIL},{PASS}") and pool[d] == ("pending", f"{FAIL},{evals_meaning.FAILS[1]}")
    assert pool[c] == ("skipped", "pass")
    assert sorted(_added()) == sorted([a, e]) and sorted(evals_grow.pending(db_session)) == sorted([b, d])
    assert (result["auto"], result["pending"], result["skipped"], result["checked"]) == (2, 2, 1, 5)


def test_two_different_failures_wait_for_the_owner(grow):
    row = _turn(1)
    _run(_judge({_q(1): [FAIL, evals_meaning.FAILS[1]]}))
    assert _pool()[row] == ("pending", f"{FAIL},{evals_meaning.FAILS[1]}") and _added() == []


@pytest.mark.parametrize("code", ["handoff", "refund_promise", "right_handoff"])
def test_the_same_rule_code_twice_is_skipped_not_asked(grow, code):
    row = _turn(1)
    _run(_judge({_q(1): [code, code]}))
    assert _pool()[row] == ("skipped", code) and _added() == [] and evals_grow.pending(db_session) == []


def test_two_different_rule_codes_wait_for_the_owner(grow):
    row = _turn(1)
    _run(_judge({_q(1): ["handoff", "number_not_allowed"]}))
    assert _pool()[row] == ("pending", "handoff,number_not_allowed") and _added() == []


def test_the_same_failure_twice_with_a_photo_reply_waits_for_the_owner(grow):
    plain = _turn(1)
    photo = _turn(2, reply=f"{REPLY} {FILE_NOTE}")  # 직원 답이 사진에 기댄다 — 글만으로 정답을 알 수 없다
    result = _run(_judge({_q(1): [FAIL, FAIL], _q(2): [FAIL, FAIL]}))
    assert _pool()[plain] == ("auto", FAIL) and _pool()[photo] == ("pending", f"{FAIL},photo")
    assert _added() == [plain] and evals_grow.pending(db_session) == [photo]
    assert (result["auto"], result["pending"]) == (1, 1)


def test_two_unknown_votes_in_a_row_stop_the_run(grow):
    rows = [_turn(n) for n in range(1, 6)]
    fake = _judge(default=(evals_meaning.UNKNOWN, evals_meaning.UNKNOWN))
    result = _run(fake)
    assert result["halted"] == evals_meaning.UNKNOWN and result["checked"] == 2 and _added() == []
    # 판정을 못 받은 건은 지나감으로 적는다 — 다음 걸음이 같은 두 건을 또 풀어 하루 몫을 다 쓰지 않게(2026-12-15 검토)
    assert _pool() == {rows[4]: ("skipped", evals_meaning.UNKNOWN), rows[3]: ("skipped", evals_meaning.UNKNOWN)}
    again = _judge(default=(PASS, PASS))
    _run(again)
    assert _q(5) not in again.calls and _q(4) not in again.calls and again.calls


def test_one_unknown_vote_is_not_written_and_does_not_stop_a_good_run(grow):
    unknown, fine = _turn(1), _turn(2)
    result = _run(_judge({_q(1): [PASS, evals_meaning.UNKNOWN], _q(2): [FAIL, FAIL]}))
    assert result["halted"] is None and result["checked"] == 2
    assert _pool() == {fine: ("auto", FAIL), unknown: ("skipped", evals_meaning.UNKNOWN)}
    assert unknown not in _added()


def test_a_brain_timeout_is_not_sent_to_the_owner(grow):
    """초안 두뇌가 두 번 다 못 받음(timeout) — 후보 탓이 아니니 확인 대기에 올리지 않고 지나감으로 적는다."""
    row = _turn(1)
    result = _run(_judge({_q(1): ["timeout", "timeout"]}))
    assert result["pending"] == 0 and _pool() == {row: ("skipped", evals_meaning.UNKNOWN)}
    assert evals_grow.pending(db_session) == []


def test_a_masked_leak_is_skipped(grow):
    first, second = _turn(1), _turn(2)
    _run(_judge({_q(1): [FAIL, evals_meaning.MASK_LEAK], _q(2): [evals_meaning.MASK_LEAK, evals_meaning.MASK_LEAK]}))
    assert _pool() == {first: ("skipped", evals_meaning.MASK_LEAK), second: ("skipped", evals_meaning.MASK_LEAK)}
    assert _added() == []


def test_the_money_cap_stops_the_run_without_raising(grow):
    _turn(1)
    _turn(2)
    result = _run(_judge(default=(brain_spend.SpendCapReached("eval_cap"),)))
    assert result["halted"] == "brain_eval_cap" and result["checked"] == 0 and _pool() == {}
    # 돈을 쓰다 멈췄다 — 같은 날 다음 걸음이 같은 차례를 다시 풀지 않게 그날을 닫는다(2026-12-15 검토)
    assert evals_grow.read_pool(db_session)["done"] is True
    assert _run(_judge(default=(PASS, PASS))) == {"off": "day_done"}


def test_the_spent_money_is_counted_like_the_exam_and_stops_at_the_cap(grow):
    for n in (1, 2, 3):
        _turn(n)
    _eval_settings(cap="100")
    result = _run(_judge(default=(PASS, PASS), spend=Decimal("30")))  # 후보 하나에 풀이 둘 = 60
    assert result["halted"] == "money_cap" and result["checked"] == 2 and result["spent_usd"] == "120"


def test_an_unready_brain_halts_without_raising(grow, monkeypatch):
    def not_ready(_session, _client):
        raise brain_spend.BrainNotReady("no_key")

    monkeypatch.setattr(evals_run, "_prepare", not_ready)
    _turn(1)
    result = _run(_judge())
    assert result["halted"] == "brain_no_key" and result["checked"] == 0 and _pool() == {}


def test_only_a_client_the_step_opened_is_closed(grow, monkeypatch):
    closed: list[int] = []
    api = SimpleNamespace(close=lambda: closed.append(1))
    monkeypatch.setattr(evals_run, "_prepare", lambda _session, _client: ({"LAHOM": ev.KNOWLEDGE}, api))
    _turn(1)
    _run(_judge(default=(PASS, PASS)))
    assert closed == []  # 손님을 받아 왔으면 닫지 않는다
    _turn(2)
    assert _run(_judge(default=(PASS, PASS)), now=_CLOCK["now"] + datetime.timedelta(days=1), client=None)["checked"] == 1
    assert closed == [1]  # 걸음 하나에 한 번만 연다 · 한 번 닫는다


def test_the_real_attempt_path_gives_the_judge_the_knowledge_the_new_draft_cited(grow):
    """가짜 두뇌 손님으로 진짜 풀이 길(새 초안 → 검사 → 판정자 두 번)을 두 번 끝까지 돌린다 — 저장된 옛 초안이 아니라 새 초안이 간다."""
    row = _turn(1, question="합성 질문 다름")  # 가짜 두뇌: 다른 안내 초안 + 근거 hours-day, 판정자: fail_conflict
    client = ev.FakeClient()
    result = evals_grow.run_eval_grow(db_session, now=_CLOCK["now"], client=client)
    assert _pool() == {row: ("auto", "fail_conflict")} and _added() == [row]
    assert result["checked"] == 1 and result["auto"] == 1 and result["halted"] is None
    assert len(client.judge_calls) == 4  # 풀이 둘 × 판정 두 번
    text = json.dumps(client.judge_calls[0]["messages"], ensure_ascii=False)
    assert "[회사 지식(AI 초안이 근거로 든 승인 항목)]" in text and "합성 안내 hours-day" in text
    assert "합성 안내 fact-size" not in text and "합성 옛 초안" not in text  # 초안이 든 근거만 · 옛 초안은 안 간다
    assert Decimal(result["spent_usd"]) == Decimal("6")  # 초안 1 + 판정 2 = 3 씩 두 번 — 시험과 같은 셈


def test_no_eval_cap_means_no_run(grow):
    _eval_settings(cap="0")
    _turn(1)
    fake = _judge()
    assert _run(fake) == {"off": "no_cap"} and fake.calls == []


# ── 상한 ────────────────────────────────────────────────────────────────
def test_the_run_stops_when_added_cases_reach_forty(grow):
    _eval_settings(added_ids=list(range(9001, 9000 + ADDED_CAP)))  # 39개
    first, second = _turn(1), _turn(2)
    fake = _judge()
    result = _run(fake)
    assert result["halted"] == "added_full" and len(fake.calls) == 1
    assert _added() == [*range(9001, 9000 + ADDED_CAP), second] and first not in _pool()  # 새 차례부터 훑는다
    _eval_settings(added_ids=list(range(9001, 9001 + ADDED_CAP)))
    assert _run(fake) == {"off": "added_full"}


def test_at_most_ten_checks_a_day_across_runs(grow):
    for n in range(1, 15):
        _turn(n)
    fake = _judge(default=(PASS, PASS))
    first = _run(fake)
    assert first["checked"] == evals_grow.MAX_CHECKS == len(fake.calls)
    assert _run(fake, now=_CLOCK["now"] + datetime.timedelta(minutes=15)) == {"off": "day_done"} and len(fake.calls) == 10
    tomorrow = _run(fake, now=_CLOCK["now"] + datetime.timedelta(days=1))
    assert tomorrow["checked"] == 4 and len(fake.calls) == 14


def test_a_finished_scan_is_not_repeated_the_same_day(grow):
    _turn(1)
    fake = _judge(default=(PASS, PASS))
    assert _run(fake)["checked"] == 1
    _turn(2)
    assert _run(fake, now=_CLOCK["now"] + datetime.timedelta(minutes=15)) == {"off": "day_done"} and len(fake.calls) == 1


def test_no_run_while_an_eval_is_busy(grow, monkeypatch):
    _turn(1)
    alive = {"status": evals.RUNNING, "heartbeat_at": evals._iso(_CLOCK["now"])}  # noqa: SLF001
    monkeypatch.setattr(evals, "latest_results", lambda _session: [alive])
    fake = _judge()
    assert _run(fake) == {"off": "eval_busy"} and fake.calls == []
    stale = {"status": evals.RUNNING, "heartbeat_at": evals._iso(_CLOCK["now"] - datetime.timedelta(hours=2))}  # noqa: SLF001
    monkeypatch.setattr(evals, "latest_results", lambda _session: [stale])
    assert _run(fake)["checked"] == 1


# ── 스위치 · 실패 ────────────────────────────────────────────────────────
@pytest.mark.parametrize("kwargs, why", [({"on": False}, "switch_off"), ({"loop": "off"}, "emergency_stop"),
                                         ({"draft": "off"}, "draft_off")])
def test_a_switched_off_run_does_nothing(grow, kwargs, why):
    _switch(**kwargs)
    _turn(1)
    fake = _judge()
    assert _run(fake) == {"off": why} and fake.calls == []
    assert db_session.get(SystemSetting, evals_grow.POOL_KEY) is None and _added() == []


def test_the_switch_defaults_to_off(app):
    assert st.DEFAULTS[EVAL_GROW_FIELD] is False
    assert _run(_judge()) == {"off": "switch_off"}


def test_a_failure_never_reaches_the_caller(grow, monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("합성 실패")

    monkeypatch.setattr(evals_grow, "_scan", boom)
    _turn(1)
    assert _run(_judge()) == {"error": "RuntimeError"}


# ── 사람이 정하는 함수 ───────────────────────────────────────────────────
def _pending(grow) -> int:
    row = _turn(1)
    _run(_judge({_q(1): [FAIL, PASS]}))
    assert evals_grow.pending(db_session) == [row]
    return row


def test_approve_adds_the_pending_case(grow):
    row = _pending(grow)
    assert evals_grow.approve(db_session, row, grow.admin) == {"id": row, "state": "auto"}
    db_session.commit()
    assert _added() == [row] and _pool()[row][0] == "auto" and evals_grow.pending(db_session) == []
    with pytest.raises(EvalError) as gone:
        evals_grow.approve(db_session, row, grow.admin)
    assert gone.value.code == "EVAL_GROW_GONE"


def test_approve_refuses_when_the_set_is_full(grow):
    row = _pending(grow)
    _eval_settings(added_ids=list(range(9001, 9001 + ADDED_CAP)))
    with pytest.raises(EvalError) as full:
        evals_grow.approve(db_session, row, grow.admin)
    assert full.value.code == "EVAL_ADDED_FULL" and evals_grow.pending(db_session) == [row]


def test_reject_keeps_the_id_so_it_is_not_found_again(grow):
    row = _pending(grow)
    assert evals_grow.reject(db_session, row, grow.admin)["state"] == "rejected"
    db_session.commit()
    assert _pool()[row][0] == "rejected" and _added() == []
    fake = _judge()
    _run(fake, now=_CLOCK["now"] + datetime.timedelta(days=1))
    assert fake.calls == []


def test_remove_added_takes_it_out_and_remembers(grow):
    row = _turn(1)
    _run(_judge())
    assert _added() == [row]
    evals_grow.remove_added(db_session, row, grow.admin)
    db_session.commit()
    assert _added() == [] and _pool()[row][0] == "rejected"
    with pytest.raises(EvalError) as gone:
        evals_grow.remove_added(db_session, row, grow.admin)
    assert gone.value.code == "EVAL_GROW_GONE"


def test_only_admins_may_decide(grow):
    row = _pending(grow)
    for act in (evals_grow.approve, evals_grow.reject, evals_grow.remove_added):
        with pytest.raises(EvalError) as denied:
            act(db_session, row, grow.other)
        assert denied.value.code == "EVAL_FORBIDDEN"
    assert evals_grow.pending(db_session) == [row]


# ── 후보 표 ─────────────────────────────────────────────────────────────
def test_the_pool_keeps_ids_and_codes_only(grow):
    _turn(1)
    _turn(2)
    _run(_judge({_q(1): [FAIL, PASS], _q(2): [FAIL, FAIL]}))
    stored = db_session.get(SystemSetting, evals_grow.POOL_KEY, populate_existing=True).setting_value
    assert set(stored) == {"items", "day", "checks", "done"}
    assert all(set(item) == {"id", "state", "code", "at"} for item in stored["items"])
    dumped = json.dumps(stored, ensure_ascii=False)
    assert SECRET not in dumped and REPLY not in dumped and _q(1) not in dumped
    logs = db_session.query(SecurityLog).filter(SecurityLog.action == evals_grow.AUDIT_GROW).all()
    assert len(logs) == 2 and all(log.user_id is None for log in logs)
    assert SECRET not in json.dumps([log.detail for log in logs], ensure_ascii=False) and REPLY not in json.dumps(
        [log.message for log in logs], ensure_ascii=False)


def test_the_pool_is_trimmed_to_fifty_pending_and_five_hundred_history():
    items = [{"id": n, "state": "skipped" if n % 2 else "auto", "code": "pass", "at": "t"} for n in range(1, 701)]
    items += [{"id": 1000 + n, "state": "pending", "code": "x", "at": "t"} for n in range(60)]
    kept = evals_grow._trim(items)  # noqa: SLF001
    history = [i for i in kept if i["state"] != "pending"]
    assert len(history) == evals_grow.HISTORY_CAP and history[0]["id"] == 201 and history[-1]["id"] == 700
    assert sum(1 for i in kept if i["state"] == "pending") == 60  # 대기는 자르지 않는다 — 50개가 차면 찾기를 멈춘다


def test_a_full_pending_list_stops_the_finder(grow):
    items = [{"id": 5000 + n, "state": "pending", "code": "x", "at": "t"} for n in range(evals_grow.PENDING_CAP)]
    db_session.merge(SystemSetting(setting_key=evals_grow.POOL_KEY, setting_value={"items": items}))
    db_session.commit()
    _turn(1)
    fake = _judge()
    assert _run(fake) == {"off": "pending_full"} and fake.calls == []


def test_strip_masks_removes_every_token_kind():
    assert evals_grow.strip_masks("[이름]님 [전화] [링크:abc.example] 안녕하세요 [주소]") == "님 안녕하세요"
    assert evals_grow.strip_masks(None) == ""
