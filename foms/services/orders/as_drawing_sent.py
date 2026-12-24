"""보낸 AS 도면 읽기 — 서랍 · 이미지 섹션 · 생산 탭이 함께 쓴다(순수 계산, 조회 · 쓰기 없음).

설계서 ``docs/specs/2026-12-24-as-request-drawer-flow_SPEC.md``. 보내기 전 파일(``drafts``)은 여기서 절대 내보내지 않는다.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from foms.services.orders.as_drawing import (
    STATUS_CANCELLED, STATUS_CONFIRMED, STATUS_TRANSFERRED, current_round, round_no, rounds,
)

#: 도면을 보낸 상태(고쳐 달라고 하면 RETURNED 가 되어 빠진다).
SENT_STATUSES = (STATUS_TRANSFERRED, STATUS_CONFIRMED)


def last_transfer(rnd: Optional[Mapping[str, Any]]) -> Optional[dict]:
    """이 차수에서 마지막으로 보낸 기록(``at`` · ``by_name`` · ``files``). 보낸 적 없으면 None."""
    history = rnd.get("history") if isinstance(rnd, Mapping) else None
    for entry in reversed(history if isinstance(history, list) else []):
        if isinstance(entry, dict) and entry.get("action") == "TRANSFER":
            return entry
    return None


def latest_round(sd: Mapping[str, Any]) -> Optional[dict]:
    """열린 차수. 없으면 그만두지 않은 마지막 차수. 그것도 없으면 None."""
    live = [r for r in rounds(sd) if r.get("status") != STATUS_CANCELLED]
    return current_round(sd) or (live[-1] if live else None)


def sent_rounds(sd: Mapping[str, Any]) -> list[dict]:
    """보낸 도면이 있는 차수 — 최근 차수부터. 그만둔 차수는 뺀다.

    Returns:
        ``{round_id, no, status, sent_at, sent_by_name, files}`` 목록. ``files`` 는 ``key`` 가 있는 항목만.
    """
    out = []
    for rnd in reversed(rounds(sd)):
        if rnd.get("status") == STATUS_CANCELLED:
            continue
        files = [f for f in rnd.get("files") or [] if isinstance(f, dict) and str(f.get("key") or "").strip()]
        if not files:
            continue
        sent = last_transfer(rnd) or {}
        out.append({"round_id": rnd.get("round_id"), "no": round_no(sd, rnd), "status": rnd.get("status"),
                    "sent_at": sent.get("at"), "sent_by_name": str(sent.get("by_name") or ""), "files": files})
    return out


__all__ = ["SENT_STATUSES", "last_transfer", "latest_round", "sent_rounds"]
