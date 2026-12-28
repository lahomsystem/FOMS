"""생산 '바뀐 것' — 생산으로 넘어온 때를 이미 있는 기록으로 다시 센다(사장님 답 205 "이미 있는 기록으로 다시 셈하기", 2026-12-02).

'바뀐 것' 창 시작은 지금 생산 · 시공 단계인 주문이면 **생산으로 넘어온 때**(와 본인이 [확인했어요]를 누른 때 가운데 늦은 쪽)다. 넘어온 때는
단계 이동 사건 가운데 생산 · 시공 밖에서 안으로 들어온 마지막 것(D22 바닥선)이다. 예전에는 그 사건과 '마지막 단계 쓰기 시각'
(``erp_stage_updated_at``) 가운데 늦은 쪽을 골라서, 제작 완료 · 완료 취소 · 수정 제작처럼 생산 안에서 단계만 옮겨도 창이 밀려 그 전에 들어온
재전달 · 수정 요청 · 시공일 변경이 '바뀐 것'과 '확인한 것'에서 모두에게 한꺼번에 사라졌다. 보통 길(도면 고객컨펌 완료 → 고객 컨펌)이 컨펌 진입을
``STAGE_CHANGED`` 로 안 남겨 요즘 주문도 걸렸다(설계서 ``2026-12-02-production-changes-entered-at``).

넘어온 사건이 없는 옛 주문은 남은 흔적으로 짐작한다(설계서 4.1 · 여쭐 것 2 의 가 — 확실한 흔적부터만):

1. 안쪽 이동이 한 번도 없으면 단계 시각(``erp_stage_updated_at``) — 마지막 단계 쓰기가 곧 넘어온 때다(제작 시작은 단계 시각을 안 민다).
2. 있으면 단계 기록(``workflow.history``)에서 마지막 바깥 단계 줄 뒤 첫 생산 · 시공 줄의 때와 첫 안쪽 이동 사건의 때 가운데 이른 쪽.
   제작 시작 줄은 그때의 단계 시각을 적어 넘어온 때와 같다. 제작 시작 기록도 없으면 처음 안쪽 이동 때부터 보인다 — 넘어온 뒤 그때까지
   바뀐 것은 빠질 수 있고, 고객 컨펌을 기다리던 동안 바뀐 것은 다시 뜨지 않는다.

둘 다 생산을 마지막으로 나간 사건(밖으로 가는 단계 이동) 뒤의 흔적만 쓴다 — 앞선 머묾의 흔적으로 창을 당기지 않는다.
도면 이력 줄(초까지만 적힘)은 이렇게 정한 창도 초까지 잘라 견준다(:mod:`foms.services.production.change_entry_time`, 사장님 답 198 ①).
읽는 곳은 :func:`foms.services.production_change_alerts.compute_window_start` 하나다(쿼리 0 — 이미 읽은 사건 · 주문 JSON 만 쓴다).
"""
from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.services.erp_display import _ensure_dict

__all__ = ["DOWNSTREAM_STAGES", "INNER_MOVE_EVENT_TYPES", "STAGE_MOVE_EVENT_TYPES", "entered_by_traces"]

#: 제작 대기(생산) 또는 그 뒤 단계 — D22(11-11) 바닥선은 이 묶음 **밖에서 안으로** 들어온 순간이다.
#: 생산→시공(제작 완료)·시공→생산(완료 취소·수정 제작)은 안쪽 이동이라 바닥선을 옮기지 않는다.
DOWNSTREAM_STAGES: frozenset[str] = frozenset({"생산", "PRODUCTION", "시공", "CONSTRUCTION"})
#: 단계를 옮기며 payload ``from``/``to`` 를 남기는 이벤트 — 일반·일괄 단계 변경(``STAGE_CHANGED``) · 강제 단계 변경
#: (``STAGE_OVERRIDE``) · 고객 컨펌 끝(``CUSTOMER_CONFIRMED``) · 컨펌에서 바로 제작 시작(``PRODUCTION_STARTED``).
STAGE_MOVE_EVENT_TYPES = ("STAGE_CHANGED", "STAGE_OVERRIDE", "CUSTOMER_CONFIRMED", "PRODUCTION_STARTED")
#: 생산 안쪽 이동만 남기는 이벤트 — 제작 완료 · 완료 취소 · 수정 제작(``foms/api/production/orders.py`` 의 전이 · 수정 제작 길).
INNER_MOVE_EVENT_TYPES = ("PRODUCTION_COMPLETED", "PRODUCTION_COMPLETE_REVERTED", "PRODUCTION_REWORK_STARTED")
#: 안쪽 이동도 되는 일반 단계 이동(생산 ↔ 시공) — ``PRODUCTION_STARTED`` 의 생산 → 생산은 회차만 열어 단계 시각을 안 민다.
_PLAIN_MOVES = ("STAGE_CHANGED", "STAGE_OVERRIDE")


