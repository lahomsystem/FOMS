"""AS 지금 회차 방문일 — 미결 뒤 다시 잡지 않았으면 '날짜 미정'(ASINST-01).

폰 AS 탭(``construction/as_board``)과 PC AS 목록(``as_dashboard_display``)이 같은 규칙을 읽도록 한 곳에 둔다.
construction · as_dashboard 쪽을 import 하지 않아 어느 쪽에서도 순환 없이 쓸 수 있다.
"""
from __future__ import annotations

import datetime
from typing import Any

from foms.services.orders.as_log import AS_VERDICT_UNRESOLVED, current_as_cycle_id


def as_visit_date(sd: dict | None) -> str:
    """방문일(``schedule.as_visit.date``, ``YYYY-MM-DD``). 없으면 빈 글."""
    schedule = (sd or {}).get("schedule") or {}
    visit = schedule.get("as_visit") if isinstance(schedule, dict) else None
    return str((visit or {}).get("date") or "").strip() if isinstance(visit, dict) else ""


def _kst_date(ts: Any) -> str:
    """UTC naive ISO 시각 → KST 날짜(``YYYY-MM-DD``). 못 읽으면 빈 글."""
    try:
        moment = datetime.datetime.fromisoformat(str(ts or ""))
    except ValueError:
        return ""
    return (moment + datetime.timedelta(hours=9)).date().isoformat()


def current_cycle(sd: dict) -> dict | None:
    """현재 건(lifecycle 을 직접 읽는다)."""
    lifecycle = sd.get("as_lifecycle")
    if not isinstance(lifecycle, dict):
        return None
    current_id = lifecycle.get("current_cycle_id")
    cycles = lifecycle.get("cycles")
    if not current_id or not isinstance(cycles, list):
        return None
    return next((c for c in cycles if isinstance(c, dict) and c.get("cycle_id") == current_id), None)


def round_visit_date(sd: dict | None) -> str:
    """지금 회차의 방문일. 같은 건에서 미결로 다음 회차가 열렸으면 그 뒤에 다시 잡은 날만 인정한다.

    PC 미결 판정도 폰 미결 판정도 방문일 칸(``schedule.as_visit``)을 비우지 않는다(주문당 한 칸이라 PC 회차 표가
    회차별 방문일을 기록으로 가려 읽는다 — ``as_round_chart._effective_round_visit``). 그래서 미결 뒤 옛 방문일을
    새 회차 방문일로 읽으면 '날짜 미정' 이어야 할 새 회차가 그 자리에서 다시 판정된다. 미결 판정 뒤에
    ① '방문일 확정' 기록이 남았거나 ② 방문 잡기 전이가 있었거나 ③ 방문일이 미결 판정 날보다 뒤면 다시 잡은 것이다.

    Returns:
        ``YYYY-MM-DD`` 또는 빈 글(날짜 미정).
    """
    visit = as_visit_date(sd)
    entries = ((sd or {}).get("shipment") or {}).get("as_log")
    if not visit or not isinstance(entries, list):
        return visit
    cycle_id = current_as_cycle_id(sd)
    cut = next((i for i in range(len(entries) - 1, -1, -1)
                if isinstance(entries[i], dict) and entries[i].get("deleted") is not True
                and entries[i].get("type") == "verdict" and entries[i].get("verdict") == AS_VERDICT_UNRESOLVED
                and entries[i].get("cycle_id") == cycle_id), None)
    if cut is None:
        return visit
    verdict_ts = str(entries[cut].get("ts") or "")
    if visit > _kst_date(verdict_ts):
        return visit
    if any(isinstance(e, dict) and e.get("deleted") is not True and e.get("type") == "system"
           and str(e.get("text") or "").startswith("방문일 확정:") for e in entries[cut + 1:]):
        return visit
    transitions = (current_cycle(sd or {}) or {}).get("transitions")
    if isinstance(transitions, list) and any(
            isinstance(tr, dict) and tr.get("command") == "AS_SCHEDULE" and str(tr.get("at") or "") > verdict_ts
            for tr in transitions):
        return visit
    return ""
