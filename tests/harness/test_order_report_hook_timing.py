"""훅 걸린 시간 적기 · 보고 시험 — 설계서 §3.1-6 · §9.2-3 "큰 일 카드 창에서 훅이 걸린 시간의 95% 가 0.3초 안".

검토 지적(12-13): 걸린 시간을 적는 코드가 없어 `ms` 칸이 0건이었고, 보고는 늘 "잰 값 없음"으로 통과했다.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import hook_timing  # noqa: E402
import order_hook  # noqa: E402
import order_ledger as ol  # noqa: E402
import order_ledger_checks as chk  # noqa: E402
import order_report as rep  # noqa: E402

SID = "sess0001"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    root = tmp_path / "tasks"
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "devices": {}, "brief": "start", "mockup_window": 3}),
                    encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(root))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    return root


def timing_rows() -> list[dict]:
    return hook_timing.read(ol.tasks_root() / "_log")


def big_cards_without_ms() -> None:
    """큰 일 카드 3건 · 서로 다른 짝 10개(장치마다 라벨 다섯 — 헛막음 비율을 내는 최소). gate 줄에는 `ms` 를 적지 않는다."""
    for i in range(10):
        ol.log_gate(f"dev{i}", f"rule{i}", card=f"c{i % 3}", would="deny", did=None, reasons=["files"])
        for j in range(5):
            ol.append(ol.tasks_root() / "_log" / "labels.jsonl", "label", "t", card=f"c{i % 3}", device=f"dev{i}",
                      rule=f"rule{i}" if j == 0 else f"rule{i}-old{j}", label="right", report="x")


def timed(hook: str, ms: float, session: str = SID, git: bool | None = None, t: str | None = None) -> None:
    row = {"t": t or ol.now_kst(), "session": session, "hook": hook, "ms": ms, "run_ms": ms, "whole": True}
    if git is not None:
        row["git"] = git
    path = ol.tasks_root() / "_log" / hook_timing.FILE_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


# ---------------------------------------------------------------- 배분기가 적는다

def test_dispatcher_writes_one_timing_row_per_event(env, monkeypatch):
    monkeypatch.setitem(order_hook.HOOKS, "bash_post", (("edits", lambda p: None),))
    order_hook.run("bash_post", {"session_id": SID, "tool_input": {"command": "git commit -F m.txt"}})
    order_hook.run("bash_post", {"session_id": SID, "tool_input": {"command": "ls"}})
    order_hook.run("judge", {"session_id": SID})
    rows = timing_rows()
    assert [(r["hook"], r.get("git"), r["session"]) for r in rows] == [
        ("bash_post", True, SID), ("bash_post", False, SID), ("judge", None, SID)]
    assert all(r["ms"] >= r["run_ms"] >= 0 for r in rows)
    # 사슬 장부(gate_log)에는 쓰지 않는다
    assert not (ol.tasks_root() / "_log" / "gate_log.jsonl").exists()


def test_timing_file_is_not_flagged_by_ledger_verify(env, monkeypatch):
    """장부 검사는 `*.jsonl` 을 모두 사슬로 읽는다 — 시간 기록이 변조로 잡히면 안 된다(12-13 replay 21 · 34)."""
    monkeypatch.setitem(order_hook.HOOKS, "judge", (("judge", lambda p: None),))
    order_hook.run("judge", {"session_id": SID})
    assert timing_rows() and chk.verify() == {}


def test_off_mode_writes_no_timing(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    order_hook.run("judge", {"session_id": SID})
    assert timing_rows() == []


def test_timing_write_failure_does_not_break_hook(env, monkeypatch):
    out = {"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": "알림"}}
    monkeypatch.setitem(order_hook.HOOKS, "edit_pre", (("gate", lambda p: out),))
    (ol.tasks_root()).mkdir(parents=True)
    (ol.tasks_root() / "_log").write_text("폴더 자리에 파일", encoding="utf-8")  # 적기가 실패한다
    assert order_hook.run("edit_pre", {"session_id": SID}) == out


def test_process_age_counts_from_process_start():
    age = hook_timing.process_age_ms()
    assert age is not None and age > 0


def test_prune_drops_old_rows_and_broken_lines(env):
    log = ol.tasks_root() / "_log"
    old = (datetime.now(ol.KST) - timedelta(days=61)).isoformat(timespec="seconds")
    timed("bash_pre", 100, t=old)
    timed("bash_pre", 120)
    with open(log / hook_timing.FILE_NAME, "a", encoding="utf-8") as fh:
        fh.write('{"t": "잘린 줄\n')
    hook_timing.prune(log, 60)
    assert [r["ms"] for r in timing_rows()] == [120]


# ---------------------------------------------------------------- 보고가 센다

def test_no_samples_is_sample_short_not_pass(env):
    big_cards_without_ms()
    lines, code = rep.report(7, "log")
    assert code == 2
    assert "훅 걸린 시간 95%: 잰 값 없음 — 표본이 모자랍니다" in lines


def test_fast_samples_from_big_card_session_pass(env):
    big_cards_without_ms()
    for _ in range(20):
        timed("bash_pre", 170)
    lines, code = rep.report(7, "log")
    assert code == 0
    assert any(x.startswith("훅 걸린 시간 95%: 170ms") and "20번" in x for x in lines), lines


def test_slow_git_bash_post_fails_and_is_named(env):
    big_cards_without_ms()
    for _ in range(18):
        timed("bash_pre", 260)
    for _ in range(2):
        timed("bash_post", 460, git=True)
    lines, code = rep.report(7, "log")
    assert code == 1
    assert "기준을 넘은 사건: bash_post(git) 460ms(2번)" in lines, lines


def test_samples_from_other_sessions_and_old_rows_are_ignored(env):
    big_cards_without_ms()
    timed("bash_pre", 900, session="other-session")
    old = (datetime.now(ol.KST) - timedelta(days=8)).isoformat(timespec="seconds")
    timed("bash_pre", 900, t=old)
    assert rep.report(7, "log")[1] == 2


def test_session_attached_to_big_card_counts_even_without_its_gate_rows(env):
    big_cards_without_ms()
    ol.append(env / "c1" / "events.jsonl", "attached", "t", session="sess-b",
              starts={"owner": 1, "edits": 1, "state": 1})
    timed("edit_pre", 950, session="sess-b")
    assert rep.report(7, "log")[1] == 1


# ---------------------------------------------------------------- 어떤 git 명령이었는지(12-21)

def test_git_verbs_reads_subcommands_in_order():
    assert hook_timing.git_verbs("cd x && git -C /c/a rebase -q origin/deploy && git push") == ["rebase", "push"]
    assert hook_timing.git_verbs("git --no-pager log -1; git status; git log") == ["log", "status"]
    assert hook_timing.git_verbs("grep -rn gitignore .") == []
    assert hook_timing.git_verbs(None) == []


def test_dispatcher_writes_git_verbs_only_for_git_commands(env, monkeypatch):
    monkeypatch.setitem(order_hook.HOOKS, "bash_post", (("edits", lambda p: None),))
    order_hook.run("bash_post", {"session_id": SID, "tool_input": {"command": "git commit -F m.txt && git push"}})
    order_hook.run("bash_post", {"session_id": SID, "tool_input": {"command": "ls"}})
    order_hook.run("judge", {"session_id": SID})
    assert [r.get("verbs") for r in timing_rows()] == [["commit", "push"], None, None]
