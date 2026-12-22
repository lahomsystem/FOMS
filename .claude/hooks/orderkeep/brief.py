"""일꾼 지시 훅 — 일꾼이 시작할 때 카드 머리를 넣고, 판정 일꾼은 표지 한 줄로만 부르게 한다(설계서 [C], U9).

도는 때: SubagentStart · PreToolUse(`Agent|Task|SendMessage|Workflow`).
일하는 창은 큰 일 카드가 붙은 창이다. 다만 planner 를 부른 것(`planner_call`)은 모든 창에서 적는다.

- SubagentStart: 보통 일꾼에게는 `additionalContext` 로 카드 머리(`task_card_state.brief_head`)를 넣는다.
  막는 일이 아니므로 log 에서도 넣는다. 판정 일꾼에게는 카드 경로와 `ORDER.md` 경로만 넣는다.
- PreToolUse(Agent · Task)
  - 판정 일꾼(`mockup-judge`): 지시문이 표지 한 줄과 같고 표지의 카드가 이 창의 카드면 손대지 않는다.
    백그라운드로 불러도 된다 — 보고는 일꾼이 끝날 때(SubagentStop, `judge_stop.py`) 카드에 적힌다
    (12-12 7판 고침: 이 창은 일꾼이 늘 백그라운드). 아니면 enforce 에서 거절하고 맞는 표지를 돌려준다.
    어느 쪽이든 `judge_call` 줄을 적는다. 표지가 맞으면 지문 기준 자리(`tree_wait` — 떨어진 프로세스가 뜬다,
    `tree_wait.py`) · 메인 뿌리(`tree_main`) · 메인을 혼자 쓰는 곳으로 볼지(`tree_main_mode`)도 함께 적는다.
  - 보통 일꾼: `order_gate.json` 의 `brief` 값이 `"deny"` 면 머리 줄이 없는 호출을 거절하고,
    `"rewrite"` 면 지시문 맨 앞에 머리를 붙여 `allow` 와 함께 돌려준다. `"start"`(처음 값)는 손대지 않는다.
  - auto 방식에서 `updatedInput` 만 주면 호출이 거절되고, `allow` 를 함께 주면 auto 검사를 건너뛴다(실측 4).
    그래서 `"rewrite"` 말고는 `updatedInput` 을 내지 않는다.
- PreToolUse(SendMessage): 받는 일꾼이 판정 일꾼이면 enforce 에서 거절한다(덧말 막기). 받는 이(`to`)는
  일꾼 번호일 수도, Agent 호출 때 붙인 이름(`name`)일 수도 있다 — 이름은 `judge_call` 줄의 `name` 으로 가린다.
  거절하지 않아 글이 가면 켜는 방식과 상관없이 `judge_sent`(일꾼 번호 · 이름 · 그 판정 호출 번호)를 남겨,
  그 일꾼의 보고를 [E1] 이 버리게 한다.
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
import task_card_words  # noqa: E402

from . import edits, judge, judge_tamper, tree_print, tree_wait  # noqa: E402

DEVICE = "brief"
AGENT_TOOLS = judge.TOOL_NAMES
JUDGE_TYPE = judge.JUDGE_TYPE
PLANNER_TYPE = "planner"
HEAD_LINE = "[작업 카드 머리 {card}]"
# 범위 낱말이 없는 `[판정 <카드>]` 는 `전부` 로 읽는다(12-15 사장님 결정 — 범위만 빠진 태그를 차단한 헛막음 1건)
JUDGE_TAG_RE = re.compile(r"\[판정 ([^\s\]]+)(?: (?:(전부|목표)|(#\d+(?: #\d+)*)))?\]")

MSG_NO_HEAD = "카드 머리가 없습니다. `python tools/harness/task_card.py brief-head` 출력을 넣어 다시 부르세요."
MSG_JUDGE = "판정 일꾼은 표지 한 줄로만 부릅니다. 지시문을 `{tag}` 한 줄로 바꿔 다시 부르세요."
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
        `전부` · `목표` 의 번호는 빈 목록이다. 범위가 없는 `[판정 <카드>]` 는 `전부` 다. 표지 한 줄이 아니면 None.
    """
    m = JUDGE_TAG_RE.fullmatch((text or "").strip())
    if not m:
        return None
    if m[2] or not m[3]:
        return m[1], m[2] or "전부", []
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
    return card if tcs.is_big(card, edits.project_root(payload)) else None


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
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", DEVICE, device=DEVICE, rule=rule,
              session=sid, card=card, reasons=[why], **{key: "deny"})
    if key == "would":  # 줄을 적은 뒤에 표시(적기가 틀어지면 다음에 다시 적는다)
        mark.parent.mkdir(parents=True, exist_ok=True)
        mark.write_text("", encoding="utf-8")


