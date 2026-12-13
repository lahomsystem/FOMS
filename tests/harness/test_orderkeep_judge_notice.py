"""판정 알림 10차 검토(12-13) 시험 — 설계서 [E1] · [F] 9.

다시 보고 적힘 줄(`judge-recorded`)은 버림 묶음과 따로 한 줄로 한 번 나가고, 같은 일꾼의 낡은 버림만 가린다.
버림 줄에는 일꾼 번호가 남고, 장부를 못 쓴 고장 글은 어느 줄을 못 썼는지 가른다.
장치 · 도우미는 `test_orderkeep_judge_stop.py` 의 것을 그대로 쓴다.
"""

from __future__ import annotations

from test_orderkeep_judge_stop import (  # noqa: F401 — env · clock 은 pytest 장치
    AGENT,
    CARD,
    SID,
    _empty_report,
    call,
    clock,
    env,
    payload,
)

import order_ledger as ol
from orderkeep import judge, judge_stop, nudge

OTHER = "b" * 17
OTHER_WHY = "보고 글에 judge-json 덩어리가 없습니다"
DONE = f"판정 보고를 카드 {CARD} 에 옮겨 적었습니다 — 합격 2 · 불합격 1. 남은 항목은 카드 요약으로 확인하세요."
MACHINE = "<task-notification>\n<task-id>b0x</task-id>\n</task-notification>"


def skip(why: str = judge.MSG_NOTHING, agent: str = AGENT) -> None:
    judge.log_skip(SID, CARD, why, via=judge_stop.VIA, agent=agent)


def recorded(agent: str = AGENT, text: str = DONE) -> None:
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", "judge", device="judge_stop",
              rule=judge_stop.RECORDED_RULE, session=SID, card=CARD, agent=agent, reasons=[text])


def notice() -> list[str]:
    """기계 글 한 번 — 나간 알림 줄들(표시도 적는다)."""
    out = nudge.handle({"hook_event_name": "UserPromptSubmit", "session_id": SID, "prompt": MACHINE})
    return out["hookSpecificOutput"]["additionalContext"].split("\n") if out else []


def gate_rows() -> list[dict]:
    return ol.read(ol.tasks_root() / "_log" / "gate_log.jsonl")


def test_recorded_rule_matches_judge_stop():
    assert nudge.RECORDED_RULE == judge_stop.RECORDED_RULE


def test_ra_other_agents_skip_stays_and_recorded_goes_alone(env):
    """다른 일꾼의 버림 · 같은 일꾼의 0줄 버림 · 다시 보고 적힘 — 다른 일꾼의 까닭이 보이고, 적힌 결과는 따로 한 줄."""
    skip(OTHER_WHY, agent="")
    skip()
    recorded()
    first, second = notice()
    assert OTHER_WHY in first and judge.MSG_NOTHING not in first and "모두" not in first
    assert second == "앞선 보고에 옮겨 적을 것이 없었던 판정 일꾼이 다시 보고했습니다. " + DONE
    assert notice() == []  # 가려진 낡은 줄에도 표시가 적혀 다음 글 때 다시 나가지 않는다


def test_rb_skip_then_recorded_and_new_skip(env):
    """버림이 먼저 알려진 뒤 다시 보고 적힘과 새 버림이 오면 — 둘 다 일어난 차례대로 나가고, '모두 N건'은 버림만 센다."""
    skip()
    (only,) = notice()
    assert judge.MSG_NOTHING in only
    recorded()
    skip(OTHER_WHY, agent="")
    lines = notice()
    assert len(lines) == 2 and OTHER_WHY in lines[1] and "모두" not in lines[1]
    assert lines[0].endswith(DONE)
    assert notice() == []


def test_rc_same_agents_skip_after_recorded_is_not_hidden(env):
    """다시 보고 적힘 뒤에 같은 일꾼의 세 번째 보고가 버려지면 그 버림은 보이고, 적힌 결과도 함께 나간다.
    일어난 차례(장부 줄 번호 순)대로라서 적힘 줄이 먼저, 뒤늦게 버려진 줄이 나중이다."""
    skip()
    recorded()
    skip(judge.MSG_SECOND)
    first, second = notice()
    assert first.endswith(DONE) and first.startswith("앞선 보고에 옮겨 적을 것이 없었던")
    assert judge.MSG_SECOND in second and judge.MSG_NOTHING not in second and "모두" not in second


def test_rc2_order_follows_the_ledger_when_skip_comes_before_recorded(env):
    """다른 일꾼의 버림이 적힘 줄보다 먼저 적혔으면 버림 줄이 먼저 나온다(차례를 뒤집지 않는다)."""
    skip(OTHER_WHY, agent="")
    recorded()
    first, second = notice()
    assert OTHER_WHY in first and second.endswith(DONE)


def test_rc4_recorded_skip_recorded_orders_by_the_latest_recorded(env):
    """적힘 → 버림 → 적힘이면 가장 늦은 적힘이 버림보다 뒤라서 버림 줄이 먼저 나온다(가장 이른 적힘 기준이 아니다)."""
    recorded(OTHER, "먼저 적은 결과")
    skip(OTHER_WHY, agent="")
    recorded(AGENT, "나중 적은 결과")
    first, second = notice()
    assert OTHER_WHY in first and "모두" not in first
    assert second.endswith("나중 적은 결과") and "2명이" in second


