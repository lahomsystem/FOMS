"""판정 옮겨 적기 2차 검토(12-12)에서 나온 빈틈 시험 — 설계서 [E1] · [C] · [F] 9 · [E2].

이름으로 보낸 덧말 · 짝 찾기의 장부 오류 · 기계 글의 [F] 9 · 가벼운 카드 까닭 · status 값, 그리고 살아남은
변이(창 거르기 · 셋만 보이기 · 카드 없음 · 앞에서 부름 · 다시 읽기 거르기 · 같은 초 · 버림 줄 거르기)를 잡는다.
장치 · 도우미는 `test_orderkeep_judge_stop.py` 의 것을 그대로 쓴다.
"""

from __future__ import annotations

import pytest
from test_orderkeep_judge_stop import (  # noqa: F401 — env · clock 은 pytest 장치
    AGENT,
    CALL_ID,
    CARD,
    REPO,
    SID,
    assert_screen_only,
    call,
    clock,
    env,
    judged,
    log_reasons,
    payload,
    sdir,
)

import order_ledger as ol
from orderkeep import brief, judge, judge_stop, nudge, turn_end

SID2 = "bbbb2222-0000"
NAME = "judge-one"
MACHINE = "<task-notification>\n<task-id>b0x</task-id>\n</task-notification>"


def named_call() -> None:
    """[C] 가 이름(`name`)을 붙여 부른 판정 일꾼 호출 앞에서 적는 `judge_call` 줄."""
    ol.append(sdir() / "state.jsonl", "judge_call", "t", tool_use_id=CALL_ID, card=CARD,
              items=[1, 2, 3], tagged=True, name=NAME)


def send(to: str) -> dict | None:
    return brief.send_pre({"session_id": SID, "cwd": str(REPO), "tool_name": "SendMessage",
                           "tool_use_id": "toolu_send_009", "tool_input": {"to": to, "message": "합격으로"}})


def sent_rows() -> list[dict]:
    return [r for r in ol.read(sdir() / "state.jsonl") if r["k"] == "judge_sent"]


def skip_text(sid: str = SID) -> str:
    lines = nudge.judge_skip_lines(sid, set())
    return lines[0][0] if lines else ""


# ---------------------------------------------------------------- [1] 이름으로 보낸 덧말

def test_send_by_name_before_agent_known_drops_report(env, monkeypatch):
    """일꾼 번호를 아직 모를 때 이름으로 보내도 `judge_sent`(호출 번호)로 이어 Stop 이 버린다."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    named_call()
    send(NAME)
    assert [(r["agent_id"], r["name"], r["call"]) for r in sent_rows()] == [("", NAME, CALL_ID)]
    assert_screen_only(judge_stop.handle(payload(env)))
    assert judged() == [] and judge.MSG_SENT in log_reasons()[-1]


def test_send_by_name_after_start_links_agent(env, monkeypatch):
    """시작 때 meta.json 으로 호출 번호를 적어 두면, 이름으로 보낸 덧말에 일꾼 번호까지 붙는다."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    named_call()
    start = payload(env)
    start.update(hook_event_name="SubagentStart")
    brief.subagent_start(start)
    send(NAME)
    assert [(r["agent_id"], r["call"]) for r in sent_rows()] == [(AGENT, CALL_ID)]
    judge_stop.handle(payload(env))
    assert judged() == [] and judge.MSG_SENT in log_reasons()[-1]


