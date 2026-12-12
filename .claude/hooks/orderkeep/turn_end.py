"""턴 끝 알림 훅(설계서 [E2], U11) — 큰 일 카드가 붙은 창의 Stop 에서 남은 항목 수를 알린다.

막지 않는다. 끝냄 낱말을 찾지도, 턴 횟수를 세지도 않는다.

내는 것
- `systemMessage`(화면) 하나만 낸다. Stop 훅이 `additionalContext` 를 내면 Claude Code 는 그 글을 모델에게
  넣고 턴을 이어 가므로, 턴 끝마다 같은 글이 되풀이되다 9번 상한에 걸려서야 끝났다(2026-12-12 U20b 실측).
- 모델에게는 다음 사장님 글이 올 때 `nudge.py` 가 "답 첫 줄에 남은 항목 수를 적어라"로 넣는다([E2] 셋째 줄).
- 입력의 `stop_hook_active` 가 참이면(다른 훅이 턴을 이어 가게 한 뒤의 Stop) 아무것도 내지 않는다.

글: "작업 카드 <이름>: 남은 항목 N개" · 0 이면 "남은 항목 없음 — 닫을 수 있습니다". 이번 턴에 큰 일로
바뀌었으면 "큰 일로 잡혔습니다(사유: …)"를 한 번 앞에 붙인다. 판정 합격이 없는 총괄 주장 줄이 있으면
끝에 "총괄이 풀어 준 줄: …"을 그대로 붙인다(남은 항목이 0 이어도).

가벼운 카드가 붙은 창이나 카드 없는 창은 None 이다. 고장은 `hook_errors.jsonl` 에 적고 넘긴다.
알렸다는 표시(`notified`)를 읽고 적는 도우미(`notified_rows` · `mark`)는 `nudge.py` 도 쓴다.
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

from . import edits  # noqa: E402

DEVICE = "turn_end"
BY = "orderkeep.turn_end"
_ID_RE = re.compile(r"[A-Za-z0-9_-]+")

# 큰 일 사유(task_card_state 의 이름)를 사장님이 읽는 말로.
REASON_WORDS = {
    "spec": "설계서를 새로 씀",
    "planner": "큰 계획 일꾼을 부름",
    "new-screen": "새 화면 파일을 만듦",
    "screens": "화면 파일을 네 개 이상 고침",
    "files": "고친 파일이 열 개를 넘음",
    "mockup": "시안이 걸린 일",
}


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


def mark(sid: str, what: str) -> dict[str, Any]:
    """알렸다는 표시를 한 줄 적는다."""
    return ol.append(state_path(sid), "notified", BY, what=what)


# ---------------------------------------------------------------- 글 만들기

def released_text(rows: list[dict[str, Any]]) -> str:
    """판정 합격이 없는 총괄 주장 줄을 종류와 까닭 그대로. 없으면 빈 글."""
    parts = []
    for r in rows:
        kind, why = str(r.get("kind")), str(r.get("why") or "")
        if kind == "small":
            file, _, reason = why.partition(" — ")
            parts.append(f'`small {file} "{reason}"`')
        else:
            parts.append(f'`{kind} "{why}"`')
    return "총괄이 풀어 준 줄: " + " · ".join(parts) if parts else ""


def status_text(state: dict[str, Any], first_big: bool = False) -> str:
    """턴 끝 글. `state` 는 `task_card_state.card_state()` 의 표."""
    n = len(state["remaining"])
    head = f"작업 카드 {state['card']}: " + (f"남은 항목 {n}개" if n else "남은 항목 없음 — 닫을 수 있습니다")
    if first_big:
        head = f"큰 일로 잡혔습니다(사유: {reason_words(state['reasons'])}). " + head
    tail = released_text(state["released"])
    return head + (" · " + tail if tail else "")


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
    message = status_text(state, first_big=first)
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
