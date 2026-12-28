"""옛 주문의 도면 한 장을 새 자리에 채운다."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Optional, Tuple

from sqlalchemy.orm import Session

from foms.areas.drawing_detail.queries.blueprint_backfill import legacy_orders
from foms.areas.drawing_detail.service.blueprint import (
    PROVENANCE_BACKFILL,
    derive_object_key,
    get_current_blueprint,
    write_current,
)
from foms.services.datetime_kst import now_utc_naive


@dataclass(frozen=True)
class BlueprintBackfillResult:
    """옛 주소 칸을 지금 도면 기록으로 옮겨 적은 결과.

    Attributes:
        total: ``blueprint_image_url`` 이 비어 있지 않은 주문 수.
        exact: 저장 key 를 뚜렷하게 뽑아낸(뽑아낼) 주문 수.
        ambiguous: 저장 key 를 짐작하지 않고 주소만 남긴 주문 수.
        projected: 이번에 지금 도면 기록을 새로 쓴(쓸) 주문 수.
        already_present: 기록이 이미 있어 건드리지 않은 주문 수.
        applied: True 면 실제로 썼고, False 면 세기만 했다.
    """

    total: int
    exact: int
    ambiguous: int
    projected: int
    already_present: int
    applied: bool


def classify_blueprint_scalar(order_id: int, url: str, now_iso: str) -> Tuple[str, dict]:
    """옛 주소를 어느 파일인지 뚜렷한 것과 아닌 것으로 가르고, 적을 기록 dict 를 만든다.

    Args:
        order_id: 대상 주문 id.
        url: 옛 주소 원문(``view_url`` 에 글자 그대로 남긴다).
        now_iso: 옮겨 적는 시각(ISO 글자).

    Returns:
        ``("exact"|"ambiguous", 기록 dict)``. ambiguous 면 ``object_key=None`` 과
        ``ambiguous=True`` 를 적고 어느 파일과도 잇지 않는다.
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
    """한 칸짜리 옛 도면 주소를 지금 쓰는 기록 꼴로 옮겨 적는다. 여러 번 돌려도 결과가 같다.

    이미 ``current`` 기록이 있는 주문은 건드리지 않으므로 멈췄다가 이어서 돌려도 된다. 옛 칸은 읽는 곳이
    있어 그대로 둔다. 어느 파일인지 뚜렷하지 않은 주소는 저장소 key 를 짐작해 적지 않는다. 커밋은 부르는 쪽이 한다.

    Args:
        session: DB 세션.
        apply: False 면 무엇을 쓸지만 세고, True 면 실제로 쓴다.
        now: 기준 시각. 시험에서 정해 준다.

    Returns:
        :class:`BlueprintBackfillResult`.
    """
    now = now or now_utc_naive()
    now_iso = now.isoformat()
    total = exact = ambiguous = projected = already = 0
    for order in legacy_orders(session):
        total += 1
        if get_current_blueprint(order) is not None:
            already += 1
            continue
        kind, current = classify_blueprint_scalar(order.id, order.blueprint_image_url, now_iso)
        exact += kind == "exact"
        ambiguous += kind == "ambiguous"
        projected += 1
        if apply:
            write_current(order, current)
    if apply:
        session.flush()
    return BlueprintBackfillResult(
        total=total, exact=exact, ambiguous=ambiguous,
        projected=projected, already_present=already, applied=apply,
    )


def remove_backfill_projection(session: Session) -> int:
    """마이그레이션을 되돌릴 때 쓴다. 옮겨 적으며 만든 기록(``provenance=migration_backfill``)만 지운다.

    올리기 표로 저장한 기록(``provenance=ticket``)과 ``blueprint`` 안의 다른 칸은 그대로 둔다.
    옛 주소 칸은 옮겨 적을 때 건드리지 않았으므로 그대로 둔다.

    Args:
        session: DB 세션.

    Returns:
        지운 기록 수.
    """
    removed = 0
    for order in legacy_orders(session):
        cur = get_current_blueprint(order)
        if cur is not None and cur.get("provenance") == PROVENANCE_BACKFILL:
            write_current(order, None)
            removed += 1
    session.flush()
    return removed


@dataclass(frozen=True)
class BlueprintCoverageReport:
    """빠짐없이 옮겨졌는지 확인한 결과. 주소만 남긴 것까지 쳐서 모두 옮겨져야 한다.

    Attributes:
        total: 옛 주소 칸에 값이 있는 주문 수.
        projected: 지금 도면 기록이 있는 주문 수.
        missing: 옛 주소는 있는데 기록이 없는 주문 수(0 이어야 끝난 것이다).
        coverage_complete: ``missing == 0`` 이면 True.
    """

    total: int
    projected: int
    missing: int
    coverage_complete: bool


def verify_blueprint_coverage(session: Session) -> BlueprintCoverageReport:
    """옛 주소가 있는 주문마다 지금 도면 기록이 있는지 확인한다.

    Args:
        session: DB 세션.

    Returns:
        :class:`BlueprintCoverageReport` (``missing==0`` 이면 끝난 것이다).
    """
    total = projected = 0
    for order in legacy_orders(session):
        total += 1
        if get_current_blueprint(order) is not None:
            projected += 1
    missing = total - projected
    return BlueprintCoverageReport(
        total=total, projected=projected, missing=missing, coverage_complete=(missing == 0)
    )