def test_rc3_order_is_by_the_latest_row_of_each_line(env):
    """버림이 둘 이상이어도 줄에 보이는 가장 늦은 버림이 적힘 줄보다 뒤면 적힘 줄이 먼저 나온다."""
    skip(OTHER_WHY, agent="")
    recorded()
    skip(judge.MSG_SECOND)
    first, second = notice()
    assert first.endswith(DONE) and "(모두 2건이라" in second and judge.MSG_SECOND in second


def test_rd_two_stale_skips_leave_only_the_recorded_line(env):
    skip()
    skip()
    recorded()
    assert notice() == ["앞선 보고에 옮겨 적을 것이 없었던 판정 일꾼이 다시 보고했습니다. " + DONE]
    assert notice() == []


def test_recorded_of_another_card_does_not_hide(env):
    """다른 카드의 '적었음' 줄은 이 카드의 버림을 가리지 않는다."""
    skip()
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", "judge", device="judge_stop",
              rule=judge_stop.RECORDED_RULE, session=SID, card="w-1211-bbbb2222", agent=AGENT, reasons=[DONE])
    first, _second = notice()
    assert judge.MSG_NOTHING in first


def test_two_recorded_agents_show_the_latest_and_count(env):
    recorded(OTHER, "먼저 적은 결과")
    recorded(AGENT, "나중 적은 결과")
    (line,) = notice()
    assert line == "앞선 보고에 옮겨 적을 것이 없었던 판정 일꾼 2명이 다시 보고했습니다(가장 최근 것만 보여 드립니다). 나중 적은 결과"


def test_long_recorded_text_is_cut_to_the_reason_limit(env):
    """다시 보고 적힘 글도 버림 까닭과 같은 상한으로 줄이되, 마지막 문장(할 일)은 살린다."""
    recorded(text="가" * 400 + ". 남은 항목은 카드 요약으로 확인하세요.")
    (line,) = notice()
    tail = line.split("다시 보고했습니다. ", 1)[1]
    assert len(tail) <= nudge.SKIP_REASON_MAX and tail.endswith("… 남은 항목은 카드 요약으로 확인하세요.")


def test_blank_report_skip_row_keeps_agent(env):
    """보고 글이 빈 백그라운드 일꾼의 버림 줄에도 일꾼 번호가 남는다(같은 일꾼의 다시 보고가 가릴 수 있게)."""
    call()
    out = judge_stop.handle(payload(env, last_assistant_message=""))
    assert judge_stop.MSG_BLANK in out["systemMessage"]
    assert gate_rows()[-1]["agent"] == AGENT


def test_unpaired_skip_row_keeps_agent(env):
    """짝이 없는 판정 일꾼 Stop(기록 없음)의 버림 줄에도 일꾼 번호가 남는다."""
    out = judge_stop.handle(payload(env, meta=False))
    assert judge_stop.MSG_NO_PAIR in out["systemMessage"]
    assert gate_rows()[-1]["agent"] == AGENT


def test_no_call_skip_row_keeps_agent(env):
    """백그라운드로 불렸는데 부른 기록이 없는 버림 줄에도 일꾼 번호가 남는다."""
    judge_stop.handle(payload(env))
    row = gate_rows()[-1]
    assert row["rule"] == "judge-skip" and row["agent"] == AGENT


def test_plain_record_writes_no_recorded_row(env):
    """앞서 0줄 보고가 없던 일꾼이 처음 보고를 적으면 '다시 보고' 줄을 남기지 않는다."""
    call()
    judge_stop.handle(payload(env))
    assert not [r for r in gate_rows() if r.get("rule") == judge_stop.RECORDED_RULE]
    assert not any("다시 보고했습니다" in x for x in notice())


def test_pair_failed_skip_row_keeps_agent(env, monkeypatch):
    """짝 찾기에서 창 장부를 못 읽은 버림 줄에도 일꾼 번호가 남는다."""
    def _broken(*_a, **_k):
        raise OSError("읽기 실패")

    monkeypatch.setattr(judge, "_judge_call", _broken)
    call()
    out = judge_stop.handle(payload(env))
    assert "OSError" in out["systemMessage"]
    assert gate_rows()[-1]["agent"] == AGENT


def test_recorded_log_failure_says_which_row_failed(env, monkeypatch):
    """다시 보고 적힘 줄을 못 쓰면 고장 글이 '판정 줄이 없다'가 아니라 그 줄을 못 썼다고 말한다."""
    call()
    judge_stop.handle(_empty_report(env))
    real = ol.append

    def _append(path, kind, by, /, **fields):
        if fields.get("rule") == judge_stop.RECORDED_RULE:
            raise OSError("장부 쓰기 실패")
        return real(path, kind, by, **fields)

    monkeypatch.setattr(judge.ol, "append", _append)
    out = judge_stop.handle(payload(env))
    assert "옮겨 적었습니다" in out["systemMessage"]
    errs = [r["err"] for r in ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")]
    assert any(e.startswith(judge_stop.ERR_RECORDED + ": OSError") for e in errs)
    assert not any(judge_stop.ERR_NOTHING in e for e in errs)
