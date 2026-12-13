"""질문 창 답 붙잡기 훅(answers) 시험 — 설계서 [A2] · §6.4 ② · §7 U6 · 실측 19."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIX = Path(__file__).resolve().parent / "fixtures" / "orderkeep"
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
import order_ledger_checks as chk  # noqa: E402
from orderkeep import answers  # noqa: E402

SID = "aaaa1111-0000"
CARD = "w-1211-aaaa1111"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """항목 셋(조각 둘, 목표 기준 하나)이 있는 카드가 이 창에 열려 있다. 켜는 방식은 log."""
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(tmp_path / "order_gate.json"))
    monkeypatch.setenv("FOMS_ORDER_GATE", "log")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    ev = ol.tasks_root() / CARD / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="abc")
    ol.append(ev, "attached", "t", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    ol.append(ev, "clause", "t", order=1, index=1, text="버튼은 오른쪽에 둔다")
    ol.append(ev, "clause", "t", order=1, index=2, text="글자는 14px")
    ol.append(ev, "goal", "t", criterion="빈 칸 0건", cmd="python x.py", **{"for": [1], "watch": []})
    sdir = ol.tasks_root() / "_sessions" / SID
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "card").write_text(CARD + "\n", encoding="utf-8")
    return tmp_path


def fixture(name: str, **over) -> dict:
    payload = json.loads((FIX / f"prompt_ask_{name}.json").read_text(encoding="utf-8"))
    payload.update(over)
    return payload


def owner_rows() -> list[dict]:
    path = ol.tasks_root() / "_sessions" / SID / "owner.jsonl"
    return ol.read(path) if path.is_file() else []


def gate_rows() -> list[dict]:
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return ol.read(path) if path.is_file() else []


def question_of(payload: dict) -> str:
    return payload["tool_input"]["questions"][0]["question"]


def set_question(payload: dict, text: str, options: list[str]) -> dict:
    payload["tool_input"]["questions"] = [{"question": text, "header": "승인", "multiSelect": False,
                                            "options": [{"label": o, "description": "-"} for o in options]}]
    return payload


def test_tagged_ask_is_written_with_tag_and_options(env):
    assert answers.handle(fixture("pre_tagged")) is None
    (row,) = owner_rows()
    assert (row["k"], row["tool_use_id"], row["tag"]) == ("ask", "toolu_ask_1", f"[카드 {CARD} #1 #2]")
    assert row["qs"][0]["options"] == ["시안 그대로 하기", "줄여서 하기"]
    assert gate_rows() == []


def test_only_hash_number_is_read_as_item_number(env):
    """`#12` 만 번호다. '12월 11일' 의 12 · 11 은 읽지 않는다."""
    p = fixture("pre_tagged")
    assert [t[2] for t in answers.tags_in(answers.questions_of(p["tool_input"]["questions"]))] == [{1, 2}]
    text = "12월 11일까지 12건 [카드 c 닫기 #12] 입니다"
    assert chk.find_tags(text) == [("c", "닫기", {12})]


def test_picked_answer_is_written_verbatim_and_pairs_with_ask(env):
    answers.handle(fixture("pre_tagged"))
    assert answers.handle(fixture("post_picked")) is None
    ask, ans = owner_rows()
    assert (ans["k"], ans["picked"], ans["tool_use_id"]) == ("answer", "줄여서 하기", ask["tool_use_id"])
    assert ans["q"] == question_of(fixture("post_picked"))
    assert answers.open_asks(SID) == []


def test_empty_answers_become_no_answer_with_context(env):
    out = answers.handle(fixture("post_empty"))
    (row,) = owner_rows()
    assert row["k"] == "no-answer"
    assert "기댄 일은 하지 말고" in out["hookSpecificOutput"]["additionalContext"]


def test_blank_value_becomes_no_answer(env):
    p = fixture("post_picked")
    p["tool_response"]["answers"] = {question_of(p): "  "}
    answers.handle(p)
    assert [r["k"] for r in owner_rows()] == ["no-answer"]


def test_no_response_at_all_is_one_no_answer(env):
    p = fixture("post_picked")
    p["tool_response"] = {}
    p["tool_input"] = {}
    answers.handle(p)
    assert [r["k"] for r in owner_rows()] == ["no-answer"]


def test_closed_window_leaves_open_ask(env):
    answers.handle(fixture("pre_tagged"))
    assert [r["tool_use_id"] for r in answers.open_asks(SID)] == ["toolu_ask_1"]


def test_string_tool_response_is_parsed(env):
    p = fixture("post_picked")
    p["tool_response"] = json.dumps(p["tool_response"], ensure_ascii=False)
    answers.handle(p)
    assert owner_rows()[0]["picked"] == "줄여서 하기"


def test_tag_without_keep_choice_is_denied_in_enforce(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")
    out = answers.handle(fixture("pre_nokeep"))
    spec = out["hookSpecificOutput"]
    assert spec["permissionDecision"] == "deny" and "그대로" in spec["permissionDecisionReason"]
    assert owner_rows() == []
    assert len(gate_rows()) == 1
    assert gate_rows()[0]["did"] == "deny" and "would" not in gate_rows()[0]


def test_enforce_writes_did_each_time_and_no_would(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")
    answers.handle(fixture("pre_nokeep"))
    answers.handle(fixture("pre_nokeep"))
    assert [("would" in r, r["did"]) for r in gate_rows()] == [(False, "deny")] * 2


def test_log_writes_would_once_for_same_window_and_card(env):
    answers.handle(fixture("pre_nokeep"))
    answers.handle(fixture("pre_nokeep"))
    assert [r["would"] for r in gate_rows()] == ["deny"]
    assert [r["k"] for r in owner_rows()] == ["ask", "ask"]


def test_tag_without_keep_choice_is_would_in_log(env):
    assert answers.handle(fixture("pre_nokeep")) is None
    assert (gate_rows()[0]["would"], gate_rows()[0]["did"]) == ("deny", "allow")
    assert [r["k"] for r in owner_rows()] == ["ask"]


def test_other_card_name_is_denied_in_enforce(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")
    p = fixture("pre_tagged")
    set_question(p, "[카드 w-9999-zzzz #1] 줄여도 됩니까?", ["시안 그대로 하기", "줄이기"])
    out = answers.handle(p)
    assert "w-9999-zzzz" in out["hookSpecificOutput"]["permissionDecisionReason"]


def test_item_not_in_card_is_denied_in_enforce(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")
    p = fixture("pre_tagged")
    set_question(p, f"[카드 {CARD} 닫기 #7] 닫아도 됩니까?", ["닫지 않고 그대로 마저 하기", "닫기"])
    out = answers.handle(p)
    assert "#7" in out["hookSpecificOutput"]["permissionDecisionReason"]


def test_plain_next_step_window_passes_even_in_enforce(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")
    assert answers.handle(fixture("pre_plain")) is None
    (row,) = owner_rows()
    assert (row["k"], row["tag"]) == ("ask", "")
    assert gate_rows() == []


def test_other_tools_and_off_mode_write_nothing(env, monkeypatch):
    answers.handle({**fixture("pre_plain"), "tool_name": "Bash"})
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    answers.handle(fixture("pre_plain"))
    assert owner_rows() == []


def test_approval_check_uses_written_rows(env):
    """적힌 줄로 `check_approval` 이 이어진다 — 승인 답은 쓸 수 있고 '그대로' 는 못 쓴다."""
    answers.handle(fixture("pre_tagged"))
    answers.handle(fixture("post_picked"))
    ok, _ = chk.check_approval("aaaa1111:2", CARD, {1}, "")
    assert ok
    p = fixture("post_picked", tool_use_id="toolu_ask_9")
    p["tool_response"]["answers"] = {question_of(p): "시안 그대로 하기"}
    answers.handle(fixture("pre_tagged", tool_use_id="toolu_ask_9"))
    answers.handle(p)
    ok, why = chk.check_approval("aaaa1111:4", CARD, {1}, "")
    assert not ok and "그대로" in why


def test_would_row_failure_leaves_no_mark_so_next_call_writes_it(env, monkeypatch):
    real = ol.append
    gate_path = ol.tasks_root() / "_log" / "gate_log.jsonl"

    def broken(path, *a, **k):
        if Path(path) == gate_path:
            raise OSError("disk")
        return real(path, *a, **k)

    monkeypatch.setattr(ol, "append", broken)
    answers.handle(fixture("pre_nokeep"))  # 훅은 실패해도 창을 막지 않는다
    assert gate_rows() == []
    monkeypatch.setattr(ol, "append", real)
    answers.handle(fixture("pre_nokeep"))
    assert [r["would"] for r in gate_rows()] == ["deny"]


def test_enforce_deny_survives_gate_log_write_failure(env, monkeypatch):
    """enforce 에서 gate_log 적기가 터져도 돌려보냄은 그대로 나가고, 고장은 hook_errors 에 남는다."""
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")

    def boom(*a, **k):
        raise OSError("lock timeout")
    monkeypatch.setattr(answers, "_log", boom)
    p = set_question(fixture("pre_tagged"), f"[카드 {CARD} #1] 진행할까요?", ["줄여서 하기"])
    out = answers.handle(p)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    errs = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert errs and errs[-1]["device"] == "answers" and "gate_log" in errs[-1]["err"]


def test_enforce_deny_survives_both_ledgers_failing(env, monkeypatch):
    """gate_log 와 hook_errors 가 함께 못 적혀도 돌려보냄은 그대로 나간다."""
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")

    def boom(*a, **k):
        raise OSError("disk full")
    monkeypatch.setattr(answers, "_log", boom)
    monkeypatch.setattr(ol, "log_error", boom)
    p = set_question(fixture("pre_tagged"), f"[카드 {CARD} #1] 진행할까요?", ["줄여서 하기"])
    out = answers.handle(p)
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
