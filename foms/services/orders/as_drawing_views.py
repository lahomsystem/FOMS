"""완료 주문 AS 도면 — 화면·채널톡에 보여 줄 값(순수 계산, 조회 0).

규칙(차수 열기·잠금·전달·확인)은 :mod:`foms.services.orders.as_drawing` 가 정본이고, 이 모듈은 그 값을
마법사 설정 · 도면방 본문 · AS 화면 상태 글로 바꾼다. 설계서 ``docs/specs/2026-11-11-as-drawing-after-completion_SPEC.md``.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from foms.services.orders.as_cycle_service import current_cycle
from foms.services.orders.as_drawing import (
    SHEET_ROUND_KEY,
    STATUS_CONFIRMED,
    STATUS_IN_PROGRESS,
    STATUS_RETURNED,
    STATUS_TRANSFERRED,
    STATUS_WAITING,
    _clean_text,
    _sheets,
    current_round,
    is_as_drawing_stage,
    open_as_cycle_id,
    round_no,
    rounds,
)

__all__ = ["ROOM_PUSH_HISTORY_KEY", "can_request", "needs_reception_first", "room_push_round", "room_push_text", "status_text",
           "status_view", "wizard_config_view"]


def wizard_config_view(order: Any, sd: Mapping) -> Optional[dict]:
    """마법사 화면(wizard-as.js)이 쓰는 값. 시공이 끝난 주문이 아니면 None.

    ``locked_sheet_ids`` = 지금 저장돼 있는 시트 중 열린 차수 시트가 아닌 것(원래·지난 차수).
    열린 차수가 있으면 그 밖의 시트(새로 만든 시트 포함)는 AS 시트다 — 서버가 저장 때 표시를 붙인다.
    """
    if not is_as_drawing_stage(order):
        return None
    cur = current_round(sd)
    open_id = cur.get("round_id") if cur else None
    cycle = current_cycle(sd if isinstance(sd, dict) else {}) if open_as_cycle_id(sd) else None
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), Mapping) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), Mapping) else {}
    return {
        "round": None if cur is None else {
            "round_id": open_id,
            "no": round_no(sd, cur),
            "status": cur.get("status"),
            "opened_at": str(cur.get("opened_at") or "")[:10],
            "memo": cur.get("memo") or "",
        },
        "as_received_date": str((cycle or {}).get("received_date") or ""),
        "original_construction_date": str(construction.get("date") or ""),
        "locked_sheet_ids": [str(s.get("id")) for s in _sheets(sd)
                             if s.get("id") and (not open_id or s.get(SHEET_ROUND_KEY) != open_id)],
    }


_STATUS_TEXT = {
    STATUS_WAITING: "도면팀 대기중",
    STATUS_IN_PROGRESS: "도면팀 작업중",
    STATUS_TRANSFERRED: "왔어요",
    STATUS_RETURNED: "고쳐 달라고 함",
    STATUS_CONFIRMED: "확인함",
}


#: AS 화면 'AS도면' 칸은 폭이 54px 이라 칸 제목과 겹치는 'AS 도면'·'도면팀' 을 뺀 짧은 글을 쓴다(스테이징 실화면 11-12).
_SHORT_TEXT = {
    STATUS_WAITING: "대기중",
    STATUS_IN_PROGRESS: "작업중",
    STATUS_TRANSFERRED: "왔어요",
    STATUS_RETURNED: "고치는 중",
    STATUS_CONFIRMED: "확인함",
}


def _shown_round(sd: Any) -> Optional[dict]:
    """AS 화면에 보일 차수 — 열린 차수, 없으면 마지막 확인한 차수. 그만둔 차수만 있으면 None."""
    if not isinstance(sd, Mapping):
        return None
    rnd = current_round(sd)
    if rnd is None:
        items = [r for r in rounds(sd) if r.get("status") == STATUS_CONFIRMED]
        rnd = items[-1] if items else None
    return rnd


def status_text(sd: Any) -> str:
    """AS 도면 상태 긴 글 — ``AS 도면 1차 · 왔어요``. 차수가 없거나 그만뒀으면 빈 글."""
    rnd = _shown_round(sd)
    label = _STATUS_TEXT.get(str((rnd or {}).get("status") or ""), "")
    return f"AS 도면 {round_no(sd, rnd)}차 · {label}" if rnd is not None and label else ""


def status_view(sd: Any) -> Optional[dict]:
    """AS 화면 'AS도면' 칸 아래 글 — 짧은 낱말들(``['1차', '대기중']``)과 마우스 글(긴 글). 없으면 None.

    낱말마다 줄바꿈 없이 그려, 좁은 칸에서도 낱말 중간이 갈리거나 옆 칸으로 넘치지 않게 한다.
    """
    full = status_text(sd)
    if not full:
        return None
    rnd = _shown_round(sd) or {}
    words = _SHORT_TEXT.get(str(rnd.get("status") or ""), "").split()
    return {"title": full, "words": [f"{round_no(sd, rnd)}차", *words]}


def needs_reception_first(order: Any, sd: Mapping) -> bool:
    """도면팀이 먼저 시작할 수 없는 주문인가 — 열린 AS 접수가 없는 협력사 주문.

    접수하며 시작하면 도면팀이 적은 글이 협력사 화면의 접수 내역에 나온다.
    """
    return bool(getattr(order, "partner_org_id", None)) and open_as_cycle_id(sd) is None


def can_request(order: Any) -> bool:
    """AS 화면 'AS도면' 칸에 [도면팀 부탁]을 낼 줄인가(설계서 §4.4) — 이미 읽은 값으로만(조회 0).

    시공이 끝난 주문 · 열린 AS 접수 · 열린 AS 도면 없음. 서버 주소
    ``/drawing/as/request`` 가 같은 조건으로 막는다.
    """
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    return bool(is_as_drawing_stage(order) and open_as_cycle_id(sd) and current_round(sd) is None)


#: AS 도면 도면방 PUSH 이력 키 — 원래 도면 도면방 이력(``channeltalk_push_drawing_room``)과 섞지 않는다.
ROOM_PUSH_HISTORY_KEY = "channeltalk_push_as_drawing_room"


def room_push_round(sd: Mapping) -> Optional[dict]:
    """도면방으로 보낼 AS 차수 — 보낸 파일이 있는 열린 차수, 없으면 마지막 확인한 차수(D4)."""
    cur = current_round(sd)
    if cur is not None and cur.get("files"):
        return cur
    for rnd in reversed(rounds(sd)):
        if rnd.get("status") == STATUS_CONFIRMED and rnd.get("files"):
            return rnd
    return None


def room_push_text(customer_text: str, sd: Mapping, rnd: Mapping) -> str:
    """도면방 본문 — ``[AS] 고객 · AS 도면 N차`` 와 무엇을 그렸는지 한 줄(설계서 D4)."""
    head = f"[AS] {customer_text} · AS 도면 {round_no(sd, rnd)}차".strip()
    memo = _clean_text(rnd.get("memo"), 200)
    return "\n".join([head, memo]) if memo else head
