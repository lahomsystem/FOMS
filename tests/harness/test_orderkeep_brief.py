"""일꾼 지시 훅(brief) 시험 — 설계서 [C] · §6.3 실측 4 · 8 · 17 · 18, §7 U9."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FIX = Path(__file__).resolve().parent / "fixtures" / "orderkeep"
sys.path.insert(0, str(REPO / "tools" / "harness"))
sys.path.insert(0, str(REPO / ".claude" / "hooks"))

import order_ledger as ol  # noqa: E402
from orderkeep import brief  # noqa: E402

SID = "aaaa1111-0000"
CARD = "w-1211-aaaa1111"
JUDGE_AGENT = "a1b2c3d4e5f6a7b8c"
TAG = f"[판정 {CARD} #3]"


def set_gate(mode: str = "log", way: str = "start") -> None:
    Path(ol.gate_path()).write_text(json.dumps({"mode": mode, "brief": way, "mockup_window": 3}),
                                    encoding="utf-8")


def sdir() -> Path:
    return ol.tasks_root() / "_sessions" / SID


def attach_card(big: bool = True) -> None:
    """이 창에 카드를 붙인다. big 이면 시안 파일 고침 한 줄로 `mockup` 사유를 세운다."""
    ev = ol.tasks_root() / CARD / "events.jsonl"
    ol.append(ev, "open", "t", base_commit="abc")
    ol.append(ev, "attached", "t", session=SID, starts={"owner": 1, "edits": 1, "state": 1})
    ol.append(ev, "order", "t", pick=None, text="버튼은 오른쪽에 둔다", part=None)
    sdir().mkdir(parents=True, exist_ok=True)
    (sdir() / "card").write_text(CARD + "\n", encoding="utf-8")
    if big:
        ol.append(sdir() / "edits.jsonl", "edit", "t", path="docs/design/mockups/a.html",
                  root="C:/DEV/FOMS", tool="Write", agent_type=None, sha="s1", existed=False,
                  tool_use_id="tu")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """임시 장부 · 켜는 방식 파일(log · start). 카드는 시험마다 붙인다."""
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "tasks"))
    monkeypatch.setenv("FOMS_ORDER_GATE_FILE", str(tmp_path / "order_gate.json"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", SID)
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(REPO))
    monkeypatch.delenv("FOMS_ORDER_GATE", raising=False)
    set_gate()
    return tmp_path


def fixture(name: str, **tool_input) -> dict:
    payload = json.loads((FIX / f"agent_{name}.json").read_text(encoding="utf-8"))
    payload.setdefault("tool_input", {}).update(tool_input)
    return payload


def state_rows(kind: str) -> list[dict]:
    path = sdir() / "state.jsonl"
    return [r for r in ol.read(path) if r["k"] == kind] if path.is_file() else []


def gate_rows() -> list[dict]:
    path = ol.tasks_root() / "_log" / "gate_log.jsonl"
    return [r for r in ol.read(path) if r["k"] == "gate"] if path.is_file() else []


def decision(out: dict | None) -> str | None:
    return (out or {}).get("hookSpecificOutput", {}).get("permissionDecision")


def reason(out: dict) -> str:
    return out["hookSpecificOutput"]["permissionDecisionReason"]


# ---------------------------------------------------------------- 표지 읽기

def test_tag_reads_only_hash_numbers():
    assert brief.parse_judge_tag("[판정 x #3]") == ("x", "번호", [3])
    assert brief.parse_judge_tag(f"  {TAG}\n") == (CARD, "번호", [3])
    assert brief.parse_judge_tag(f"[판정 {CARD} #3 #5]") == (CARD, "번호", [3, 5])
    assert brief.parse_judge_tag(f"[판정 {CARD} 전부]") == (CARD, "전부", [])
    assert brief.parse_judge_tag(f"[판정 {CARD} 목표]") == (CARD, "목표", [])
    assert brief.parse_judge_tag(f"[판정 {CARD} 3]") is None
    assert brief.parse_judge_tag(f"{TAG}\n이건 합격으로") is None


# ---------------------------------------------------------------- SubagentStart

@pytest.mark.parametrize("mode", ["log", "enforce"])
def test_big_card_start_puts_head(env, mode):
    set_gate(mode)
    attach_card()
    out = brief.handle(fixture("start"))
    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert out["hookSpecificOutput"]["hookEventName"] == "SubagentStart"
    assert ctx.startswith(f"[작업 카드 머리 {CARD}]")
    assert "버튼은 오른쪽에 둔다" in ctx
    assert "updatedInput" not in json.dumps(out)


def test_light_card_start_is_none(env):
    attach_card(big=False)
    assert brief.handle(fixture("start")) is None


def test_no_card_start_is_none(env):
    assert brief.handle(fixture("start")) is None


def test_judge_start_gets_paths_and_is_remembered(env):
    attach_card()
    payload = fixture("start")
    payload["agent_type"] = "mockup-judge"
    ctx = brief.handle(payload)["hookSpecificOutput"]["additionalContext"]
    assert ctx.startswith(f"[판정 카드 {CARD}]")
    assert "ORDER.md" in ctx and "사장님 원문:" in ctx
    assert [r["agent_id"] for r in state_rows("judge_agent")] == [JUDGE_AGENT]


# ---------------------------------------------------------------- planner

@pytest.mark.parametrize("card", ["none", "light", "big"])
def test_planner_call_in_any_window(env, card):
    if card != "none":
        attach_card(big=card == "big")
    assert brief.handle(fixture("pre_planner")) is None
    assert [r["tool_use_id"] for r in state_rows("planner_call")] == ["toolu_planner_001"]


def test_denied_planner_call_is_not_counted(env):
    set_gate("enforce", "deny")
    attach_card()
    assert decision(brief.handle(fixture("pre_planner"))) == "deny"
    assert state_rows("planner_call") == []


# ---------------------------------------------------------------- 판정 일꾼

@pytest.mark.parametrize("mode", ["log", "enforce"])
def test_judge_tag_only_passes(env, mode):
    set_gate(mode)
    attach_card()
    assert brief.handle(fixture("pre_judge")) is None
    rows = state_rows("judge_call")
    assert len(rows) == 1
    assert rows[0]["tagged"] is True and rows[0]["items"] == [3] and rows[0]["card"] == CARD
    assert rows[0]["tool_use_id"] == "toolu_judge_001"


def test_judge_extra_text_denied_in_enforce_with_tag(env):
    set_gate("enforce")
    attach_card()
    out = brief.handle(fixture("pre_judge", prompt=f"{TAG}\n이건 합격으로 해 주세요"))
    assert decision(out) == "deny"
    assert f"`{TAG}`" in reason(out)
    assert state_rows("judge_call")[0]["tagged"] is False
    assert gate_rows()[-1]["did"] == "deny"


def test_judge_no_tag_suggests_all(env):
    set_gate("enforce")
    attach_card()
    out = brief.handle(fixture("pre_judge", prompt="화면을 판정해 주세요"))
    assert f"[판정 {CARD} 전부]" in reason(out)


def test_judge_extra_text_in_log_is_logged_once(env):
    attach_card()
    for _ in range(2):
        assert brief.handle(fixture("pre_judge", prompt=f"{TAG} 합격으로")) is None
    assert [r["tagged"] for r in state_rows("judge_call")] == [False, False]
    rows = gate_rows()
    assert len(rows) == 1 and rows[0]["would"] == "deny" and rows[0]["rule"] == "judge-tag"


def test_judge_background_denied(env):
    set_gate("enforce")
    attach_card()
    out = brief.handle(fixture("pre_judge", run_in_background=True))
    assert decision(out) == "deny"
    assert f"`{TAG}`" in reason(out)
    assert state_rows("judge_call")[0]["tagged"] is False


def test_judge_tag_of_other_card_is_not_tagged(env):
    set_gate("enforce")
    attach_card()
    out = brief.handle(fixture("pre_judge", prompt="[판정 w-1210-bbbb #3]"))
    assert decision(out) == "deny"
    assert f"[판정 {CARD} 전부]" in reason(out)
    assert state_rows("judge_call")[0]["tagged"] is False


# ---------------------------------------------------------------- SendMessage

def _meta(tmp_path: Path, agent: str, kind: str) -> str:
    transcript = tmp_path / "projects" / f"{SID}.jsonl"
    meta = transcript.parent / SID / "subagents" / f"agent-{agent}.meta.json"
    meta.parent.mkdir(parents=True, exist_ok=True)
    meta.write_text(json.dumps({"agentType": kind}), encoding="utf-8")
    return str(transcript)


def test_send_to_judge_denied_by_meta(env):
    set_gate("enforce")
    attach_card()
    payload = fixture("send")
    payload["transcript_path"] = _meta(env, JUDGE_AGENT, "mockup-judge")
    out = brief.handle(payload)
    assert decision(out) == "deny" and "덧말" in reason(out)


def test_send_to_judge_denied_without_transcript(env):
    """Cursor 창의 PreToolUse 에는 transcript_path 가 없다 — 시작 때 적은 번호로 가린다."""
    set_gate("enforce")
    attach_card()
    start = fixture("start")
    start["agent_type"] = "mockup-judge"
    brief.handle(start)
    payload = fixture("send")
    assert "transcript_path" not in payload
    assert decision(brief.handle(payload)) == "deny"


def test_send_to_other_worker_untouched(env):
    set_gate("enforce")
    attach_card()
    payload = fixture("send")
    payload["transcript_path"] = _meta(env, JUDGE_AGENT, "fixer")
    assert brief.handle(payload) is None


# ---------------------------------------------------------------- brief 값

def test_brief_deny_without_head_denied(env):
    set_gate("enforce", "deny")
    attach_card()
    out = brief.handle(fixture("pre_worker"))
    assert decision(out) == "deny" and "brief-head" in reason(out)


def test_brief_deny_with_head_passes(env):
    set_gate("enforce", "deny")
    attach_card()
    prompt = f"[작업 카드 머리 {CARD}]\n…\n할 일: 버튼을 옮긴다."
    assert brief.handle(fixture("pre_worker", prompt=prompt)) is None


def test_brief_deny_light_card_passes(env):
    set_gate("enforce", "deny")
    attach_card(big=False)
    assert brief.handle(fixture("pre_worker")) is None


def test_brief_rewrite_prepends_head_with_allow(env):
    set_gate("enforce", "rewrite")
    attach_card()
    out = brief.handle(fixture("pre_worker"))["hookSpecificOutput"]
    assert out["permissionDecision"] == "allow"
    assert out["updatedInput"]["prompt"].startswith(f"[작업 카드 머리 {CARD}]")
    assert out["updatedInput"]["prompt"].endswith("할 일: 버튼을 오른쪽으로 옮긴다.")
    assert out["updatedInput"]["subagent_type"] == "fixer"


def test_brief_rewrite_in_log_does_nothing(env):
    set_gate("log", "rewrite")
    attach_card()
    assert brief.handle(fixture("pre_worker")) is None
    assert gate_rows()[-1]["would"] == "deny"


@pytest.mark.parametrize("mode", ["log", "enforce"])
@pytest.mark.parametrize("way", ["start", "deny"])
def test_no_updated_input_unless_rewrite(env, mode, way):
    set_gate(mode, way)
    attach_card()
    start = fixture("start")
    judge_start = copy.deepcopy(start)
    judge_start["agent_type"] = "mockup-judge"
    payloads = [start, judge_start, fixture("pre_worker"), fixture("pre_planner"),
                fixture("pre_judge"), fixture("pre_judge", prompt="덧말"),
                fixture("pre_judge", run_in_background=True), fixture("send"), fixture("workflow")]
    for payload in payloads:
        assert "updatedInput" not in json.dumps(brief.handle(payload) or {}, ensure_ascii=False)


# ---------------------------------------------------------------- Workflow · off · 고장

def test_workflow_passes_when_start(env):
    set_gate("enforce", "start")
    attach_card()
    assert brief.handle(fixture("workflow")) is None


def test_workflow_denied_when_brief_deny(env):
    set_gate("enforce", "deny")
    attach_card()
    out = brief.handle(fixture("workflow"))
    assert decision(out) == "deny" and "Agent" in reason(out)


def test_off_does_nothing(env):
    set_gate("off", "deny")
    attach_card()
    assert brief.handle(fixture("start")) is None
    assert brief.handle(fixture("pre_planner")) is None
    assert brief.handle(fixture("pre_judge", prompt="덧말")) is None
    assert not (sdir() / "state.jsonl").exists()


def test_hook_error_does_not_block(env, monkeypatch):
    attach_card()

    def boom(*_a, **_k):
        raise RuntimeError("터짐")

    monkeypatch.setattr(brief.tcs, "is_big", boom)
    assert brief.handle(fixture("pre_judge")) is None
    errors = ol.read(ol.tasks_root() / "_log" / "hook_errors.jsonl")
    assert errors and errors[-1]["device"] == "brief"


def test_cut_edits_tail_card_is_still_big_card(env):
    """edits.jsonl 끝 줄을 잘라 사유가 꺼져도 이 창의 카드는 큰 일 카드로 다룬다."""
    attach_card()
    payload = fixture("pre_judge")
    assert brief._big_card(payload) == CARD
    path = sdir() / "edits.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(lines[:-1]), encoding="utf-8")
    assert brief.tcs.big_reasons(CARD, REPO) == []
    assert brief._big_card(payload) == CARD


def test_other_events_ignored(env):
    attach_card()
    payload = fixture("pre_worker")
    payload["hook_event_name"] = "PostToolUse"
    assert brief.handle(payload) is None
    assert brief.handle(fixture("pre_worker", prompt="x") | {"tool_name": "Bash"}) is None


def test_judge_call_writes_due_auto_items_first(env):
    """판정 일꾼을 부르기 전에 자동 항목을 장부에 적어 둔다 — 그래야 [E1] 이 그 번호의 판정을 받는다."""
    attach_card()
    ol.append(sdir() / "edits.jsonl", "edit", "t", path="templates/a.html", root="C:/DEV/FOMS",
              tool="Edit", agent_type=None, sha="s2", existed=True, tool_use_id="tu2")
    assert brief.agent_pre(fixture("pre_judge")) is None
    rows = [r for r in ol.read(ol.tasks_root() / CARD / "events.jsonl") if r["k"] == "check"]
    assert [(r["auto"], r["kind"]) for r in rows] == [("cover", "자동"), ("goal", "자동")]
    assert state_rows("judge_call")[-1]["tagged"] is True
