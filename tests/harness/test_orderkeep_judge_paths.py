"""판정 옮겨 적기의 두 길(SubagentStop · PostToolUse)이 함께 쓰는 관문 시험 — 설계서 [E1] · [C] · [F] · [E2].

덧말 뒤 보고 · 장부 오류 · 다른 호출 번호로 다시 들이밈 · meta.json 다시 읽기 · 판정 중 커밋 · 판정 중 셈 ·
버린 까닭 알리기, 그리고 변이(같은 초 · 주장 줄 · shell 줄 · 카드 범위 · PostToolUse 표시 · 첫 judge_call)를
잡는 시험이다. 장치 · 도우미는 `test_orderkeep_judge_stop.py` 의 것을 그대로 쓴다(파일이 500줄을 넘지 않게).
"""

from __future__ import annotations

import json

import pytest
from test_orderkeep_judge_stop import (  # noqa: F401 — env · clock 은 pytest 장치
    AGENT,
    CALL_ID,
    CARD,
    FIX,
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
    seen,
)

import order_ledger as ol
from orderkeep import judge, judge_stop, nudge, turn_end

CALL_ID2 = "toolu_judge_002"
SID2 = "bbbb2222-0000"


def verdicts() -> list[dict]:
    return [r for r in judged() if r["k"] == "verdict"]


def post(tool_use_id: str = CALL_ID, text: str | None = None) -> dict:
    """PostToolUse(bypass 모양) 입력. `text` 를 주면 보고 글을 바꾼다."""
    out = json.loads((FIX / "judge_bypass.json").read_text(encoding="utf-8"))
    out["tool_use_id"] = tool_use_id
    if text is not None:
        out["tool_response"]["content"] = [{"type": "text", "text": text}]
    return out


def edit_row(kind: str = "edit", sid: str = SID) -> None:
    ol.append(ol.tasks_root() / "_sessions" / sid / "edits.jsonl", kind, "t", path="templates/a.html",
              root="C:/DEV/FOMS", tool="Edit", agent_type=None, sha="s1", existed=True, tool_use_id="tu")


# ---------------------------------------------------------------- [1] 덧말 뒤 보고

def test_report_after_send_dropped_on_stop(env):
    call()
    ol.append(sdir() / "state.jsonl", "judge_sent", "t", agent_id=AGENT, tool_use_id="toolu_send")
    assert_screen_only(judge_stop.handle(payload(env)))
    assert judged() == [] and judge.MSG_SENT in log_reasons()[-1]


def test_report_after_send_dropped_on_post_tool_use(env):
    call()
    ol.append(sdir() / "state.jsonl", "judge_sent", "t", agent_id=AGENT, tool_use_id="toolu_send")
    judge.handle(post())
    assert judged() == [] and judge.MSG_SENT in log_reasons()[-1]


# ---------------------------------------------------------------- [3] 장부 오류

@pytest.mark.parametrize("ledger", ["events.jsonl", "state.jsonl"])
@pytest.mark.parametrize("exc", [TimeoutError("잠금 3초 넘김"), OSError("쓰기 실패")])
def test_ledger_error_leaves_reason(env, monkeypatch, ledger, exc):
    """잠금 시간 넘김 · 쓰기 실패도 사슬 깨짐처럼 까닭을 남기고 버린다(흔적 없이 사라지지 않는다)."""
    real = ol.append_planned

    def broken(path, by, plan):
        if path.name == ledger:
            raise exc
        return real(path, by, plan)

    call()
    monkeypatch.setattr(ol, "append_planned", broken)
    assert_screen_only(judge_stop.handle(payload(env)))
    assert judged() == []
    assert "읽거나 쓰지 못했습니다" in log_reasons()[-1] and type(exc).__name__ in log_reasons()[-1]


# ---------------------------------------------------------------- [4] · M5 두 길이 같은 표시를 씀

def test_post_tool_use_with_other_call_after_dropped_stop(env):
    """첫 Stop 이 버려진 뒤 같은 일꾼의 보고를 다른 호출 번호로 PostToolUse 에 보내도 적지 않는다."""
    call()
    judge_stop.handle(payload(env, last_assistant_message="합격입니다."))
    ol.append(sdir() / "state.jsonl", "judge_call", "t", tool_use_id=CALL_ID2, card=CARD,
              items=[1, 2, 3], tagged=True)
    judge.handle(post(CALL_ID2))
    assert judged() == [] and judge.MSG_SECOND in log_reasons()[-1]


