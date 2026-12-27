"""잠근 주문 문서에서 기록 한 줄을 고치거나 감추고, 해결 · 미해결을 적는다."""

from __future__ import annotations

from typing import Any, Dict

from foms.areas.as_visits.service.log import (
    append_verdict_log,
    current_as_cycle_id,
    current_as_round,
    current_reception_entry,
    sync_as_pending_with_verdict,
)
from foms.areas.as_visits.service.status import AS_COMPLETED, current_cycle, cycle_status
from foms.services.datetime_kst import now_utc_naive


def _locked_entry(sd: Dict[str, Any], log_id: str) -> Dict[str, Any]:
    """잠긴 사본에서 그 줄을 다시 찾는다. 그사이 사라졌으면 ValueError(호출부에서 409)."""
    entries = (sd.get("shipment") or {}).get("as_log") or []
    locked = next((e for e in entries if isinstance(e, dict) and e.get("id") == log_id), None)
    if locked is None:
        raise ValueError("항목을 찾을 수 없습니다.")
    return locked


def _is_current_reception(sd: Dict[str, Any], entry: Dict[str, Any]) -> bool:
    """지금 건의 접수 글인가. 화면 위 "증상"(shipment.as_content)은 이 글을 따라간다."""
    cycle_id = entry.get("cycle_id")
    return bool(entry.get("type") == "reception" and cycle_id and cycle_id == current_as_cycle_id(sd))


def rewrite_log_entry(sd: Dict[str, Any], log_id: str, text: str, user: Any) -> Dict[str, Any]:
    """기록 한 줄의 글과 고친 사람을 바꾸고 그 줄을 돌려준다.

    지금 건의 접수 글을 고치면 "증상"도 함께 바꾼다. 안 그러면 기록은 고쳐졌는데 증상 줄은
    처음 문구 그대로 남는다.

    Args:
        sd: 잠긴 structured_data 사본.
        log_id: 고칠 줄 id.
        text: 위험한 태그를 뺀 새 글.
        user: 고치는 직원(None 가능).

    Raises:
        ValueError: 그 줄이 없다.
    """
    locked = _locked_entry(sd, log_id)
    locked["text"] = text
    locked["edited_at"] = now_utc_naive().isoformat()
    locked["edited_by"] = user.name if user else ""
    if _is_current_reception(sd, locked):
        sd["shipment"]["as_content"] = text
    return locked


def hide_log_entry(sd: Dict[str, Any], log_id: str, user: Any) -> None:
    """기록 한 줄에 지웠다는 표시만 적는다. 글 · 쓴 사람 · 시각은 그대로 남는다.

    지금 건의 접수 글을 지우면 "증상"은 남은 접수 글로, 없으면 빈 값으로 바꾼다. 안 그러면
    글은 지웠는데 증상 줄 · 출고 표 · 지도에는 옛 글이 그대로 남는다.

    Args:
        sd: 잠긴 structured_data 사본.
        log_id: 지울 줄 id.
        user: 지우는 직원(None 가능).

    Raises:
        ValueError: 그 줄이 없다.
    """
    locked = _locked_entry(sd, log_id)
    locked["deleted"] = True
    locked["deleted_at"] = now_utc_naive().isoformat()
    locked["deleted_by"] = user.name if user else ""
    if _is_current_reception(sd, locked):
        remaining = current_reception_entry(sd)
        sd["shipment"]["as_content"] = str(remaining.get("text") or "") if remaining else ""


def add_verdict(sd: Dict[str, Any], verdict: str, text: str, user: Any) -> Dict[str, Any]:
    """해결 · 미해결 한 줄을 적고 목록의 미결 표시를 맞춘다.

    이미 끝난 AS 에 미결을 붙일 때는 미결 표시를 다시 켜지 않는다. 끝난 건이 미결 목록에
    되살아나지 않게 하려는 것이다.

    Args:
        sd: 잠긴 structured_data 사본.
        verdict: ``resolved`` 또는 ``unresolved``.
        text: 위험한 태그를 뺀 사유. 비어 있어도 된다.
        user: 적는 직원(None 가능).

    Returns:
        ``{"entry": 적은 줄, "current_round": 적은 뒤의 회차}``.
    """
    case_closed = cycle_status(current_cycle(sd)) == AS_COMPLETED
    entry = append_verdict_log(
        sd, verdict=verdict, text=text,
        by=(user.name if user else ""), by_id=(user.id if user else None))
    if verdict == "resolved" or not case_closed:
        sync_as_pending_with_verdict(sd, verdict)
    return {"entry": entry, "current_round": current_as_round(sd)}
