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
    assert judge_stop.MSG_LIGHT == judge.MSG_LIGHT and judge_stop._light_kind is judge.light_kind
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


# ---------------------------------------------------------------- 8차 검토 4 — 부를 때 가벼웠다가 도는 사이 큰 일이 됨

def _call_light(env, monkeypatch, call_id: str) -> None:
    """가벼운 카드 창에서 판정 일꾼을 부른다(PreToolUse) — 호출 줄 대신 `judge_light` 줄만 남는다."""
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: False)
    brief.agent_pre({"hook_event_name": "PreToolUse", "tool_name": "Agent", "session_id": SID,
                     "tool_use_id": call_id, "cwd": str(env),
                     "tool_input": {"subagent_type": "mockup-judge", "prompt": f"[카드 {CARD} 전부]"}})


def _state_rows(kind: str) -> list[dict]:
    state = sdir() / "state.jsonl"
    return [r for r in (ol.read(state) if state.is_file() else []) if r.get("k") == kind]


def test_light_call_row_keeps_time_call_id_and_card(env, monkeypatch):
    _call_light(env, monkeypatch, CALL)
    rows = _state_rows("judge_light")
    assert [(r["tool_use_id"], r["card"]) for r in rows] == [(CALL, CARD)] and rows[0]["t"]
    assert not _state_rows("judge_call")


def test_front_call_light_then_big_is_dropped_by_rule(env, monkeypatch):
    """앞에서 부름: 부를 때 가벼웠고 도는 사이 큰 일이 됐다 — 실패로 세지 않고, '큰 일 카드가 아니라서'가 아니라
    '도는 사이 큰 일이 됨' 글로 버린다(지금은 큰 일 카드라 다시 부르면 적힌다)."""
    _call_light(env, monkeypatch, CALL)
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: True)
    judge.handle({"hook_event_name": "PostToolUse", "tool_name": "Agent", "session_id": SID,
                  "tool_use_id": CALL, "cwd": str(env),
                  "tool_response": {"status": "completed", "agentType": "mockup-judge", "agentId": AGENT,
                                    "content": [{"type": "text", "text": "보고"}]}})
    rows = _skips()
    assert [r["reasons"] for r in rows] == [[judge.MSG_TURNED_BIG]] and judge.MSG_TURNED_BIG != judge.MSG_LIGHT
    assert orj.judge_counts(rows, []) == {"judge_failed": 0, "judge_dropped": 1}


def test_background_call_light_then_big_is_dropped_by_rule(env, monkeypatch):
    """백그라운드로 부름: 끝날 때(SubagentStop) meta 의 호출 번호로 `judge_light` 줄을 찾아 같은 글로 버린다."""
    from orderkeep import nudge
    from test_orderkeep_judge_stop import CALL_ID, payload

    _call_light(env, monkeypatch, CALL_ID)
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: True)
    judge_stop.handle(payload(env))
    rows = _skips()
    assert [r["reasons"] for r in rows] == [[judge_stop.MSG_TURNED_BIG]]
    assert judge_stop.MSG_TURNED_BIG == judge.MSG_TURNED_BIG
    assert orj.judge_counts(rows, []) == {"judge_failed": 0, "judge_dropped": 1}
    (lead, _mark), = nudge.judge_skip_lines(SID, set())  # 다시 부르라는 말은 한 번만(까닭 글이 이미 말한다)
    assert lead.count("다시 불러") == 1 and "다시 부르세요" not in lead


def test_big_from_start_without_call_row_is_still_a_failure(env, monkeypatch):
    """처음부터 큰 일 카드면 예전대로다 — 다른 호출 번호의 `judge_light` 줄은 이 보고를 버림으로 바꾸지 않는다."""
    from test_orderkeep_judge_stop import CALL_ID, payload

    _call_light(env, monkeypatch, "toolu_other_light")
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: True)
    judge_stop.handle(payload(env))
    rows = _skips()
    assert [r["reasons"] for r in rows] == [[judge.MSG_NO_CALL]]
    assert orj.judge_counts(rows, []) == {"judge_failed": 1, "judge_dropped": 0}
    assert not judge.is_light({"session_id": SID, "cwd": str(env)}, CARD, CALL_ID)


