"""알림 줄 훅(nudge) 시험 — 설계서 [F] · [G] · [Q] · [E2] 대체 길, §7 U11."""

from __future__ import annotations

import itertools
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
from orderkeep import nudge  # noqa: E402

SID = "aaaa1111-0000"
OTHER = "bbbb2222-0000"
CARD = "w-1211-aaaa1111"
SCREENS = ("templates/a.html", "templates/b.html", "static/c.css", "static/d.js")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 · 켜는 방식 파일(log) · 1초씩 늘어나는 시계."""
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    base = datetime(2026, 12, 11, 9, 0, 0, tzinfo=ol.KST)
    tick = itertools.count()
    monkeypatch.setattr(ol, "now_kst",
                        lambda: (base + timedelta(seconds=next(tick))).isoformat(timespec="seconds"))
    return tmp_path


def sdir(sid: str = SID) -> Path:
    return ol.tasks_root() / "_sessions" / sid


def ev(kind: str, **fields) -> dict:
    return ol.append(ol.tasks_root() / CARD / "events.jsonl", kind, "test", **fields)


def owner(kind: str, **fields) -> dict:
    return ol.append(sdir() / "owner.jsonl", kind, "test", **fields)


def make_card(screens: tuple[str, ...] = SCREENS) -> None:
    """창 SID 에 붙은 열린 카드(기본은 화면 파일 넷을 고쳐 큰 일)."""
    ev("open", base_commit="abc")
    ev("attached", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    sdir().mkdir(parents=True, exist_ok=True)
    (sdir() / "card").write_text(CARD + "\n", encoding="utf-8")
    for rel in screens:
        ol.append(sdir() / "edits.jsonl", "edit", "test", path=rel, root="C:/DEV/FOMS", tool="Edit",
                  agent_type=None, sha="s1", existed=True, tool_use_id="tu")


def say(prompt: str = "계속해", **extra) -> dict | None:
    payload = {"hook_event_name": "UserPromptSubmit", "session_id": SID, "cwd": str(REPO),
               "prompt": prompt, **extra}
    return nudge.handle(payload)


def context(out: dict | None) -> str:
    return out["hookSpecificOutput"]["additionalContext"] if out else ""


def compact() -> None:
    ol.append(sdir() / "state.jsonl", "compact", "test", count=1)


# ---------------------------------------------------------------- [F] 1 차이표

@pytest.mark.parametrize("prompt", ["왜 시안이랑 다르게 만들었어", "목업이랑 왜 달라", "왜 내가 말한 대로 안 했어",
                                    "왜 똑같이 안 만들었냐"])
def test_diff_table_line_for_why_plus_mockup_word(env, prompt):
    out = say(prompt)  # 카드 없는 창에서도 나간다
    assert "사과로 시작하지 말 것" in context(out) and "차이표" in context(out)
    assert "systemMessage" not in out


@pytest.mark.parametrize("prompt", ["왜 이렇게 느려", "시안 보여 줘", "계속해"])
def test_no_diff_table_without_both_words(env, prompt):
    assert say(prompt) is None


def test_machine_text_is_ignored(env):
    assert say("<task-notification>왜 시안이랑 다르게</task-notification>") is None


def test_off_mode_is_silent(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    assert say("왜 시안이랑 다르게 만들었어") is None


# ---------------------------------------------------------------- 고장 알림은 한 번만

def test_hook_failure_is_told_once_in_both_channels(env):
    ol.log_error("judge", "ValueError: 깨짐\n두 번째 줄", SID)
    out = say()
    assert "지시 지킴 장치 고장: judge ValueError: 깨짐 두 번째 줄" in out["systemMessage"]
    assert "지시 지킴 장치 고장: judge" in context(out)
    assert say() is None


def test_other_windows_failure_is_not_told(env):
    ol.log_error("judge", "다른 창 고장", OTHER)
    assert say() is None


def test_only_the_latest_three_failures_are_shown_but_all_marked(env):
    for i in range(5):
        ol.log_error("edits", f"고장 {i}", SID)
    out = say()
    assert out["systemMessage"].count("지시 지킴 장치 고장") == 3 and "고장 4" in out["systemMessage"]
    assert say() is None


def test_broken_ledger_in_nudge_is_logged_not_raised(env):
    ol.log_error("judge", "x", SID)
    say()
    path = sdir() / "state.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace('"n":1', '"n":7'), encoding="utf-8")
    assert say("왜 시안이랑 다르게") is not None  # 차이표 줄은 장부와 무관하게 나간다
    assert any(r["device"] == "nudge" for r in ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl"))


# ---------------------------------------------------------------- [F] 3 질문 창이 닫힘

def test_unpaired_ask_becomes_closed_once(env):
    owner("ask", tool_use_id="t1", qs=[{"q": "정할까요"}], tag="")
    owner("ask", tool_use_id="t2", qs=[{"q": "고를까요"}], tag="")
    owner("answer", tool_use_id="t2", q="고를까요", picked="예")
    out = say()
    assert "질문 창이 답 없이 닫혔습니다" in context(out)
    rows = ol.read(sdir() / "owner.jsonl")
    assert [r["tool_use_id"] for r in rows if r["k"] == "closed"] == ["t1"]
    assert say() is None


# ---------------------------------------------------------------- [F] 2 큰 일로 잡힘 · 8 남은 항목

def test_big_reason_told_once_then_remaining_line(env):
    make_card()
    first = context(say())
    assert "큰 일로 잡혔습니다(사유: 화면 파일을 네 개 이상 고침)" in first
    assert "order --pick" in first and "여쭈" not in first
    assert "남은 항목 2개. 이번 답 첫 줄에 이 수를 적으세요" in first
    second = context(say())
    assert "큰 일로 잡혔습니다" not in second and "남은 항목 2개" in second


def test_light_card_gets_no_card_lines(env):
    make_card(("templates/a.html",))
    assert say() is None


def test_released_line_is_added_to_remaining_line(env):
    make_card()
    ev("no-mockup", reason="시안이 없는 일입니다")
    assert 'no-mockup "시안이 없는 일입니다"' in context(say())


# ---------------------------------------------------------------- [G] 새 창 권고

def test_new_window_advice_after_second_compact_once_with_card_name(env):
    make_card()
    say()  # 큰 일 사유가 처음 선 것을 알림
    compact()
    assert "새 창에서" not in context(say())
    compact()
    advice = context(say())
    assert f"python tools/harness/task_card.py attach {CARD}" in advice and "단위가 큽니다" in advice
    compact()
    assert "단위가 큽니다" not in context(say())


def test_compacts_before_the_big_reason_do_not_count(env):
    make_card(("templates/a.html",))
    compact()
    compact()
    for rel in SCREENS[1:]:
        ol.append(sdir() / "edits.jsonl", "edit", "test", path=rel, root="C:/DEV/FOMS", tool="Edit",
                  agent_type=None, sha="s1", existed=True, tool_use_id="tu")
    assert "단위가 큽니다" not in context(say())


# ---------------------------------------------------------------- [Q] 질문 창 횟수

def test_fifth_marked_ask_is_told_once(env):
    make_card()
    say()
    for i in range(4):
        owner("ask", tool_use_id=f"t{i}", qs=[], tag=f"[카드 {CARD} #{i + 1}]")
        owner("answer", tool_use_id=f"t{i}", q="q", picked="그대로")
    assert "다섯 번째" not in context(say()) and "5번째" not in context(say())
    owner("ask", tool_use_id="t9", qs=[], tag=f"[카드 {CARD} 닫기 #1]")
    owner("answer", tool_use_id="t9", q="q", picked="그대로")
    assert "표지가 든 질문 창이 5번째" in context(say())
    assert "표지가 든 질문 창" not in context(say())


def test_unmarked_asks_are_not_counted(env):
    make_card()
    say()
    for i in range(6):
        owner("ask", tool_use_id=f"t{i}", qs=[], tag="")
        owner("answer", tool_use_id=f"t{i}", q="q", picked="예")
    assert "표지가 든 질문 창" not in context(say())


# ---------------------------------------------------------------- [F] 6 요약 · 7 목표 기준

def test_summary_advice_after_new_item_once(env):
    make_card()
    say()
    assert "task_card.py summary" not in context(say())
    ev("clause", order=1, index=1, text="버튼은 오른쪽에 둔다")
    assert "보고 글에 `task_card.py summary` 를 붙이세요" in context(say())
    assert "새 항목이나 승인이 생겼습니다" not in context(say())
    ev("allow", item=1, pick="1")
    assert "새 항목이나 승인이 생겼습니다" in context(say())


def test_goal_without_check_advises_judge_brief_once(env):
    make_card()
    ev("goal", criterion="빈 칸 0건", cmd="python x.py", **{"for": [1], "watch": []})
    assert "judge-brief --goals" in context(say())
    assert "judge-brief --goals" not in context(say())


def test_goal_with_check_is_not_advised(env):
    make_card()
    ev("goal", criterion="빈 칸 0건", cmd="python x.py", **{"for": [1], "watch": []})
    ev("goal_check", item=1, clause=1, target="x", measures="y", counterexample="", result="pass",
       agent="ag1", report="r")
    assert "judge-brief --goals" not in context(say())


def test_new_goal_after_first_is_advised_again(env):
    make_card()
    ev("goal", criterion="하나", cmd="a", **{"for": [1], "watch": []})
    say()
    ev("goal", criterion="둘", cmd="b", **{"for": [1], "watch": []})
    assert "judge-brief --goals" in context(say())


# ---------------------------------------------------------------- 장부 이상 알림

def test_shell_touched_ledger_is_told_once(env):
    make_card()
    ev("tamper", file="tasks/x/events.jsonl", why="줄이 줄었습니다")
    out = say()
    assert "셸이 장부를 건드렸습니다: tasks/x/events.jsonl — 줄이 줄었습니다" in out["systemMessage"]
    assert "셸이 장부를 건드렸습니다" not in context(say())


def test_broken_ledger_is_told_once(env):
    make_card()
    path = ol.tasks_root() / CARD / "events.jsonl"
    path.write_text(path.read_text(encoding="utf-8").replace('"n":2', '"n":9', 1), encoding="utf-8")
    out = say()
    assert "장부가 깨졌습니다" in out["systemMessage"]
    assert "장부가 깨졌습니다" not in context(say())


# ---------------------------------------------------------------- 1,000자 · 고장 격리

def test_pack_always_keeps_first_line_and_skips_overflow():
    marks: list[str] = []
    out = nudge.pack([("가" * 600, None), ("나" * 600, lambda: marks.append("x")), ("다" * 300, None)],
                     budget=1000)
    assert [t[0] for t in out] == ["가", "다"] and marks == []
    assert nudge.pack([("라" * 1200, None)], budget=1000) == ["라" * 1200]


def test_pack_keeps_unmarked_line_before_marked_lines():
    """표시 없는 줄(차이표 안내처럼 그 턴에만 오는 줄)을 먼저 담는다 — 표시 있는 줄은 빠져도 다음 턴에 다시 온다.
    내는 차례는 원래 차례 그대로이고, 뺀 줄의 표시는 적지 않는다."""
    marks: list[str] = []
    out = nudge.pack([("가" * 750, lambda: marks.append("가")), ("나" * 200, lambda: marks.append("나")),
                      ("다" * 300, None)], budget=1000)
    assert [t[0] for t in out] == ["나", "다"] and marks == ["나"]


def test_keep_tail_long_last_sentence_cuts_from_the_front():
    """마지막 문장이 상한의 절반보다 길면 그것만 살리려다 앞을 다 버리지 않고 앞에서부터 자른다."""
    text = "가" * 100 + ". " + "나" * 200
    assert nudge._keep_tail(text, 280) == text[:280]
    short = "가" * 300 + ". " + "나" * 100
    assert nudge._keep_tail(short, 280) == "가" * 178 + "… " + "나" * 100


def test_many_skips_leave_room_for_diff_table(env):
    """긴 지문 버림이 세 건 쌓여도 버림 줄은 가장 늦은 한 건만 보이고 나머지는 세기만 해서, 같은 턴의 차이표 안내
    줄이 1,000자 예산에 함께 든다. 표시는 세 건 모두 적는다(검토 7차 B)."""
    long_tail = "그 창의 일이 끝난 뒤에 판정 일꾼을 다시 불러 주세요"
    log = ol.tasks_root() / "_log" / "gate_log.jsonl"
    for i in range(3):
        ol.append(log, "gate", "judge", device="judge_stop", rule="judge-skip", session=SID, card=CARD,
                  reasons=[f"{i}번 판정하는 동안 메인 폴더의 파일이 바뀌었습니다. 바뀐 파일: " + "x/" * 200 + f". {long_tail}"])
    out = context(say("왜 시안이랑 다르게 만들었어?"))
    skip = next(line for line in out.split("\n") if line.startswith("백그라운드 판정 일꾼의 보고"))
    assert nudge.DIFF_TABLE in out and len(skip) < 500
    assert "(모두 3건, 가장 늦은 것만 보입니다)" in skip and skip.endswith(f"{long_tail}.")
    assert "2번 판정" in skip and "0번 판정" not in skip and "1번 판정" not in skip
    from orderkeep import turn_end

    assert sum(str(r.get("what")).startswith("judge-skip:") for r in turn_end.notified_rows(SID)) == 3
    assert "백그라운드" not in context(say("계속해"))


def test_one_item_failure_does_not_stop_the_others(env, monkeypatch):
    make_card()
    monkeypatch.setattr(nudge, "summary_line", lambda *a, **k: 1 / 0)
    out = say()
    assert "큰 일로 잡혔습니다" in context(out)
    errors = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert any("ZeroDivisionError" in r["err"] and r["device"] == "nudge" for r in errors)


def test_bad_session_id_returns_none(env):
    assert nudge.handle({"hook_event_name": "UserPromptSubmit", "session_id": "../x", "prompt": "왜 시안"}) is None