def _payload(event: Any) -> dict[str, Any]:
    """이벤트 payload(dict 가 아니면 빈 dict)."""
    return event.payload if isinstance(event.payload, dict) else {}


def _is_inner_move(event: Any) -> bool:
    """생산 · 시공 안에서 단계만 옮긴 사건인가(제작 완료 · 완료 취소 · 수정 제작 · 생산 ↔ 시공 단계 변경)."""
    if event.event_type in INNER_MOVE_EVENT_TYPES:
        return True
    payload = _payload(event)
    return (event.event_type in _PLAIN_MOVES and payload.get("from") in DOWNSTREAM_STAGES
            and payload.get("to") in DOWNSTREAM_STAGES)


def _last_exit(events: Iterable[Any]) -> datetime.datetime | None:
    """생산 · 시공에서 밖으로 나간 마지막 단계 이동 사건의 때(없으면 None)."""
    times = [e.created_at for e in events
             if e.event_type in STAGE_MOVE_EVENT_TYPES and e.created_at is not None
             and _payload(e).get("from") in DOWNSTREAM_STAGES and _payload(e).get("to") not in DOWNSTREAM_STAGES]
    return max(times) if times else None


def _row_time(row: dict[str, Any]) -> datetime.datetime | None:
    """단계 기록 한 줄의 ``updated_at``(ISO 글) → naive UTC. 읽을 수 없으면 None."""
    raw = row.get("updated_at")
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        parsed = datetime.datetime.fromisoformat(raw.strip())
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return parsed


def _first_row_after_outside(structured_data: Any) -> datetime.datetime | None:
    """``workflow.history`` 에서 마지막 바깥 단계 줄 뒤에 오는 첫 생산 · 시공 줄의 때(설계서 4.1 ②). 없으면 None."""
    workflow = _ensure_dict(structured_data).get("workflow")
    rows = workflow.get("history") if isinstance(workflow, dict) else None
    rows = [r for r in rows if isinstance(r, dict) and r.get("stage")] if isinstance(rows, list) else []
    outside = [i for i, r in enumerate(rows) if r["stage"] not in DOWNSTREAM_STAGES]
    for row in rows[(outside[-1] + 1) if outside else 0:]:
        when = _row_time(row)
        if when is not None:
            return when
    return None


def entered_by_traces(order: Any, events: list[Any]) -> datetime.datetime | None:
    """생산으로 넘어온 사건이 없는 주문의 넘어온 때 짐작(모듈 설명의 차례, 쿼리 0).

    Args:
        order: 지금 생산 · 시공 단계인 주문(ORM). ``erp_stage_updated_at`` · ``created_at`` · ``structured_data`` 를 읽는다.
        events: 그 주문의 이벤트(:data:`STAGE_MOVE_EVENT_TYPES` · :data:`INNER_MOVE_EVENT_TYPES` 가 실려 있어야 한다).

    Returns:
        짐작한 넘어온 때(naive UTC). 흔적이 하나도 없으면 None.
    """
    last_exit = _last_exit(events)

    def _in_this_stay(when: datetime.datetime | None) -> bool:
        return when is not None and (last_exit is None or when > last_exit)

    inner = [e.created_at for e in events if _is_inner_move(e) and _in_this_stay(e.created_at)]
    if not inner:  # ① 안쪽 이동 없음 — 마지막 단계 쓰기가 곧 넘어온 때
        return getattr(order, "erp_stage_updated_at", None) or getattr(order, "created_at", None)
    first_row = _first_row_after_outside(getattr(order, "structured_data", None))
    return min([min(inner)] + ([first_row] if _in_this_stay(first_row) else []))  # ② 단계 기록 · 첫 안쪽 이동 중 이른 쪽
