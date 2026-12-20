"""운영 올리기 붙잡기 훅(promote_guard) 시험 — 설계서 [E3] · §7 U13. 가짜 입력만 쓴다."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
from task_card_state_load import sha256_file  # noqa: E402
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


def fail_item(agent: str = "judge01") -> None:
    """원문 조각 1번에 불합격 판정을 붙인다(보고 글 사본과 지문까지)."""
    d = ol.tasks_root() / CARD
    ol.append(d / "events.jsonl", "clause", "t", order=1, index=1, text="단추 색을 시안대로")
    (d / "verdicts").mkdir(exist_ok=True)
    report = d / "verdicts" / f"{agent}.md"
    report.write_text("## 판정 보고\n불합격\n", encoding="utf-8")
    ol.append(d / "events.jsonl", "verdict", "t", item=1, result="fail", evidence="a.html:1", quote="원문",
              agent=agent, report=sha256_file(report))


def owner_says(kind: str, text: str) -> None:
    """이 창 사장님 장부에 글 한 줄(직접 쓴 글 `prompt` 또는 질문 창 답 `answer`)."""
    path = ol.tasks_root() / "_sessions" / SID / "owner.jsonl"
    if kind == "prompt":
        ol.append(path, "prompt", "t", prompt_id="p", text=text)
    else:
        ol.append(path, "answer", "t", tool_use_id="toolu_q", q="총괄이 쓴 물음 — 운영에 올릴까요?", picked=text)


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


def test_enforce_denies_production_push_with_failed_item_and_released_lines(env):
    open_card(released=True)
    fail_item()
    out = pg.handle(payload("git push origin production"))
    reason = out["hookSpecificOutput"]["permissionDecisionReason"]
    assert denied(out) and CARD in reason and "불합격 판정이 난 항목이 1개" in reason and "단추 색" in reason
    assert 'no-mockup "시안 없는 서버 일이라 봄"' in reason
    assert "직접 쓰시거나 질문 창에서 고르시면 허락" in reason
    assert [(r.get("did"), r.get("remaining")) for r in gate_rows()] == [("deny", [1])]


def test_unseen_and_auto_items_alone_do_not_block(env):
    """불합격 판정이 없으면 안 봄 · 자동 칸이 남아 있어도 지나간다(12-15 헛막음 8/8, 사장님 결정)."""
    open_card()
    pg_state = pg._open_card(SID)[1]
    assert pg_state["remaining"]  # 자동 칸이 남아 있다
    ol.append(ol.tasks_root() / CARD / "events.jsonl", "clause", "t", order=1, index=1, text="아직 판정 전")
    assert pg.handle(payload("git push origin production")) is None and gate_rows() == []


@pytest.mark.parametrize("kind,text", [
    ("answer", "운영까지 올리기"),
    ("answer", "운영 서버에도 올리기 (권함)"),
    ("answer", "이 수정만 지금 운영에 (추천)"),
    ("prompt", "운영에도 0.3.2 올려 줘"),
    ("prompt", "핫픽스 단추 색 고쳐"),
])
def test_owner_consent_in_this_window_lets_push_through(env, kind, text):
    open_card()
    fail_item()
    owner_says(kind, text)
    assert pg.handle(payload("git push origin production")) is None and gate_rows() == []


@pytest.mark.parametrize("kind,text", [
    ("answer", "넘기고 올리기 (추천)"),       # 운영 낱말이 없다
    ("prompt", "운영에는 아직 올리지 마"),
    ("prompt", "운영 반영 했으면 찌꺼기 정리하고 마무리"),
])
def test_words_without_consent_still_block(env, kind, text):
    open_card()
    fail_item()
    owner_says(kind, text)
    assert denied(pg.handle(payload("git push origin production")))


def test_consent_before_last_promotion_is_used_up(env):
    clock = iter(f"2026-12-15T10:{m:02d}:00+09:00" for m in range(60))
    env.setattr(ol, "now_kst", lambda: next(clock))  # 장부 시각은 초 단위라 줄마다 1분씩 띄운다
    open_card()
    fail_item()
    owner_says("prompt", "운영에 올려 줘")
    assert pg.handle(payload("git push origin production")) is None
    pg.handle(payload("git push origin production", "PostToolUse", tool_response={"exit_code": 0}))
    assert denied(pg.handle(payload("git push origin production")))  # 한 번 올린 뒤에는 새 허락이 있어야 한다
    owner_says("answer", "운영에도 올리기 (추천)")
    assert pg.handle(payload("git push origin production")) is None


@pytest.mark.parametrize("cmd", [
    "git push origin HEAD:production",
    "gh pr create --base production --title x",
    "gh pr create --base=production --title x",
])
def test_other_direct_production_forms_are_denied(env, cmd):
    open_card()
    fail_item()
    assert denied(pg.handle(payload(cmd)))


def test_log_mode_only_writes_would_line(env):
    env.setenv("FOMS_ORDER_GATE", "log")
    open_card()
    fail_item()
    assert pg.handle(payload("git push origin production")) is None
    assert [r.get("would") for r in gate_rows()] == ["deny"]


def test_log_mode_writes_would_once_for_same_window_and_card(env):
    env.setenv("FOMS_ORDER_GATE", "log")
    open_card()
    fail_item()
    pg.handle(payload("git push origin production"))
    pg.handle(payload("git push origin production"))
    assert [r.get("would") for r in gate_rows()] == ["deny"]


def test_production_push_only_inside_heredoc_body_is_not_caught(env):
    open_card()
    fail_item()
    cmd = "cat > note.md <<'EOF'\ngit push origin production\ngh pr create --base production\nEOF"
    assert pg.handle(payload(cmd)) is None and gate_rows() == []
    assert pg.handle(payload("echo 'git push origin production'")) is None


def test_light_card_or_no_card_passes(env):
    assert pg.handle(payload("git push origin production")) is None  # 열린 카드 없음
    open_card(big=False)
    assert pg.handle(payload("git push origin production")) is None


def test_promote_tool_and_dry_run_are_not_stopped_here(env):
    open_card()
    fail_item()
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
