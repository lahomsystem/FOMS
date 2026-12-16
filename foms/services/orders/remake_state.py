"""재시공(장 하나만 다시 만들기) 축 — 읽기 전용 규칙(설계서 2026-12-16-remake-one-item §3).

``structured_data['remake'] = {current_cycle_id, cycles:[...]}`` 를 읽기만 한다. DB · Flask 없음 —
문지기 · 일정 · 정산 · 밤 자동 완료가 무거운 import 없이 부른다. 쓰기는 ``remake_service`` 몫.

상태: RECEIVED → DRAWING_FIX | TO_FACTORY → MAKING → MADE → 재방문 [시공 완료]로 닫힘(평면 칸 NULL).
재방문 날짜 · 시공자(``visit``)는 상태와 따로 언제든 잡는다(사장님: 접수 때부터 날을 잡을 수 있다).
"""
from __future__ import annotations

from typing import Any, Optional

from foms.services.feature_flags import env_bool

__all__ = [
    "CLOSED",
    "CANCELLED",
    "FLAG",
    "OPEN_STATUSES",
    "REASONS",
    "REMAKE_GATE_CODE",
    "REMAKE_GATE_MESSAGE",
    "REMAKE_ACTIVE_CODE",
    "remake_block_body",
    "DONE_KIND",
    "VISIT_KIND",
    "schedule_rows",
    "STATUSES",
    "current_cycle",
    "cycle_no",
    "enabled",
    "open_cycle",
    "remake_open",
    "complete_gate_message",
    "revisit_early_message",
    "revisit_ready",
    "visit_date",
]

#: 스위치(web · WORKER · FOMS-cron 같은 값). 꺼지면 API 는 404, 다른 기능은 지금과 같다.
FLAG = "FOMS_REMAKE_ENABLED"

RECEIVED = "RECEIVED"
DRAWING_FIX = "DRAWING_FIX"
TO_FACTORY = "TO_FACTORY"
MAKING = "MAKING"
MADE = "MADE"
#: 열린 건 상태(평면 칸 ``orders.remake_status`` 값 도메인).
OPEN_STATUSES: tuple[str, ...] = (RECEIVED, DRAWING_FIX, TO_FACTORY, MAKING, MADE)
STATUSES = OPEN_STATUSES
#: 닫힌 건(재방문 [시공 완료]) · 취소한 건 — 건 안의 ``status`` 에만 남는다(평면 칸은 NULL).
CLOSED = "CLOSED"
CANCELLED = "CANCELLED"
#: [시공 완료] 문지기 — 재시공이 열려 있는데 재방문 날짜 · 시공자가 안 잡혔으면 막는다(관리자도 못 뚫는다).
REMAKE_GATE_CODE = "REMAKE_OPEN"
REMAKE_GATE_MESSAGE = "재시공이 아직 열려 있습니다. 출고에서 재방문 날짜와 시공자를 잡은 뒤 완료할 수 있습니다."
#: 기사님이 고르는 까닭(제작 잘못 · 도면 잘못 · 실측 잘못 · 모름).
REASONS: tuple[str, ...] = ("make", "drawing", "measure", "unknown")


def enabled() -> bool:
    """재시공 스위치(기본 꺼짐)."""
    return env_bool(FLAG, default=False)


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _cycles(sd: Any) -> list[dict]:
    return [c for c in (_dict(_dict(sd).get("remake")).get("cycles") or []) if isinstance(c, dict)]


def current_cycle(sd: Any) -> Optional[dict]:
    """``current_cycle_id`` 가 가리키는 건(닫힌 건이어도 낸다). 없으면 None."""
    cid = str(_dict(_dict(sd).get("remake")).get("current_cycle_id") or "")
    if not cid:
        return None
    return next((c for c in _cycles(sd) if str(c.get("cycle_id") or "") == cid), None)


def open_cycle(sd: Any) -> Optional[dict]:
    """열린 재시공 건(상태가 열린 값). 한 주문에 하나뿐이다."""
    cycle = current_cycle(sd)
    return cycle if cycle is not None and cycle.get("status") in OPEN_STATUSES else None


def remake_open(order: Any) -> bool:
    """주문에 열린 재시공이 있는가 — 평면 칸이 먼저, 없으면 ``structured_data``(백필 전 행 대비)."""
    if getattr(order, "remake_status", None) in OPEN_STATUSES:
        return True
    return open_cycle(getattr(order, "structured_data", None)) is not None


def visit_date(cycle: Any) -> Optional[str]:
    """재방문 날짜('YYYY-MM-DD') — 없으면 None."""
    return str(_dict(_dict(cycle).get("visit")).get("date") or "").strip()[:10] or None


def revisit_ready(cycle: Any) -> bool:
    """재방문 날짜와 시공자가 모두 잡혔는가(재방문 [시공 완료] 문지기)."""
    visit = _dict(_dict(cycle).get("visit"))
    workers = [str(w).strip() for w in (visit.get("workers") or []) if str(w or "").strip()]
    return bool(visit_date(cycle)) and bool(workers)