# ---------------------------------------------------------------- 출력 모양

def _context(event: str, text: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def _deny(reason: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def decision_of(out: dict[str, Any] | None) -> str | None:
    """훅 출력의 `permissionDecision`(없으면 None)."""
    return (out or {}).get("hookSpecificOutput", {}).get("permissionDecision")


def _refuse(sid: str, card: str | None, rule: str, reason: str) -> dict[str, Any] | None:
    """enforce 면 거절 출력, log 면 막았을 일만 적고 None."""
    decided = ol.mode(DEVICE)
    try:  # 줄을 못 적어도 막음 응답은 돌려준다(적기 고장은 hook_errors 에만 남긴다)
        _gate(sid, card, rule, decided, reason)
    except Exception as exc:  # noqa: BLE001 — 기록 실패가 막음을 삼키지 않게
        try:  # 오류 장부마저 못 적어도 막음 응답은 돌려준다
            ol.log_error(DEVICE, f"gate_log 적기 실패: {type(exc).__name__}: {exc}"[:300], sid)
        except Exception:  # noqa: BLE001
            pass
    return _deny(reason) if decided == "enforce" else None


# ---------------------------------------------------------------- SubagentStart

def _judge_context(card: str, repo_root: Path | None) -> str:
    data = tcs.load_card(card, repo_root)
    task_card_words.refresh_order_md(data)
    return "\n".join([f"[판정 카드 {card}]",
                      f"카드 경로: {data.card_dir.as_posix()}",
                      f"사장님 원문: {(data.card_dir / 'ORDER.md').as_posix()}",
                      "카드와 사장님 원문은 직접 읽고, 표지에 적힌 항목만 판정한다."]
                     + task_card_words.judge_lines(data))


def subagent_start(payload: dict[str, Any]) -> dict[str, Any] | None:
    """SubagentStart — 큰 일 카드 창의 일꾼에게 카드 머리를 넣는다. 판정 일꾼에게는 경로만.

    판정 일꾼이면 창이 어떻든 `judge_agent` 줄(일꾼 번호, meta.json 을 읽으면 그 판정 호출 번호도)을
    적어 둔다(`send_pre` 가 읽는다 — 이름으로 보낸 덧말을 일꾼 번호로 잇는다).
    """
    sid, agent = _sid(payload), str(payload.get("agent_id") or "")
    if sid and payload.get("agent_type") == JUDGE_TYPE and judge._ID_RE.fullmatch(agent):
        call_id = (judge.meta_of(payload, agent) or {}).get("toolUseId") or ""
        ol.append(_state_path(sid), "judge_agent", DEVICE, agent_id=agent, tool_use_id=str(call_id))
    card = _big_card(payload)
    if not card:
        return None
    root = edits.project_root(payload)
    if payload.get("agent_type") == JUDGE_TYPE:
        return _context("SubagentStart", _judge_context(card, root))
    data = tcs.load_card(card, root)
    task_card_words.refresh_order_md(data)
    return _context("SubagentStart", tcs.brief_head(data))


# ---------------------------------------------------------------- PreToolUse(Agent · Task)

def _suggest_tag(card: str, prompt: str) -> str:
    """돌려줄 표지. 지시문에 이 카드의 표지가 있으면 그 모양을 살리고, 없으면 `전부`."""
    found = _find_tag(prompt)
    if found and found[0] == card:
        return tcs.judge_tag(card, found[2] or None, goals=found[1] == "목표")
    return tcs.judge_tag(card)


def _tamper_fields(payload: dict[str, Any], sid: str, card: str) -> dict[str, int]:
    """부를 때의 "셸이 장부를 건드림" 항목 번호(`tamper_no`)와 마지막 `tamper` 줄 번호(`tamper_upto`).

    판정 훅은 이 두 칸으로만 그 항목의 판정을 받는다 — 판정하는 동안 생긴 `tamper` 줄은 합격이 덮지 못하고,
    부른 뒤 항목이 늘어도 엉뚱한 항목에 붙지 않는다. 못 재면 고장 줄만 남기고 빈 사전(그 항목은 판정을 못 받는다).
    """
    try:
        return judge_tamper.call_fields(card, edits.project_root(payload))
    except Exception as exc:  # noqa: BLE001 — judge_call 은 그대로 적는다
        tree_print._log(DEVICE, f"판정 전 '셸이 장부를 건드림' 번호를 재지 못함: {type(exc).__name__}: {exc}", sid)
        return {}


def _judge_call(payload: dict[str, Any], sid: str, card: str) -> dict[str, Any] | None:
    """판정 일꾼 호출 — `judge_call` 을 적고, 표지 한 줄이 아니면 거절한다(백그라운드는 막지 않는다)."""
    ti = _tool_input(payload)
    prompt = str(ti.get("prompt") or "")
    tag = parse_judge_tag(prompt)
    tagged = bool(tag) and tag[0] == card
    try:  # 판정이 자동 항목을 받게 먼저 적는다. 뜻밖의 예외가 새면 judge_call 줄이 안 적힌다
        tcs.write_auto_items(card, DEVICE, edits.project_root(payload))
    except Exception as exc:  # noqa: BLE001 — 고장 줄만 남기고 judge_call 은 그대로 적는다
        tree_print._log(DEVICE, f"판정 전 자동 항목을 적지 못함: {type(exc).__name__}: {exc}", sid)
    named = {"name": str(ti["name"])} if ti.get("name") else {}  # SendMessage 가 이 이름으로도 보낸다
    # 작업 폴더 지문 — 판정하는 동안 셸로 고친 파일까지 [E1] 이 잡는다(표지가 틀린 호출은 어차피 버려져 재지 않는다)
    # tree_wait · tree_main · tree_main_mode — 기준은 떨어진 프로세스가 뜨고 기다리지 않는다. 예외는 안에서 삼킨다
    tree = tree_wait.call_fields(payload, sid, DEVICE, card) if tagged else {}
    tamper = _tamper_fields(payload, sid, card) if tagged else {}
    ol.append(_state_path(sid), "judge_call", DEVICE, tool_use_id=payload.get("tool_use_id"),
              card=card, items=tag[2] if tag else [], tagged=tagged, **named, **tree, **tamper)
    if tagged:
        return None
    return _refuse(sid, card, "judge-tag", MSG_JUDGE.format(tag=_suggest_tag(card, prompt)))


def _light_call(payload: dict[str, Any], sid: str) -> None:
    """가벼운 카드 창의 판정 일꾼 호출 — 호출 줄은 적지 않고 `judge_light` 줄(시각 · 호출 번호 · 카드)만 남긴다.

    끝날 때 두 길이 이 줄을 보고 실패로 세지 않는다(`judge_light.py`) — 호출 번호와 카드가 함께 맞고 지금도 가벼우면
    '가벼운 카드' 글(`MSG_LIGHT`), 도는 사이 큰 일이 됐으면 다시 부르라는 글(`MSG_TURNED_BIG`), 호출 번호만 맞고
    창의 카드가 바뀌었으면 지금 카드에서 다시 부르라는 글(`MSG_CARD_CHANGED`)로 버린다. 카드가 없는 창은 판정 훅이
    아무것도 하지 않으니 적지 않는다."""
    card = judge._window_card(sid)
    if card and payload.get("tool_use_id"):
        ol.append(_state_path(sid), "judge_light", DEVICE, tool_use_id=payload.get("tool_use_id"), card=card)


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
    elif kind == JUDGE_TYPE:
        _light_call(payload, sid)
    if kind == PLANNER_TYPE and decision_of(out) != "deny":
        ol.append(_state_path(sid), "planner_call", DEVICE, tool_use_id=payload.get("tool_use_id"))
    return out


# ---------------------------------------------------------------- PreToolUse(SendMessage · Workflow)

def _rows(sid: str) -> list[dict[str, Any]]:
    path = _state_path(sid)
    return ol.read(path) if path.is_file() else []


def _agent_of_call(rows: list[dict[str, Any]], call_id: str) -> str:
    """판정 호출 번호로 일꾼 번호를 찾는다(`judge_agent` · `judge_seen` 줄). 아직 모르면 빈 글."""
    hits = [str(r.get("agent_id") or "") for r in rows
            if r.get("k") in ("judge_agent", "judge_seen") and call_id and r.get("tool_use_id") == call_id]
    return next((a for a in hits if a), "")


def _call_of_agent(payload: dict[str, Any], rows: list[dict[str, Any]], agent: str) -> str:
    """일꾼 번호로 그 판정 호출 번호를 찾는다(meta.json · `judge_agent` · `judge_seen`). 모르면 빈 글."""
    found = (judge.meta_of(payload, agent) or {}).get("toolUseId")
    if found:
        return str(found)
    hits = [str(r.get("tool_use_id") or "") for r in rows
            if r.get("k") in ("judge_agent", "judge_seen") and r.get("agent_id") == agent]
    return next((c for c in hits if c), "")


def judge_targets(payload: dict[str, Any], to: str) -> list[dict[str, str]]:
    """SendMessage 의 받는 이가 판정 일꾼이면 [{agent_id, name, call}, …], 아니면 빈 목록.

    받는 이가 이 창 `judge_call` 줄의 `name` 과 같으면 이름으로 보낸 것이다. 같은 이름으로 부른 판정이
    여럿이면 어느 일꾼에게 닿을지 모르니, 아직 보고를 맡지 않은(`judge_seen` 없는) 호출을 모두 담는다
    (모두 보고를 맡았으면 마지막 것 하나). 일꾼 번호는 판정 호출 번호 → `judge_agent` 줄로 잇고,
    아직 모르면 빈 글로 둔다([E1] 은 호출 번호로도 잇는다). 이름이 아니면 일꾼 번호로 보고
    meta.json 의 agentType 이나 `judge_agent` 줄로 가린다.
    """
    rows = _rows(_sid(payload))
    named = [r for r in rows if r.get("k") == "judge_call" and r.get("name") == to]
    if named:
        seen = {r.get("tool_use_id") for r in rows if r.get("k") == "judge_seen"}
        live = [r for r in named if r.get("tool_use_id") not in seen] or named[-1:]
        out = []
        for r in live:
            call_id = str(r.get("tool_use_id") or "")
            out.append({"agent_id": _agent_of_call(rows, call_id), "name": to, "call": call_id})
        return out
    if not judge._ID_RE.fullmatch(to):
        return []
    known = any(r.get("k") == "judge_agent" and r.get("agent_id") == to for r in rows)
    if not known and judge._meta_type(payload, to) != JUDGE_TYPE:
        return []
    return [{"agent_id": to, "name": "", "call": _call_of_agent(payload, rows, to)}]


def send_pre(payload: dict[str, Any]) -> dict[str, Any] | None:
    """SendMessage — 받는 일꾼이 판정 일꾼이면 큰 일 카드 창에서 enforce 에 거절한다.

    거절하지 않아 글이 가면(log · 가벼운 카드 · 카드 없음) 켜는 방식과 상관없이 `judge_sent` 줄을 남긴다.
    [E1] 이 이 줄을 보고 그 일꾼의 보고를 어느 길로 오든 버린다. 다른 일꾼에게 가는 글은 건드리지 않는다.
    """
    sid = _sid(payload)
    to = str(_tool_input(payload).get("to") or "")
    targets = judge_targets(payload, to) if sid and to else []
    if not targets:
        return None
    card = _big_card(payload)
    out = _refuse(sid, card, "judge-send", MSG_SEND) if card else None
    if decision_of(out) != "deny":
        for target in targets:
            ol.append(_state_path(sid), "judge_sent", DEVICE, tool_use_id=payload.get("tool_use_id"), **target)
    return out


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
