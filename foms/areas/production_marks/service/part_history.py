"""한 주문에서 도면 표시와 공정 칸이 바뀐 기록을 화면에 보일 줄로 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.production_base.service.part_constants import (
    BASIC_ALLOWED_PART,
    BASIC_ALLOWED_PARTS,
    basic_word,
)
from foms.areas.production_base.service.restart_card import STOP_WORD, VIA_RESTART
from foms.areas.production_base.service.step_expand import UNKNOWN_FINISHER
from foms.areas.production_marks.schemas.part_history import MARK_EVENT
from foms.areas.production_marks.service.order_card_carry import (
    ACTION_ORDER_CARD,
    VIA_ORDER_CARD,
)
from foms.services.datetime_kst import parse_datetime_utc
from models import OrderEvent

#: 수정 제작이 고른 도면을 미정으로 돌린 줄(``action: 'rework'``)의 글.
REWORK_WORD = "수정 제작 — 미정으로"

#: 완료 취소가 고른 도면의 검수를 미정으로 돌린 줄(``action: 'uncomplete'``)의 글.
UNCOMPLETE_WORD = "완료 취소 — 미정으로"


def _payload(event: OrderEvent) -> dict[str, Any]:
    return event.payload if isinstance(event.payload, dict) else {}


def _same_sheet(payload: dict[str, Any], filters: dict[str, Any]) -> bool:
    """고른 도면의 기록인가. 도면 파일이나 장 번호 가운데 하나만 맞아도 같은 도면으로 본다."""
    hit_key = filters["key"] and payload.get("key") == filters["key"]
    hit_sheet = filters["sheet_id"] and payload.get("sheet_id") == filters["sheet_id"]
    return bool(hit_key or hit_sheet)


def matches(event: OrderEvent, filters: dict[str, Any]) -> bool:
    """고른 파트와 도면에 맞는 기록인가."""
    payload = _payload(event)
    is_mark = event.event_type == MARK_EVENT
    if is_mark and payload.get("action") == ACTION_ORDER_CARD and payload.get("via") == VIA_ORDER_CARD:
        # 도면이 처음 와서 '도면 없음' 카드의 표시를 새 도면 줄로 옮긴 뒤, 옛 카드를 미정으로 돌린 기록이다.
        # 보여 줄 낱말이 없어 목록에서 뺀다. 새 도면 줄에 남은 기록은 그대로 보인다.
        return False
    part = payload.get("part") if is_mark else payload.get("key")
    if filters["part"] and part != filters["part"]:
        return False
    if filters["key"] or filters["sheet_id"]:
        return is_mark and _same_sheet(payload, filters)
    return True


def _iso(value: Any) -> Optional[str]:
    aware = parse_datetime_utc(value) if value is not None else None
    return aware.isoformat() if aware is not None else None


def history_word(payload: dict[str, Any]) -> Optional[str]:
    """기록 줄에 그대로 보일 글. None 이면 화면이 제 낱말 표에서 고른다.

    도면이 바뀌어 옛 도면 줄을 닫은 기록(``done`` · ``via: 'restart'``)은 다 끝낸 것이 아니라서 '작업 멈춤'으로 적는다.
    """
    action, part = payload.get("action"), payload.get("part")
    if action == "rework":
        return REWORK_WORD
    if action == "uncomplete":
        return UNCOMPLETE_WORD
    if action == "done" and payload.get("via") == VIA_RESTART:
        return STOP_WORD
    if part == BASIC_ALLOWED_PART or part not in BASIC_ALLOWED_PARTS:
        return None
    if action == "basic":
        return basic_word(part)
    return f"{basic_word(part)} 취소" if action == "undo" and payload.get("from") == "BASIC" else None


def _done_members(payload: dict[str, Any], field: str) -> list[dict[str, Any]]:
    return [m for m in payload.get(field) or [] if isinstance(m, dict) and m.get("done")]


def _stopped_names(payload: dict[str, Any]) -> str:
    """도면이 바뀌어 이번에 몫이 닫힌 사람 이름을 모두 잇는다. 앞뒤 사람 목록이 없는 기록이면 빈 글."""
    before = {(m.get("uid"), m.get("name")) for m in _done_members(payload, "holders_before")}
    closed = [m for m in _done_members(payload, "holders_after") if (m.get("uid"), m.get("name")) not in before]
    names = [str(m.get("name") or "").strip() for m in closed]
    return " · ".join(dict.fromkeys(name for name in names if name))


def _by_name(event: OrderEvent, payload: dict[str, Any], names: dict[int, str]) -> Optional[str]:
    """그 줄에 적을 사람. 작업 멈춤 줄에는 새 도면을 끝낸 사람이 아니라 몫이 멈춘 사람을 적는다."""
    if payload.get(UNKNOWN_FINISHER):  # 누가 끝냈는지 모르는 기록이다. 보낸 사람 이름을 대신 적지 않는다
        by_name = None
    else:
        by_name = payload.get("by_name") or names.get(int(event.created_by_user_id or 0))
    if event.event_type == MARK_EVENT and payload.get("via") == VIA_RESTART:
        by_name = _stopped_names(payload) or by_name
    return by_name or None


def _what_changed(event: OrderEvent, payload: dict[str, Any]) -> dict[str, Any]:
    """무엇이 어떻게 바뀌었는지. 공정 칸 기록에는 도면과 앞뒤 상태가 없다."""
    if event.event_type != MARK_EVENT:
        return {"kind": "step_on" if payload.get("done") else "step_off", "word": None, "part": payload.get("key"),
                "drawing_key": None, "sheet_id": None, "from": None, "to": None}
    return {"kind": payload.get("action"), "word": history_word(payload), "part": payload.get("part"),
            "drawing_key": payload.get("key"), "sheet_id": payload.get("sheet_id"),
            "from": payload.get("from"), "to": payload.get("to")}


def history_item(event: OrderEvent, names: dict[int, str]) -> dict[str, Any]:
    """기록 한 줄. 시각은 시간대가 붙은 UTC 글이고 화면이 한국 시각으로 바꾼다.

    ``target_name`` 은 담당 바꾸기와 시작 취소의 대상, ``to_name`` 은 담당을 받은 사람이다.
    ``joined_late`` 는 늦게 누른 [작업 시작]이 같이 작업으로 넘어갔다는 뜻이다.
    """
    payload = _payload(event)
    return {
        "at": _iso(event.created_at),
        **_what_changed(event, payload),
        "by_name": _by_name(event, payload, names),
        "from_name": payload.get("from_name"),
        "holder_name": payload.get("holder_name"),
        "target_name": payload.get("target_name"),
        "to_name": payload.get("to_name"),
        "joined_late": bool(payload.get("joined_late")),
        "override": bool(payload.get("override")),
        "via": payload.get("via"),
        "trigger": payload.get("trigger"),
    }
