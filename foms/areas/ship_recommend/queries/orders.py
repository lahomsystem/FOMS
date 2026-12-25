"""추천에 쓸 주문과 작업자 이름을 한 번에 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import load_only

from models import InstallationWorker, Order


def _load_orders_map(db, ids: list[int]) -> dict[int, Order]:
    if not ids:
        return {}
    rows = (
        db.query(Order)
        .options(
            load_only(
                Order.id,
                Order.status,
                Order.deleted_at,
                Order.address,
                Order.is_erp_order,
                Order.structured_data,
                Order.customer_name,
                Order.lat,
                Order.lng,
                Order.geocode_status,
                Order.scheduled_date,
                # 별도 시공 판정(지방 상차 · 상차 표)에 쓰는 칸 — 안 실으면 주문마다 따로 읽는다(N+1).
                Order.is_regional,
                Order.shipping_scheduled_date,
                Order.erp_stage_code,
            )
        )
        .filter(Order.id.in_(ids), Order.active_filter())
        .all()
    )
    return {o.id: o for o in rows}


def _worker_name_map(db, worker_ids: list) -> dict[int, str]:
    """crew worker_id 들을 **한 번에** display_name 으로 해석한다(연결 표시용).

    예전에는 연결된 추천 1건마다 따로 조회했다(N+1, 2026-10-01 성능 검사 P1-4).
    """
    ids = sorted({int(w) for w in worker_ids if w is not None})
    if not ids:
        return {}
    rows = (
        db.query(InstallationWorker)
        .options(load_only(InstallationWorker.id, InstallationWorker.display_name))
        .filter(InstallationWorker.id.in_(ids))
        .all()
    )
    return {w.id: w.display_name for w in rows}