def test_post_tool_use_leaves_seen_so_later_stop_is_dropped(env):
    """PostToolUse 가 보고를 버려도 `judge_seen` 을 남긴다 — 뒤따르는 Stop 의 멀쩡한 보고는 적지 않는다."""
    call()
    judge.handle(post(text="합격입니다."))
    assert [(r["tool_use_id"], r["agent_id"]) for r in seen()] == [(CALL_ID, AGENT)]
    judge_stop.handle(payload(env))
    assert judged() == [] and judge.MSG_SECOND in log_reasons()[-1]


# ---------------------------------------------------------------- [5] meta.json 다시 읽기

def test_meta_written_late_is_read_again(env, monkeypatch):
    """판정 일꾼인데 meta.json 이 아직 없으면 0.2초 간격으로 다시 읽어, 두 번째에 생기면 적는다."""
    call()
    p = payload(env, meta=False)
    naps = []

    def nap(sec):
        naps.append(sec)
        if len(naps) == 2:
            payload(env)  # 이제 meta.json 이 생긴다
    monkeypatch.setattr(judge_stop, "_sleep", nap)
    assert_screen_only(judge_stop.handle(p))
    assert naps == [judge_stop.META_GAP] * 2 and len(verdicts()) == 3


def test_half_written_meta_is_read_again(env, monkeypatch):
    call()
    p = payload(env)
    meta = sdir().parent.parent.parent / "proj" / SID / "subagents" / f"agent-{AGENT}.meta.json"
    good = meta.read_text(encoding="utf-8")
    meta.write_text(good[:15], encoding="utf-8")
    monkeypatch.setattr(judge_stop, "_sleep", lambda sec: meta.write_text(good, encoding="utf-8"))
    judge_stop.handle(p)
    assert len(verdicts()) == 3


def test_missing_meta_of_judge_leaves_reason_and_clears_judging(env, monkeypatch):
    """세 번 다시 읽어도 없으면 '짝을 못 찾음'을 남긴다 — 턴 끝의 '판정 중'도 지워진다."""
    call()
    naps = []
    monkeypatch.setattr(judge_stop, "_sleep", naps.append)
    assert turn_end.judging_count(SID, CARD) == 1
    assert_screen_only(judge_stop.handle(payload(env, meta=False)))
    assert len(naps) == judge_stop.META_RETRIES
    assert judge_stop.MSG_NO_PAIR in log_reasons()[-1]
    assert turn_end.judging_count(SID, CARD) == 0


def test_missing_meta_of_other_agent_is_not_retried(env, monkeypatch):
    naps = []
    monkeypatch.setattr(judge_stop, "_sleep", naps.append)
    call()
    assert judge_stop.handle(payload(env, agent_type="fixer", meta=False)) is None
    assert naps == [] and log_reasons() == []


# ---------------------------------------------------------------- [6] · M3 판정 중 커밋 · 셸 고침

def test_commit_only_during_judging_is_written(env):
    call()
    edit_row("shell-commit")
    judge_stop.handle(payload(env))
    assert len(verdicts()) == 3


def test_shell_edit_during_judging_not_written(env):
    call()
    edit_row("shell")
    judge_stop.handle(payload(env))
    assert judged() == [] and judge.MSG_CHANGED in log_reasons()[-1]


def test_async_message_says_do_not_edit():
    assert "판정이 끝날 때까지는 파일을 고치지 마세요" in judge.MSG_ASYNC


# ---------------------------------------------------------------- M1 · M2 같은 초 · 주장 줄

def test_edit_in_same_second_as_call_not_written(env, clock):
    clock.hold()
    call()
    edit_row()
    judge_stop.handle(payload(env))
    assert judged() == [] and judge.MSG_CHANGED in log_reasons()[-1]


@pytest.mark.parametrize("kind,fields", [
    ("no-mockup", {"reason": "시안 없음"}),
    ("small", {"file": "templates/b.html", "reason": "작은 창"}),
    ("already", {"claim": "이미 있음", "evidence": "a.py:1", "for": [1]}),
])
def test_claim_in_same_second_as_call_not_written(env, clock, kind, fields):
    clock.hold()
    call()
    ol.append(ol.tasks_root() / CARD / "events.jsonl", kind, "t", **fields)
    judge_stop.handle(payload(env))
    assert judged() == [] and judge.CLAIM_WORDS[kind] in log_reasons()[-1]


