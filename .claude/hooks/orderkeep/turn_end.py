"""턴 끝 알림 훅(설계서 [E2], U11) — 큰 일 카드가 붙은 창의 Stop 에서 남은 항목 수를 알린다.

막지 않는다. 끝냄 낱말을 찾지도, 턴 횟수를 세지도 않는다.

내는 것
- `systemMessage`(화면) 하나만 낸다. Stop 훅이 `additionalContext` 를 내면 Claude Code 는 그 글을 모델에게
  넣고 턴을 이어 가므로, 턴 끝마다 같은 글이 되풀이되다 9번 상한에 걸려서야 끝났다(2026-12-12 U20b 실측).
- 모델에게는 다음 사장님 글이 올 때 `nudge.py` 가 "답 첫 줄에 남은 항목 수를 적어라"로 넣는다([E2] 셋째 줄).
- 입력의 `stop_hook_active` 가 참이면(다른 훅이 턴을 이어 가게 한 뒤의 Stop) 아무것도 내지 않는다.

글: "작업 카드 <이름>: 남은 항목 N개" · 0 이면 "남은 항목 없음 — 닫을 수 있습니다". 이번 턴에 큰 일로
바뀌었으면 "큰 일로 잡혔습니다(사유: …)"를 한 번 앞에 붙인다. 판정 합격이 없는 총괄 주장 줄이 있으면
끝에 "총괄이 풀어 준 줄: …"을 그대로 붙인다(남은 항목이 0 이어도). 아직 끝나지 않은 판정 일꾼이 있으면
맨 끝에 "판정 중 N명"을 붙인다. 수는 Stop 입력의 `background_tasks` 가운데 mockup-judge 를 센다. 그 칸이
없을 때만 장부로 센다 — 이 카드로 표지를 달고 부른 `judge_call` 가운데 `judge_seen` 이 없고, 30분 안이며,
같은 카드의 더 새 판정 줄 · 이 창의 버림(judge-skip) 줄보다 뒤인 호출(죽은 일꾼의 호출이 끝없이 남지 않게).

가벼운 카드가 붙은 창이나 카드 없는 창은 None 이다. 고장은 `hook_errors.jsonl` 에 적고 넘긴다.
알렸다는 표시(`notified`)를 읽고 적는 도우미(`notified_rows` · `mark`)는 `nudge.py` 도 쓴다.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

_HARNESS = Path(__file__).resolve().parents[3] / "tools" / "harness"
if str(_HARNESS) not in sys.path:
    sys.path.insert(0, str(_HARNESS))

import order_ledger as ol  # noqa: E402
import task_card_state as tcs  # noqa: E402
import task_card_state_reasons as tcr  # noqa: E402

from . import edits  # noqa: E402

DEVICE = "turn_end"
BY = "orderkeep.turn_end"
_ID_RE = re.compile(r"[A-Za-z0-9_-]+")

# 큰 일 사유(task_card_state 의 이름)를 사장님이 읽는 말로 — 정본은 `task_card_state_reasons.REASON_TEXT`(카드 요약과 같은 글).
REASON_WORDS = tcr.REASON_TEXT

JUDGE_TYPE = "mockup-judge"
JUDGE_ROWS = ("verdict", "goal_check", "new_area")
JUDGE_TTL = timedelta(minutes=30)
# background_tasks 의 status 가운데 끝난 것(작은 글자로 견준다). 실측은 running 과 빈 목록만 봤다.
# 모르는 값은 아직 도는 것으로 센다 — 더 세면 "판정 중"이 한 번 더 뜰 뿐이지만, 덜 세면 판정이 도는데
# 끝났다고 보고하게 된다.
FINISHED = ("completed", "complete", "done", "success", "succeeded", "failed", "failure", "error", "errored",
            "killed", "stopped", "cancelled", "canceled", "timed_out", "timeout")


def reason_words(reasons: list[str]) -> str:
    """사유 이름 목록을 사장님 말로 이어 붙인다."""
    return " · ".join(REASON_WORDS.get(r, r) for r in reasons)


# ---------------------------------------------------------------- 알렸다는 표시

def state_path(sid: str) -> Path:
    return ol.tasks_root() / "_sessions" / sid / "state.jsonl"


def notified_rows(sid: str) -> list[dict[str, Any]]:
    """이 창이 이미 알린 것의 표시 줄(`notified`)들. 장부가 없으면 빈 목록."""
    path = state_path(sid)
    if not path.is_file():
        return []
    return [r for r in ol.read(path) if r.get("k") == "notified"]


def _rows_or_empty(path: Path) -> list[dict[str, Any]]:
    """장부 줄. 없거나 깨졌으면 빈 목록(턴 끝 글의 셈 하나 때문에 알림을 통째로 잃지 않게)."""
    if not path.is_file():
        return []
    try:
        return ol.read(path)
    except (ol.LedgerError, OSError):
        return []


def _settled_at(sid: str, card: str) -> str:
    """이 창 판정 일꾼이 이 카드에 적은 가장 새 판정 줄(verdict · goal_check · new_area) · 이 창이 남긴
    버림(judge-skip) 줄의 시각.

    없으면 빈 글. 판정 줄과 버림 줄 모두 창마다 따로 본다 — 같은 카드에 붙은 다른 창의 판정을 버린 줄이 이 창의
    판정 호출을 끝난 것으로 만들지 않게.
    """
    mine = {r.get("agent_id") for r in _rows_or_empty(state_path(sid)) if r.get("k") == "judge_agent"}
    times = [str(r.get("t") or "") for r in _rows_or_empty(ol.tasks_root() / card / "events.jsonl")
             if r.get("k") in JUDGE_ROWS and r.get("agent") in mine - {None, ""}]
    times += [str(r.get("t") or "") for r in _rows_or_empty(ol.tasks_root() / "_log" / "gate_log.jsonl")
              if r.get("rule") == "judge-skip" and r.get("card") == card and r.get("session") == sid]
    return max(times, default="")


def _ledger_judging(sid: str, card: str) -> int:
    """장부로 센 판정 중 수 — `judge_seen` 없는 호출 가운데 30분 안이고 그 카드의 마지막 판정 · 버림보다 뒤인 것."""
    rows = _rows_or_empty(state_path(sid))
    if not rows:
        return 0
    seen = {r.get("tool_use_id") for r in rows if r.get("k") == "judge_seen"}
    old = (datetime.fromisoformat(ol.now_kst()) - JUDGE_TTL).isoformat(timespec="seconds")
    floor = max(old, _settled_at(sid, card))
    calls = {r.get("tool_use_id") for r in rows
             if r.get("k") == "judge_call" and r.get("card") == card and r.get("tagged")
             and str(r.get("t") or "") > floor}
    return len(calls - seen - {None, ""})


def judging_count(sid: str, card: str, payload: dict[str, Any] | None = None) -> int:
    """아직 끝나지 않은 판정 일꾼 수.

    Args:
        sid: 창 번호.
        card: 이 창의 카드.
        payload: Stop 입력. `background_tasks` 목록이 있으면 그 가운데 mockup-judge(끝난 것 빼고)를 센다.

    Returns:
        `background_tasks` 가 없을 때만 장부로 센 수(`_ledger_judging`).
    """
    tasks = (payload or {}).get("background_tasks")
    if isinstance(tasks, list):
        return sum(1 for t in tasks if isinstance(t, dict) and t.get("agent_type") == JUDGE_TYPE
                   and str(t.get("status") or "").lower() not in FINISHED)
    return _ledger_judging(sid, card)


def mark(sid: str, what: str) -> dict[str, Any]:
    """알렸다는 표시를 한 줄 적는다."""
    return ol.append(state_path(sid), "notified", BY, what=what)


# ---------------------------------------------------------------- 글 만들기

def _cut(text: str, limit: int | None) -> str:
    """`limit` 이 있으면 한 줄로 펴서 그 글자 수 안으로 줄인다(넘치면 끝에 줄임표)."""
    if limit is None:
        return text
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[:limit - 1] + "…"


def released_parts(rows: list[dict[str, Any]], why_max: int | None = None) -> list[str]:
    """판정 합격이 없는 총괄 주장 줄 하나하나를 종류와 까닭 그대로. `why_max` 가 있으면 까닭마다 그 글자 수 안으로 줄인다."""
    parts = []
    for r in rows:
        kind, why = str(r.get("kind")), str(r.get("why") or "")
        if kind == "small":
            file, _, reason = why.partition(" — ")
            parts.append(f'`small {_cut(file, why_max)} "{_cut(reason, why_max)}"`')
        else:
            parts.append(f'`{kind} "{_cut(why, why_max)}"`')
    return parts


def released_text(rows: list[dict[str, Any]]) -> str:
    """판정 합격이 없는 총괄 주장 줄을 종류와 까닭 그대로. 없으면 빈 글."""
    parts = released_parts(rows)
    return "총괄이 풀어 준 줄: " + " · ".join(parts) if parts else ""


def status_text(state: dict[str, Any], first_big: bool = False, judging: int = 0) -> str:
    """턴 끝 글. `state` 는 `task_card_state.card_state()` 의 표, `judging` 은 아직 판정 중인 일꾼 수."""
    n = len(state["remaining"])
    head = f"작업 카드 {state['card']}: " + (f"남은 항목 {n}개" if n else "남은 항목 없음 — 닫을 수 있습니다")
    if first_big:
        head = f"큰 일로 잡혔습니다(사유: {reason_words(state['reasons'])}). " + head
    tail = released_text(state["released"])
    text = head + (" · " + tail if tail else "")
    return text + (f" · 판정 중 {judging}명" if judging else "")


def _out(message: str) -> dict[str, Any]:
    # additionalContext 를 넣지 않는다 — Stop 에서는 턴을 이어 가게 만든다(위 머리말).
    return {"systemMessage": message}


# ---------------------------------------------------------------- 들머리

def _run(payload: dict[str, Any], sid: str) -> dict[str, Any] | None:
    card = edits.current_card(sid)
    if not card:
        return None
    data = tcs.load_card(card, edits.project_root(payload))
    state = tcs.card_state(data)
    if not state["big"]:
        return None
    key = f"big-turn:{card}"
    first = key not in {r.get("what") for r in notified_rows(sid)}
    message = status_text(state, first_big=first, judging=judging_count(sid, card, payload))
    if first:
        mark(sid, key)
    return _out(message)


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Stop 입력 하나를 받아 큰 일 카드의 남은 항목을 알린다.

    Args:
        payload: 훅 입력 그대로(`session_id` · `cwd` …).

    Returns:
        `systemMessage` 만 담은 출력. 카드가 없거나 가벼운 카드이거나 `stop_hook_active` 이거나
        `off` 이거나 고장이면 None.
    """
    sid = str(payload.get("session_id") or "")
    if payload.get("stop_hook_active") or not _ID_RE.fullmatch(sid) or ol.mode(DEVICE) == "off":
        return None
    try:
        return _run(payload, sid)
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        try:
            ol.log_error(DEVICE, f"{type(exc).__name__}: {exc}"[:300], sid)
        except Exception:  # noqa: BLE001
            pass
        return None
