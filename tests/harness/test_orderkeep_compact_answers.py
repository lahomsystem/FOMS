"""압축 · 새 창 머리와 `owner` 목록이 질문 창 답을 직접 쓰신 글과 가르는지 본다."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
import task_card_read as trc  # noqa: E402
import task_card_state as tcs  # noqa: E402
from orderkeep import compact  # noqa: E402

SID = "aaaa1111-0000"
CARD = "w-1212-aaaa1111"
OWN = "버튼은 오른쪽에 둔다. 직접 쓴 글."
ANSWER = tcs.answer_order_text("어느 쪽으로 할까요?", "일하는 곳 따라 (추천)")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    return tmp_path


def make_card(orders: tuple[str, ...]) -> None:
    ev = ol.tasks_root() / CARD / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="abc")
    ol.append(ev, "attached", "t", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    for text in orders:
        ol.append(ev, "order", "t", pick=None, text=text, part=None)
    sdir = ol.tasks_root() / "_sessions" / SID
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "card").write_text(CARD + "\n", encoding="utf-8")
    ol.append(sdir / "edits.jsonl", "edit", "t", path="docs/design/mockups/a.html", root="C:/DEV/FOMS",
              tool="Write", agent_type=None, sha="s1", existed=False, tool_use_id="tu")


def head_text() -> str:
    out = compact.session_start({"session_id": SID, "source": "resume", "hook_event_name": "SessionStart"})
    return out["hookSpecificOutput"]["additionalContext"]


def test_answer_line_is_not_under_own_text_heading(env):
    make_card((ANSWER, OWN))
    text = head_text()
    own_part, answer_part = text.split(compact.ANSWER_HEAD)
    assert OWN in own_part and ANSWER not in text
    assert "어느 쪽으로 할까요? → 일하는 곳 따라 (추천)" in answer_part
    assert "어느 쪽으로 할까요?" not in own_part.split("사장님 원문(맨 처음):")[1]


def test_only_answers_still_gets_head_and_fits_budget(env):
    make_card((ANSWER,) * 400)
    text = head_text()
    assert compact.NO_OWN_TEXT in text and compact.ANSWER_HEAD in text
    assert len(text) <= compact.BUDGET
    assert "를 읽어라" in text


def test_answer_heading_absent_without_answers(env):
    make_card((OWN,))
    assert compact.ANSWER_HEAD not in head_text()


def test_owner_list_shows_question_with_picked_text():
    row = {"_s": SID, "n": 3, "t": "t", "k": "answer", "q": "어느 쪽으로 할까요?", "picked": "일하는 곳 따라"}
    assert trc._owner_line(row).endswith("고르신 답  어느 쪽으로 할까요? → 일하는 곳 따라")


def test_owner_list_cuts_long_question_and_keeps_picked_without_question():
    long_q = "물" * 200
    line = trc._owner_line({"_s": SID, "n": 1, "t": "t", "k": "answer", "q": long_q, "picked": "고른 글"})
    assert "물" * 40 + "… → 고른 글" in line and "물" * 41 not in line
    bare = trc._owner_line({"_s": SID, "n": 1, "t": "t", "k": "answer", "q": "", "picked": "고른 글"})
    assert bare.endswith("고르신 답  고른 글")
