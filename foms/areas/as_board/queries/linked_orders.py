"""이어 둔 주문의 일정과 실측 값을 한 번에 읽는다."""

from __future__ import annotations

from typing import Any

from models import Order, OrderScheduleDate


def _batch_load_ref_schedule_snapshot(ref_ids: set[int], db: Any) -> dict[int, dict[str, Any]]:
    """기준 주문들의 현재 시공일 스냅샷을 단일 in_() 쿼리로 배치 조회 (N+1 금지).

    JSONB 필터 없이 `id, status, deleted_at, erp_construction_date, scheduled_date,
    customer_name, partner_org_id` 7개 컬럼만 읽는다(색인 없는 JSONB 를 훑지 않는다).
    customer_name 은 배지에 번호 대신 고객명을 보이려고 읽는다 — 별도 쿼리를 만들지 않고
    이미 열려 있는 배치 조회에 컬럼만 추가한다. partner_org_id 는 보는 사람이 그 주문을 읽을 수
    있는지(협력사 계정) 판정용이다(:func:`_viewer_can_read_ref`).

    Args:
        ref_ids: 조회할 기준 주문 id 집합.
        db: SQLAlchemy 세션.

    Returns:
        ``{ref_order_id: {"current_date": str|None, "missing": bool,
        "customer_name": str|None, "partner_org_id": int|None}}``. missing=True 는 DELETED 상태이거나
        soft-delete(``deleted_at`` 존재)된 경우. 결과에 없는 id 는 호출측이
        "조회 불가(orphan)"로 처리한다.
    """
    if not ref_ids:
        return {}
    query_rows = (
        db.query(
            Order.id,
            Order.status,
            Order.deleted_at,
            Order.erp_construction_date,
            Order.scheduled_date,
            Order.customer_name,
            Order.partner_org_id,
        )
        .filter(Order.id.in_(ref_ids))
        .all()
    )
    snapshot: dict[int, dict[str, Any]] = {}
    for oid, status, deleted_at, erp_date, sched_date, customer_name, partner_org_id in query_rows:
        missing = bool(deleted_at) or str(status or "") == "DELETED"
        snapshot[int(oid)] = {
            "current_date": erp_date or sched_date or None,
            "missing": missing,
            "customer_name": customer_name or None,
            "partner_org_id": partner_org_id,
        }
    return snapshot


def _batch_load_ref_measurement_snapshot(
    ref_ids: set[int], db: Any
) -> dict[int, dict[str, Any]]:
    """기준 실측 주문들의 **현재 실측일**·고객명을 렌더 행 한정으로 배치 조회한다.

    쿼리 2개뿐이다: ① 기준 주문 메타(id/status/deleted_at/customer_name),
    ② `order_schedule_dates` 의 `kind='measurement'` 날짜(가장 이른 날은 읽은 뒤 고른다). 둘 다 `in_()` 한정이라
    전체 스캔·N+1 이 없고 JSONB 술어도 쓰지 않는다.
    싱크 컬럼(`erp_measurement_date`)을 읽지 않는 이유 — 복수 실측 일정 중 첫 날짜만 담아
    SSOT 가 아니다(쓰기 API `_ref_measurement_date` 와 같은 규약).

    Args:
        ref_ids: 조회할 기준 실측 주문 id 집합.
        db: SQLAlchemy 세션.

    Returns:
        ``{ref_order_id: {"measurement_date": str|None, "customer_name": str|None,
        "missing": bool}}``. missing=True 는 DELETED·soft-delete 된 기준 주문.
        결과에 없는 id 는 호출측이 "조회 불가(orphan)"로 처리한다.
    """
    if not ref_ids:
        return {}
    snapshot: dict[int, dict[str, Any]] = {}
    for oid, status, deleted_at, customer_name in (
        db.query(Order.id, Order.status, Order.deleted_at, Order.customer_name)
        .filter(Order.id.in_(ref_ids))
        .all()
    ):
        snapshot[int(oid)] = {
            "measurement_date": None,
            "customer_name": customer_name or None,
            "missing": bool(deleted_at) or str(status or "") == "DELETED",
        }
    if snapshot:
        _fill_first_measurement_dates(snapshot, db)
    return snapshot


def _fill_first_measurement_dates(snapshot: dict[int, dict[str, Any]], db: Any) -> None:
    """주문마다 가장 이른 실측일을 한 번에 읽어 ``measurement_date`` 에 채운다."""
    date_rows = (
        db.query(OrderScheduleDate.order_id, OrderScheduleDate.date)
        .filter(
            OrderScheduleDate.order_id.in_(list(snapshot.keys())),
            OrderScheduleDate.kind == "measurement",
        )
        .all()
    )
    for oid, value in date_rows:
        entry = snapshot.get(int(oid))
        text = str(value or "").strip()
        if entry is None or not text:
            continue
        current = entry["measurement_date"]
        if current is None or text < current:
            entry["measurement_date"] = text
