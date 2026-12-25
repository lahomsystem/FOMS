"""기록 창 맨 위의 상태 카드와 증상 한 줄을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.as_board.service.round_parts import _dday_fields, _preview_text, _short_md
from foms.areas.as_visits.service.availability import as_availability_label
from foms.areas.as_visits.service.billing_text import as_billing_badge_kind, as_billing_state_text
from foms.areas.as_visits.service.log import current_as_cycle_id, current_reception_entry


def visit_values(sd: dict) -> tuple[dict, str]:
    """``(방문 칸, 방문일)``. 방문 칸에 날짜가 없으면 출고 쪽 옛 칸을 읽는다."""
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    as_visit = schedule.get("as_visit") if isinstance(schedule.get("as_visit"), dict) else {}
    shipment = sd.get("shipment") or {}
    date = str(as_visit.get("date") or "").strip() or str(shipment.get("as_visit_date") or "").strip()
    return as_visit, date


def _availability_card(as_visit: dict, history: list[dict]) -> dict[str, Any]:
    """방문 가능시간 칸."""
    raw = as_visit.get("availability")
    availability = raw if isinstance(raw, dict) and raw else None
    values = availability or {}
    return {
        "label": as_availability_label(availability),
        "note": str(values.get("note") or "").strip(),
        # 편집 칩(erp-as-avail-chip)의 data-avail-* 를 미리 채우는 값.
        # 여는 창은 목록 칩과 같은 것을 쓴다.
        "days": str(values.get("days") or "").strip(),
        "time": str(values.get("time") or "").strip(),
        "history": history,
    }


def state_card(sd: dict, histories: dict[str, list[dict]], today: datetime.date) -> dict[str, Any]:
    """방문일 · 가능시간 · 비용 · 그 밖의 변경 기록을 담은 카드."""
    as_visit, visit_date = visit_values(sd)
    billing = (sd.get("shipment") or {}).get("as_billing")
    return {
        "visit": {
            "date": visit_date, "md": _short_md(visit_date),
            "time": str(as_visit.get("time") or "").strip(),
            "history": histories["visit"], **_dday_fields(visit_date, today),
        },
        "availability": _availability_card(as_visit, histories["availability"]),
        "billing": {
            "kind": as_billing_badge_kind(billing),
            "state_text": as_billing_state_text(billing),
            "history": histories["billing"],
        },
        "other_history": histories["other"],
    }


def _as_content_is_deleted_reception(sd: dict, entries: list) -> bool:
    """``shipment.as_content`` 가 **지운** 현재 건 접수 글과 같은가(= 낡은 값이라 증상으로 못 쓴다).

    예전에는 접수 글을 지울 때 as_content 를 같이 비우지 않아, 그때 지운 주문에는 지운 글이
    남아 있다. 그 값을 증상 줄에 다시 내면 지운 글이 살아난다.
    """
    cycle_id = current_as_cycle_id(sd)
    content = str((sd.get("shipment") or {}).get("as_content") or "")
    if not cycle_id or not content:
        return False
    return any(
        isinstance(e, dict) and e.get("deleted") is True and e.get("type") == "reception"
        and e.get("cycle_id") == cycle_id and str(e.get("text") or "") == content
        for e in entries)


def symptom_text(sd: dict, entries: list, reception: dict | None) -> str:
    """증상 한 줄. 현재 건의 접수 원문(기록 수정이 바로 보이게) → as_content → 맨 아래 접수 줄."""
    current = current_reception_entry(sd)
    text = _preview_text(current.get("text")) if current else ""
    if not text and not _as_content_is_deleted_reception(sd, entries):
        text = _preview_text((sd.get("shipment") or {}).get("as_content"))
    if not text and reception:
        text = _preview_text(reception.get("text"))
    return text
