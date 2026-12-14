"""가벼운 카드 창에서 판정 일꾼을 앞에서(끝날 때까지 기다리는 방식으로) 불렀을 때 — 7차 검토 1.

`brief.py` 는 큰 일 카드에서만 호출 줄을 적으므로 가벼운 카드 창의 판정 보고는 짝이 없는 것이 정상이다. 앞 길
(`judge.handle`)도 뒤 길(`judge_stop`)과 같은 판단(`judge.is_light`)으로 '가벼운 카드' 글을 남겨, 기간 보고가 이것을
'적으려다 실패'로 세지 않게 한다. 큰 일 카드에서 호출 줄이 없을 때만 실패 글(`MSG_NO_CALL`)이다.
"""
from __future__ import annotations

from test_orderkeep_judge_stop import AGENT, CARD, SID, clock, env, sdir  # noqa: F401 — env · clock 은 pytest 장치

import order_ledger as ol
import order_report_judge as orj
from orderkeep import brief, judge, judge_stop

CALL = "toolu_light1"


def _skips() -> list[dict]:
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return [r for r in (ol.read(path) if path.is_file() else []) if r.get("rule") == "judge-skip"]


def _front(env, monkeypatch, big: bool) -> dict:
    """판정 일꾼을 앞에서 부르고(PreToolUse) 끝난 보고(PostToolUse)를 넘긴다."""
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: big)
    if not big:  # 큰 일 카드면 호출 줄을 적었어야 한다 — 여기서는 그 줄이 빠진 경우를 본다
        brief.agent_pre({"hook_event_name": "PreToolUse", "tool_name": "Agent", "session_id": SID,
                         "tool_use_id": CALL, "cwd": str(env),
                         "tool_input": {"subagent_type": "mockup-judge", "prompt": f"[카드 {CARD} 전부]"}})
    state = sdir() / "state.jsonl"
    assert not [r for r in (ol.read(state) if state.is_file() else []) if r.get("k") == "judge_call"]
    return judge.handle({"hook_event_name": "PostToolUse", "tool_name": "Agent", "session_id": SID,
                         "tool_use_id": CALL, "cwd": str(env),
                         "tool_response": {"status": "completed", "agentType": "mockup-judge", "agentId": AGENT,
                                           "content": [{"type": "text", "text": "보고"}]}})


def test_light_card_front_call_is_a_designed_drop(env, monkeypatch):
    out = _front(env, monkeypatch, big=False)
    rows = _skips()
    assert [r["reasons"] for r in rows] == [[judge.MSG_LIGHT]]
    assert judge_stop.MSG_LIGHT == judge.MSG_LIGHT and judge_stop._is_light is judge.is_light
    text = out["hookSpecificOutput"]["additionalContext"]
    assert text == f"판정 보고를 카드 {CARD} 에 옮겨 적지 않았습니다 — {judge.MSG_LIGHT}."  # 다시 부르라는 꼬리 없음
    assert orj.judge_counts(rows, []) == {"judge_failed": 0, "judge_dropped": 1}


def test_big_card_without_call_row_is_a_failure(env, monkeypatch):
    _front(env, monkeypatch, big=True)
    rows = _skips()
    assert [r["reasons"] for r in rows] == [[judge.MSG_NO_CALL]]
    assert orj.judge_counts(rows, []) == {"judge_failed": 1, "judge_dropped": 0}


def test_unreadable_card_keeps_no_call_reason(env, monkeypatch):
    """카드를 못 읽으면 가볍다고 단정하지 않는다 — 원래 까닭(실패)을 남긴다."""
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
    assert judge.is_light({"cwd": str(env)}, CARD) is False