# ---------------------------------------------------------------- M4 · M7 카드 범위 · 마지막 judge_call

def test_edit_outside_card_range_of_other_window_is_fine(env):
    """판정 중에 붙은 둘째 창의, 카드에 붙기 전 줄(범위 밖)은 '판정 중 고침'이 아니다."""
    call()
    edit_row(sid=SID2)
    edit_row(sid=SID2)
    ol.append(ol.tasks_root() / CARD / "events.jsonl", "attached", "t", session=SID2,
              starts={"owner": 1, "edits": 3, "state": 1})
    judge_stop.handle(payload(env))
    assert len(verdicts()) == 3


def test_last_judge_call_of_same_id_is_used(env):
    call(tagged=False)
    call(tagged=True)
    judge_stop.handle(payload(env))
    assert len(verdicts()) == 3


# ---------------------------------------------------------------- [2] 판정 중 셈

def task(agent_type: str, status: str = "running") -> dict:
    return {"id": "x", "type": "local_agent", "status": status, "description": "d", "agent_type": agent_type}


def test_judging_counts_background_tasks_first(env):
    call()
    bg = {"background_tasks": [task("mockup-judge"), task("fixer"), task("mockup-judge", "completed")]}
    assert turn_end.judging_count(SID, CARD, bg) == 1
    assert turn_end.judging_count(SID, CARD, {"background_tasks": []}) == 0
    assert turn_end.judging_count(SID, CARD, {}) == 1


def test_judging_ledger_drops_old_calls(env, clock):
    call()
    clock.jump(minutes=31)
    assert turn_end.judging_count(SID, CARD) == 0
    ol.append(sdir() / "state.jsonl", "judge_call", "t", tool_use_id=CALL_ID2, card=CARD, items=[1], tagged=True)
    assert turn_end.judging_count(SID, CARD) == 1


def test_judging_ledger_drops_calls_before_newer_verdict_or_skip(env, clock):
    call()
    judge.log_skip(SID, CARD, "시험")
    assert turn_end.judging_count(SID, CARD) == 0
    ol.append(sdir() / "state.jsonl", "judge_call", "t", tool_use_id=CALL_ID2, card=CARD, items=[1], tagged=True)
    assert turn_end.judging_count(SID, CARD) == 1
    clock.hold()
    # 다른 창 일꾼(z)이 같은 카드에 적은 판정은 이 창의 판정 중 셈을 지우지 않는다(3차 검토).
    ol.append(ol.tasks_root() / CARD / "events.jsonl", "verdict", "t", item=1, result="pass", agent="z")
    assert turn_end.judging_count(SID, CARD) == 1
    ol.append(sdir() / "state.jsonl", "judge_agent", "t", agent_id="y", tool_use_id=CALL_ID2)
    ol.append(ol.tasks_root() / CARD / "events.jsonl", "verdict", "t", item=1, result="pass", agent="y")
    assert turn_end.judging_count(SID, CARD) == 0


def test_turn_end_passes_stop_payload(env, monkeypatch):
    """턴 끝 훅은 Stop 입력을 넘겨 `background_tasks` 로 센다."""
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    ol.append(sdir() / "edits.jsonl", "edit", "t", path="docs/design/mockups/a.html", root="C:/DEV/FOMS",
              tool="Write", agent_type=None, sha="s1", existed=False, tool_use_id="tu")
    out = turn_end.handle({"session_id": SID, "cwd": str(REPO), "background_tasks": [task("mockup-judge")]})
    assert "판정 중 1명" in out["systemMessage"]


# ---------------------------------------------------------------- [7] 버린 까닭을 총괄에게 한 번

def test_stop_skip_reaches_lead_once(env, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    call()
    judge_stop.handle(payload(env, last_assistant_message=""))
    judge.handle(post(CALL_ID2))  # PostToolUse 길의 버림은 그 자리에서 이미 총괄에게 갔다
    ask = {"session_id": SID, "prompt": "다음 일 해 주세요", "cwd": str(REPO)}
    text = nudge.handle(ask)["hookSpecificOutput"]["additionalContext"]
    assert text.count("판정 일꾼의 보고를 카드에") == 1 and "보고 글이 비어" in text
    assert "어느 판정 호출의 것인지" not in text
    again = (nudge.handle(ask) or {}).get("hookSpecificOutput", {}).get("additionalContext", "")
    assert "판정 일꾼의 보고를 카드에" not in again
