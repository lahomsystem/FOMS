"""주문 화면의 "본 시공자 · AS 기사 · 이력 한 줄" 값 — 서버 한 곳에서 셈해 템플릿에 준다.

설계서 2026-12-22-as-main-installer-visible §5.1. AS 를 한 번이라도 받은 주문에만 값이 있고,
받은 적 없는 주문은 ``has_as`` 가 거짓이라 화면이 지금 그대로 나온다.
이력 한 줄 셈은 ``as_assignees.build_history_line`` 이 하고, 여기서는 불러 쓰기만 한다.
"""

from __future__ import annotations

from typing import Any, Dict

from foms.services.orders.as_assignees import build_history_line
from foms.services.shipment.main_installers import has_main, main_names

_EMPTY: Dict[str, Any] = {"has_as": False, "main_names": [], "history_line": ""}


def order_as_owner_view(sd: Any) -> Dict[str, Any]:
    """``{has_as, main_names, history_line}`` — AS 를 받은 적 없으면 ``has_as`` 거짓."""
    if not isinstance(sd, dict):
        return dict(_EMPTY)
    lifecycle = sd.get("as_lifecycle")
    cycles = lifecycle.get("cycles") if isinstance(lifecycle, dict) else None
    has_as = bool(cycles) or has_main(sd)
    if not has_as:
        return dict(_EMPTY)
    return {
        "has_as": True,
        "main_names": main_names(sd),
        "history_line": build_history_line(sd),
    }


def as_worker_kept_stages() -> list[str]:
    """AS 접수 창이 'AS 기사' 칸을 숨기는 단계 — 시공이 아직 남아 서버가 고른 이름을 안 적는 단계와 같은 묶음.

    화면은 이 목록과 주문 단계를 견줘 칸을 숨긴다(서버 판정은 ``as_cycle_service.workers_kept_stage``).
    """
    from foms.services.orders.as_cycle_service import WORKERS_KEPT_ON_REGISTER_STAGE_CODES  # 무거운 묶음이라 늦게 읽는다

    return list(WORKERS_KEPT_ON_REGISTER_STAGE_CODES)


__all__ = ["as_worker_kept_stages", "order_as_owner_view"]
