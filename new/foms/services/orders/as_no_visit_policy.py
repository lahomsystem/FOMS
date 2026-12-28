"""AS 방문 없이 종료 — 누가 · 언제 할 수 있는가, 방문 없이 닫힌 건인가(화면 단추 · 글 판정).

화면(단추를 그릴지)과 API(막을지)가 같은 판정을 쓴다. 가벼운 모듈이다 — 템플릿 필터로도 등록되므로
AS 건 서비스(``as_cycle_service``)를 가져오지 않는다. 종료를 실제로 하는 쪽은 ``as_close_no_visit``.
"""
from __future__ import annotations

from typing import Any, Optional

from foms.services.erp_order_flags import is_erp_order_record
from foms.services.orders.as_axis_read import AS_OPEN_VALUES, read_as_status
from foms.services.orders.as_cancel_policy import user_may_cancel_as

#: 건(``as_lifecycle.cycles[]`` 한 칸)에 방문 없이 종료한 사실을 적는 칸 이름.
NO_VISIT_KEY = "no_visit"
CLOSE_NO_VISIT_FORBIDDEN_MESSAGE = "방문 없이 종료는 관리자 · CS팀 · 회계팀만 할 수 있습니다."
NOT_OPEN_MESSAGE = "접수 · 진행 중인 AS 만 방문 없이 종료할 수 있습니다."


def as_close_no_visit_allowed(order: Any, user: Any = None) -> bool:
    """[방문 없이 종료] 단추를 그릴 수 있는가 — ERP 주문이고, 현재 AS 가 접수 · 진행 중이고, 사용자에게 권한이 있다.

    권한은 AS 접수 취소와 같다(관리자 · CS 능력, 회계팀 포함). AS 축은 건 기록이 먼저, 없으면 옛 상태 글이다.
    """
    if order is None or not getattr(order, "id", None) or not is_erp_order_record(order):
        return False
    return user_may_cancel_as(user) and read_as_status(order) in AS_OPEN_VALUES


def _structured(order: Any) -> dict:
    sd = order.get("structured_data") if isinstance(order, dict) else getattr(order, "structured_data", None)
    return sd if isinstance(sd, dict) else {}


def _current_cycle(sd: dict) -> Optional[dict]:
    """현재 건 — 현재 건 번호가 가리키는 건, 없으면 마지막 건."""
    lifecycle = sd.get("as_lifecycle")
    cycles = [c for c in ((lifecycle or {}).get("cycles") or []) if isinstance(c, dict)] if isinstance(lifecycle, dict) else []
    if not cycles:
        return None
    current_id = lifecycle.get("current_cycle_id")
    return next((c for c in cycles if current_id and c.get("cycle_id") == current_id), cycles[-1])


def _cycle_status(cycle: dict) -> str:
    transitions = cycle.get("transitions")
    if isinstance(transitions, list) and transitions and isinstance(transitions[-1], dict):
        return str(transitions[-1].get("to") or "").strip() or "RECEIVED"
    return "RECEIVED"


def as_no_visit_closed(order: Any) -> bool:
    """현재(마지막) AS 건이 완료이고 방문 없이 종료한 표식이 있는가 — 화면이 "방문 없이 종료" 글을 보일 때 쓴다."""
    cycle = _current_cycle(_structured(order))
    if cycle is None or _cycle_status(cycle) != "COMPLETED":
        return False
    mark = cycle.get(NO_VISIT_KEY)
    return isinstance(mark, dict) and bool(mark)


__all__ = [
    "CLOSE_NO_VISIT_FORBIDDEN_MESSAGE",
    "NOT_OPEN_MESSAGE",
    "NO_VISIT_KEY",
    "as_close_no_visit_allowed",
    "as_no_visit_closed",
]
