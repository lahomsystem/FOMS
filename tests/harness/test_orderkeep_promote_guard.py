"""운영 올리기 붙잡기 훅(promote_guard) 시험 — 설계서 [E3] · §7 U13. 가짜 입력만 쓴다."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
from orderkeep import promote_guard as pg  # noqa: E402

SID = "aaaa1111-0000"
CARD = "w-1211-aaaa1111"
BIG_FILES = [f"static/css/a{i}.css" for i in range(4)]


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(tmp_path / "order_gate.json"))
    monkeypatch.setenv("FOMS_ORDER_GATE", "enforce")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.setattr(pg, "_head", lambda: "f" * 40)
    return monkeypatch


def open_card(big: bool = True, released: bool = False) -> None:
    ev = ol.tasks_root() / CARD / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="abc")
    ol.append(ev, "attached", "t", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    sdir = ol.tasks_root() / "_sessions" / SID
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "card").write_text(CARD + "\n", encoding="utf-8")
    for rel in BIG_FILES if big else ["docs/a.md"]:
        ol.append(sdir / "edits.jsonl", "edit", "t", path=rel, root="C:/DEV/FOMS", sha="s", tool_use_id="x",
                  existed=True, tool="Edit", agent_type=None)
    if released:
        ol.append(ev, "no-mockup", "t", reason="시안 없는 서버 일이라 봄")


def payload(cmd: str, event: str = "PreToolUse", **extra) -> dict:
    return {"session_id": SID, "hook_event_name": event, "tool_name": "Bash", "tool_input": {"command": cmd},
            **extra}


def events() -> list[dict]:
    return ol.read(ol.tasks_root() / CARD / "events.jsonl")


def gate_rows() -> list[dict]:
    p = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return ol.read(p) if p.is_file() else []


def denied(out) -> bool:
    return bool(out) and out["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_enforce_denies_production_push_with_remaining_items_and_released_lines(env):
    open_card(released=True)
    out = pg.handle(payload("git push origin production"))
    reason = out["hookSpecificOutput"]["permissionDecisionReason"]
    assert denied(out) and CARD in reason and "남은 항목" in reason
    assert 'no-mockup "시안 없는 서버 일이라 봄"' in reason
    assert [r.get("did") for r in gate_rows()] == ["deny"]


@pytest.mark.parametrize("cmd", [
    "git push origin HEAD:production",
    "gh pr create --base production --title x",
    "gh pr create --base=production --title x",
])
def test_other_direct_production_forms_are_denied(env, cmd):
    open_card()
    assert denied(pg.handle(payload(cmd)))


def test_log_mode_only_writes_would_line(env):
    env.setenv("FOMS_ORDER_GATE", "log")
    open_card()
    assert pg.handle(payload("git push origin production")) is None
    assert [r.get("would") for r in gate_rows()] == ["deny"]


def test_log_mode_writes_would_once_for_same_window_and_card(env):
    env.setenv("FOMS_ORDER_GATE", "log")
    open_card()
    pg.handle(payload("git push origin production"))
    pg.handle(payload("git push origin production"))
    assert [r.get("would") for r in gate_rows()] == ["deny"]


def test_production_push_only_inside_heredoc_body_is_not_caught(env):
    open_card()
    cmd = "cat > note.md <<'EOF'\ngit push origin production\ngh pr create --base production\nEOF"
    assert pg.handle(payload(cmd)) is None and gate_rows() == []
    assert pg.handle(payload("echo 'git push origin production'")) is None


def test_light_card_or_no_card_passes(env):
    assert pg.handle(payload("git push origin production")) is None  # 열린 카드 없음
    open_card(big=False)
    assert pg.handle(payload("git push origin production")) is None


def test_promote_tool_and_dry_run_are_not_stopped_here(env):
    open_card()
    assert pg.handle(payload("python tools/harness/promote_own_to_production.py --session-id x")) is None
    assert pg.handle(payload("git push --dry-run origin production")) is None


def test_staging_push_is_not_blocked_and_one_line_goes_to_card(env):
    open_card()
    assert pg.handle(payload("git push origin deploy")) is None
    assert pg.handle(payload("git push origin deploy", "PostToolUse", tool_response={"exit_code": 0})) is None
    staged = [r for r in events() if r["k"] == "staged"]
    assert len(staged) == 1 and staged[0]["commit"] == "f" * 40 and staged[0]["remaining"]
    assert "스테이징" in staged[0]["note"]


def test_deploy_push_tool_writes_staged_line_but_failed_push_does_not(env):
    open_card()
    pg.handle(payload("python tools/harness/deploy_push.py", "PostToolUse", tool_response={"exit_code": 1}))
    assert not [r for r in events() if r["k"] == "staged"]
    pg.handle(payload("python tools/harness/deploy_push.py", "PostToolUse", tool_response={"exit_code": 0}))
    assert len([r for r in events() if r["k"] == "staged"]) == 1


def test_promote_tool_success_writes_promoted_line(env):
    open_card()
    cmd = "python tools/harness/promote_own_to_production.py --session-id x"
    pg.handle(payload(cmd, "PostToolUse", tool_response={"exit_code": 0}))
    rows = ol.read(ol.tasks_root() / "_sessions" / SID / "state.jsonl")
    assert [r["k"] for r in rows] == ["promoted"]


def test_hook_failure_never_blocks(env):
    open_card()
    env.setattr(pg, "classify", lambda c: 1 / 0)
    assert pg.handle(payload("git push origin production")) is None
    errs = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert errs and "ZeroDivisionError" in errs[0]["err"]


def test_non_bash_or_bad_session_is_ignored(env):
    open_card()
    assert pg.handle({**payload("git push origin production"), "tool_name": "Edit"}) is None
    assert pg.handle({**payload("git push origin production"), "session_id": ""}) is None


@pytest.mark.parametrize("response", [
    {},                                  # 끝 코드 칸이 없다
    {"stdout": "OK", "stderr": ""},      # 실제 Bash 응답처럼 끝 코드 칸이 없다
    {"exit_code": None},                 # 칸은 있으나 비었다
    {"exit_code": "0"},                  # 모르는 꼴
    {"exit_code": 0, "interrupted": True},
    "done",                              # 사전이 아니다
    None,
])
def test_promote_tool_without_known_exit_code_does_not_write_promoted_line(env, response):
    open_card()
    cmd = "python tools/harness/promote_own_to_production.py --session-id x"
    pg.handle(payload(cmd, "PostToolUse", tool_response=response))
    assert not (ol.tasks_root() / "_sessions" / SID / "state.jsonl").exists()


def test_promote_tool_with_returncode_zero_writes_promoted_line(env):
    open_card()
    cmd = "python tools/harness/promote_own_to_production.py --session-id x"
    pg.handle(payload(cmd, "PostToolUse", tool_response={"returncode": 0}))
    assert [r["k"] for r in ol.read(ol.tasks_root() / "_sessions" / SID / "state.jsonl")] == ["promoted"]
