"""사장님 글 장부 훅(prompt) 시험 — 설계서 [A1] · §6.3 실측 7 · 19, §7 U6."""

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
from orderkeep import prompt  # noqa: E402

SID = "aaaa1111-0000"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(tmp_path / "order_gate.json"))
    monkeypatch.setenv("FOMS_ORDER_GATE", "log")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    return tmp_path


def fixture(name: str, **over) -> dict:
    payload = json.loads((FIX / f"prompt_{name}.json").read_text(encoding="utf-8"))
    payload.update(over)
    return payload


def owner_rows() -> list[dict]:
    path = ol.tasks_root() / "_sessions" / SID / "owner.jsonl"
    return ol.read(path) if path.is_file() else []


def gate_rows() -> list[dict]:
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return ol.read(path) if path.is_file() else []


def test_owner_text_is_written_whole_with_prompt_id(env):
    assert prompt.handle(fixture("owner")) is None
    (row,) = owner_rows()
    assert (row["k"], row["text"], row["prompt_id"]) == ("prompt", "버튼은 오른쪽에 두세요", "p-1")
    assert gate_rows() == []


def test_task_notification_is_not_written_and_ids_are_returned(env):
    p = fixture("task_notification")
    assert prompt.machine_ids(p["prompt"]) == ["toolu_bg_1"]
    prompt.handle(p)
    assert owner_rows() == []


def test_agent_message_is_not_written(env):
    p = fixture("agent_message")
    assert prompt.machine_ids(p["prompt"]) == []
    prompt.handle(p)
    assert owner_rows() == []


def test_owner_text_has_no_machine_ids(env):
    assert prompt.machine_ids("<span class=\"x\">a</span>") is None
    assert prompt.machine_ids("계속") is None


def test_span_head_is_written_and_logged_as_unknown_head(env):
    p = fixture("span")
    prompt.handle(p)
    (row,) = owner_rows()
    assert row["text"] == p["prompt"]
    (log,) = gate_rows()
    assert (log["k"], log["head"], log["session"]) == ("unknown-head", "<span", SID)


def test_single_word_continue_is_written(env):
    prompt.handle(fixture("owner", prompt="계속"))
    assert [r["text"] for r in owner_rows()] == ["계속"]


def test_size_declaration_makes_nothing_but_one_ledger_line(env):
    prompt.handle(fixture("grade"))
    assert len(owner_rows()) == 1
    files = [p for p in (env / "tasks").rglob("*") if p.is_file()]
    assert files and all(p.name.startswith("owner.jsonl") for p in files)
    assert not (env / "tasks" / "_log").exists()


def test_empty_prompt_and_missing_session_are_skipped(env):
    prompt.handle(fixture("owner", prompt="  "))
    prompt.handle(fixture("owner", session_id=""))
    assert owner_rows() == []


def test_off_mode_writes_nothing(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    prompt.handle(fixture("owner"))
    assert owner_rows() == []


def test_two_prompts_chain_numbers(env):
    prompt.handle(fixture("owner", prompt="하나"))
    prompt.handle(fixture("owner", prompt="둘"))
    assert [r["n"] for r in owner_rows()] == [1, 2]
    assert ol.read_checked(ol.tasks_root() / "_sessions" / SID / "owner.jsonl")[1] == []


def test_broken_ledger_logs_error_and_does_not_raise(env):
    path = ol.tasks_root() / "_sessions" / SID / "owner.jsonl"
    path.parent.mkdir(parents=True)
    path.write_text("not json\n", encoding="utf-8")
    assert prompt.handle(fixture("owner")) is None
    errs = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert errs and errs[0]["device"] == "prompt"