def test_light_row_of_other_card_is_not_this_cards_mark(env, monkeypatch):
    """호출 번호는 같은데 카드가 다른 `judge_light` 줄은 이 카드의 표시가 아니다 — 가벼운 카드에서 백그라운드로 부른
    뒤 창의 카드가 다른 큰 일 카드로 바뀐 것이니, 실패가 아니라 '부른 뒤 카드가 바뀜' 글로 버린다(10차 검토 5)."""
    from orderkeep import nudge
    from test_orderkeep_judge_stop import CALL_ID, payload

    ol.append(sdir() / "state.jsonl", "judge_light", brief.DEVICE, tool_use_id=CALL_ID, card="w-1211-other000")
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: True)
    judge_stop.handle(payload(env))
    rows = _skips()
    assert [r["reasons"] for r in rows] == [[judge.MSG_CARD_CHANGED]]
    assert judge_stop.MSG_CARD_CHANGED == judge.MSG_CARD_CHANGED not in (judge.MSG_LIGHT, judge.MSG_TURNED_BIG)
    assert orj.judge_counts(rows, []) == {"judge_failed": 0, "judge_dropped": 1}
    assert judge.light_kind({"session_id": SID, "cwd": str(env)}, CARD, CALL_ID) == judge.CARD_CHANGED
    assert not judge.light_kind({"session_id": SID, "cwd": str(env)}, CARD, "toolu_someone_else")  # 번호가 다르면 실패
    (lead, _mark), = nudge.judge_skip_lines(SID, set())  # 다시 부르라는 말은 한 번만
    assert lead.count("다시 불러") == 1 and "다시 부르세요" not in lead


def test_light_row_without_card_does_not_drop_a_failure(env, monkeypatch):
    """카드 칸이 빈 `judge_light` 줄은 표시로 보지 않는다 — 호출 번호만 맞춘 빈 줄로 큰 카드의 실패를 버리지 못한다."""
    from test_orderkeep_judge_stop import CALL_ID
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: True)
    ol.append(sdir() / "state.jsonl", "judge_light", brief.DEVICE, tool_use_id=CALL_ID, card="")
    assert not judge.light_kind({"session_id": SID, "cwd": str(env)}, CARD, CALL_ID)


def test_front_call_then_card_changed_is_dropped_by_rule(env, monkeypatch):
    """앞에서 불러도 같다 — 가벼운 카드 A 에서 부르고 창의 카드가 큰 일 카드 B 로 바뀌면 '카드가 바뀜' 글로 버린다."""
    other = "w-1211-other000"
    ol.append(sdir() / "state.jsonl", "judge_light", brief.DEVICE, tool_use_id=CALL, card=other)
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: True)
    judge.handle({"hook_event_name": "PostToolUse", "tool_name": "Agent", "session_id": SID,
                  "tool_use_id": CALL, "cwd": str(env),
                  "tool_response": {"status": "completed", "agentType": "mockup-judge", "agentId": AGENT,
                                    "content": [{"type": "text", "text": "보고"}]}})
    rows = _skips()
    assert [r["reasons"] for r in rows] == [[judge.MSG_CARD_CHANGED]]
    assert orj.judge_counts(rows, []) == {"judge_failed": 0, "judge_dropped": 1}


def test_card_changed_to_light_card_says_light(env, monkeypatch):
    """바뀐 지금 카드가 가벼우면 다시 불러도 안 적히니 '카드가 바뀜'이 아니라 '가벼운 카드' 글이다."""
    from test_orderkeep_judge_stop import CALL_ID

    ol.append(sdir() / "state.jsonl", "judge_light", brief.DEVICE, tool_use_id=CALL_ID, card="w-1211-other000")
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: False)
    assert judge.light_kind({"session_id": SID, "cwd": str(env)}, CARD, CALL_ID) == judge.LIGHT


def test_big_card_judge_call_writes_no_light_row(env, monkeypatch):
    """큰 일 카드 창에서 판정 일꾼을 부르면 호출 줄만 적고 `judge_light` 줄은 적지 않는다(`agent_pre` 의 elif)."""
    monkeypatch.setattr(brief.tcs, "is_big", lambda *a, **k: True)
    brief.agent_pre({"hook_event_name": "PreToolUse", "tool_name": "Agent", "session_id": SID,
                     "tool_use_id": CALL, "cwd": str(env),
                     "tool_input": {"subagent_type": "mockup-judge", "prompt": "판정해 주세요"}})
    assert [r["tool_use_id"] for r in _state_rows("judge_call")] == [CALL]
    assert not _state_rows("judge_light")
