"""훅 배분기(order_hook) 시험 — 설계서 [W] · §3.1-5 · §3.1-7, §7 U19."""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_hook  # noqa: E402
import order_ledger as ol  # noqa: E402
from orderkeep import edits, edits_bash  # noqa: E402

SID = "aaaa1111-0000"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 · 켜는 방식 파일(log)."""
    gate = tmp_path / "order_gate.json"
    gate.write_text(json.dumps({"mode": "log", "mockup_window": 3}), encoding="utf-8")
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(gate))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    return tmp_path


def error_rows() -> list[dict]:
    path = ol.tasks_root() / "_log" / "hook_errors.jsonl"
    return ol.read(path) if path.is_file() else []


def deny(reason: str, context: str = "", event: str = "PreToolUse") -> dict:
    spec = {"hookEventName": event, "permissionDecision": "deny", "permissionDecisionReason": reason}
    if context:
        spec["additionalContext"] = context
    return {"hookSpecificOutput": spec}


def note(text: str, event: str = "PreToolUse", message: str = "") -> dict:
    out: dict = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}
    if message:
        out["systemMessage"] = message
    return out


# ---------------------------------------------------------------- 꼭 넣을 경우 1 — 장치 고장

def test_device_exception_is_logged_and_other_devices_still_run(env, monkeypatch):
    def boom(payload):
        raise RuntimeError("장치가 깨졌다")

    monkeypatch.setitem(order_hook.HOOKS, "turn_end",
                        (("turn_end", boom), ("nudge", lambda p: note("두 번째 장치", "Stop"))))
    out = order_hook.run("turn_end", {"session_id": SID})
    assert out["hookSpecificOutput"]["additionalContext"] == "두 번째 장치"
    rows = error_rows()
    assert len(rows) == 1
    assert rows[0]["device"] == "turn_end" and rows[0]["session"] == SID
    assert "RuntimeError" in rows[0]["err"] and "장치가 깨졌다" in rows[0]["err"]


def test_main_exits_zero_when_device_raises(env, monkeypatch, capsysbinary):
    def boom(payload):
        raise ValueError("고장")

    monkeypatch.setitem(order_hook.HOOKS, "turn_end", (("turn_end", boom),))
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(
        {"session_id": SID}).encode("utf-8")), encoding="utf-8"))
    assert order_hook.main(["turn_end"]) == 0
    assert capsysbinary.readouterr().out == b""
    assert len(error_rows()) == 1


def test_script_exits_zero_on_garbage_input_and_unknown_name(env):
    environ = {**os.environ, "FOMS_ORDER_TASKS_ROOT": str(ol.tasks_root()),
               "FOMS_ORDER_GATE_FILE": os.environ["FOMS_ORDER_GATE_FILE"]}
    script = str(REPO / ".claude" / "hooks" / "order_hook.py")
    for name, stdin in (("turn_end", b"not json"), ("nope", b"{}"), ("turn_end", b"")):
        done = subprocess.run([sys.executable, script, name], input=stdin, env=environ,
                              capture_output=True, timeout=60, check=False)
        assert done.returncode == 0 and done.stdout == b""


def test_failure_to_log_does_not_raise(env, monkeypatch):
    monkeypatch.setattr(ol, "log_error", lambda *a, **k: (_ for _ in ()).throw(OSError("디스크")))
    monkeypatch.setitem(order_hook.HOOKS, "judge",
                        (("judge", lambda p: (_ for _ in ()).throw(RuntimeError("x"))),))
    assert order_hook.run("judge", {"session_id": SID}) is None


# ---------------------------------------------------------------- 꼭 넣을 경우 2 — off

def test_off_mode_runs_nothing_and_prints_nothing(env, monkeypatch, capsysbinary):
    calls: list[str] = []

    def spy(payload):
        calls.append("called")
        return deny("막아라", "알림")

    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    monkeypatch.setitem(order_hook.HOOKS, "edit_pre", (("gate", spy),))
    assert order_hook.run("edit_pre", {"session_id": SID}) is None
    order_hook.emit(order_hook.run("edit_pre", {"session_id": SID}))
    assert calls == [] and capsysbinary.readouterr().out == b""


def test_off_mode_with_real_devices_writes_no_ledger(env, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_GATE", "off")
    payload = {"session_id": SID, "prompt": "안녕하세요", "hook_event_name": "UserPromptSubmit"}
    assert order_hook.run("prompt", payload) is None
    assert not (ol.tasks_root() / "_sessions").exists()


# ---------------------------------------------------------------- 꼭 넣을 경우 3 — 합치기

def test_merge_keeps_deny_and_joins_context_and_system_message():
    out = order_hook.merge([
        note("첫 알림", message="화면 글 하나"),
        deny("규칙 1 에 걸렸습니다", "막은 까닭 안내"),
        note("셋째 알림", message="화면 글 둘"),
    ])
    spec = out["hookSpecificOutput"]
    assert spec["permissionDecision"] == "deny"
    assert spec["permissionDecisionReason"] == "규칙 1 에 걸렸습니다"
    assert spec["additionalContext"] == "첫 알림\n막은 까닭 안내\n셋째 알림"
    assert spec["hookEventName"] == "PreToolUse"
    assert out["systemMessage"] == "화면 글 하나\n화면 글 둘"


def test_merge_joins_two_deny_reasons_without_repeating_same_one():
    out = order_hook.merge([deny("하나"), deny("둘"), deny("하나")])
    assert out["hookSpecificOutput"]["permissionDecisionReason"] == "하나\n둘"


def test_merge_without_deny_does_not_invent_decision():
    out = order_hook.merge([note("알림", message="화면")])
    assert "permissionDecision" not in out["hookSpecificOutput"]


def test_merge_empty_and_text_outputs():
    assert order_hook.merge([]) is None
    assert order_hook.merge([None, {}, ""]) is None
    assert order_hook.merge(["앞 글", None, "뒷 글"]) == "앞 글\n뒷 글"


def test_run_merges_deny_and_note_from_two_devices(env, monkeypatch):
    monkeypatch.setitem(order_hook.HOOKS, "bash_pre", (
        ("edits", lambda p: note("알림 글", message="화면 글")),
        ("promote_guard", lambda p: deny("운영에 올릴 수 없습니다")),
    ))
    out = order_hook.run("bash_pre", {"session_id": SID})
    assert out["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert out["hookSpecificOutput"]["additionalContext"] == "알림 글"
    assert out["systemMessage"] == "화면 글"


def test_emit_writes_utf8_json_with_korean_intact(capsysbinary):
    order_hook.emit(note("한글 알림"))
    line = capsysbinary.readouterr().out.decode("utf-8")
    assert "한글 알림" in line and json.loads(line)["hookSpecificOutput"]["additionalContext"] == "한글 알림"


# ---------------------------------------------------------------- 꼭 넣을 경우 4 — bash_fail

def test_bash_fail_reaches_bash_post_with_commits_from_ledger(env, monkeypatch):
    seen: list[tuple] = []
    synced = [{"root": "C:/DEV/FOMS", "commit": "abc"}]
    monkeypatch.setattr(order_hook, "_commits", lambda payload: synced)
    monkeypatch.setattr(edits_bash, "bash_post", lambda payload, s=None: seen.append((payload, s)) or [])
    payload = {"session_id": SID, "hook_event_name": "PostToolUseFailure", "tool_name": "Bash",
               "tool_use_id": "tu-1", "tool_input": {"command": "git commit -F x"}, "error": "exit 1"}
    assert order_hook.run("bash_fail", payload) is None
    assert seen == [(payload, synced)]
    assert error_rows() == []


def test_bash_fail_without_tool_response_does_not_break(env, monkeypatch):
    monkeypatch.setattr(order_hook, "_commits", lambda payload: None)
    payload = {"session_id": SID, "hook_event_name": "PostToolUseFailure", "tool_name": "Bash",
               "tool_use_id": "tu-2", "tool_input": {"command": "false"}, "error": "exit 1"}
    assert order_hook.run("bash_fail", payload) is None
    assert error_rows() == []


# ---------------------------------------------------------------- 배분표

ROUTES = {
    "session_start": [("compact", "session_start")],
    "pre_compact": [("compact", "pre_compact")],
    "bash_pre": [("edits", "bash_pre"), ("promote_guard", "handle")],
    "edit_pre": [("gate", "edit_pre")],
    "edit_post": [("edits", "edit_post")],
    "sub_start": [("brief", "subagent_start")],
    "brief": [("brief", "handle")],
    "judge": [("judge", "handle")],
    "judge_stop": [("judge_stop", "handle")],
    "ask_pre": [("answers", "handle")],
    "ask_post": [("answers", "handle")],
    "turn_end": [("turn_end", "handle")],
    "prompt": [("prompt", "handle"), ("nudge", "handle")],
}


@pytest.mark.parametrize("name", sorted(ROUTES))
def test_each_hook_calls_its_devices_in_order(env, monkeypatch, name):
    import importlib
    called: list[tuple[str, str]] = []
    for module, func in ROUTES[name]:
        mod = importlib.import_module(f"orderkeep.{module}")
        monkeypatch.setattr(mod, func, lambda *a, _k=(module, func), **kw: called.append(_k))
    monkeypatch.setattr(order_hook, "_daily_prune", lambda p: None)
    order_hook.run(name, {"session_id": SID, "prompt": "x", "tool_input": {}})
    assert called == ROUTES[name]


def test_hook_names_match_design_table():
    assert set(order_hook.HOOKS) == set(ROUTES) | {"bash_post", "bash_fail"}


def test_bash_post_syncs_commits_only_when_command_has_git(env, monkeypatch):
    import order_commits
    sync_calls: list[tuple] = []
    posts: list[tuple] = []
    monkeypatch.setattr(edits, "project_root", lambda payload: Path("C:/DEV/FOMS"))
    monkeypatch.setattr(order_commits, "sync_commits",
                        lambda root, sid, budget_sec=None: sync_calls.append((root, sid, budget_sec)) or [{"root": "r"}])
    monkeypatch.setattr(edits, "bash_post", lambda payload, synced=None: posts.append(synced) or [])
    monkeypatch.setitem(order_hook.HOOKS, "bash_post", (("edits", order_hook._bash_post),))
    base = {"session_id": SID, "tool_name": "Bash", "hook_event_name": "PostToolUse"}
    order_hook.run("bash_post", {**base, "tool_input": {"command": "ls -la"}})
    order_hook.run("bash_post", {**base, "tool_input": {"command": "git commit -F m.txt"}})
    # 훅에서는 시간 상한(order_commits.HOOK_BUDGET_SEC)을 켠다
    assert sync_calls == [(Path("C:/DEV/FOMS"), SID, order_commits.HOOK_BUDGET_SEC)]
    assert posts == [None, [{"root": "r"}]]


def test_bash_post_sync_failure_is_logged_but_edits_still_runs(env, monkeypatch):
    import order_commits
    posts: list[object] = []
    monkeypatch.setattr(edits, "project_root", lambda payload: Path("C:/DEV/FOMS"))
    monkeypatch.setattr(order_commits, "sync_commits", lambda root, sid, budget_sec=None: (_ for _ in ()).throw(RuntimeError("git 고장")))
    monkeypatch.setattr(edits, "bash_post", lambda payload, synced=None: posts.append(synced) or [])
    monkeypatch.setitem(order_hook.HOOKS, "bash_post", (("edits", order_hook._bash_post),))
    order_hook.run("bash_post", {"session_id": SID, "tool_input": {"command": "git status"}})
    assert posts == [None]
    assert [r["device"] for r in error_rows()] == ["order_commits"]


def test_prompt_task_notification_settles_each_tool_use_id(env, monkeypatch):
    from orderkeep import nudge, prompt
    settled: list[tuple] = []
    monkeypatch.setattr(prompt, "handle", lambda p: None)
    monkeypatch.setattr(nudge, "handle", lambda p: None)
    monkeypatch.setattr(edits, "bg_settle", lambda tid, sid=None, commits=None: settled.append((tid, sid)) or [])
    text = ("<task-notification><tool-use-id>toolu_01</tool-use-id>"
            "<tool-use-id>toolu_02</tool-use-id></task-notification>")
    order_hook.run("prompt", {"session_id": SID, "prompt": text, "hook_event_name": "UserPromptSubmit"})
    order_hook.run("prompt", {"session_id": SID, "prompt": "사장님 글", "hook_event_name": "UserPromptSubmit"})
    assert settled == [("toolu_01", SID), ("toolu_02", SID)]


def test_prompt_real_devices_record_owner_text(env):
    out = order_hook.run("prompt", {"session_id": SID, "prompt": "버튼을 남색으로 바꿔 주세요",
                                    "hook_event_name": "UserPromptSubmit", "cwd": str(REPO)})
    rows = ol.read(ol.tasks_root() / "_sessions" / SID / "owner.jsonl")
    assert [r["k"] for r in rows] == ["prompt"] and rows[0]["text"] == "버튼을 남색으로 바꿔 주세요"
    assert out is None or isinstance(out, dict)
    assert error_rows() == []


def test_session_start_prunes_once_a_day_on_startup_only(env, monkeypatch):
    import order_ledger_checks as chk
    from orderkeep import compact
    pruned: list[int] = []
    monkeypatch.setattr(compact, "session_start", lambda p: None)
    monkeypatch.setattr(chk, "prune", lambda days=60: pruned.append(days) or [])
    for source in ("resume", "startup", "startup"):
        order_hook.run("session_start", {"session_id": SID, "source": source})
    assert pruned == [order_hook.PRUNE_DAYS]
