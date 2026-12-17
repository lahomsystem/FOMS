"""판정 옮겨 적기 훅 — 판정 일꾼의 보고를 카드에 옮겨 적는다(설계서 [E1], U10).

길은 둘이고, 검사 · 적기는 같은 함수(`record`)를 탄다.

- SubagentStop(`judge_stop.py`): 일꾼이 끝날 때. 보고 글은 입력의 `last_assistant_message`.
  백그라운드로 부른 일꾼은 이 길로만 적힌다(12-12 7판 고침: 이 창은 일꾼이 늘 백그라운드로 뜬다).
  auto 방식 창에서 백그라운드로 부르면 이 입력에 마지막 말이 오지 않아 못 적는다(실측) — 앞에서 부르게 한다.
- PostToolUse(`Agent|Task`, 이 파일의 `handle`): 앞에서 부른 일꾼이 끝났을 때. 보고 글은 `tool_response`.
  - bypass 방식: `tool_response.content[].text`
  - auto 방식: `tool_response.handbackReport.text` (이때 `content` 에는 안내문만 온다)
  - 백그라운드면 `status: "async_launched"` 만 온다 → 적지 않고 "일꾼이 끝날 때 적힌다"고만 알린다.

짝 맞추기는 일꾼을 부른 호출의 `tool_use_id` 로 [C] 가 적은 `judge_call` 줄을 찾는 한 길뿐이다
(PostToolUse 는 입력의 `tool_use_id`, SubagentStop 은 `agent-<id>.meta.json` 의 `toolUseId`).
auto 보고에 딸려 오는 `handbackReport.toolUseId` 는 일꾼을 부른 호출의 번호가 아니라 일꾼이
보고할 때 쓴 도구 호출의 번호라서(실측 16) 쓰지 않는다.

같은 일꾼의 보고는 한 번만 맡는다(`take_report`, 두 길이 함께) — 처음 맡을 때 창 장부에 `judge_seen` 을
남기고, 그 뒤의 보고(SendMessage 로 다시 깨운 Stop · 다른 호출 번호로 온 PostToolUse)는 결과와 상관없이
버린다. 덧말을 받은 일꾼(`judge_sent` 줄, [C] 가 켜는 방식과 상관없이 적는다)의 보고도 버린다.
판정하는 동안(`judge_call` 뒤) 그 카드에 고친 파일 줄(`edit` · `shell`)이나 총괄 주장 줄이 생겼으면
적지 않는다(판정 줄 시각이 끝난 때라 낡은 합격이 새것처럼 읽힌다). 커밋(`shell-commit`)은 세지 않는다.
장부가 못 잡는 셸 고침(`.py` · `.md` 등)은 부를 때와 적을 때의 작업 폴더 지문(`tree_print.py`)을 견줘 잡는다.
장부를 못 읽거나 · 잠금을 못 잡거나 · 쓰기에 실패해도 흔적 없이 사라지지 않게 까닭을 남기고 버린다.
보고 읽기와 줄 만들기(순수 함수)는 `judge_plan.py` 에 있다.

적는 것: 보고 글 전문을 `tasks/<카드>/verdicts/<agentId>.md` 에 두고(바이트 그대로),
`events.jsonl` 에 verdict · goal_check · new_area 줄을 덧붙인다. 줄의 `report` 칸은 그 파일의
sha256 이다. 읽을 때의 유효 조건은 `task_card_state_items.valid_judge_rows` 가 따진다.

조건이 하나라도 어긋나면 아무것도 적지 않고 `gate_log.jsonl` 에 까닭을 남기며 총괄에게 알린다.
켜는 방식이 `log` 여도 적는다(장부 적기는 log 에서도 한다, §3.1-4). `off` 일 때만 쉰다.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
from sha_builtin import sha256  # noqa: E402
from task_card_state_load import ranges_from_events  # noqa: E402

from . import edits, judge_tamper, judge_tree, tree_print  # noqa: E402
from .judge_light import CARD_CHANGED, LIGHT, TURNED_BIG, is_light, light_kind  # noqa: E402,F401 — 두 길이 함께 쓴다
from .judge_tree import (  # noqa: E402,F401 — 지문 버림 글은 judge_tree.py, 이름은 여기서 다시 내보낸다
    MSG_MAIN_MOVED,
    MSG_MAIN_UNSURE,
    TreeSkip,
)
from .judge_plan import (  # noqa: E402,F401 — 보고 읽기 · 줄 만들기는 judge_plan.py, 이름은 여기서 다시 내보낸다
    Skip,
    _parse,
    _plan,
    drop_note,
)

DEVICE = "judge"
JUDGE_TYPE = "mockup-judge"
TOOL_NAMES = ("Agent", "Task")
_ID_RE = re.compile(r"[A-Za-z0-9_-]+")
JUDGE_KINDS = ("verdict", "goal_check", "new_area")
# 판정 유효성을 줄 시각으로 따지는 총괄 주장 줄(task_card_state_items 의 released_claims)
CLAIM_KINDS = ("no-mockup", "small", "already")
# 판정하는 동안 생기면 판정을 버리는 고친 파일 줄. `shell-commit` 은 파일 내용을 바꾸지 않고 이미
# `edit` · `shell` 줄로 잡힌 고침을 커밋으로 옮길 뿐이라 세지 않는다(커밋만 해도 버려지던 결함).
EDIT_KINDS = ("edit", "shell")
# 장부를 못 읽거나(사슬 깨짐) · 잠금을 3초 안에 못 잡거나 · 파일 쓰기에 실패한 경우. 판정은 버리고 까닭을 남긴다.
LEDGER_ERRORS = (ol.LedgerError, TimeoutError, OSError)
MSG_CHANGED = "판정하는 동안 파일이 고쳐졌으니 판정 일꾼을 다시 불러 주세요"
CLAIM_WORDS = {"no-mockup": "시안이 없는 일", "small": "작은 화면", "already": "이미 있다고 함"}
MSG_CLAIMED = "판정하는 동안 총괄이 판정 없이 풀어 주는 줄('{kind}')을 새로 적었으니 판정 일꾼을 다시 불러 주세요"
MSG_NO_CALL = "이 보고가 어느 판정 호출의 것인지 찾지 못했습니다. 판정 일꾼을 표지 한 줄로 부르지 않았거나 호출 기록이 맞지 않습니다. 표지 한 줄로 다시 불러 주세요"
MSG_UNTAGGED = "지시문이 표지 한 줄이 아니었습니다. 판정 일꾼을 표지 한 줄로 다시 불러 주세요"
# 호출 줄 없는 판정 보고 셋 — 두 길(여기 · `judge_stop`)이 `light_kind` 로 같이 가른다(`judge_light.py`). 지금 카드가
# 가벼우면 MSG_LIGHT(다시 불러도 안 적히니 꼬리 없음). `judge_light` 줄이 호출 번호 · 카드 둘 다 맞고 그 사이 큰 일이
# 됐으면 MSG_TURNED_BIG, 호출 번호만 맞고 카드가 다르면 MSG_CARD_CHANGED — 둘 다 다시 부르면 적힌다.
MSG_LIGHT = "이 창의 카드는 큰 일 카드가 아니라서 판정을 적지 않습니다. 판정은 큰 일 카드에만 적힙니다"
MSG_TURNED_BIG = ("판정 일꾼을 부를 때는 가벼운 카드였는데 일꾼이 도는 사이 큰 일 카드가 되었습니다. "
                  "이 판정은 적지 않았으니 판정 일꾼을 표지 한 줄로 다시 불러 주세요")
MSG_CARD_CHANGED = ("판정 일꾼을 부른 뒤 창의 카드가 바뀌었습니다. "
                    "이 판정은 적지 않았으니 지금 카드에서 판정 일꾼을 표지 한 줄로 다시 불러 주세요")
# 판정 보고에 적을 줄이 0개일 때. 화면 글(`MSG_EMPTY`)과, 백그라운드 길에서 총괄에게 넘길 까닭(`MSG_NOTHING`).
MSG_NOTHING = "판정 보고에 합격 · 불합격을 매긴 항목이 하나도 없어 적을 것이 없었습니다"
MSG_EMPTY = ("판정 보고에 합격 · 불합격을 매긴 항목이 하나도 없어 카드 {card} 에 적을 것이 없었습니다. "
             "판정이 필요하면 판정 일꾼을 다시 불러 주세요.")
MSG_SECOND = "같은 일꾼의 두 번째 보고입니다"
MSG_SENT = "판정 일꾼에게 덧말을 보낸 뒤의 보고입니다"
MSG_ASYNC = ("판정 일꾼을 백그라운드로 불렀습니다. 판정은 일꾼이 끝날 때 카드에 적힙니다. "
             "판정이 끝날 때까지는 파일을 고치지 마세요. 그사이에 고치면 판정이 버려집니다.")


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


def _meta_paths(payload: dict[str, Any], agent: str) -> list[Path]:
    """`agent-<id>.meta.json` 이 있을 자리. 일꾼 기록 옆(SubagentStop) · 총괄 기록 이름 폴더 아래."""
    name = f"agent-{agent}.meta.json"
    out = []
    atp = payload.get("agent_transcript_path")
    if atp:
        out.append(Path(str(atp)).parent / name)
    tp = payload.get("transcript_path")
    if tp:
        out.append(Path(str(tp)).parent / str(payload.get("session_id")) / "subagents" / name)
        out.append(Path(str(tp)).with_suffix("") / "subagents" / name)
    return out


def meta_of(payload: dict[str, Any], agent: str) -> dict[str, Any] | None:
    """`agent-<id>.meta.json` 내용(agentType · toolUseId …). 파일이 없거나 못 읽으면 None."""
    for meta in _meta_paths(payload, agent):
        if not meta.is_file():
            continue
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None
    return None


def _meta_type(payload: dict[str, Any], agent: str) -> str | None:
    """`agent-<id>.meta.json` 의 agentType. 파일이 없거나 못 읽으면 None(따지지 않는다)."""
    return (meta_of(payload, agent) or {}).get("agentType")


def _state_path(sid: str) -> Path:
    return ol.tasks_root() / "_sessions" / sid / "state.jsonl"


def mark_seen(sid: str, tool_use_id: Any, agent: str) -> bool:
    """이 일꾼의 보고를 맡았다는 표시(`judge_seen`)를 남긴다. 이미 있으면 남기지 않고 False.

    두 길(SubagentStop · PostToolUse)이 함께 쓴다. 같은 일꾼의 `judge_seen` 이 호출 번호와 상관없이
    하나라도 있으면 False 다 — 첫 보고가 버려진 뒤 다른 호출 번호로 다시 들이미는 길도 막는다.
    읽기와 덧붙이기를 잠금 하나로 묶어, 같은 일꾼의 보고 둘이 함께 와도 하나만 True 를 받는다.
    """
    def plan(rows: list[dict[str, Any]]) -> list[tuple[str, dict]]:
        if any(r.get("k") == "judge_seen" and r.get("agent_id") == agent for r in rows):
            return []
        return [("judge_seen", {"tool_use_id": tool_use_id, "agent_id": agent})]

    return bool(ol.append_planned(_state_path(sid), DEVICE, plan))


def _was_sent(sid: str, agent: str, call_id: str = "") -> bool:
    """이 일꾼에게 덧말(SendMessage)이 갔나 — [C] 의 `send_pre` 가 남긴 `judge_sent` 줄로 가린다.

    일꾼 번호가 같거나, 판정 호출 번호(`call`)가 같으면 간 것으로 본다. 이름으로 보낸 덧말은 보낼 때
    일꾼 번호를 아직 모를 수 있어서, 이름 → `judge_call` 줄의 호출 번호로 이어 둔 `call` 칸으로 잇는다.
    """
    path = _state_path(sid)
    if not path.is_file():
        return False
    return any(r.get("k") == "judge_sent" and ((agent and r.get("agent_id") == agent)
                                               or (call_id and r.get("call") == call_id))
               for r in ol.read(path))


def _empty_marker(card: str, agent: str) -> Path:
    """판정 줄이 0개였던 보고의 표시 파일. 보고 글 파일(`.md`)이 아니라서 `written` 이 세지 않는다."""
    return ol.tasks_root() / card / "verdicts" / f"{agent}.empty"


def take_report(sid: str, tool_use_id: Any, agent: str, card: str = "") -> None:
    """보고를 맡을지 가리는 첫 관문(두 길이 함께 쓴다). 맡지 않을 보고면 `Skip`.

    결과와 상관없이 먼저 `judge_seen` 을 남기고(처음일 때만), 처음이 아니면 두 번째 보고로,
    덧말을 받은 일꾼이면 그 보고로 버린다. 창 장부를 못 읽거나 쓰지 못해도 까닭을 남기고 버린다.
    앞선 보고가 판정 줄 0개로 끝났다면(`card` 의 `<일꾼>.empty` 표시) 두 번째 보고로 보지 않는다 —
    아직 적은 것이 없는 일꾼이 다시 보고하면 그때 적는다.
    """
    try:
        first = mark_seen(sid, tool_use_id, agent)
        sent = _was_sent(sid, agent, str(tool_use_id or ""))
    except LEDGER_ERRORS as exc:
        raise Skip(f"창 장부를 읽거나 쓰지 못했습니다({type(exc).__name__}: {exc})") from None
    if not first and not (card and _ID_RE.fullmatch(agent) and _empty_marker(card, agent).exists()):
        raise Skip(MSG_SECOND)
    if sent:
        raise Skip(MSG_SENT)


# ---------------------------------------------------------------- 적는 조건 1~4

def _check_call(payload: dict[str, Any], resp: dict[str, Any], call: dict[str, Any] | None, card: str = "") -> str:
    """조건 1 · 2 · 3 을 따지고 일꾼 번호를 낸다. 어긋나면 `Skip`.

    호출 줄이 없으면 `light_kind` 대로 `MSG_LIGHT` · `MSG_TURNED_BIG` · `MSG_CARD_CHANGED`(설계대로 버림), 처음부터
    큰 일 카드면 `MSG_NO_CALL`."""
    status = resp.get("status")
    if status != "completed":
        raise Skip(f"일꾼이 아직 끝나지 않았습니다(상태: {status})")
    if resp.get("agentType") != JUDGE_TYPE:
        raise Skip(f"일꾼 종류가 {JUDGE_TYPE} 가 아닙니다({resp.get('agentType')})")
    agent = str(resp.get("agentId") or "")
    if not _ID_RE.fullmatch(agent):
        raise Skip("일꾼 번호를 읽지 못했습니다")
    meta = _meta_type(payload, agent)
    if meta is not None and meta != JUDGE_TYPE:
        raise Skip(f"일꾼 기록에 적힌 종류가 판정 일꾼({JUDGE_TYPE})이 아닙니다({meta})")
    if call is None:
        kind = light_kind(payload, card, payload.get("tool_use_id")) if card else ""
        raise Skip(MSG_LIGHT if kind == LIGHT else MSG_TURNED_BIG if kind == TURNED_BIG
                   else MSG_CARD_CHANGED if kind == CARD_CHANGED else MSG_NO_CALL)
    if not call.get("tagged"):
        raise Skip(MSG_UNTAGGED)
    return agent


def written(cdir: Path, rows: list[dict[str, Any]], agent: str) -> bool:
    """이 일꾼의 보고가 이미 카드에 적혔나."""
    if (cdir / "verdicts" / f"{agent}.md").exists():
        return True
    return any(r.get("k") in JUDGE_KINDS and r.get("agent") == agent for r in rows)


def _check_first(cdir: Path, rows: list[dict[str, Any]], agent: str) -> None:
    """조건 4 — 일꾼마다 첫 보고만 받는다."""
    if written(cdir, rows, agent):
        raise Skip(MSG_SECOND)


def _edit_rows_since(rows: list[dict[str, Any]], since: str) -> bool:
    """카드에 붙은 창들의 고친 파일 장부에 `since` 뒤(같은 초 포함) 줄이 있나(카드 범위 안만)."""
    _, ranges = ranges_from_events(rows)
    for sid, rng in ranges.items():
        path = ol.tasks_root() / "_sessions" / sid / "edits.jsonl"
        if not path.is_file():
            continue
        start, end = rng["edits"]
        for r in ol.read(path):
            n = int(r.get("n") or 0)
            if r.get("k") in EDIT_KINDS and n >= start and (end is None or n <= end) \
                    and str(r.get("t", "")) >= since:
                return True
    return False


def _check_unchanged(rows: list[dict[str, Any]], call: dict[str, Any]) -> None:
    """판정하는 동안(`judge_call` 줄 뒤) 이 카드에 고친 파일 줄 · 총괄 주장 줄이 생겼으면 `Skip`.

    판정 줄의 시각은 옮겨 적는 때라서, 그사이 고친 것이 있으면 읽는 쪽(잣대 바뀜 · no-mockup · small ·
    already 를 줄 시각으로 견준다)이 낡은 합격을 새것으로 센다. 같은 초는 '판정하는 동안'으로 본다.
    """
    since = str(call.get("t") or "")
    if not since:
        raise Skip("판정 일꾼을 부른 시각을 읽지 못했습니다")
    claims = [r for r in rows if r.get("k") in CLAIM_KINDS and str(r.get("t", "")) >= since]
    if claims:
        raise Skip(MSG_CLAIMED.format(kind=CLAIM_WORDS.get(claims[-1].get("k"), claims[-1].get("k"))))
    if _edit_rows_since(rows, since):
        raise Skip(MSG_CHANGED)


def _check_tree(call: dict[str, Any], rows: list[dict[str, Any]], sid: str | None) -> list[str]:
    """작업 폴더 지문이 바뀌었으면 `TreeSkip`, 아니면 적은 뒤 남길 까닭 글(`judge_tree.check_tree`)."""
    return judge_tree.check_tree(call, rows, sid, DEVICE)


def _note_tree(card: str, notes: list[str], sid: str | None) -> None:
    """판정을 적은 뒤 메인 지문이 바뀐 까닭(`_check_tree` 가 낸 글)을 `gate_log` 에 한 줄씩 남긴다."""
    for why in notes:
        try:
            ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", DEVICE, device=DEVICE,
                      rule="judge-tree-main", session=sid, card=card, reasons=[why])
        except LEDGER_ERRORS as exc:
            tree_print._log(DEVICE, f"메인 지문 까닭 줄을 gate_log 에 못 적음({type(exc).__name__}): {why}", sid)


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
        raise Skip(MSG_SECOND) from None
    return sha256(data).hexdigest()


def record(card: str, agent: str, text: str, call: dict[str, Any],
           sid: str | None = None, dropped: list[int] | None = None, via: str = DEVICE) -> list[tuple[str, dict]]:
    """보고 글 하나를 따져 카드에 옮겨 적는다(두 길이 함께 쓴다). 적은 (종류, 칸) 목록을 낸다.

    카드 장부를 읽고 줄을 만들어 덧붙이기까지를 잠금 하나로 묶는다 — 그사이 총괄이 항목을 더해도
    '새 탭 · 새 영역' 항목 번호가 어긋나지 않는다. 하나라도 어긋나면 `Skip`(아무것도 적지 않는다) — 다만
    이 호출에 없던 항목 줄만은 빼고 나머지를 적고, 뺀 번호를 `dropped` 에 담아 `gate_log` 에 남긴다.
    """
    dropped = [] if dropped is None else dropped
    cdir = ol.tasks_root() / card
    events = cdir / "events.jsonl"
    if not events.is_file():
        raise Skip("카드 기록이 없습니다")
    try:
        rows = ol.read(events)
    except LEDGER_ERRORS as exc:
        raise Skip(f"카드 장부를 읽거나 쓰지 못했습니다({type(exc).__name__}: {exc})") from None
    _check_first(cdir, rows, agent)  # 두 번째 보고는 지문을 다시 뜨지 않고 버린다(잠금 안에서 한 번 더 따진다)
    notes = _check_tree(call, rows, sid)
    tamper = judge_tamper.context(card, call)  # 부를 때 적은 "셸이 장부를 건드림" 번호 · 합격을 막을 까닭 — 장부를 읽으므로 잠금 밖에서 잰다(번호가 없으면 읽지 않는다)
    planned: list[tuple[str, dict]] = []

    def build(rows: list[dict[str, Any]]) -> list[tuple[str, dict]]:
        if ranges_from_events(rows)[0] != "open":
            raise Skip(f"카드 {card} 가 이미 닫혔습니다")
        _check_first(cdir, rows, agent)
        _check_unchanged(rows, call)
        planned.extend(_plan(_parse(text, card), rows, call, dropped, tamper))
        if not planned:  # 판정 줄이 0개면 보고 글을 두지 않는다 — 같은 일꾼의 다음 보고가 두 번째로 버려지지 않게
            _empty_marker(card, agent).parent.mkdir(parents=True, exist_ok=True)
            _empty_marker(card, agent).touch()
            return []
        sha = _store(cdir, agent, text)
        return [(kind, {"agent": agent, "report": sha, **fields}) for kind, fields in planned]

    try:
        ol.append_planned(events, DEVICE, build)
    except LEDGER_ERRORS as exc:
        # 잠금 시간 넘김(TimeoutError) · 파일 쓰기 실패(OSError)도 사슬 깨짐과 같이 까닭을 남기고 버린다.
        raise Skip(f"카드 장부를 읽거나 쓰지 못했습니다({type(exc).__name__}: {exc})") from None
    if planned:  # "판정을 적었습니다"는 판정 줄을 실제로 적은 뒤에만 남긴다(적을 줄이 0개면 남기지 않는다)
        _note_tree(card, notes, sid)
        _clear_empty(card, agent, sid)
    if dropped:
        _note_dropped(card, agent, dropped, sid, via, bool(planned))  # 뒤 길(judge_stop)이면 그 이름으로 남겨 nudge 가 총괄에게 다음 턴에 알린다
    return planned


def _note_dropped(card: str, agent: str, dropped: list[int], sid: str | None, via: str = DEVICE, written: bool = True) -> None:
    """이 호출에 없던 항목 줄을 빼고 적은 것을 `gate_log` 에 한 줄(`rule=judge-dropped`) 남긴다. 못 쓰면 고장 줄만."""
    try:
        ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", DEVICE, device=via, rule="judge-dropped",
                  session=sid, card=card, agent=agent, written=written, reasons=[drop_note(dropped)],
                  items=sorted({int(n) for n in dropped if getattr(n, "why", "") not in judge_tamper.KEPT}))
    except Exception as exc:  # noqa: BLE001 — 판정은 이미 적혔다. 알림 글에는 그대로 실린다
        ol.log_error(DEVICE, f"뺀 항목 줄을 gate_log 에 못 적음({type(exc).__name__}: {exc})"[:300], sid)


def _clear_empty(card: str, agent: str, sid: str | None) -> None:
    """판정 줄이 적혔으니 앞선 0줄 보고의 `.empty` 표시를 지운다. 못 지워도 판정은 이미 적혔다."""
    try:
        _empty_marker(card, agent).unlink(missing_ok=True)
    except OSError as exc:
        ol.log_error(DEVICE, f".empty 표시를 지우지 못했습니다({type(exc).__name__}: {exc})"[:300], sid)


def _record(payload: dict[str, Any], resp: dict[str, Any], card: str,
            call: dict[str, Any] | None, dropped: list[int]) -> list[tuple[str, dict]]:
    """PostToolUse 길 — 조건을 따지고 판정을 옮겨 적는다. 적은 줄 목록을 낸다."""
    agent = _check_call(payload, resp, call, card)
    take_report(str(payload.get("session_id")), payload.get("tool_use_id"), agent, card)
    return record(card, agent, _report_text(resp), call or {}, str(payload.get("session_id") or ""), dropped)


def _out(message: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message}}


def log_skip(sid: str, card: str, why: str, via: str = DEVICE, tail: bool = True, agent: str = "") -> str:
    """버린 까닭을 `gate_log.jsonl` 에 남기고 알릴 글을 낸다.

    `via` 는 줄의 `device` 칸이다. SubagentStop 길은 `judge_stop` 을 넘긴다 — 그 길의 글은 화면에만 뜨고
    총괄에게는 가지 않으므로, 다음 사장님 글이나 기계 글 때 [F](`nudge.judge_skip_lines`)가 이 칸으로 골라 한 번 알린다.
    `agent` 를 주면 줄에 일꾼 번호를 함께 남긴다(0줄 보고 뒤 같은 일꾼의 다시 보고를 알림에서 잇는 데 쓴다).
    `tail` 이 거짓이면(지문 버림 — 까닭 글이 이미 다시 부르라는 말로 끝난다) 표지 · judge-json 꼬리를 떼고 낸다.
    이 줄조차 못 쓰면 예외가 그대로 올라가 `hook_errors.jsonl` 에 남는다.
    """
    extra = {"agent": agent} if agent else {}
    ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "gate", DEVICE, device=via,
              rule="judge-skip", session=sid, card=card, reasons=[why], **extra)
    if not tail or why.rstrip(". ").endswith("주세요"):  # 까닭이 이미 다시 부르라고 하면 같은 말을 또 붙이지 않는다
        return f"판정 보고를 카드 {card} 에 옮겨 적지 않았습니다 — {why}."
    return (f"판정 보고를 카드 {card} 에 옮겨 적지 않았습니다 — {why}. "
            "판정 일꾼은 표지 한 줄로 불러 주세요(백그라운드로 불러도 됩니다). "
            "보고 끝에는 judge-json 덩어리가 있어야 합니다.")


def _skip(sid: str, card: str, skip: Skip) -> dict[str, Any]:
    return _out(log_skip(sid, card, str(skip), tail=not isinstance(skip, TreeSkip) and str(skip) != MSG_LIGHT))


def done_text(card: str, plan: list[tuple[str, dict]], dropped: list[int] | None = None) -> str:
    """옮겨 적은 뒤 알릴 글. 적은 줄이 하나도 없으면 '적었습니다'가 아니라 적을 것이 없었다고 알린다."""
    note = f" {drop_note(dropped)}" if dropped else ""
    if not plan:
        return (f"판정 보고를 카드 {card} 에 옮겨 적지 않았습니다." if dropped else MSG_EMPTY.format(card=card)) + note
    votes = [f for k, f in plan if k == "verdict"]
    ok = sum(1 for v in votes if v["result"] == "pass")
    counts = [f"합격 {ok} · 불합격 {len(votes) - ok}"] if votes else []
    counts += [f"{name} {n}줄" for kind, name in (("goal_check", "잣대 확인"), ("new_area", "새 영역"))
               if (n := sum(1 for k, _ in plan if k == kind))]
    return f"판정 보고를 카드 {card} 에 옮겨 적었습니다 — {' · '.join(counts)}.{note} 남은 항목은 카드 요약으로 확인하세요."


def _already_written(card: str, agent: str) -> dict[str, Any] | None:
    """일꾼이 끝날 때(SubagentStop) 이미 적었으면 그 줄로 알린다. 안 적혔으면 None."""
    cdir = ol.tasks_root() / card
    events = cdir / "events.jsonl"
    rows = ol.read(events) if events.is_file() else []
    if not _ID_RE.fullmatch(agent) or not written(cdir, rows, agent):
        return None
    mine = [(r["k"], r) for r in rows if r.get("k") in JUDGE_KINDS and r.get("agent") == agent]
    return _out(done_text(card, mine))


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """PostToolUse(Agent|Task) 입력 하나를 받아 판정 일꾼 보고를 카드에 옮겨 적는다.

    Args:
        payload: 훅 입력 그대로(`session_id` · `tool_use_id` · `tool_response` …).

    백그라운드로 부른 일꾼(`async_launched`)은 여기서 적지 않는다 — 일꾼이 끝날 때
    `judge_stop.handle`(SubagentStop)이 적는다. 그 길이 먼저 적었으면 적었다고만 알린다.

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
    if resp.get("status") == "async_launched" and call is not None:
        # 정상 길이다 — 버림으로 남기지 않는다. 표지가 틀린 호출은 일꾼이 끝날 때 그 길이 까닭을 남긴다.
        return _out(MSG_ASYNC) if call.get("tagged") else None
    if resp.get("status") == "completed" and resp.get("agentType") == JUDGE_TYPE:
        done = _already_written(card, str(resp.get("agentId") or ""))
        if done is not None:
            return done
    dropped: list[int] = []
    try:
        plan = _record(payload, resp, card, call, dropped)
    except Skip as skip:
        return _skip(sid, card, skip)
    return _out(done_text(card, plan, dropped))