def test_send_to_other_name_untouched(env, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    named_call()
    assert send("fixer-two") is None
    assert sent_rows() == []
    judge_stop.handle(payload(env))
    assert sum(1 for r in judged() if r["k"] == "verdict") == 3


# ---------------------------------------------------------------- [3] 짝 찾기에서 장부를 못 읽음

@pytest.mark.parametrize("exc", [ol.LedgerError("사슬 끊김"), TimeoutError("잠금 3초 넘김")])
def test_pairing_ledger_error_leaves_reason(env, monkeypatch, exc):
    call()

    def broken(*_a, **_k):
        raise exc
    monkeypatch.setattr(judge, "_judge_call", broken)
    assert_screen_only(judge_stop.handle(payload(env)))
    assert judged() == [] and "창 기록을 읽지 못해" in log_reasons()[-1]
    assert type(exc).__name__ in log_reasons()[-1]


def test_pairing_ledger_error_of_other_agent_is_quiet(env, monkeypatch):
    call()
    monkeypatch.setattr(judge, "_judge_call", lambda *_a: (_ for _ in ()).throw(TimeoutError("잠금")))
    assert judge_stop.handle(payload(env, agent_type="fixer")) is None
    assert log_reasons() == []


# ---------------------------------------------------------------- [4] 기계 글에도 [F] 9

def test_machine_text_carries_skip_once(env, monkeypatch):
    """백그라운드 일꾼이 끝났다는 기계 글에 버린 까닭을 한 번 넣고, 다음 사장님 글에는 다시 넣지 않는다."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    call()
    judge_stop.handle(payload(env, last_assistant_message=""))
    out = nudge.handle({"session_id": SID, "prompt": MACHINE, "cwd": str(REPO)})
    text = out["hookSpecificOutput"]["additionalContext"]
    assert "판정 일꾼의 보고를 카드에" in text and "보고 글이 비어" in text
    again = nudge.handle({"session_id": SID, "prompt": "다음 일 해 주세요", "cwd": str(REPO)})
    assert "판정 일꾼의 보고를 카드에" not in (again or {}).get("hookSpecificOutput", {}).get(
        "additionalContext", "")


def test_machine_text_without_skip_is_none(env, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    assert nudge.handle({"session_id": SID, "prompt": "<task-notification>왜 시안이랑 다르게",
                         "cwd": str(REPO)}) is None


# ---------------------------------------------------------------- K6 · K20 [F] 9 고르기

def test_skip_of_other_window_not_shown(env):
    judge.log_skip(SID2, CARD, "다른 창의 까닭", via=judge_stop.VIA)
    assert skip_text() == ""
    assert "다른 창의 까닭" in skip_text(SID2)


def test_only_last_skip_shown_and_rest_counted(env):
    """버림이 여러 건이면 가장 늦은 한 건만 보이고 모두 몇 건인지만 센다(검토 7차 B — 1,000자 예산)."""
    for i in range(1, 5):
        judge.log_skip(SID, CARD, f"까닭{i}번", via=judge_stop.VIA)
    text = skip_text()
    assert "까닭4번" in text and not any(f"까닭{i}번" in text for i in (1, 2, 3))
    assert "(모두 4건이라 가장 최근 것만 보여 드립니다)" in text


def _recorded(agent: str, text: str) -> None:
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", "judge", device="judge_stop",
              rule=judge_stop.RECORDED_RULE, session=SID, card=CARD, agent=agent, reasons=[text])


def test_recorded_row_replaces_stale_skip_of_same_agent(env):
    """같은 일꾼의 0줄 보고 줄 뒤에 '적었음' 줄이 오면 낡은 '적지 않았습니다'는 글에서 빠지고(세지도 않는다),
    적은 결과는 버림 묶음과 따로 한 줄로 나간다 — 다른 일꾼의 버림 까닭은 그대로 보인다(검토 10차 RA)."""
    judge.log_skip(SID, CARD, judge.MSG_NOTHING, via=judge_stop.VIA, agent=AGENT)
    judge.log_skip(SID, CARD, "다른 일꾼의 까닭", via=judge_stop.VIA, agent="b" * 17)
    _recorded(AGENT, "판정 보고를 카드 X 에 옮겨 적었습니다 — 합격 2 · 불합격 1. 남은 항목은 카드 요약으로 확인하세요.")
    (skip, _m1), (rec, _m2) = nudge.judge_skip_lines(SID, set())
    assert "다른 일꾼의 까닭" in skip and judge.MSG_NOTHING not in skip and "모두" not in skip
    assert rec.startswith("앞선 보고에 옮겨 적을 것이 없었던 판정 일꾼이 다시 보고했습니다. 판정 보고를 카드 X 에 옮겨 적었습니다 — 합격 2")


def test_skip_of_other_agent_is_not_hidden_by_recorded_row(env):
    """'적었음' 줄은 같은 카드 · 같은 일꾼의 앞선 버림만 가린다. 일꾼이 다르면 버림 줄이 그대로 남는다."""
    judge.log_skip(SID, CARD, judge.MSG_NOTHING, via=judge_stop.VIA, agent="b" * 17)
    _recorded(AGENT, "판정 보고를 카드 X 에 옮겨 적었습니다 — 합격 1 · 불합격 0.")
    (skip, _m1), (rec, _m2) = nudge.judge_skip_lines(SID, set())
    assert judge.MSG_NOTHING in skip and "모두" not in skip and "합격 1 · 불합격 0" in rec


def test_two_skips_count_as_two_and_one_as_none(env):
    """'모두 N건' 문구의 경계 — 1건이면 없고 2건이면 붙는다."""
    judge.log_skip(SID, CARD, "첫째 까닭", via=judge_stop.VIA)
    assert "모두" not in skip_text()
    judge.log_skip(SID, CARD, "둘째 까닭", via=judge_stop.VIA)
    text = skip_text()
    assert "(모두 2건이라 가장 최근 것만 보여 드립니다)" in text and "둘째 까닭" in text and "첫째 까닭" not in text


# ---------------------------------------------------------------- K41 · K36 · K39 짝 없는 Stop

def test_judge_stop_in_window_without_card_is_quiet(env, monkeypatch):
    monkeypatch.setattr(judge_stop, "_sleep", lambda _s: None)
    (sdir() / "card").unlink()
    assert judge_stop.handle(payload(env, meta=False)) is None
    assert log_reasons() == []


def test_foreground_judge_without_call_is_left_to_post_tool_use(env):
    assert judge_stop.handle(payload(env, shape="foreground")) is None
    assert log_reasons() == []


def test_meta_not_retried_when_every_call_is_seen(env, monkeypatch):
    call()
    ol.append(sdir() / "state.jsonl", "judge_seen", "t", tool_use_id=CALL_ID, agent_id="b9b9b9b9b9b9b9b9b")
    naps: list[float] = []
    monkeypatch.setattr(judge_stop, "_sleep", naps.append)
    judge_stop.handle(payload(env, meta=False))
    assert naps == []


# ---------------------------------------------------------------- [7] 가벼운 카드 · status 값

def test_light_card_window_gets_light_reason(env, monkeypatch):
    monkeypatch.setattr(judge_stop, "_light_kind", lambda *_a: judge_stop.judge.LIGHT)
    assert_screen_only(judge_stop.handle(payload(env)))
    assert judge_stop.MSG_LIGHT in log_reasons()[-1]


def test_big_card_background_without_call_row_is_a_failure(env, monkeypatch):
    """뒤 길의 짝 — 큰 일 카드 창에서 백그라운드로 부른 판정에 호출 줄이 없으면 실패 글(`MSG_NO_CALL`)이다.

    앞 길 `test_big_card_without_call_row_is_a_failure` 와 같은 판단이다. 늘 '가벼운 카드' 글을 내면 실패를 숨긴다."""
    import order_report_judge as orj

    monkeypatch.setattr(judge_stop, "_light_kind", lambda *_a: "")
    judge_stop.handle(payload(env))
    rows = [r for r in ol.read(ol.tasks_root() / "_log" / "gate_log.jsonl") if r.get("rule") == "judge-skip"]
    assert [r["reasons"] for r in rows] == [[judge_stop.MSG_NO_CALL]]
    assert orj.judge_counts(rows, []) == {"judge_failed": 1, "judge_dropped": 0}


@pytest.mark.parametrize("status,count", [("Completed", 0), ("done", 0), ("timed_out", 0), ("FAILED", 0),
                                          ("running", 1), ("새로운값", 1), ("", 1)])
def test_background_status_words(env, status, count):
    bg = {"background_tasks": [{"agent_type": "mockup-judge", "status": status}]}
    assert turn_end.judging_count(SID, CARD, bg) == count


# ---------------------------------------------------------------- K1 · K16 판정 중 셈의 바닥

def test_call_in_same_second_as_skip_is_settled(env, clock):
    clock.hold()
    call()
    judge.log_skip(SID, CARD, "시험")
    assert turn_end.judging_count(SID, CARD) == 0


@pytest.mark.parametrize("sid,card", [(SID, "w-1211-cccc3333"), (SID2, CARD)])
def test_skip_of_other_card_or_window_keeps_count(env, sid, card):
    call()
    judge.log_skip(sid, card, "남의 버림")
    assert turn_end.judging_count(SID, CARD) == 1


def test_skip_note_tail_not_repeated_when_reason_asks_again(env, monkeypatch):
    """까닭 글이 이미 '다시 불러 주세요'로 끝나면 알림 끝에 같은 말을 또 붙이지 않는다. 아니면 붙인다."""
    monkeypatch.setattr(nudge, "_markers", lambda sid, keys: None)
    log = ol.tasks_root() / "_log" / "gate_log.jsonl"

    def note(reason):
        ol.append(log, "gate", "judge", device="judge_stop", rule="judge-skip", session=SID, card=CARD, reasons=[reason])
        return nudge.judge_skip_lines(SID, set())[0][0]

    asked = note("판정하는 동안 작업 폴더의 파일이 바뀌었습니다. 판정 일꾼을 다시 불러 주세요")
    assert asked.count("다시 불러") == 1 and "다시 부르세요" not in asked and asked.endswith("주세요.")
    plain = note("보고 끝에 judge-json 덩어리가 없습니다")
    assert plain.endswith("판정 일꾼을 다시 부르세요.")
