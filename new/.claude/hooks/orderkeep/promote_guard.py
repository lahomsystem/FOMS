"""운영 올리기 붙잡기 훅 — 열린 큰 카드의 불합격 항목을 보고, 스테이징 올림과 운영 승격을 카드에 적는다(설계서 [E3], U13).

- `pre`(PreToolUse Bash): 셸 명령이 운영으로 곧바로 올리는 것(`git push ... production` · `gh pr create --base production`)이고
  이 창의 열린 카드에 불합격 판정이 난 항목이 있는데 사장님 허락(`promote_open_card.owner_consent`)이 없으면
  enforce 에서 돌려보내고, log 에서는 `gate_log.jsonl` 에 `would: deny` 로 적는다. 안 봄 · 자동 항목만 남았으면 지나간다.
  heredoc 본문과 따옴표 안 글은 명령이 아니라서 보지 않는다. `promote_own_to_production.py` 는 스스로 따지므로 지나간다.
- `post`(PostToolUse Bash): 스테이징 올림(`git push ... deploy` · `deploy_push.py`)은 막지 않고 카드에 `staged` 한 줄만 적는다.
  `promote_own_to_production.py` 나 운영 직접 올림이 끝 코드 0 으로 끝난 것이 분명하면(칸이 없으면 모름) 창 장부
  `state.jsonl` 에 `promoted` 한 줄을 적는다 — 사장님 허락 한 번으로 운영에 한 번만 올린다.
훅 걸이(settings.json)는 U20 몫이다. 이 모듈은 고장 나도 일을 막지 않는다(§3.1-5).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import guard_policy as gp  # noqa: E402
import order_ledger as ol  # noqa: E402

from . import edits  # noqa: E402


def _summ():
    """`task_card_read_summary` — 운영 올리기 명령일 때만 쓰므로 셸 명령마다 불러오지 않는다(12-14 훅 빠르게)."""
    import task_card_read_summary

    return task_card_read_summary


DEVICE = "E3"
RULE = "promote-direct"
BY = "orderkeep.promote_guard"
PROJECT_ROOT = _HARNESS.parents[1]
PROMOTE_TOOL = "promote_own_to_production.py"
STAGE_TOOL = "deploy_push.py"


def classify(command: str) -> dict[str, bool]:
    """명령 안의 실제 실행 조각만 보고 운영 올림 · 스테이징 올림 · 승격 도구 부름을 가른다."""
    out = {"production": False, "staging": False, "promote_tool": False}
    text = gp._strip_heredoc_bodies(str(command or "").replace("\r\n", "\n").replace("\r", "\n"))
    for info in gp.find_push_segments(text):
        if info["kind"] == "git_push" and not info.get("dry_run"):
            out["production"] |= "production" in info["targets"]
            out["staging"] |= "deploy" in info["targets"]
    for seg in gp._split_segments(text):
        tokens = gp._shape_tokens(gp._tokenize(re.sub(r"\s+", " ", seg).strip()))
        names = [Path(t.replace("\\", "/")).name for t in tokens[:3]]
        out["staging"] |= STAGE_TOOL in names
        out["promote_tool"] |= PROMOTE_TOOL in names
        if tokens[:3] == ["gh", "pr", "create"]:
            base = [tokens[i + 1] for i, t in enumerate(tokens[:-1]) if t in ("--base", "-B")]
            base += [t.split("=", 1)[1] for t in tokens if t.startswith("--base=")]
            out["production"] |= "production" in base
    return out


def _open_card(sid: str) -> tuple[str, dict[str, Any]] | None:
    name = edits.current_card(sid)
    if not name:
        return None
    import task_card_state as tcs  # 운영 올리기 명령일 때만 쓴다 — 셸 명령마다 불러오지 않는다(12-16)

    data = tcs.load_card(name, PROJECT_ROOT)
    if data.status != "open":
        return None
    return name, tcs.card_state(data, PROJECT_ROOT, _summ().subagents_dirs(data))


def _poc():
    """`tools/harness/promote_open_card` — 운영 올리기 명령일 때만 쓴다."""
    import promote_open_card

    return promote_open_card


def pre(payload: dict[str, Any], sid: str) -> dict[str, Any] | None:
    if not classify(_command(payload))["production"] or (way := ol.mode(DEVICE)) == "off":
        return None
    found = _open_card(sid)
    if not found:
        return None
    poc = _poc()
    name, state = found[0], poc.blocking(found[1])
    if not state["remaining"] or poc.owner_consent(sid) is not None:
        return None
    fields = {"card": name, "reasons": list(state["reasons"]), "remaining": list(state["remaining"])}
    if way == "log":
        mark = edits.session_dir(sid) / "would" / f"{DEVICE}-{RULE}-{name}"
        if not mark.exists():
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.write_text("", encoding="utf-8")
            ol.log_gate(DEVICE, RULE, would="deny", **fields)
        return None
    ol.log_gate(DEVICE, RULE, did="deny", **fields)
    lines = poc.stop_lines(name, state)
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": "\n".join(lines)}}


def _head() -> str:
    r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, capture_output=True, text=True,
                       timeout=30)
    return r.stdout.strip() if r.returncode == 0 else ""


def _succeeded(payload: dict[str, Any], known_only: bool = False) -> bool:
    """명령이 잘 끝났나. `known_only` 면 끝 코드 0 이 분명히 적힌 때만 참(칸이 없거나 모르는 꼴은 "모름" = 거짓)."""
    resp = payload.get("tool_response")
    if not isinstance(resp, dict):
        return not known_only
    code = resp.get("exit_code", resp.get("returncode"))
    if known_only and (isinstance(code, bool) or not isinstance(code, int)):
        return False
    return not resp.get("interrupted") and code in (0, None)


def post(payload: dict[str, Any], sid: str) -> dict[str, Any] | None:
    kinds = classify(_command(payload))
    if (kinds["promote_tool"] or kinds["production"]) and _succeeded(payload, known_only=True):
        ol.append(ol.tasks_root() / "_sessions" / sid / "state.jsonl", "promoted", BY)
    if kinds["staging"] and _succeeded(payload):
        found = _open_card(sid)
        if found:
            name, state = found
            ol.append(ol.tasks_root() / name / "events.jsonl", "staged", BY, commit=_head(),
                      remaining=list(state["remaining"]),
                      note=f"남은 항목 {len(state['remaining'])}개인 채 스테이징에 올림" if state["remaining"]
                      else "스테이징에 올림")
    return None


def _command(payload: dict[str, Any]) -> str:
    tool_input = payload.get("tool_input")
    return str(tool_input.get("command", "")) if isinstance(tool_input, dict) else ""


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Bash 의 앞 · 뒤 훅 입력 하나를 받는다. 막을 때만 `permissionDecision: deny` 출력을 돌려주고 그 밖에는 None."""
    sid = str(payload.get("session_id") or "")
    if payload.get("tool_name") != "Bash" or not re.fullmatch(r"[A-Za-z0-9_-]+", sid):
        return None
    try:
        if payload.get("hook_event_name") == "PreToolUse":
            return pre(payload, sid)
        if payload.get("hook_event_name") == "PostToolUse":
            return post(payload, sid)
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        try:
            ol.log_error(DEVICE, f"{type(exc).__name__}: {exc}"[:300], sid)
        except Exception:  # noqa: BLE001
            pass
    return None
