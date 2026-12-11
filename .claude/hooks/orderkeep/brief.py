"""일꾼 지시 훅 — 일꾼이 시작할 때 카드 머리를 넣고, 판정 일꾼은 표지 한 줄로만 부르게 한다(설계서 [C], U9).

도는 때: SubagentStart · PreToolUse(`Agent|Task|SendMessage|Workflow`).
일하는 창은 큰 일 카드가 붙은 창이다. 다만 planner 를 부른 것(`planner_call`)은 모든 창에서 적는다.

- SubagentStart: 보통 일꾼에게는 `additionalContext` 로 카드 머리(`task_card_state.brief_head`)를 넣는다.
  막는 일이 아니므로 log 에서도 넣는다. 판정 일꾼에게는 카드 경로와 `ORDER.md` 경로만 넣는다.
- PreToolUse(Agent · Task)
  - 판정 일꾼(`mockup-judge`): 지시문이 표지 한 줄과 같고, 표지의 카드가 이 창의 카드이며, 앞에서 부르면
    손대지 않는다. 아니면 enforce 에서 거절하고 맞는 표지를 돌려준다. 어느 쪽이든 `judge_call` 줄을 적는다.
  - 보통 일꾼: `order_gate.json` 의 `brief` 값이 `"deny"` 면 머리 줄이 없는 호출을 거절하고,
    `"rewrite"` 면 지시문 맨 앞에 머리를 붙여 `allow` 와 함께 돌려준다. `"start"`(처음 값)는 손대지 않는다.
  - auto 방식에서 `updatedInput` 만 주면 호출이 거절되고, `allow` 를 함께 주면 auto 검사를 건너뛴다(실측 4).
    그래서 `"rewrite"` 말고는 `updatedInput` 을 내지 않는다.
- PreToolUse(SendMessage): 받는 일꾼이 판정 일꾼이면 enforce 에서 거절한다(덧말 막기).
- PreToolUse(Workflow): 그 안의 일꾼에 SubagentStart 가 도는지 아직 못 쟀다. `brief` 가 `"start"` 면
  지나가게 두고, `"deny"` · `"rewrite"`(SubagentStart 가 닿지 않는 곳이 있다는 뜻)면 enforce 에서 거절한다.

log 에서는 거절하지 않고 `gate_log.jsonl` 에 "막았을 일"을 같은 카드 · 규칙마다 한 번만 남긴다. `off` 면 아무것도 하지 않는다.
훅이 고장 나도 일을 막지 않는다 — `hook_errors.jsonl` 에 적고 넘긴다(§3.1-5).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
import task_card_state as tcs  # noqa: E402

from . import edits, judge  # noqa: E402

DEVICE = "brief"
AGENT_TOOLS = judge.TOOL_NAMES
JUDGE_TYPE = judge.JUDGE_TYPE
PLANNER_TYPE = "planner"
HEAD_LINE = "[작업 카드 머리 {card}]"
JUDGE_TAG_RE = re.compile(r"\[판정 (\S+) (?:(전부|목표)|(#\d+(?: #\d+)*))\]")

MSG_NO_HEAD = "카드 머리가 없습니다. `python tools/harness/task_card.py brief-head` 출력을 넣어 다시 부르세요."
MSG_JUDGE = "판정 일꾼은 표지 한 줄로만, 앞에서 부릅니다. 지시문을 `{tag}` 한 줄로 바꿔 다시 부르세요."
MSG_SEND = "판정 일꾼에게는 덧말을 보낼 수 없습니다. 새로 부르세요."
MSG_WORKFLOW = "큰 일 카드가 붙은 창에서는 Workflow 안의 일꾼에게 카드 머리가 들어가는지 장담할 수 없습니다. Agent 로 나눠 부르세요."
MSG_REWRITE = "카드 머리를 지시문 맨 앞에 붙였습니다."


# ---------------------------------------------------------------- 표지 · 머리 읽기

def parse_judge_tag(text: str) -> tuple[str, str, list[int]] | None:
    """판정 표지 한 줄을 읽는다. 번호는 `#3` 꼴만 읽는다.

    Args:
        text: 표지 한 줄(앞뒤 빈칸은 무시한다).

    Returns:
        (카드 이름, 모양, 항목 번호). 모양은 `번호` · `전부` · `목표` 가운데 하나이고,
        `전부` · `목표` 의 번호는 빈 목록이다. 표지 한 줄이 아니면 None.
    """
    m = JUDGE_TAG_RE.fullmatch((text or "").strip())
    if not m:
        return None
    if m[2]:
        return m[1], m[2], []
    return m[1], "번호", [int(x) for x in re.findall(r"#(\d+)", m[3])]


def _find_tag(text: str) -> tuple[str, str, list[int]] | None:
    """글 안 어디에 있든 첫 표지."""
    m = JUDGE_TAG_RE.search(text or "")
    return parse_judge_tag(m[0]) if m else None


def has_brief_head(prompt: str, card: str) -> bool:
    """지시문에 `[작업 카드 머리 <카드>]` 줄이 따로 한 줄로 있나."""
    want = HEAD_LINE.format(card=card)
    return any(line.strip() == want for line in (prompt or "").splitlines())


# ---------------------------------------------------------------- 창 · 카드

def _sid(payload: dict[str, Any]) -> str:
    sid = str(payload.get("session_id") or "")
    return sid if judge._ID_RE.fullmatch(sid) else ""


def _big_card(payload: dict[str, Any]) -> str | None:
    """이 창에 붙은 열린 카드가 큰 일 카드면 그 이름."""
    sid = _sid(payload)
    card = judge._window_card(sid) if sid else None
    if not card:
        return None
    return card if tcs.big_reasons(card, edits.project_root(payload)) else None


def _tool_input(payload: dict[str, Any]) -> dict[str, Any]:
    value = payload.get("tool_input")
    return value if isinstance(value, dict) else {}


def _state_path(sid: str) -> Path:
    return edits.session_dir(sid) / "state.jsonl"


def _gate(sid: str, card: str | None, rule: str, decided: str, why: str) -> None:
    """`gate_log.jsonl` 에 한 줄. enforce 면 막을 때마다 `did`, log 면 같은 카드 · 규칙에 한 번만 `would`(§3.1-4)."""
    key = "did" if decided == "enforce" else "would"
    if key == "would":
        base = ol.tasks_root() / card if card else edits.session_dir(sid)
        mark = base / "would" / f"{DEVICE}-{rule}"
        if mark.exists():
            return
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text("", encoding="utf-8")
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", DEVICE, device=DEVICE, rule=rule,
              session=sid, card=card, reasons=[why], **{key: "deny"})


# ---------------------------------------------------------------- 출력 모양

def _context(event: str, text: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def _deny(reason: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def _refuse(sid: str, card: str | None, rule: str, reason: str) -> dict[str, Any] | None:
    """enforce 면 거절 출력, log 면 막았을 일만 적고 None."""
    decided = ol.mode(DEVICE)
    _gate(sid, card, rule, decided, reason)
    return _deny(reason) if decided == "enforce" else None


# ---------------------------------------------------------------- SubagentStart

def _judge_context(card: str, repo_root: Path | None) -> str:
    data = tcs.load_card(card, repo_root)
    return "\n".join([f"[판정 카드 {card}]",
                      f"카드 경로: {data.card_dir.as_posix()}",
                      f"사장님 원문: {(data.card_dir / 'ORDER.md').as_posix()}",
                      "카드와 사장님 원문은 직접 읽고, 표지에 적힌 항목만 판정한다."])


def subagent_start(payload: dict[str, Any]) -> dict[str, Any] | None:
    """SubagentStart — 큰 일 카드 창의 일꾼에게 카드 머리를 넣는다. 판정 일꾼에게는 경로만.

    판정 일꾼이면 창이 어떻든 `judge_agent` 줄(일꾼 번호)을 적어 둔다(`send_pre` 가 읽는다).
    """
    sid, agent = _sid(payload), str(payload.get("agent_id") or "")
    if sid and payload.get("agent_type") == JUDGE_TYPE and judge._ID_RE.fullmatch(agent):
        ol.append(_state_path(sid), "judge_agent", DEVICE, agent_id=agent)
    card = _big_card(payload)
    if not card:
        return None
    root = edits.project_root(payload)
    if payload.get("agent_type") == JUDGE_TYPE:
        return _context("SubagentStart", _judge_context(card, root))
    return _context("SubagentStart", tcs.brief_head(tcs.load_card(card, root)))


# ---------------------------------------------------------------- PreToolUse(Agent · Task)

def _suggest_tag(card: str, prompt: str) -> str:
    """돌려줄 표지. 지시문에 이 카드의 표지가 있으면 그 모양을 살리고, 없으면 `전부`."""
    found = _find_tag(prompt)
    if found and found[0] == card:
        return tcs.judge_tag(card, found[2] or None, goals=found[1] == "목표")
    return tcs.judge_tag(card)


def _judge_call(payload: dict[str, Any], sid: str, card: str) -> dict[str, Any] | None:
    """판정 일꾼 호출 — `judge_call` 을 적고, 표지 한 줄이 아니거나 백그라운드면 거절한다."""
    ti = _tool_input(payload)
    prompt = str(ti.get("prompt") or "")
    tag = parse_judge_tag(prompt)
    background = bool(ti.get("run_in_background"))
    tagged = bool(tag) and tag[0] == card and not background
    tcs.write_auto_items(card, DEVICE, edits.project_root(payload))  # 판정이 자동 항목을 받게 먼저 적는다
    ol.append(_state_path(sid), "judge_call", DEVICE, tool_use_id=payload.get("tool_use_id"),
              card=card, items=tag[2] if tag else [], tagged=tagged)
    if tagged:
        return None
    rule = "judge-background" if background else "judge-tag"
    return _refuse(sid, card, rule, MSG_JUDGE.format(tag=_suggest_tag(card, prompt)))


def _rewrite(payload: dict[str, Any], sid: str, card: str) -> dict[str, Any] | None:
    """`brief` 가 rewrite — 지시문 맨 앞에 머리를 붙이고 allow 를 함께 준다(enforce 에서만)."""
    if ol.mode(DEVICE) != "enforce":
        _gate(sid, card, "brief-rewrite", "log", "카드 머리를 붙였을 호출")
        return None
    ti = dict(_tool_input(payload))
    head = tcs.brief_head(tcs.load_card(card, edits.project_root(payload)))
    ti["prompt"] = head + "\n\n" + str(ti.get("prompt") or "")
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                   "permissionDecisionReason": MSG_REWRITE, "updatedInput": ti}}


def _worker_call(payload: dict[str, Any], sid: str, card: str) -> dict[str, Any] | None:
    """보통 일꾼 호출 — `brief` 값에 따라 그대로 두거나 · 거절하거나 · 머리를 붙인다."""
    way = ol.load_gate().get("brief", "start")
    prompt = str(_tool_input(payload).get("prompt") or "")
    if way not in ("deny", "rewrite") or has_brief_head(prompt, card):
        return None
    if way == "deny":
        return _refuse(sid, card, "brief-deny", MSG_NO_HEAD)
    return _rewrite(payload, sid, card)


def agent_pre(payload: dict[str, Any]) -> dict[str, Any] | None:
    """PreToolUse(Agent · Task). planner 호출은 어느 창에서나(거절되지 않았을 때) 적는다."""
    sid = _sid(payload)
    if not sid:
        return None
    kind = _tool_input(payload).get("subagent_type")
    card = _big_card(payload)
    out = None
    if card and kind == JUDGE_TYPE:
        out = _judge_call(payload, sid, card)
    elif card:
        out = _worker_call(payload, sid, card)
    denied = (out or {}).get("hookSpecificOutput", {}).get("permissionDecision") == "deny"
    if kind == PLANNER_TYPE and not denied:
        ol.append(_state_path(sid), "planner_call", DEVICE, tool_use_id=payload.get("tool_use_id"))
    return out


# ---------------------------------------------------------------- PreToolUse(SendMessage · Workflow)

def _is_judge_agent(payload: dict[str, Any], agent: str) -> bool:
    """받는 일꾼이 판정 일꾼인가 — `meta.json` 의 agentType, 없으면 이 창의 `judge_agent` 줄로 가린다."""
    if judge._meta_type(payload, agent) == JUDGE_TYPE:
        return True
    path = _state_path(_sid(payload))
    if not path.is_file():
        return False
    return any(r.get("k") == "judge_agent" and r.get("agent_id") == agent for r in ol.read(path))


def send_pre(payload: dict[str, Any]) -> dict[str, Any] | None:
    """SendMessage — 받는 일꾼이 판정 일꾼이면 거절한다. 다른 일꾼에게 가는 글은 건드리지 않는다."""
    card = _big_card(payload)
    to = str(_tool_input(payload).get("to") or "")
    if not card or not judge._ID_RE.fullmatch(to):
        return None
    if not _is_judge_agent(payload, to):
        return None
    return _refuse(_sid(payload), card, "judge-send", MSG_SEND)


def workflow_pre(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Workflow — `brief` 가 start 면 지나가게 둔다. deny · rewrite 면 큰 일 카드 창에서 거절한다."""
    if ol.load_gate().get("brief", "start") not in ("deny", "rewrite"):
        return None
    card = _big_card(payload)
    if not card:
        return None
    return _refuse(_sid(payload), card, "brief-workflow", MSG_WORKFLOW)


# ---------------------------------------------------------------- 나눠 보내기

def _route(payload: dict[str, Any]) -> dict[str, Any] | None:
    ev, tool = payload.get("hook_event_name"), payload.get("tool_name")
    if ev == "SubagentStart":
        return subagent_start(payload)
    if ev != "PreToolUse":
        return None
    if tool in AGENT_TOOLS:
        return agent_pre(payload)
    if tool == "SendMessage":
        return send_pre(payload)
    if tool == "Workflow":
        return workflow_pre(payload)
    return None


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """훅 입력 하나를 받아 카드 머리 넣기 · 판정 일꾼 지키기 · planner 적기를 한다.

    Args:
        payload: 훅 입력 그대로(SubagentStart 또는 PreToolUse).

    Returns:
        훅 출력(`hookSpecificOutput`). 할 일이 없거나 `off` 이거나 훅이 고장 나면 None.
    """
    if ol.mode(DEVICE) == "off":
        return None
    try:
        return _route(payload)
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        try:
            ol.log_error(DEVICE, f"{type(exc).__name__}: {exc}"[:300], payload.get("session_id"))
        except Exception:  # noqa: BLE001
            pass
        return None
