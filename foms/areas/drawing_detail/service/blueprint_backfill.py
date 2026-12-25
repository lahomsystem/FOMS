"""옛 주문의 도면 한 장을 새 자리에 채운다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from foms.areas.drawing_detail.queries.blueprint_backfill import _legacy_orders
from foms.areas.drawing_detail.service.blueprint import (
    PROVENANCE_BACKFILL,
    _write_current,
    derive_object_key,
    get_current_blueprint,
)
from foms.services.datetime_kst import now_utc_naive


@dataclass(frozen=True)
class BlueprintBackfillResult:
    """scalar → projection safe backfill 결과.

    Attributes:
        total: blueprint_image_url 이 비어있지 않은 order 수.
        exact: object_key 를 canonical 로 유도한(또는 유도될) order 수.
        ambiguous: object_key 를 자동 추정하지 않고 URL 만 보존한 order 수.
        projected: 이번 run 에서 새로 current projection 을 쓴(또는 쓸) order 수.
        already_present: 이미 current projection 이 있어 건드리지 않은 order 수.
        applied: True=실제 쓰기, False=dry-run(무쓰기).
    """

    total: int
    exact: int
    ambiguous: int
    projected: int
    already_present: int
    applied: bool


def classify_blueprint_scalar(order_id: int, url: str, now_iso: str) -> Tuple[str, dict]:
    """legacy scalar URL 을 exact/ambiguous 로 분류하고 projection dict 를 만든다.

    Args:
        order_id: 대상 주문 id.
        url: scalar 원문 URL(무손실로 ``view_url`` 에 보존).
        now_iso: backfill 시각 ISO 문자열.

    Returns:
        ``("exact"|"ambiguous", projection_dict)``. ambiguous 는 ``object_key=None`` +
        ``ambiguous=True`` 로 자동 매핑을 하지 않는다.
    """
    key = derive_object_key(url, order_id)
    current = {
        "attachment_id": None,
        "object_key": key,
        "filename": None,
        "view_url": url,
        "uploaded_at": now_iso,
        "uploaded_by": None,
        "provenance": PROVENANCE_BACKFILL,
    }
    if key is not None:
        return "exact", current
    current["ambiguous"] = True
    return "ambiguous", current


def apply_blueprint_backfill(
    session: Session, *, apply: bool = False, now: Optional[datetime.datetime] = None
) -> BlueprintBackfillResult:
    """legacy scalar 를 typed current projection 으로 무손실 backfill 한다(dry-run 기본·멱등).

    이미 ``current`` projection 이 있는 order 는 건드리지 않는다(멱등·resume). scalar 는
    수정하지 않는다(read 소비처 무회귀 — projection 병행). ambiguous URL 은 object_key 를
    자동 추정하지 않는다. 커밋은 호출자 몫.

    Args:
        session: DB 세션.
        apply: False(기본)=dry-run(무쓰기·계획만), True=실제 projection 쓰기.
        now: 기준 시각(테스트 주입).

    Returns:
        :class:`BlueprintBackfillResult`.
    """
    now = now or now_utc_naive()
    now_iso = now.isoformat()
    total = exact = ambiguous = projected = already = 0
    for order in _legacy_orders(session):
        total += 1
        if get_current_blueprint(order) is not None:
            already += 1
            continue
        kind, current = classify_blueprint_scalar(order.id, order.blueprint_image_url, now_iso)
        exact += kind == "exact"
        ambiguous += kind == "ambiguous"
        projected += 1
        if apply:
            _write_current(order, current)
    if apply:
        session.flush()
    return BlueprintBackfillResult(
        total=total, exact=exact, ambiguous=ambiguous,
        projected=projected, already_present=already, applied=apply,
    )


def remove_backfill_projection(session: Session) -> int:
    """migration downgrade 용: provenance=migration_backfill 인 current projection 만 제거한다.

    ticket 으로 저장된 projection(provenance=ticket)이나 다른 blueprint sub-key 는 보존한다.
    scalar 는 backfill 이 건드리지 않았으므로 그대로 둔다.

    Args:
        session: DB 세션.

    Returns:
        제거한 projection 수.
    """
    removed = 0
    for order in _legacy_orders(session):
        cur = get_current_blueprint(order)
        if cur is not None and cur.get("provenance") == PROVENANCE_BACKFILL:
            _write_current(order, None)
            removed += 1
    session.flush()
    return removed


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
