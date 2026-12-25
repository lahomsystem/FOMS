"""옛 주문의 도면 한 장을 새 자리에 채운다."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from foms.areas.drawing_detail.queries.blueprint_backfill import _legacy_orders
from foms.areas.drawing_detail.service.blueprint import get_current_blueprint


@dataclass(frozen=True)
class BlueprintCoverageReport:
    """coverage 검증 결과(exact + ambiguous-preserved = 100%).

    Attributes:
        total: scalar 를 가진 order 수.
        projected: current projection 을 가진 order 수.
        missing: scalar 는 있으나 projection 이 없는 order 수(0 이어야 완료).
        coverage_complete: ``missing == 0`` 이면 True.
    """

    total: int
    projected: int
    missing: int
    coverage_complete: bool


def verify_blueprint_coverage(session: Session) -> BlueprintCoverageReport:
    """scalar 를 가진 모든 order 가 current projection 을 갖는지(coverage 100%) 검증한다.

    Args:
        session: DB 세션.

    Returns:
        :class:`BlueprintCoverageReport` (``missing==0`` 이면 완료).
    """
    total = projected = 0
    for order in _legacy_orders(session):
        total += 1
        if get_current_blueprint(order) is not None:
            projected += 1
    missing = total - projected
    return BlueprintCoverageReport(
        total=total, projected=projected, missing=missing, coverage_complete=(missing == 0)
    )
