"""판정 옮겨 적기 훅 — 판정 일꾼의 보고를 카드에 옮겨 적는다(설계서 [E1], U10).

도는 때: PostToolUse(`Agent|Task`). SubagentStop 은 쓰지 않는다 — auto 방식에서는 그 입력에
마지막 말(`last_assistant_message`)이 오지 않는다(실측). 보고 글은 `tool_response` 에서 읽는다.

- bypass 방식: `tool_response.content[].text`
- auto 방식: `tool_response.handbackReport.text` (이때 `content` 에는 안내문만 온다)
- 백그라운드로 부르면 `status: "async_launched"` 만 오고 일꾼 종류도 보고 글도 없다 → 적지 않는다.

짝 맞추기는 이 뒤 훅의 `tool_use_id` 로 [C] 가 적은 `judge_call` 줄을 찾는 한 길뿐이다.
auto 보고에 딸려 오는 `handbackReport.toolUseId` 는 일꾼을 부른 호출의 번호가 아니라 일꾼이
보고할 때 쓴 도구 호출의 번호라서(실측 16) 쓰지 않는다.

적는 것: 보고 글 전문을 `tasks/<카드>/verdicts/<agentId>.md` 에 두고(바이트 그대로),
`events.jsonl` 에 verdict · goal_check · new_area 줄을 덧붙인다. 줄의 `report` 칸은 그 파일의
sha256 이다. 읽을 때의 유효 조건은 `task_card_state_items.valid_judge_rows` 가 따진다.

조건이 하나라도 어긋나면 아무것도 적지 않고 `gate_log.jsonl` 에 까닭을 남기며 총괄에게 알린다.
켜는 방식이 `log` 여도 적는다(장부 적기는 log 에서도 한다, §3.1-4). `off` 일 때만 쉰다.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
from task_card_state_items import ITEM_KINDS, build_items  # noqa: E402
from task_card_state_load import CardData  # noqa: E402

from . import edits  # noqa: E402

DEVICE = "judge"
JUDGE_TYPE = "mockup-judge"
TOOL_NAMES = ("Agent", "Task")
RESULTS = ("pass", "fail")
_BLOCK_RE = re.compile(r"```judge-json[ \t]*\r?\n(.*?)```", re.S)
_ID_RE = re.compile(r"[A-Za-z0-9_-]+")
NEW_AREA_ITEM = "새 탭 · 새 영역: {file}"
JUDGE_KINDS = ("verdict", "goal_check", "new_area")


class Skip(Exception):
    """조건이 어긋나 적지 않는다. 글은 까닭이다."""


# ---------------------------------------------------------------- 입력 읽기

def _response(payload: dict[str, Any]) -> dict[str, Any]:
    """`tool_response` 를 사전으로. 글로 오면 JSON 으로 풀어 본다."""
    resp = payload.get("tool_response")
    if isinstance(resp, str):
        try:
            resp = json.loads(resp)
        except ValueError:
            return {}
    return resp if isinstance(resp, dict) else {}


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [c.get("text", "") if isinstance(c, dict) else str(c) for c in content]
        return "\n".join(p for p in parts if isinstance(p, str) and p)
    return ""


def _report_text(resp: dict[str, Any]) -> str:
    """보고 글. auto 는 `handbackReport.text`, 그 밖에는 `content`."""
    hand = resp.get("handbackReport")
    if isinstance(hand, dict) and isinstance(hand.get("text"), str) and hand["text"].strip():
        return hand["text"]
    return _content_text(resp.get("content"))


def _window_card(sid: str) -> str | None:
    """이 창에 지금 열려 있는 카드 이름. 없거나 닫힌 카드면 None(`edits.current_card` 와 같은 뜻)."""
    if not _ID_RE.fullmatch(sid):
        return None
    return edits.current_card(sid)


def _judge_call(sid: str, tool_use_id: Any) -> dict[str, Any] | None:
    """뒤 훅의 `tool_use_id` 와 같은 `judge_call` 줄(마지막 것). 짝은 이 값으로만 맞춘다."""
    path = ol.tasks_root() / "_sessions" / sid / "state.jsonl"
    if not tool_use_id or not path.is_file():
        return None
    hits = [r for r in ol.read(path)
            if r.get("k") == "judge_call" and r.get("tool_use_id") == tool_use_id]
    return hits[-1] if hits else None


def _meta_type(payload: dict[str, Any], agent: str) -> str | None:
    """`agent-<id>.meta.json` 의 agentType. 파일이 없거나 못 읽으면 None(따지지 않는다)."""
    tp = payload.get("transcript_path")
    if not tp:
        return None
    meta = Path(str(tp)).parent / str(payload.get("session_id")) / "subagents" / f"agent-{agent}.meta.json"
    try:
        return json.loads(meta.read_text(encoding="utf-8")).get("agentType")
    except (OSError, ValueError, AttributeError):
        return None


# ---------------------------------------------------------------- 적는 조건 1~4

def _check_call(payload: dict[str, Any], resp: dict[str, Any], call: dict[str, Any] | None) -> str:
    """조건 1 · 2 · 3 을 따지고 일꾼 번호를 낸다. 어긋나면 `Skip`."""
    status = resp.get("status")
    if status == "async_launched":
        raise Skip("백그라운드로 불러 보고 글이 오지 않았습니다(async_launched)")
    if status != "completed":
        raise Skip(f"일꾼이 끝나지 않았습니다(status={status})")
    if resp.get("agentType") != JUDGE_TYPE:
        raise Skip(f"일꾼 종류가 {JUDGE_TYPE} 가 아닙니다({resp.get('agentType')})")
    agent = str(resp.get("agentId") or "")
    if not _ID_RE.fullmatch(agent):
        raise Skip("일꾼 번호(agentId)를 읽지 못했습니다")
    meta = _meta_type(payload, agent)
    if meta is not None and meta != JUDGE_TYPE:
        raise Skip(f"일꾼 기록(meta.json)의 종류가 {JUDGE_TYPE} 가 아닙니다({meta})")
    if call is None:
        raise Skip("이 호출의 judge_call 줄이 없습니다(표지 한 줄로 부르지 않았거나 짝이 안 맞음)")
    if not call.get("tagged"):
        raise Skip("지시문이 표지 한 줄이 아니었습니다(tagged 가 거짓)")
    return agent


def _check_first(cdir: Path, rows: list[dict[str, Any]], agent: str) -> None:
    """조건 4 — 일꾼마다 첫 보고만 받는다."""
    if (cdir / "verdicts" / f"{agent}.md").exists():
        raise Skip("같은 일꾼의 두 번째 보고입니다")
    if any(r.get("k") in JUDGE_KINDS and r.get("agent") == agent for r in rows):
        raise Skip("같은 일꾼의 두 번째 보고입니다")


# ---------------------------------------------------------------- 보고 읽기(조건 5)

def _parse(text: str, card: str) -> dict[str, Any]:
    """보고 글 끝의 `judge-json` 덩어리(마지막 것)를 읽는다."""
    blocks = _BLOCK_RE.findall(text)
    if not blocks:
        raise Skip("보고 끝에 judge-json 덩어리가 없습니다")
    try:
        report = json.loads(blocks[-1])
    except ValueError:
        raise Skip("judge-json 을 읽지 못했습니다") from None
    if not isinstance(report, dict):
        raise Skip("judge-json 모양이 맞지 않습니다")
    if report.get("card") != card:
        raise Skip(f"judge-json 의 카드({report.get('card')})가 이 창의 카드가 아닙니다")
    return report


def _entries(report: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = report.get(key) or []
    if not isinstance(value, list) or not all(isinstance(e, dict) for e in value):
        raise Skip(f"judge-json 의 {key} 모양이 맞지 않습니다")
    return value


def _number(entry: dict[str, Any], key: str) -> int:
    try:
        return int(entry[key])
    except (KeyError, TypeError, ValueError):
        raise Skip(f"판정 줄의 {key} 를 읽지 못했습니다") from None


def _result(entry: dict[str, Any]) -> str:
    if entry.get("result") not in RESULTS:
        raise Skip(f"result 는 pass · fail 둘뿐입니다({entry.get('result')})")
    return str(entry["result"])


def _allowed(call: dict[str, Any], real: set[int]) -> set[int]:
    """판정을 받을 수 있는 항목. `judge_call` 에 번호가 적혔으면 그 안, 비었으면(전부 · 목표) 카드 항목 전부."""
    items = call.get("items")
    if not isinstance(items, list) or not items:
        return real
    nums = set()
    for x in items:
        text = str(x).lstrip("#")
        if text.isdigit():
            nums.add(int(text))
    return nums


def _numbering(rows: list[dict[str, Any]]) -> list[tuple[int, dict[str, Any]]]:
    """항목 줄과 그 번호(`build_items` 와 같은 센 법: 시안 칸 · 조각 · 기준 · 완료 항목 줄 차례)."""
    out = []
    for row in rows:
        if row.get("k") in ITEM_KINDS:
            out.append((len(out) + 1, row))
    return out


# ---------------------------------------------------------------- 옮길 줄 만들기

def _goal_ok(no: int, checks: list[dict[str, Any]]) -> bool:
    """목표 기준은 goal_checks 에 그 항목의 줄이 있고 모두 pass 이며 반례가 비었을 때만 합격이다."""
    mine = [c for c in checks if _number(c, "item") == no]
    return bool(mine) and all(c.get("result") == "pass" and not str(c.get("counterexample") or "").strip()
                              for c in mine)


def _plan_goal_checks(checks: list[dict[str, Any]], allowed: set[int]) -> list[tuple[str, dict]]:
    out = []
    for c in checks:
        no = _number(c, "item")
        if no not in allowed:
            raise Skip(f"judge_call 에 없던 항목의 목표 확인입니다(#{no})")
        out.append(("goal_check", {
            "item": no, "clause": c.get("clause"), "target": str(c.get("target") or ""),
            "measures": str(c.get("measures") or ""),
            "counterexample": str(c.get("counterexample") or ""), "result": _result(c)}))
    return out


def _plan_verdicts(verdicts: list[dict[str, Any]], checks: list[dict[str, Any]],
                   goals: set[int], allowed: set[int]) -> list[tuple[str, dict]]:
    out = []
    for v in verdicts:
        no = _number(v, "item")
        if no not in allowed:
            raise Skip(f"judge_call 에 없던 항목의 판정입니다(#{no})")
        result = _result(v)
        if no in goals and result == "pass" and not _goal_ok(no, checks):
            result = "fail"
        out.append(("verdict", {"item": no, "result": result, "evidence": str(v.get("evidence") or ""),
                                "quote": str(v.get("quote") or "")}))
    return out


def _plan_new_areas(areas: list[dict[str, Any]], rows: list[dict[str, Any]]) -> list[tuple[str, dict]]:
    """새 탭 · 새 영역. 불합격이면 완료 항목 "새 탭 · 새 영역: <파일>"을 만들어 불합격 판정을 건다."""
    numbered = _numbering(rows)
    nxt = len(numbered) + 1
    known = {str(r.get("item")): no for no, r in numbered if r.get("k") == "check"}
    out: list[tuple[str, dict]] = []
    for a in areas:
        file, result = str(a.get("file") or ""), _result(a)
        out.append(("new_area", {"file": file, "what": str(a.get("what") or ""), "result": result}))
        text = NEW_AREA_ITEM.format(file=file)
        if text not in known and result == "fail":
            out.append(("check", {"item": text, "kind": "화면", "auto": None}))
            known[text], nxt = nxt, nxt + 1
        if text in known:
            out.append(("verdict", {"item": known[text], "result": result, "evidence": file,
                                    "quote": str(a.get("what") or "")}))
    return out


def _plan(report: dict[str, Any], rows: list[dict[str, Any]], call: dict[str, Any]) -> list[tuple[str, dict]]:
    """보고 하나를 장부 줄 목록으로. 하나라도 어긋나면 `Skip`(아무것도 적지 않는다)."""
    items = build_items(CardData(name="", repo_root=Path("."), window=0, events=rows))
    real = {it["no"] for it in items}
    goals = {it["no"] for it in items if it["kind"] == "goal"}
    allowed = _allowed(call, real) & real
    checks = _entries(report, "goal_checks")
    plan = _plan_goal_checks(checks, allowed)
    plan += _plan_verdicts(_entries(report, "verdicts"), checks, goals, allowed)
    return plan + _plan_new_areas(_entries(report, "new_areas"), rows)


# ---------------------------------------------------------------- 적기 · 알리기

def _store(cdir: Path, agent: str, text: str) -> str:
    """보고 글 전문을 바이트 그대로 두고 sha256 을 낸다."""
    path = cdir / "verdicts" / f"{agent}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    try:
        with open(path, "xb") as fh:
            fh.write(data)
    except FileExistsError:
        raise Skip("같은 일꾼의 두 번째 보고입니다") from None
    return hashlib.sha256(data).hexdigest()


def _record(payload: dict[str, Any], resp: dict[str, Any], card: str,
            call: dict[str, Any] | None) -> list[tuple[str, dict]]:
    """조건을 따지고 판정을 옮겨 적는다. 적은 줄 목록을 낸다."""
    agent = _check_call(payload, resp, call)
    cdir = ol.tasks_root() / card
    events = cdir / "events.jsonl"
    if not events.is_file():
        raise Skip("카드 장부(events.jsonl)가 없습니다")
    rows = ol.read(events)
    _check_first(cdir, rows, agent)
    text = _report_text(resp)
    plan = _plan(_parse(text, card), rows, call or {})
    sha = _store(cdir, agent, text)
    for kind, fields in plan:
        ol.append(events, kind, DEVICE, agent=agent, report=sha, **fields)
    return plan


def _out(message: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}


def _skip(sid: str, card: str, why: str) -> dict[str, Any]:
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", DEVICE, device=DEVICE,
              rule="judge-skip", session=sid, card=card, reasons=[why])
    return _out(f"판정 보고를 카드 {card} 에 옮겨 적지 않았습니다 — {why}. "
                "판정 일꾼은 표지 한 줄로, 앞에서 불러 주세요. 보고 끝에는 judge-json 덩어리가 있어야 합니다.")


def _done(card: str, plan: list[tuple[str, dict]]) -> dict[str, Any]:
    votes = [f for k, f in plan if k == "verdict"]
    ok = sum(1 for v in votes if v["result"] == "pass")
    return _out(f"판정 보고를 카드 {card} 에 옮겨 적었습니다 — 합격 {ok} · 불합격 {len(votes) - ok}. "
                "남은 항목은 카드 요약으로 확인하세요.")


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """PostToolUse(Agent|Task) 입력 하나를 받아 판정 일꾼 보고를 카드에 옮겨 적는다.

    Args:
        payload: 훅 입력 그대로(`session_id` · `tool_use_id` · `tool_response` …).

    Returns:
        총괄에게 알릴 `additionalContext` 출력. 판정 일꾼 호출이 아니거나 카드가 없거나
        `off` 이면 None.
    """
    if payload.get("tool_name") not in TOOL_NAMES or ol.mode(DEVICE) == "off":
        return None
    sid = str(payload.get("session_id") or "")
    card = _window_card(sid)
    if not card:
        return None
    resp = _response(payload)
    call = _judge_call(sid, payload.get("tool_use_id"))
    if call is None and resp.get("agentType") != JUDGE_TYPE:
        return None
    try:
        plan = _record(payload, resp, card, call)
    except Skip as skip:
        return _skip(sid, card, str(skip))
    return _done(card, plan)
