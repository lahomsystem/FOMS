"""사장님 글 장부 훅 — 사장님이 보낸 글을 받는 즉시 적는다(설계서 [A1], U6).

도는 때: UserPromptSubmit. 모든 창에서 돈다. 한 줄을 덧붙이는 일이 전부라 작은 일을 방해하지 않는다.

- `tasks/_sessions/<창 번호>/owner.jsonl` 에 종류 `prompt`(`prompt_id` · 글 전문)를 적는다.
- 빼는 것은 `order_ledger.MACHINE_HEADS` 의 기계 머리(`<task-notification` · `<agent-message` · `<cross-session-message`)뿐이다.
  `<span class=` 처럼 꺾쇠로 시작하는 다른 글은 사장님이 붙여 넣은 HTML 일 수 있으므로(실측 19) 적고,
  `gate_log.jsonl` 에 "모르는 머리" 한 줄을 남겨 목록을 손볼 때 쓴다.
- 글자 수 기준이 없다("계속" 한 마디도 적는다). 글 맨 앞의 크기 선언(`**A` ~ `**D`)도 읽지 않는다.
  표시를 세우지 않고 적기만 한다 — 시안 낌새 · `핫픽스` 는 읽는 쪽이 이 장부에서 그때그때 센다.
- 켜는 방식이 `log` 여도 적는다. `off` 일 때만 쉰다. 훅 고장은 `hook_errors.jsonl` 에 남기고 일을 막지 않는다.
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

from . import edits  # noqa: E402

DEVICE = "prompt"
BY = "orderkeep.prompt"
_SESSION_RE = re.compile(r"[A-Za-z0-9_-]+")
_HEAD_RE = re.compile(r"<[A-Za-z][\w:-]*")


def machine_ids(text: str) -> list[str] | None:
    """기계 글이면 그 안의 `<tool-use-id>` 값 목록(없으면 빈 목록), 사장님 글이면 None."""
    if not ol.is_machine_text(text or ""):
        return None
    return edits.notified_tool_use_ids(text)


def unknown_head(text: str) -> str | None:
    """목록에 없는 꺾쇠 머리(`<span` 꼴). 꺾쇠로 시작하지 않으면 None."""
    m = _HEAD_RE.match((text or "").lstrip())
    return m[0] if m else None


def owner_file(sid: str) -> Path:
    """이 창의 사장님 글 장부."""
    return edits.session_dir(sid) / "owner.jsonl"


def record(payload: dict[str, Any]) -> dict[str, Any] | None:
    """글 하나를 장부에 적는다. 적은 줄을 돌려주고, 기계 글이거나 빈 글이면 None."""
    sid = str(payload.get("session_id") or "")
    text = payload.get("prompt")
    if not _SESSION_RE.fullmatch(sid) or not isinstance(text, str) or not text.strip():
        return None
    if machine_ids(text) is not None:
        return None
    row = ol.append(owner_file(sid), "prompt", BY, prompt_id=payload.get("prompt_id"), text=text)
    head = unknown_head(text)
    if head:
        ol.append(ol.tasks_root() / "_log" / "gate_log.jsonl", "unknown-head", BY,
                  session=sid, head=head)
    return row


def handle(payload: dict[str, Any]) -> dict[str, Any] | None:
    """UserPromptSubmit 입력 하나를 받아 적는다. 출력할 것은 없다.

    Args:
        payload: 훅 입력 그대로(`session_id` · `prompt` · `prompt_id` …).

    Returns:
        늘 None(적기만 한다).
    """
    if payload.get("hook_event_name", "UserPromptSubmit") != "UserPromptSubmit":
        return None
    try:
        if ol.mode(DEVICE) != "off":
            record(payload)
    except Exception as exc:  # noqa: BLE001 — 훅 고장은 일을 막지 않는다(§3.1-5)
        try:
            ol.log_error(DEVICE, f"{type(exc).__name__}: {exc}"[:300], payload.get("session_id"))
        except Exception:  # noqa: BLE001
            pass
    return None
