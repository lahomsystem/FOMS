"""새 주문이 처음 서는 단계를 정한다."""

from __future__ import annotations

from typing import Any

from foms.core.company import current_company


def _has_measurement_date(
    schedule: dict[str, Any] | None,
    items: list[dict[str, Any]] | None,
) -> bool:
    """Return True when schedule or any item carries a non-empty measurement date."""
    sched = schedule if isinstance(schedule, dict) else {}
    if str(sched.get("measurement_date") or "").strip():
        return True
    for raw in items or []:
        if isinstance(raw, dict) and str(raw.get("measurement_date") or "").strip():
            return True
    return False


def resolve_initial_workflow_stage(
    *,
    orderer: str | None = None,
    schedule: dict[str, Any] | None = None,
    items: list[dict[str, Any]] | None = None,
) -> str:
    """새 ERP 주문의 첫 단계. 주문 폼의 저장 규칙과 같다.

    실측일(일정이나 제품)이 있거나 발주사가 우리 브랜드가 아니면 실측, 그 밖에는 접수다.
    """
    if _has_measurement_date(schedule, items):
        return "MEASURE"
    orderer_name = (orderer or "").strip()
    if orderer_name and orderer_name != current_company().default_orderer:
        return "MEASURE"
    return "RECEIVED"