def complete_gate_message(sd: Any, today_iso: str) -> Optional[str]:
    """[시공 완료] 문지기 — 열린 재시공이 날짜 · 기사님이 없거나 재방문 날 전이면 안내 글, 아니면 None."""
    cycle = open_cycle(sd)
    if cycle is None:
        return None
    if not revisit_ready(cycle):
        return REMAKE_GATE_MESSAGE
    return revisit_early_message(cycle, today_iso)


def revisit_early_message(cycle: Any, today_iso: str) -> Optional[str]:
    """재방문 날이 아직 안 왔으면 안내 글, 왔으면 None(재방문 날부터만 완료 — 2026-12-16 사장님 답)."""
    day = visit_date(cycle)
    if not day or today_iso >= day:
        return None
    return f"재시공은 재방문 날({int(day[5:7])}/{int(day[8:10])})부터 완료할 수 있습니다."


#: 일정 줄 종류 — 열린 건의 재방문 날은 화면(폰 · 출고 · 태블릿)이 읽고, 닫힌 건의 날은 정산만 읽는다.
VISIT_KIND = "remake_visit"
DONE_KIND = "remake_done"


def schedule_rows(sd: Any) -> list[tuple[str, str]]:
    """재방문 날 일정 줄 ``[(종류, 'YYYY-MM-DD')]`` — 열린 건은 ``VISIT_KIND``, 닫힌 건은 ``DONE_KIND``.

    취소한 건은 뺀다. 닫힌 건의 날을 남겨야 달이 바뀐 뒤에도 정산이 재방문 달에서 그 주문을 찾는다.
    """
    live = open_cycle(sd)
    rows: list[tuple[str, str]] = []
    for cycle in _cycles(sd):
        day = visit_date(cycle)
        if not day or cycle.get("status") == CANCELLED:
            continue
        row = (VISIT_KIND if cycle is live else DONE_KIND, day)
        if row not in rows:
            rows.append(row)
    return rows


def cycle_no(sd: Any, cycle_id: Optional[str] = None) -> int:
    """"재시공 N회"의 N — 취소하지 않은 건 가운데 몇 번째인가(없는 건이면 다음 번호)."""
    live = [c for c in _cycles(sd) if c.get("status") != CANCELLED]
    for i, cycle in enumerate(live, start=1):
        if cycle_id and str(cycle.get("cycle_id") or "") == cycle_id:
            return i
    return len(live) + 1


#: 재시공이 열려 있어 막힌 다른 명령([시공 불가] · 기사님 [AS 접수] · 공장 [수정 제작])의 코드.
REMAKE_ACTIVE_CODE = "REMAKE_ACTIVE"
_BLOCK_MESSAGES = {
    "fail": "재시공이 열려 있어 시공 불가로 돌릴 수 없습니다. 재방문으로 마무리해 주세요.",
    "as": "재시공이 열려 있어 AS를 접수할 수 없습니다. 재방문을 마친 뒤 접수해 주세요.",
    "rework": "재시공이 열려 있어 수정 제작을 시작할 수 없습니다. 재시공 목록에서 진행해 주세요.",
}


def remake_block_body(order: Any, action: str) -> Optional[dict]:
    """열린 재시공 때문에 막히면 409 응답 몸(``{'success','data','code','error','message'}``), 아니면 None."""
    if not remake_open(order):
        return None
    message = _BLOCK_MESSAGES[action]
    return {"success": False, "data": None, "code": REMAKE_ACTIVE_CODE, "error": message, "message": message}


def card_view(sd: Any) -> Optional[dict]:
    """기사님 폰 첫 화면 카드에 싣는 재시공 칸 — 스위치가 꺼졌거나 열린 건이 없으면 None.

    ``{"no": 회차, "status": 상태, "visit_date": 재방문 날(없으면 ""), "visit_time": 재방문 시각(없으면 ""),
    "items": [장 이름], "specs": [장 크기 글 — items 와 같은 순서, 없으면 ""], "note": 접수 때 적은 글,
    "photo_count": 접수 때 올린 사진 수}``. 재방문 카드(시안 PhoneRevisit 21-37줄)가 읽는다.
    """
    if not enabled():
        return None
    cycle = open_cycle(sd)
    if cycle is None:
        return None
    rows = [i for i in (cycle.get("items") or []) if isinstance(i, dict)]
    photos = cycle.get("photo_ids")
    return {"no": int(cycle.get("no") or 0), "status": cycle.get("status"),
            "visit_date": visit_date(cycle) or "", "visit_time": str(_dict(cycle.get("visit")).get("time") or "").strip(),
            "items": [str(i.get("name") or "") for i in rows],
            "specs": [str(i.get("spec") or "").strip() for i in rows],
            "note": str(cycle.get("note") or "").strip(),
            "photo_count": len(photos) if isinstance(photos, list) else 0}
